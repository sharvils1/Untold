"""OpenAI adapter (spec 07). The only code that holds `OPENAI_API_KEY`.

Endpoints (checked against the OpenAI documentation; see
docs/kiro-usage/openai-model-verification.md):
  GET  /v1/models              model listing, used to verify configured model names
  POST /v1/responses           structured text (text.format json_schema, strict)
  POST /v1/images/generations  image from a prompt, b64_json
  POST /v1/images/edits        image from a photo and a prompt (multipart, image[])

Errors are mapped to stable codes. Provider error bodies, headers and the key are never copied into
exceptions or logs. Only transient failures are retried, at most MAX_RETRIES times.
"""

import base64
import binascii
import json
import logging
import threading
import time
from collections.abc import Callable
from typing import Any

import httpx

from app.config import AISettings
from app.imagegen.provider import ImageResult, ProviderError, TextResult

log = logging.getLogger("app.imagegen")

MAX_RETRIES = 2
MAX_RETRY_AFTER = 20.0
MODELS_TTL = 600.0
MAX_IMAGE_BYTES = 10 * 1024 * 1024
USAGE_KEYS = ("input_tokens", "output_tokens", "total_tokens")
_TRANSIENT = {408, 409, 500, 502, 503, 504}


def image_mime(data: bytes) -> str | None:
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


def _usage(body: dict[str, Any]) -> dict[str, int]:
    raw = body.get("usage")
    if not isinstance(raw, dict):
        return {}
    return {k: raw[k] for k in USAGE_KEYS if isinstance(raw.get(k), int) and raw[k] >= 0}


