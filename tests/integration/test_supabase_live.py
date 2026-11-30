"""Opt-in test against a REAL Supabase project. Skipped unless configured.

Run: set SUPABASE_URL and SUPABASE_TEST_ACCESS_TOKEN (a real, unexpired user access token),
then `uv run pytest -m live -q`. Until this passes, no production authentication claim is made.
"""

import os

import pytest

from app.auth.errors import AuthError
from app.auth.verifier import build_verifier
from app.config import get_auth_settings

pytestmark = pytest.mark.live
TOKEN = os.environ.get("SUPABASE_TEST_ACCESS_TOKEN")
URL = os.environ.get("SUPABASE_URL")


@pytest.mark.skipif(not (TOKEN and URL), reason="set SUPABASE_URL and SUPABASE_TEST_ACCESS_TOKEN")
def test_real_supabase_access_token_is_verified_against_real_jwks():
    verifier = build_verifier(get_auth_settings(env_file=None))
    user = verifier.verify(TOKEN)  # type: ignore[arg-type]
    assert user.user_id


@pytest.mark.skipif(not (TOKEN and URL), reason="set SUPABASE_URL and SUPABASE_TEST_ACCESS_TOKEN")
def test_real_project_rejects_a_tampered_token():
    verifier = build_verifier(get_auth_settings(env_file=None))
    head, payload, sig = TOKEN.split(".")  # type: ignore[union-attr]
    flipped = ("A" if sig[3] != "A" else "B").join([sig[:3], sig[4:]])
    with pytest.raises(AuthError):
        verifier.verify(f"{head}.{payload}.{flipped}")
