from datetime import datetime

from pydantic import BaseModel


class ProviderOut(BaseModel):
    id: str
    label: str
    summary: str


class PromptIncludes(BaseModel):
    """Which profile fields were placed in the prompt, so the UI can tell the user."""

    display_name: bool
    introduction: bool
    interests: list[str]


class PromptOut(BaseModel):
    provider: str
    provider_label: str
    extraction_id: str
    schema_version: str
    prompt_version: str
    issued_at: datetime
    prompt: str
    includes: PromptIncludes
