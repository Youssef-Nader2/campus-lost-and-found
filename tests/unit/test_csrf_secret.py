"""M2: a configured CSRF_SECRET lets form tokens survive restarts and workers."""

import re

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.main import create_public_app
from tests.unit.fakes import database_down

ORIGIN = "http://127.0.0.1:8000"
FIELDS = {
    "title": "Synthetic",
    "description": "Example",
    "kind": "lost",
    "category": "other",
    "location": "Library",
    "event_date": "2026-11-01",
}


@pytest.fixture
def env(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u@127.0.0.1:5432/never")
    monkeypatch.setenv("LOCAL_STORAGE_DIR", str(tmp_path / "photos"))
    monkeypatch.setenv("PUBLIC_ORIGIN", ORIGIN)
    monkeypatch.delenv("CSRF_SECRET", raising=False)
    return monkeypatch


def issue_token():
    """Load the form from one app process; return its token and cookie."""
    with TestClient(create_public_app(), base_url=ORIGIN) as first:
        first.app.state.session_factory = database_down
        html = first.get("/ui/new").text
        token = re.search(r'name="csrf_token" value="([^"]+)"', html).group(1)
        return token, first.cookies.get("campus_public_csrf")


def submit_to_another_process(token, cookie):
    """Post the form to a fresh app process (a restart or a second worker)."""

    def database_down():
        raise OperationalError("connect", {}, Exception("synthetic"))

    with TestClient(create_public_app(), base_url=ORIGIN) as second:
        second.app.state.session_factory = database_down
        second.cookies.set("campus_public_csrf", cookie)
        return second.post(
            "/ui/reports",
            data={**FIELDS, "csrf_token": token},
            # Browsers send the empty file part, which makes the body multipart.
            files={"photo": ("", b"", "application/octet-stream")},
            headers={"Origin": ORIGIN},
        )


def test_configured_secret_keeps_forms_valid_across_processes(env):
    env.setenv("CSRF_SECRET", "synthetic-csrf-secret-" + "x" * 20)
    token, cookie = issue_token()
    response = submit_to_another_process(token, cookie)
    # The token was accepted; the request then reached the (down) database.
    assert response.status_code == 503


def test_without_secret_each_process_has_its_own_key(env):
    token, cookie = issue_token()
    assert submit_to_another_process(token, cookie).status_code == 403


@pytest.mark.parametrize(
    "secret", ["short", "replace-with-a-long-random-value-0000", " " + "x" * 40]
)
def test_weak_or_placeholder_secret_stops_startup(env, secret):
    env.setenv("CSRF_SECRET", secret)
    with pytest.raises(ValueError, match="CSRF_SECRET"):
        with TestClient(create_public_app(), base_url=ORIGIN):
            pass
