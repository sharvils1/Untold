"""Credential and configuration failures through the real adapter and the real API (spec 07).

The OpenAI adapter here is the REAL adapter code talking to a FAKE HTTP transport. No request
reaches OpenAI. These tests show that missing, wrong or misconfigured credentials fail safely; they
say nothing about how the real service behaves.
"""

import json

import httpx
import pytest
from aiutil import SECRET, FakeStore, settings
from test_cards_ai_api import ai, ask, pick, preview  # noqa: F401  (fixtures and helpers)
from test_cards_api import rich  # noqa: F401
from test_identity_api import get, h, post, stack, two_sources  # noqa: F401

from app.config import AISettings, ConfigError, get_ai_settings
from app.imagegen.dependency import AIContext, build_context
from app.imagegen.openai_provider import OpenAIProvider

SPEC = {"mode": "abstract", "archetype": "seer", "palette": "ink", "motif": "moon", "mood": "calm"}


class Upstream:
    """A fake OpenAI. `models` is what GET /v1/models lists; `status` forces an error."""

    def __init__(self, models=("text-m", "img-m"), status=None):
        self.models, self.status, self.requests = list(models), status, []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append((request.method, request.url.path))
        if self.status:
            return httpx.Response(
                self.status, json={"error": {"code": "invalid_api_key", "message": f"bad {SECRET}"}}
            )
        if request.url.path.endswith("/models"):
            return httpx.Response(200, json={"data": [{"id": m} for m in self.models]})
        return httpx.Response(500, json={"error": {}})


def real_adapter(app, upstream, **over):
    cfg = settings(**over)
    provider = OpenAIProvider(cfg, httpx.MockTransport(upstream), lambda s: None)
    app.state.ai = AIContext(cfg, provider, FakeStore())
    return provider


def api_start(s, uid="a"):
    p = post(s, "/api/avatars/preview", SPEC).json()
    return s.client.post("/api/avatars", data=SPEC | {"prompt_hash": p["prompt_hash"]}, headers=h())


# ---- configuration -------------------------------------------------------------------------


def test_nothing_set_means_nothing_is_enabled(monkeypatch):
    for name in ("OPENAI_API_KEY", "OPENAI_TEXT_MODEL", "OPENAI_IMAGE_MODEL"):
        monkeypatch.delenv(name, raising=False)
    s = get_ai_settings(env_file=None)
    assert not s.text_enabled and not s.image_enabled and s.openai_api_key is None
    ctx = build_context()
    assert ctx.provider is None and not ctx.text_available and not ctx.image_available


def test_a_key_without_a_model_enables_only_what_has_a_model():
    only_text = AISettings(_env_file=None, openai_api_key=SECRET, openai_text_model="t")
    assert only_text.text_enabled and not only_text.image_enabled
    only_image = AISettings(_env_file=None, openai_api_key=SECRET, openai_image_model="i")
    assert only_image.image_enabled and not only_image.text_enabled
    no_key = AISettings(_env_file=None, openai_text_model="t", openai_image_model="i")
    assert not no_key.text_enabled and not no_key.image_enabled


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("OPENAI_BASE_URL", "http://evil.example/v1"),
        ("OPENAI_BASE_URL", "ftp://api.openai.com"),
        ("AI_IMAGE_QUALITY", "ultra"),
        ("AI_IMAGE_SIZE", "huge"),
        ("AI_PER_DAY", "0"),
    ],
)
def test_bad_settings_are_rejected_by_name_without_echoing_values(monkeypatch, name, value):
    monkeypatch.setenv(name, value)
    monkeypatch.setenv("OPENAI_API_KEY", SECRET)
    with pytest.raises(ConfigError) as e:
        get_ai_settings(env_file=None)
    assert name in str(e.value) and value not in str(e.value) and SECRET not in str(e.value)


def test_a_misconfigured_environment_switches_the_features_off_instead_of_crashing(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", SECRET)
    monkeypatch.setenv("OPENAI_TEXT_MODEL", "t")
    monkeypatch.setenv("OPENAI_BASE_URL", "http://not-local.example")
    ctx = build_context()
    assert ctx.provider is None and not ctx.text_available


def test_the_key_is_never_printed_by_settings_or_the_context(monkeypatch):
    cfg = settings()
    ctx = AIContext(cfg, OpenAIProvider(cfg), None)
    assert SECRET not in repr(cfg) + str(cfg) + repr(ctx) + repr(cfg.model_dump())
    assert SECRET not in json.dumps(cfg.model_dump(mode="json"), default=str)


# ---- invalid credentials, through the API --------------------------------------------------


def test_a_rejected_key_fails_safely_for_wording(rich):
    upstream = Upstream(status=401)
    real_adapter(rich.app, upstream)
    ids = pick(rich, "Folklore", "Maps")
    r = ask(rich, ids)
    assert r.status_code == 502 and r.json()["code"] == "provider_rejected"
    assert SECRET not in r.text and "invalid_api_key" not in r.text
    assert rich.admin.execute("select count(*) from public.card_proposals").fetchone()[0] == 0
    assert rich.admin.execute("select outcome from public.ai_usage").fetchone()[0] == "released"
    assert get(rich, "/api/cards").status_code == 200  # the deterministic studio is untouched
    assert all(
        path.endswith("/models") for _, path in upstream.requests
    )  # nothing was sent but the list


def test_a_rejected_key_fails_safely_for_avatars(stack):
    upstream = Upstream(status=403)
    real_adapter(stack.app, upstream)
    started = api_start(stack)
    assert started.status_code == 202
    done = get(stack, f"/api/avatars/{started.json()['id']}").json()
    assert done["status"] == "failed" and done["error_code"] == "provider_rejected"
    assert SECRET not in json.dumps(done) and done["has_image"] is False
    assert stack.admin.execute("select outcome from public.ai_usage").fetchone()[0] == "released"
    assert all(path.endswith("/models") for _, path in upstream.requests)


def test_a_model_the_key_cannot_see_is_never_called(stack):
    upstream = Upstream(models=("some-other-model",))
    real_adapter(stack.app, upstream)
    done = get(stack, f"/api/avatars/{api_start(stack).json()['id']}").json()
    assert done["status"] == "failed" and done["error_code"] == "model_unavailable"
    assert [p for _, p in upstream.requests] == ["/v1/models"]  # listed, then stopped


def test_a_model_the_key_cannot_see_is_never_called_for_wording(rich):
    upstream = Upstream(models=("nothing-relevant",))
    real_adapter(rich.app, upstream)
    r = ask(rich, pick(rich, "Folklore", "Maps"))
    assert r.status_code == 503 and r.json()["code"] == "model_unavailable"
    assert [p for _, p in upstream.requests] == ["/v1/models"]


def test_an_unreachable_provider_is_a_typed_error_and_costs_nothing(stack):
    def down(request):
        raise httpx.ConnectError("no route")

    cfg = settings()
    stack.app.state.ai = AIContext(
        cfg, OpenAIProvider(cfg, httpx.MockTransport(down), lambda s: None), FakeStore()
    )
    done = get(stack, f"/api/avatars/{api_start(stack).json()['id']}").json()
    assert done["error_code"] == "provider_unavailable"
    assert stack.admin.execute("select outcome from public.ai_usage").fetchone()[0] == "released"


def test_status_reports_configuration_without_calling_the_provider(stack):
    upstream = Upstream()
    real_adapter(stack.app, upstream)
    body = get(stack, "/api/ai/status").json()
    assert body["text"]["available"] and body["image"]["available"]
    assert upstream.requests == []  # status never talks to OpenAI
    assert SECRET not in json.dumps(body)
