"""Opt-in smoke test against the REAL OpenAI API (spec 07). Run: `uv run pytest -m live`.

Skipped unless OPENAI_API_KEY, OPENAI_TEXT_MODEL and OPENAI_IMAGE_MODEL are set in the environment
or the git-ignored .env. It spends a small amount of money (one text call, one low-quality image).
Record the result in docs/kiro-usage/openai-model-verification.md only if it was actually run.
Prints no key.
"""

import pytest

from app.cards import proposals
from app.config import get_ai_settings
from app.imagegen.openai_provider import OpenAIProvider, image_mime
from app.imagegen.prompt import build_prompt

pytestmark = pytest.mark.live


def attr(n, label, value):
    return {"id": f"00000000-0000-4000-8000-{n:012d}", "category": "interest", "label": label,
            "value": value, "basis": "explicit", "confidence": 0.7, "status": "confirmed"}  # fmt: skip


@pytest.fixture(scope="module")
def provider():
    settings = get_ai_settings()
    if not (settings.text_enabled and settings.image_enabled):
        pytest.skip("OPENAI_API_KEY, OPENAI_TEXT_MODEL and OPENAI_IMAGE_MODEL are not all set")
    p = OpenAIProvider(settings)
    yield p
    p.close()


def test_configured_models_are_listed_by_the_provider(provider):
    provider.check_model("text")
    provider.check_model("image")


def test_a_structured_text_call_returns_valid_proposals(provider):
    attrs = [attr(1, "Folklore", "Likes reading folk tales."),
             attr(2, "Maps", "Collects old maps.")]  # fmt: skip
    payload, claims = proposals.payload_for(attrs)
    result = provider.structured_text(
        proposals.INSTRUCTIONS, payload, "card_proposals",
        proposals.response_schema([c["alias"] for c in payload["claims"]]),
    )  # fmt: skip
    kept, rejected = proposals.validate_all(result.data, claims, "c" * 64)
    print(f"live text: kept={len(kept)} rejected={rejected} usage={result.usage}")
    assert isinstance(result.data, dict) and result.request_id


def test_a_low_quality_image_is_returned_as_a_real_image(provider):
    spec = {"mode": "abstract", "archetype": "seer", "palette": "ink", "motif": "moon",
            "mood": "calm"}  # fmt: skip
    result = provider.generate_image(build_prompt(spec), "1024x1024", "low", "live-smoke-test")
    print(f"live image: bytes={len(result.data)} mime={result.mime} usage={result.usage}")
    assert image_mime(result.data) == result.mime and len(result.data) > 1000
