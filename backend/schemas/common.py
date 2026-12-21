from datetime import datetime
from typing import Annotated, Optional, Self

from pydantic import AfterValidator, BaseModel, EmailStr, model_validator

# one account per address, whatever case it is typed in
Email = Annotated[EmailStr, AfterValidator(str.lower)]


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
