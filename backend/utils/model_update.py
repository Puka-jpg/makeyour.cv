from typing import Any

from fastapi import HTTPException
from pydantic import BaseModel


def apply_update(row: Any, payload: BaseModel) -> None:
    """Copy every field the client sent, so null clears a field.

    Null on a NOT NULL column is skipped rather than failing the save.
    """
    columns = row.__table__.c
    for key, value in payload.model_dump(exclude_unset=True).items():
        if key not in columns:
            continue
        if value is None and not columns[key].nullable:
            continue
        setattr(row, key, value)
    # the payload may carry only one of the dates, so check the merged row
    start, end = getattr(row, "start_date", None), getattr(row, "end_date", None)
    if start and end and end < start:
        raise HTTPException(422, "End date is before the start date")


def fit_strings(row: Any) -> None:
    """Cut text to its column length, for values we did not type ourselves."""
    for col in row.__table__.c:
        limit = getattr(col.type, "length", None)
        value = getattr(row, col.key, None)
        if limit and isinstance(value, str) and len(value) > limit:
            setattr(row, col.key, value[:limit])
