import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class ProfileOut(BaseModel):
    """The caller's own profile. Owner-only data: this schema is never used for other users."""

    model_config = ConfigDict(extra="forbid")

    user_id: uuid.UUID
    display_name: str | None
    created_at: datetime
    updated_at: datetime
