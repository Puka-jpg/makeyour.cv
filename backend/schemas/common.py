from datetime import datetime
from typing import Annotated, Any, List, Optional, Self, TypeVar

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    EmailStr,
    model_validator,
)

# one account per address, whatever case it is typed in
Email = Annotated[EmailStr, AfterValidator(str.lower)]

T = TypeVar("T")


def _none_to_empty(v: Any) -> Any:
    return [] if v is None else v


# the model sends null for an empty list often enough to fail both attempts
Items = Annotated[List[T], BeforeValidator(_none_to_empty)]


class ErrorResponseSchema(BaseModel):
    detail: str


# Base schemas for reusability
class TimestampSchema(BaseModel):
    """Timestamp fields for responses"""

    created_at: datetime
    updated_at: Optional[datetime] = None


class ContentBaseSchema(BaseModel):
    """Base for content with display ordering"""

    display_order: int = 0
    is_active: bool = True


class EnhancementMetadataSchema(BaseModel):
    """AI enhancement tracking metadata"""

    enhancement_prompt_used: Optional[str] = None
    last_enhanced_at: Optional[datetime] = None


class DateRangeSchema(BaseModel):
    """Rejects an end before the start. Input schemas only: old rows must still load."""

    @model_validator(mode="after")
    def _end_after_start(self) -> Self:
        start = getattr(self, "start_date", None)
        end = getattr(self, "end_date", None)
        if start and end and end < start:
            raise ValueError("End date is before the start date")
        return self
