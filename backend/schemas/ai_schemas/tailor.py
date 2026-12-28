from typing import List, Literal, Optional
from uuid import UUID

from pydantic import BaseModel, Field

from schemas.common import Items

Section = Literal["summary", "experience", "project"]
Field_ = Literal["summary_text", "description", "achievements", "highlights"]


class TailorInputSchema(BaseModel):
    job_description: str = Field(min_length=50, max_length=15000)


class RawSuggestion(BaseModel):
    """What the model returns; ids, fields and indexes are checked before use"""

    section: Section
    item_id: Optional[str] = None
    field: Field_
    index: Optional[int] = None
    # text being rewritten; picks the bullet, since the model's index drifts
    original: str = ""
    suggested: str
    reason: str = ""


class RawTailorOutput(BaseModel):
    suggestions: Items[RawSuggestion] = []


class RawRequirement(BaseModel):
    term: str
    covered: bool = False
    # resume words that show it; covered only counts when they are really there
    evidence: str = ""


class RawRequirements(BaseModel):
    requirements: Items[RawRequirement] = []


class SuggestionSchema(BaseModel):
    section: Section
    item_id: Optional[UUID] = None
    field: Field_
    # position in achievements/highlights; null for text fields
    index: Optional[int] = None
    original: str
    suggested: str
    reason: str
    # job-ad terms this rewrite adds that the resume never mentions
    added_terms: List[str]


class RequirementSchema(BaseModel):
    term: str
    covered: bool


class TailorOutputSchema(BaseModel):
    # the job's main asks, so even a poor match shows what is missing
    requirements: List[RequirementSchema]
    suggestions: List[SuggestionSchema]
