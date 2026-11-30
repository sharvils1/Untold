"""OpenAI adapter against a FAKE HTTP transport shaped from the documentation (spec 07).

None of this is a real call to OpenAI. Live behaviour is only claimed from `pytest -m live`.
"""

import base64
import json

import httpx
import pytest

from app.config import AISettings
from app.imagegen.openai_provider import MAX_RETRIES, OpenAIProvider
from app.imagegen.provider import MESSAGES, ProviderError

KEY = "sk-test-" + "k3y" * 8
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 32
SCHEMA = {"type": "object", "properties": {}, "required": [], "additionalProperties": False}


def settings(**over):
    values = {"openai_api_key": KEY, "openai_text_model": "text-m", "openai_image_model": "img-m"}
    return AISettings(_env_file=None, **(values | over))


class Fake:
    """Replays queued responses per path and records every request."""

    def __init__(self, models=("text-m", "img-m")):
        self.queue: dict[str, list] = {}
        self.requests: list[httpx.Request] = []
        self.models = list(models)

    def push(self, path, *items):
        self.queue.setdefault(path, []).extend(items)

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        path = request.url.path.removeprefix("/v1")
        if path == "/models" and path not in self.queue:
            return httpx.Response(200, json={"data": [{"id": m} for m in self.models]})
        item = self.queue[path].pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    def calls(self, path):
        return [r for r in self.requests if r.url.path == "/v1" + path]


def provider(fake=None, **over):
    fake = fake or Fake()
    sleeps: list[float] = []
    p = OpenAIProvider(settings(**over), httpx.MockTransport(fake), sleeps.append)
    return p, fake, sleeps


def text_ok(payload):
    body = {
        "output": [
            {"type": "message", "content": [{"type": "output_text", "text": json.dumps(payload)}]}
        ],
        "usage": {"input_tokens": 10, "output_tokens": 5, "total_tokens": 15, "secret": 1},
    }
    return httpx.Response(200, json=body, headers={"x-request-id": "req_1"})


def image_ok(data=PNG, usage=None):
    body = {
        "data": [{"b64_json": base64.b64encode(data).decode()}],
        "usage": usage or {"output_tokens": 7},
    }
    return httpx.Response(200, json=body, headers={"x-request-id": "req_img"})


def err(status, code=None, headers=None):
    return httpx.Response(status, json={"error": {"code": code, "message": f"leak {KEY}"}},
                          headers=headers or {})  # fmt: skip


def call_text(p):
    return p.structured_text("be exact", {"claims": []}, "x", SCHEMA)


def test_text_success_sends_documented_request_and_keeps_only_known_usage():
    p, fake, _ = provider()
    fake.push("/responses", text_ok({"proposals": []}))
    r = call_text(p)
    assert r.data == {"proposals": []} and r.request_id == "req_1" and r.model == "text-m"
    assert r.usage == {"input_tokens": 10, "output_tokens": 5, "total_tokens": 15}
    req = fake.calls("/responses")[0]
    body = json.loads(req.content)
    assert (
        body["text"]["format"]["type"] == "json_schema" and body["text"]["format"]["strict"] is True
    )
    assert body["model"] == "text-m" and body["store"] is False
    assert req.headers["authorization"] == f"Bearer {KEY}"


def test_image_generation_request_and_result():
    p, fake, _ = provider(ai_image_size="1024x1024", ai_image_quality="low")
    fake.push("/images/generations", image_ok())
    r = p.generate_image("a lantern", "1024x1024", "low", "hash123")
    assert r.data == PNG and r.mime == "image/png" and r.usage == {"output_tokens": 7}
    body = json.loads(fake.calls("/images/generations")[0].content)
    assert body == {"model": "img-m", "prompt": "a lantern", "size": "1024x1024", "quality": "low",
                    "n": 1, "output_format": "png", "safety_identifier": "hash123"}  # fmt: skip


def test_image_edit_is_multipart_with_the_photo():
    p, fake, _ = provider()
    fake.push("/images/edits", image_ok())
    p.edit_image("stylise", PNG, "1024x1024", "low", "h")
    req = fake.calls("/images/edits")[0]
    assert req.headers["content-type"].startswith("multipart/form-data")
    assert b'name="image[]"' in req.content and b'name="prompt"' in req.content


def test_model_must_be_listed_and_listing_is_cached():
    p, fake, _ = provider(Fake(models=("text-m",)))
    with pytest.raises(ProviderError) as e:
        p.generate_image("x", "1024x1024", "low", "h")
    assert e.value.code == "model_unavailable"
    assert not fake.calls("/images/generations")  # the provider was not asked to generate
    fake.push("/responses", text_ok({}), text_ok({}))
    call_text(p)
    call_text(p)
    assert len(fake.calls("/models")) == 1


def test_unconfigured_makes_no_request():
    fake = Fake()
    p = OpenAIProvider(AISettings(_env_file=None), httpx.MockTransport(fake), lambda s: None)
    assert not p.text_available and not p.image_available
    with pytest.raises(ProviderError) as e:
        call_text(p)
    assert e.value.code == "not_configured" and fake.requests == []


