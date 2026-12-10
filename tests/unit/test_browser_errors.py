"""M4: browser pages get HTML error pages; the JSON API keeps JSON errors."""

import pytest
from fastapi.testclient import TestClient

from app.main import create_admin_app, create_public_app

HTML = {"Accept": "text/html,application/xhtml+xml,*/*;q=0.8"}


@pytest.fixture
def public(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u@127.0.0.1:5432/never")
    monkeypatch.setenv("LOCAL_STORAGE_DIR", str(tmp_path / "photos"))
    monkeypatch.setenv("PUBLIC_ORIGIN", "http://127.0.0.1:8000")
    with TestClient(create_public_app(), base_url="http://127.0.0.1:8000") as client:
        yield client


def is_html_page(response, heading):
    return (
        response.headers["content-type"].startswith("text/html")
        and heading in response.text
        and '{"error"' not in response.text
    )


def test_bad_query_on_a_page_shows_html(public):
    response = public.get("/?offset=abc", headers=HTML)
    assert response.status_code == 422
    assert is_html_page(response, "check the link")


def test_unknown_page_shows_html_not_found(public):
    response = public.get("/no-such-page", headers=HTML)
    assert response.status_code == 404
    assert is_html_page(response, "Page not found")


def test_api_routes_keep_json_even_for_browsers(public):
    response = public.get("/reports/not-a-uuid", headers=HTML)
    assert response.status_code == 422
    assert response.json() == {
        "error": {"code": "invalid_request", "message": "Invalid request"}
    }


def test_non_browser_clients_keep_json(public):
    response = public.get("/no-such-page")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_rejected_form_token_explains_how_to_recover(public):
    response = public.post(
        "/ui/reports",
        data={"csrf_token": "forged"},
        files={"photo": ("", b"", "application/octet-stream")},
        headers={**HTML, "Origin": "http://127.0.0.1:8000"},
    )
    assert response.status_code in (403, 422)
    assert response.headers["content-type"].startswith("text/html")
    assert "reload" in response.text.lower()


def test_oversized_upload_on_a_page_shows_html(public):
    response = public.post(
        "/ui/reports",
        content=b"x" * 16,
        headers={
            **HTML,
            "Content-Type": "multipart/form-data; boundary=x",
            "Content-Length": str(6 * 1024 * 1024),
        },
    )
    assert response.status_code == 413
    assert is_html_page(response, "5 MiB")


def test_unexpected_failure_on_a_page_shows_html_without_details(public):
    def broken_factory():
        raise RuntimeError("synthetic-internal-detail")

    public.app.state.session_factory = broken_factory
    response = public.get("/", headers=HTML)
    assert response.status_code == 500
    assert is_html_page(response, "Something went wrong")
    assert "synthetic-internal-detail" not in response.text


def test_admin_login_prompt_survives_html_error_page(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u@127.0.0.1:5432/never")
    monkeypatch.setenv("LOCAL_STORAGE_DIR", str(tmp_path / "photos"))
    monkeypatch.setenv("ADMIN_ENABLED", "true")
    monkeypatch.setenv("ADMIN_ORIGIN", "http://127.0.0.1:8001")
    monkeypatch.setenv("ADMIN_PASSWORD", "synthetic-admin-secret-" + "x" * 16)
    with TestClient(
        create_admin_app(),
        base_url="http://127.0.0.1:8001",
        client=("127.0.0.1", 5000),
    ) as admin:
        response = admin.get("/admin", headers=HTML)
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Basic"
    assert is_html_page(response, "Sign-in required")
