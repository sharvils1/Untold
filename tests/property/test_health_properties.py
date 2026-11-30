from fastapi.testclient import TestClient
from hypothesis import given, settings
from hypothesis import strategies as st

from app.config import Settings
from app.main import create_app

client = TestClient(create_app(Settings(_env_file=None, app_env="test")))

SAFE = st.from_regex(r"[A-Za-z0-9_\-]{1,20}", fullmatch=True)


@settings(max_examples=200, deadline=None)
@given(st.dictionaries(SAFE, SAFE, max_size=5))
def test_health_ignores_query_params(params):
    r = client.get("/api/health", params=params)
    assert r.status_code == 200 and r.json() == {"status": "ok"}


@settings(max_examples=200, deadline=None)
@given(SAFE)
def test_unknown_paths_never_5xx_and_always_typed(name):
    r = client.get(f"/api/x-{name}")
    assert r.status_code == 404
    assert r.json()["code"] == "not_found"