@pytest.mark.parametrize(
    ("first", "code"),
    [
        (err(500), "provider_unavailable"),
        (err(429), "provider_rate_limited"),
        (httpx.ReadTimeout("slow"), "provider_timeout"),
        (httpx.ConnectError("down"), "provider_unavailable"),
    ],
)
def test_transient_failures_retry_then_succeed(first, code):
    p, fake, sleeps = provider()
    fake.push("/responses", first, text_ok({"ok": 1}))
    assert call_text(p).attempts == 2
    assert len(sleeps) == 1


@pytest.mark.parametrize(
    ("failure", "code"),
    [
        (lambda: err(500), "provider_unavailable"),
        (lambda: err(429), "provider_rate_limited"),
        (lambda: httpx.ReadTimeout("slow"), "provider_timeout"),
    ],
)
def test_retries_are_bounded(failure, code):
    p, fake, sleeps = provider()
    fake.push("/responses", *[failure() for _ in range(MAX_RETRIES + 3)])
    with pytest.raises(ProviderError) as e:
        call_text(p)
    assert e.value.code == code and e.value.attempts == MAX_RETRIES + 1
    assert len(fake.calls("/responses")) == MAX_RETRIES + 1 and len(sleeps) == MAX_RETRIES


@pytest.mark.parametrize(
    ("response", "code"),
    [
        (err(400, "moderation_blocked"), "moderation_blocked"),
        (err(400, "invalid_request"), "provider_rejected"),
        (err(401), "provider_rejected"),
        (err(403), "provider_rejected"),
        (err(429, "insufficient_quota"), "provider_quota"),
    ],
)
def test_user_and_quota_errors_are_not_retried(response, code):
    p, fake, sleeps = provider()
    fake.push("/images/generations", response)
    with pytest.raises(ProviderError) as e:
        p.generate_image("x", "1024x1024", "low", "h")
    assert e.value.code == code and len(fake.calls("/images/generations")) == 1 and sleeps == []


def test_retry_after_is_honoured_and_capped():
    p, fake, sleeps = provider()
    fake.push("/responses", err(429, headers={"retry-after": "7"}),
              err(429, headers={"retry-after": "999"}), text_ok({}))  # fmt: skip
    call_text(p)
    assert sleeps == [7.0, 20.0]


@pytest.mark.parametrize(
    "bad",
    [
        httpx.Response(200, json={"data": []}),
        httpx.Response(200, json={"data": [{"b64_json": "!!not base64!!"}]}),
        httpx.Response(
            200, json={"data": [{"b64_json": base64.b64encode(b"GIF89a....").decode()}]}
        ),
        httpx.Response(200, json={"data": [{"b64_json": ""}]}),
        httpx.Response(200, content=b"<html>"),
    ],
)
def test_bad_image_bodies_are_invalid_output(bad):
    p, fake, _ = provider()
    fake.push("/images/generations", bad)
    with pytest.raises(ProviderError) as e:
        p.generate_image("x", "1024x1024", "low", "h")
    assert e.value.code == "invalid_output"


@pytest.mark.parametrize(
    "bad",
    [
        httpx.Response(200, json={"output": []}),
        httpx.Response(
            200,
            json={
                "output": [{"type": "message", "content": [{"type": "output_text", "text": "[1]"}]}]
            },
        ),
        httpx.Response(
            200,
            json={
                "output": [
                    {"type": "message", "content": [{"type": "output_text", "text": "nope"}]}
                ]
            },
        ),
        httpx.Response(200, content=b"x"),
    ],
)
def test_bad_text_bodies_are_invalid_output(bad):
    p, fake, _ = provider()
    fake.push("/responses", bad)
    with pytest.raises(ProviderError) as e:
        call_text(p)
    assert e.value.code == "invalid_output"


def test_refusal_is_reported():
    p, fake, _ = provider()
    fake.push(
        "/responses",
        httpx.Response(
            200,
            json={
                "output": [{"type": "message", "content": [{"type": "refusal", "refusal": "no"}]}]
            },
        ),
    )
    with pytest.raises(ProviderError) as e:
        call_text(p)
    assert e.value.code == "provider_refused"


def test_the_key_never_appears_in_errors_settings_or_messages():
    p, fake, _ = provider()
    fake.push("/responses", err(500), err(500), err(500))
    with pytest.raises(ProviderError) as e:
        call_text(p)
    shown = " ".join(
        [str(e.value), repr(e.value), e.value.message, repr(p.settings), str(p.settings)]
    )
    assert KEY not in shown and "k3yk3y" not in shown
    assert all(KEY not in m for m in MESSAGES.values())


def test_every_code_has_a_message_and_status():
    for code in MESSAGES:
        assert ProviderError(code).message and 400 <= ProviderError(code).status < 600


def test_text_request_body_contains_only_the_payload_given():
    p, fake, _ = provider()
    fake.push("/responses", text_ok({}))
    p.structured_text("rules", {"claims": [{"alias": "c1", "label": "Maps"}]}, "x", SCHEMA)
    body = json.loads(fake.calls("/responses")[0].content)
    assert json.loads(body["input"]) == {"claims": [{"alias": "c1", "label": "Maps"}]}
    assert KEY not in json.dumps(body)
