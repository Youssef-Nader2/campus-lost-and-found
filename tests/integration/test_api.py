import os
import secrets
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

from app.database import transaction
from app.main import create_admin_app, create_public_app
from app.models import Report
from app.repositories import reports


def body(**changes):
    data = {
        "title": "Blue notebook",
        "description": "Found near library",
        "kind": "found",
        "category": "stationery",
        "location": "Library",
        "event_date": "2026-11-01",
    }
    data.update(changes)
    return data


@pytest.fixture
def public(factory, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", os.environ["TEST_DATABASE_URL"])
    with TestClient(create_public_app(), client=("127.0.0.1", 51000)) as client:
        client.app.state.session_factory = factory
        yield client


@pytest.fixture
def admin(factory, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", os.environ["TEST_DATABASE_URL"])
    monkeypatch.setenv("ADMIN_ENABLED", "true")
    secret = secrets.token_urlsafe(32)
    monkeypatch.setenv("ADMIN_PASSWORD", secret)
    with TestClient(create_admin_app(), client=("127.0.0.1", 51000)) as client:
        client.app.state.session_factory = factory
        yield client, secret


def test_health_create_retrieve_and_new_session(public, factory):
    assert public.get("/health").json() == {"status": "ready"}
    assert public.get("/reports").json() == {
        "items": [],
        "total": 0,
        "limit": 50,
        "offset": 0,
    }
    ids = []
    for kind in ("lost", "found"):
        response = public.post("/reports", json=body(kind=kind))
        assert response.status_code == 201
        data = response.json()
        ids.append(uuid.UUID(data["id"]))
        assert data["kind"] == kind and data["status"] == "open"
        assert data["photo_url"] is None and "photo_key" not in data
        assert response.headers["location"] == "/reports/" + data["id"]
        assert public.get(response.headers["location"]).json() == data
    with transaction(factory) as session:
        assert [session.get(Report, value).kind for value in ids] == ["lost", "found"]


def test_missing_and_malformed_ids(public):
    assert public.get(f"/reports/{uuid.uuid4()}").status_code == 404
    assert public.get("/reports/not-a-uuid").status_code == 422


@pytest.mark.parametrize(
    "payload",
    [
        {},
        body(title=" "),
        body(title="bad\x00title"),
        body(title="x" * 121),
        body(description="x" * 5001),
        body(category=" "),
        body(location="x" * 161),
        body(kind="other"),
        body(event_date="not-a-date"),
        body(event_date="2026-02-30"),
        body(event_date=1),
        body(status="resolved"),
        body(id=str(uuid.uuid4())),
        body(photo_key="secret"),
        body(created_at="2026-01-01T00:00:00Z"),
    ],
)
def test_validation_and_mass_assignment(public, payload):
    response = public.post("/reports", json=payload)
    assert response.status_code == 422
    assert response.json() == {
        "error": {"code": "invalid_request", "message": "Invalid request"}
    }
    assert public.get("/reports").json()["total"] == 0


def test_filters_search_literal_injection_pagination(public):
    for payload in (
        body(title="100% Useful_Notes", description="Slash " + chr(92) + " marker"),
        body(title="100x UsefulXNotes", kind="lost"),
        body(title="Other", category="other"),
    ):
        assert public.post("/reports", json=payload).status_code == 201
    assert (
        public.get(
            "/reports",
            params={"kind": "found", "category": "stationery", "status": "open"},
        ).json()["total"]
        == 1
    )
    assert public.get("/reports", params={"q": "USEFUL"}).json()["total"] == 2
    for query in ("%", "_", chr(92)):
        assert public.get("/reports", params={"q": query}).json()["total"] == 1
    assert public.get("/reports", params={"q": "%' OR 1=1 --"}).json()["total"] == 0
    one = public.get("/reports", params={"limit": 1, "offset": 0}).json()
    two = public.get("/reports", params={"limit": 1, "offset": 1}).json()
    assert (
        one["total"] == two["total"] == 3
        and one["items"][0]["id"] != two["items"][0]["id"]
    )
    assert one == public.get("/reports", params={"limit": 1, "offset": 0}).json()


@pytest.mark.parametrize(
    "params",
    [
        {"limit": 0},
        {"limit": 101},
        {"offset": -1},
        {"offset": 9223372036854775808},
        {"q": "\x00"},
        {"kind": "other"},
        {"status": "bad"},
        {"q": " "},
        {"q": "x" * 201},
    ],
)
def test_invalid_filters(public, params):
    assert public.get("/reports", params=params).status_code == 422


def test_admin_auth_and_status(public, admin):
    client, secret = admin
    created = public.post("/reports", json=body()).json()
    path = f"/reports/{created['id']}/status"
    assert public.patch(
        path, json={"status": "resolved"}, auth=("admin", secret)
    ).status_code in (404, 405)
    assert client.patch(path, json={"status": "resolved"}).status_code == 401
    assert (
        client.patch(
            path, json={"status": "resolved"}, auth=("admin", "incorrect")
        ).status_code
        == 401
    )
    assert (
        client.patch(
            path, json={"status": "invalid"}, auth=("admin", secret)
        ).status_code
        == 422
    )
    assert (
        client.patch(
            path, json={"status": "resolved", "id": "x"}, auth=("admin", secret)
        ).status_code
        == 422
    )
    assert (
        client.patch(
            path,
            json={"status": "resolved"},
            auth=("admin", secret),
            headers={"Origin": "http://evil.invalid"},
        ).status_code
        == 403
    )
    for state in ("resolved", "resolved", "open"):
        r = client.patch(path, json={"status": state}, auth=("admin", secret))
        assert r.status_code == 200 and r.json()["status"] == state
    assert (
        client.patch(
            f"/reports/{uuid.uuid4()}/status",
            json={"status": "open"},
            auth=("admin", secret),
        ).status_code
        == 404
    )
    assert (
        client.patch(
            "/reports/bad/status", json={"status": "open"}, auth=("admin", secret)
        ).status_code
        == 422
    )


def test_controlled_dependency_failure_is_sanitized(public, monkeypatch):
    def fail(*args, **kwargs):
        raise OperationalError("sensitive SQL", {}, Exception("sensitive details"))

    monkeypatch.setattr(reports, "list_reports", fail)
    response = public.get("/reports")
    assert response.status_code == 503
    assert response.json() == {
        "error": {"code": "unavailable", "message": "Database unavailable"}
    }
    assert "sensitive" not in response.text


def test_commit_failure_rolls_back_without_success(public, engine):
    class FailCommit(Session):
        def commit(self):
            raise OperationalError("secret SQL", {}, Exception("secret connection"))

    public.app.state.session_factory = sessionmaker(
        bind=engine, class_=FailCommit, expire_on_commit=False
    )
    response = public.post("/reports", json=body(title="rollback marker"))
    assert response.status_code == 503 and "secret" not in response.text
    with Session(engine) as session:
        assert (
            session.scalar(select(Report).where(Report.title == "rollback marker"))
            is None
        )


def test_existing_object_key_is_never_exposed(public, factory):
    from datetime import date

    with transaction(factory) as session:
        item = reports.create_report(
            session,
            title="Synthetic",
            description="Record",
            kind="lost",
            category="other",
            location="Campus",
            event_date=date(2026, 11, 1),
            photo_key="reports/private/photo",
        )
        item_id = item.id
    response = public.get(f"/reports/{item_id}")
    assert response.status_code == 200 and response.json()["photo_url"] is None
    assert "photo_key" not in response.json() and "reports/private" not in response.text
