"""Provider interface for AI expression (spec 07). No I/O here.

`app/imagegen` is the only package that talks to an AI provider. Other modules receive an object
that satisfies `AIProvider` and never see an HTTP client or a key.
"""

from dataclasses import dataclass, field
from typing import Any, Protocol

# Stable machine-readable failure codes. Messages are fixed and never contain provider text.
MESSAGES = {
    "not_configured": "AI features are not set up on this server.",
    "model_unavailable": "The configured AI model is not available to this server.",
    "provider_unavailable": "The AI provider could not be reached. Nothing was changed.",
    "provider_timeout": "The AI provider took too long. Nothing was changed.",
    "provider_rate_limited": "The AI provider is busy. Try again in a little while.",
    "provider_quota": "The AI provider account has no capacity left. Nothing was changed.",
    "moderation_blocked": "The AI provider declined this request. Change the choices and retry.",
    "provider_refused": "The AI provider declined to answer. Nothing was changed.",
    "provider_rejected": "The AI provider rejected the request. Nothing was changed.",
    "invalid_output": "The AI provider returned something that could not be used.",
}
HTTP_STATUS = {
    "not_configured": 503,
    "model_unavailable": 503,
    "provider_unavailable": 502,
    "provider_timeout": 504,
    "provider_rate_limited": 503,
    "provider_quota": 503,
    "moderation_blocked": 422,
    "provider_refused": 422,
    "provider_rejected": 502,
    "invalid_output": 502,
}


class ProviderError(Exception):
    """A provider call failed. `code` is one of MESSAGES; `request_id` is the provider's id."""

    def __init__(self, code: str, request_id: str | None = None, attempts: int = 1):
        super().__init__(code)
        self.code = code
        self.request_id = request_id
        self.attempts = attempts

    @property
    def message(self) -> str:
        return MESSAGES[self.code]

    @property
    def status(self) -> int:
        return HTTP_STATUS[self.code]


@dataclass(frozen=True)
class TextResult:
    data: dict[str, Any]
    model: str
    request_id: str | None
    usage: dict[str, int] = field(default_factory=dict)
    attempts: int = 1


@dataclass(frozen=True)
class ImageResult:
    data: bytes
    mime: str
    model: str
    request_id: str | None
    usage: dict[str, int] = field(default_factory=dict)
    attempts: int = 1


class AIProvider(Protocol):
    name: str
    text_model: str | None
    image_model: str | None

    @property
    def text_available(self) -> bool: ...

    @property
    def image_available(self) -> bool: ...

    def check_model(self, kind: str) -> None:
        """Raise ProviderError(model_unavailable) unless the model is listed by the provider."""

    def structured_text(
        self, instructions: str, payload: dict[str, Any], schema_name: str, schema: dict[str, Any]
    ) -> TextResult: ...

    def generate_image(
        self, prompt: str, size: str, quality: str, safety_identifier: str
    ) -> ImageResult: ...

    def edit_image(
        self, prompt: str, photo_png: bytes, size: str, quality: str, safety_identifier: str
    ) -> ImageResult: ...
