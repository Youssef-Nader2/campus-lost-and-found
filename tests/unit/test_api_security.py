import secrets

import pytest
from fastapi.testclient import TestClient

from app.main import create_admin_app, create_public_app


@pytest.fixture
def configured(monkeypatch):
    # Startup validates a URL without opening a connection.
    monkeypatch.setenv(
        "DATABASE_URL", "postgresql+psycopg://local@127.0.0.1:5432/disposable"
    )
    monkeypatch.setenv("ADMIN_ENABLED", "true")
    secret = secrets.token_urlsafe(32)
    monkeypatch.setenv("ADMIN_PASSWORD", secret)
    return secret


def test_import_and_openapi_public_does_not_register_admin():
    app = create_public_app()
    paths = app.openapi()["paths"]
    assert "/health" in paths and "/reports" in paths
    assert "/reports/{report_id}/status" not in paths


def test_admin_openapi_is_separate_and_requires_basic(configured):
    app = create_admin_app()
    paths = app.openapi()["paths"]
    op = paths["/reports/{report_id}/status"]["patch"]
    assert op["security"] and "/reports" not in paths


@pytest.mark.parametrize(
    "secret", ["", "REPLACE_LOCALLY", "short", " " * 24, "change_me_123456789"]
)
def test_missing_or_placeholder_admin_secret_fails_startup(monkeypatch, secret):
    monkeypatch.setenv(
        "DATABASE_URL", "postgresql+psycopg://local@127.0.0.1:5432/disposable"
    )
    monkeypatch.setenv("ADMIN_ENABLED", "true")
    monkeypatch.setenv("ADMIN_PASSWORD", secret)
    with pytest.raises(ValueError):
        with TestClient(create_admin_app(), client=("127.0.0.1", 40000)):
            pass


def test_admin_disabled_fails_startup(monkeypatch):
    monkeypatch.delenv("ADMIN_ENABLED", raising=False)
    with pytest.raises(ValueError, match="disabled"):
        with TestClient(create_admin_app(), client=("127.0.0.1", 40000)):
            pass


def test_missing_database_url_fails_startup(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(ValueError, match="DATABASE_URL"):
        with TestClient(create_public_app()):
            pass


def test_remote_peer_cannot_forge_forwarded_headers(configured):
    with TestClient(create_admin_app(), client=("203.0.113.9", 5000)) as client:
        response = client.patch(
            "/reports/00000000-0000-0000-0000-000000000001/status",
            json={"status": "resolved"},
            auth=("admin", configured),
            headers={
                "X-Forwarded-For": "127.0.0.1",
                "X-Forwarded-Proto": "https",
                "Host": "localhost",
            },
        )
        assert response.status_code == 403
        assert client.get("/docs").status_code == 403


def test_public_admin_path_not_registered_even_with_auth_and_spoofed_headers(
    configured,
):
    with TestClient(create_public_app()) as client:
        response = client.patch(
            "/reports/00000000-0000-0000-0000-000000000001/status",
            json={"status": "resolved"},
            auth=("admin", configured),
            headers={
                "X-Forwarded-For": "127.0.0.1",
                "X-Forwarded-Proto": "https",
                "Host": "localhost",
            },
        )
        assert response.status_code in (404, 405)


def test_public_api_rejects_internal_mcp_identity(configured):
    with TestClient(create_public_app()) as client:
        response = client.post(
            "/reports", headers={"X-Campus-MCP-User": "alice"}, json={}
        )
        assert response.status_code == 403


@pytest.mark.parametrize(
    "target",
    [
        "127.0.0.1:5432/ordinary_reports",
        "127.0.0.1/campus_mcp_test",
        "127.0.0.1:5432/campus_mcp_test?hostaddr=203.0.113.9",
        "203.0.113.9:5432/campus_mcp_test",
    ],
)
def test_mcp_database_refuses_other_targets_before_connecting(monkeypatch, target):
    from app import mcp_access

    def forbidden(*args):
        pytest.fail("Invalid target reached engine creation")

    monkeypatch.setenv("MCP_DATABASE_URL", f"postgresql+psycopg://local@{target}")
    monkeypatch.setenv("MCP_DATABASE_CLUSTER_ID", "123")
    monkeypatch.setattr(mcp_access, "create_database_engine", forbidden)
    with pytest.raises(ValueError, match="dedicated loopback"):
        mcp_access.create_mcp_engine()


def test_validation_does_not_acquire_database(configured):
    with TestClient(create_public_app()) as client:

        def forbidden():
            raise AssertionError("database must not be acquired")

        client.app.state.session_factory = forbidden
        assert client.get("/reports/not-a-uuid").status_code == 422
        assert client.get("/reports", params={"limit": 0}).status_code == 422
        assert client.post("/reports", json={"kind": "bad"}).status_code == 422


def test_simulated_health_failure_is_safe(configured, monkeypatch):
    from contextlib import contextmanager
    from sqlalchemy.exc import OperationalError
    from app.routes import health

    @contextmanager
    def unavailable(factory):
        raise OperationalError("sensitive SQL", {}, Exception("sensitive host"))
        yield

    monkeypatch.setattr(health, "transaction", unavailable)
    with TestClient(create_public_app()) as client:
        result = client.get("/health")
        assert result.status_code == 503
        assert result.json() == {
            "error": {"code": "unavailable", "message": "Database unavailable"}
        }
        assert "sensitive" not in result.text
