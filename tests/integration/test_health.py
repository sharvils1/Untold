import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app

SECRET_MARKER = "super-secret-marker-value"


@pytest.fixture
def client(monkeypatch) -> TestClient:
    monkeypatch.setenv("OPENAI_API_KEY", SECRET_MARKER)
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", SECRET_MARKER)
    return TestClient(create_app(Settings(_env_file=None, app_env="test")))


def test_health_ok(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}
    assert r.headers["content-type"].startswith("application/json")


def test_health_requires_no_auth(client):
    assert client.get("/api/health", headers={"Authorization": "Bearer junk"}).status_code == 200


def test_health_body_and_headers_contain_no_secrets(client):
    r = client.get("/api/health")
    assert SECRET_MARKER not in r.text
    assert SECRET_MARKER not in str(dict(r.headers))


def test_health_post_returns_typed_405(client):
    r = client.post("/api/health")
    assert r.status_code == 405
    assert r.json()["code"] == "method_not_allowed"


def test_unknown_route_returns_typed_404_without_trace(client):
    r = client.get("/api/nope")
    assert r.status_code == 404
    body = r.json()
    assert body["code"] == "not_found"
    assert "Traceback" not in r.text


def test_docs_enabled_outside_production(client):
    assert client.get("/api/openapi.json").status_code == 200


def test_docs_disabled_in_production():
    c = TestClient(create_app(Settings(_env_file=None, app_env="production")))
    assert c.get("/api/openapi.json").status_code == 404
    assert c.get("/api/docs").status_code == 404
    assert c.get("/api/health").status_code == 200


def test_ready_reports_503_without_a_database(client):
    r = client.get("/api/ready")
    assert r.status_code == 503
    assert set(r.json()) <= {"code", "message"}
    assert SECRET_MARKER not in r.text