class OpenAIProvider:
    name = "openai"

    def __init__(
        self,
        settings: AISettings,
        transport: httpx.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ):
        self.settings = settings
        self.text_model = settings.openai_text_model
        self.image_model = settings.openai_image_model
        self._key = settings.openai_api_key
        self._sleep = sleep
        self._clock = clock
        self._client = httpx.Client(
            base_url=settings.openai_base_url, transport=transport, follow_redirects=False
        )
        self._models: tuple[float, set[str]] | None = None
        self._lock = threading.Lock()

    # ---- availability ----------------------------------------------------------------------

    @property
    def text_available(self) -> bool:
        return self.settings.text_enabled

    @property
    def image_available(self) -> bool:
        return self.settings.image_enabled

    def close(self) -> None:
        self._client.close()

    # ---- HTTP core -------------------------------------------------------------------------

    def _headers(self) -> dict[str, str]:
        if self._key is None:
            raise ProviderError("not_configured")
        return {"Authorization": f"Bearer {self._key.get_secret_value()}"}

    @staticmethod
    def _classify(response: httpx.Response) -> str:
        status = response.status_code
        try:
            error = response.json().get("error") or {}
        except (ValueError, AttributeError):
            error = {}
        code = error.get("code") if isinstance(error, dict) else None
        if status == 429:
            return "provider_quota" if code == "insufficient_quota" else "provider_rate_limited"
        if code == "moderation_blocked":
            return "moderation_blocked"
        if status in _TRANSIENT:
            return "provider_unavailable"
        return "provider_rejected"

    def _retry_delay(self, attempt: int, response: httpx.Response | None) -> float:
        if response is not None:
            try:
                return min(float(response.headers.get("retry-after", "")), MAX_RETRY_AFTER)
            except ValueError:
                pass
        return min(0.5 * (2**attempt), MAX_RETRY_AFTER)

    def _send(
        self, method: str, path: str, timeout: float, **kwargs: Any
    ) -> tuple[httpx.Response, int]:
        """One logical call with retries. Returns the 2xx response and the number of attempts."""
        headers = self._headers()
        last: ProviderError | None = None
        for attempt in range(MAX_RETRIES + 1):
            response: httpx.Response | None = None
            try:
                response = self._client.request(
                    method, path, headers=headers, timeout=timeout, **kwargs
                )
            except httpx.TimeoutException:
                last = ProviderError("provider_timeout", attempts=attempt + 1)
            except httpx.HTTPError:
                last = ProviderError("provider_unavailable", attempts=attempt + 1)
            else:
                request_id = response.headers.get("x-request-id")
                if response.is_success:
                    return response, attempt + 1
                code = self._classify(response)
                last = ProviderError(code, request_id, attempt + 1)
                if code not in ("provider_unavailable", "provider_rate_limited"):
                    break
            if attempt < MAX_RETRIES:
                self._sleep(self._retry_delay(attempt, response))
        assert last is not None
        log.warning("provider call failed code=%s attempts=%d", last.code, last.attempts)
        raise last

    # ---- models ----------------------------------------------------------------------------

    def _model_ids(self) -> set[str]:
        with self._lock:
            now = self._clock()
            if self._models is not None and now - self._models[0] < MODELS_TTL:
                return self._models[1]
        response, _ = self._send("GET", "/models", 15.0)
        try:
            ids = {m["id"] for m in response.json()["data"] if isinstance(m.get("id"), str)}
        except (ValueError, KeyError, TypeError, AttributeError):
            raise ProviderError("invalid_output", response.headers.get("x-request-id")) from None
        with self._lock:
            self._models = (now, ids)
        return ids

    def check_model(self, kind: str) -> None:
        model = self.text_model if kind == "text" else self.image_model
        if self._key is None or not model:
            raise ProviderError("not_configured")
        if model not in self._model_ids():
            raise ProviderError("model_unavailable")

    # ---- text ------------------------------------------------------------------------------

    def structured_text(
        self, instructions: str, payload: dict[str, Any], schema_name: str, schema: dict[str, Any]
    ) -> TextResult:
        self.check_model("text")
        body = {
            "model": self.text_model,
            "instructions": instructions,
            "input": json.dumps(payload, ensure_ascii=False, sort_keys=True),
            "text": {
                "format": {
                    "type": "json_schema",
                    "name": schema_name,
                    "strict": True,
                    "schema": schema,
                }  # fmt: skip
            },
            "store": False,
        }
        response, attempts = self._send("POST", "/responses", self.settings.ai_text_timeout,
                                        json=body)  # fmt: skip
        request_id = response.headers.get("x-request-id")
        try:
            data = response.json()
            text = None
            for item in data.get("output", []):
                for part in item.get("content", []) if item.get("type") == "message" else []:
                    if part.get("type") == "refusal":
                        raise ProviderError("provider_refused", request_id, attempts)
                    if part.get("type") == "output_text" and isinstance(part.get("text"), str):
                        text = part["text"]
            parsed = json.loads(text) if text is not None else None
        except ProviderError:
            raise
        except (ValueError, TypeError, AttributeError):
            raise ProviderError("invalid_output", request_id, attempts) from None
        if not isinstance(parsed, dict):
            raise ProviderError("invalid_output", request_id, attempts)
        return TextResult(parsed, str(self.text_model), request_id, _usage(data), attempts)

    # ---- images ----------------------------------------------------------------------------

    def _image_result(self, response: httpx.Response, attempts: int) -> ImageResult:
        request_id = response.headers.get("x-request-id")
        try:
            body = response.json()
            raw = base64.b64decode(body["data"][0]["b64_json"], validate=True)
        except (ValueError, KeyError, IndexError, TypeError, binascii.Error):
            raise ProviderError("invalid_output", request_id, attempts) from None
        mime = image_mime(raw)
        if mime is None or not raw or len(raw) > MAX_IMAGE_BYTES:
            raise ProviderError("invalid_output", request_id, attempts)
        return ImageResult(raw, mime, str(self.image_model), request_id, _usage(body), attempts)

    def generate_image(
        self, prompt: str, size: str, quality: str, safety_identifier: str
    ) -> ImageResult:
        self.check_model("image")
        body = {
            "model": self.image_model, "prompt": prompt, "size": size, "quality": quality,
            "n": 1, "output_format": "png", "safety_identifier": safety_identifier,
        }  # fmt: skip
        response, attempts = self._send(
            "POST", "/images/generations", self.settings.ai_image_timeout, json=body
        )
        return self._image_result(response, attempts)

    def edit_image(
        self, prompt: str, photo_png: bytes, size: str, quality: str, safety_identifier: str
    ) -> ImageResult:
        self.check_model("image")
        data = {
            "model": str(self.image_model), "prompt": prompt, "size": size, "quality": quality,
            "n": "1", "output_format": "png", "safety_identifier": safety_identifier,
        }  # fmt: skip
        files = [("image[]", ("photo.png", photo_png, "image/png"))]
        response, attempts = self._send(
            "POST", "/images/edits", self.settings.ai_image_timeout, data=data, files=files
        )
        return self._image_result(response, attempts)
