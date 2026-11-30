"""Fakes for the AI provider and image store (spec 07).

THESE ARE FAKES. They stand in for OpenAI and Supabase Storage in tests and must never be
presented as a real call in documents or demos.
"""

import base64
import io
import time

from PIL import Image

from app.config import AISettings
from app.imagegen.dependency import AIContext
from app.imagegen.provider import ImageResult, ProviderError, TextResult
from app.imagegen.storage import StorageError

SECRET = "sk-test-" + "z9y8" * 8


def png_bytes(color=(40, 20, 80), size=(64, 64)) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", size, color).save(out, format="PNG")
    return out.getvalue()


def photo_bytes(fmt="JPEG", size=(300, 200), exif=True) -> bytes:
    out = io.BytesIO()
    img = Image.new("RGB", size, (200, 120, 60))
    if exif and fmt == "JPEG":
        tags = Image.Exif()
        tags[0x010F] = "SECRET-CAMERA-MAKER"
        tags[0x8825] = {1: "N", 2: (51.0, 30.0, 0.0)}  # GPS block
        img.save(out, format=fmt, exif=tags)
    else:
        img.save(out, format=fmt)
    return out.getvalue()


def settings(**over) -> AISettings:
    values = {
        "openai_api_key": SECRET,
        "openai_text_model": "fake-text",
        "openai_image_model": "fake-image",
    }
    return AISettings(_env_file=None, **(values | over))


def grounded(payload, n=1, title_claims=2):
    """A well-formed, grounded model reply built from the payload it was given."""
    claims = payload["claims"]
    aliases = [c["alias"] for c in claims]
    first = claims[0]
    proposals = []
    palettes = ["ink", "rust", "tide"]
    for i in range(n):
        proposals.append(
            {
                "title": " and ".join(c["label"] for c in claims[:title_claims])[:60],
                "statements": [{"text": first["value"], "cites": [aliases[0]]}],
                "palette": palettes[i % 3],
                "motif": "lantern",
                "composition": "framed" if 2 <= len(claims) <= 5 else "centered",
            }
        )
    return {"proposals": proposals}


class FakeProvider:
    name = "fake"
    text_model = "fake-text"
    image_model = "fake-image"

    def __init__(self, text=True, image=True):
        self._text, self._image = text, image
        self.text_calls: list[dict] = []
        self.image_calls: list[dict] = []
        self.text_reply = grounded  # callable(payload) -> dict, or a dict, or ProviderError
        self.image_reply = None  # bytes, ProviderError, or callable
        self.checked: list[str] = []
        self.delay = 0.0  # seconds to wait inside a call, so a browser can see the pending state

    @property
    def text_available(self):
        return self._text

    @property
    def image_available(self):
        return self._image

    def check_model(self, kind):
        self.checked.append(kind)

    def structured_text(self, instructions, payload, schema_name, schema):
        self.text_calls.append({"instructions": instructions, "payload": payload, "schema": schema})
        if self.delay:
            time.sleep(self.delay)
        reply = self.text_reply
        if isinstance(reply, ProviderError):
            raise reply
        data = reply(payload) if callable(reply) else reply
        return TextResult(
            data, "fake-text", "req_fake_text", {"input_tokens": 11, "output_tokens": 7}
        )

    def _make_image(self, record):
        self.image_calls.append(record)
        if self.delay:
            time.sleep(self.delay)
        reply = self.image_reply
        if isinstance(reply, ProviderError):
            raise reply
        data = reply() if callable(reply) else (reply or png_bytes())
        return ImageResult(
            data, "image/png", "fake-image", "req_fake_image", {"output_tokens": 1000}
        )

    def generate_image(self, prompt, size, quality, safety_identifier):
        return self._make_image(
            {
                "kind": "generate",
                "prompt": prompt,
                "size": size,
                "quality": quality,
                "safety_identifier": safety_identifier,
            }  # fmt: skip
        )

    def edit_image(self, prompt, photo_png, size, quality, safety_identifier):
        return self._make_image(
            {
                "kind": "edit",
                "prompt": prompt,
                "photo": photo_png,
                "size": size,
                "quality": quality,
                "safety_identifier": safety_identifier,
            }  # fmt: skip
        )


class FakeStore:
    def __init__(self):
        self.objects: dict[str, tuple[bytes, str]] = {}
        self.fail_put = False
        self.fail_delete = False

    def put(self, path, data, mime):
        if self.fail_put:
            raise StorageError("put")
        self.objects[path] = (data, mime)

    def get(self, path):
        if path not in self.objects:
            raise StorageError("get 404")
        return self.objects[path][0]

    def delete(self, path):
        if self.fail_delete:
            raise StorageError("delete")
        self.objects.pop(path, None)

    def delete_prefix(self, prefix):
        if self.fail_delete:
            raise StorageError("delete")
        gone = [p for p in self.objects if p.startswith(prefix.rstrip("/") + "/")]
        for p in gone:
            del self.objects[p]
        return gone


def install(app, provider=None, store=None, **settings_over) -> AIContext:
    ctx = AIContext(settings(**settings_over), provider, store)
    app.state.ai = ctx
    return ctx


def b64(data: bytes) -> str:
    return base64.b64encode(data).decode()
