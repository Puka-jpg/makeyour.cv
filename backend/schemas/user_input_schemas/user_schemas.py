from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from schemas.common import Email


class UserUpdateSchema(BaseModel):
    """Schema for updating a user - all fields optional"""

    username: Optional[str] = None
    email: Optional[Email] = None


class UserResponseSchema(BaseModel):
    """What the client may see of a user, never the password hash"""

    id: UUID
    email: str
    first_name: str
    last_name: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
