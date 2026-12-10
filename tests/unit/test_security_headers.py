"""M6: browser hardening headers, a strict CSP, and API docs off by default."""

import uuid
from datetime import date, datetime, timezone
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.main import create_public_app
from app.storage.s3 import S3Storage
from tests.unit.fakes import database_down


def make_client(monkeypatch, tmp_path, **env):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u@127.0.0.1:5432/never")
    monkeypatch.setenv("LOCAL_STORAGE_DIR", str(tmp_path / "photos"))
    monkeypatch.setenv("PUBLIC_ORIGIN", "http://127.0.0.1:8000")
    monkeypatch.delenv("PUBLIC_API_DOCS", raising=False)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    return TestClient(create_public_app(), base_url="http://127.0.0.1:8000")


@pytest.fixture
def public(monkeypatch, tmp_path):
    with make_client(monkeypatch, tmp_path) as client:
        client.app.state.session_factory = database_down
        yield client


def csp(response):
    return {
        part.strip().split(" ", 1)[0]: part.strip().split(" ", 1)[1]
        for part in response.headers["content-security-policy"].split(";")
        if part.strip()
    }


def test_pages_carry_a_strict_content_security_policy(public):
    policy = csp(public.get("/ui/new"))
    assert policy["default-src"] == "'none'"
    # Only the site's own deferred script; no inline or third-party code.
    assert policy["script-src"] == "'self'"
    assert policy["style-src"] == "'self'"
    # blob: shows the chosen photo's preview before upload.
    assert policy["img-src"] == "'self' blob:"
    assert policy["form-action"] == "'self'"
    assert policy["frame-ancestors"] == "'none'"
    assert policy["base-uri"] == "'none'"


def test_every_response_carries_basic_hardening_headers(public):
    for response in (public.get("/ui/new"), public.get("/reports/not-a-uuid")):
        assert response.headers["x-content-type-options"] == "nosniff"
        assert response.headers["x-frame-options"] == "DENY"
        # Keeps same-origin Referer intact for the CSRF fallback check.
        assert response.headers["referrer-policy"] == "strict-origin-when-cross-origin"


class SigningS3:
    def put_object(self, **kwargs):
        pass

    def generate_presigned_url(self, ClientMethod, Params, ExpiresIn):
        return f"https://photos.s3.amazonaws.com/{Params['Key']}?X-Amz-Signature=x"


class OneReportDatabase:
    def __init__(self, row):
        self.row = row

    def __call__(self):
        return self

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def scalar(self, statement):
        return 1

    def scalars(self, statement):
        return iter([self.row])

    def commit(self):
        pass


def test_s3_photo_host_is_allowed_for_images_only(public):
    public.app.state.storage = S3Storage("photos", "us-east-1", client=SigningS3())
    row = SimpleNamespace(
        id=uuid.uuid4(),
        title="Synthetic",
        description="Example",
        kind="lost",
        category="other",
        location="Library",
        event_date=date(2026, 11, 1),
        status="open",
        photo_key="reports/" + "ab" * 16 + "/photo",
        created_at=datetime.now(timezone.utc),
    )
    public.app.state.session_factory = OneReportDatabase(row)

    policy = csp(public.get("/"))

    assert policy["img-src"] == "'self' blob: https://photos.s3.amazonaws.com"
    assert policy["default-src"] == "'none'"


def test_api_docs_are_off_by_default(public):
    for path in ("/docs", "/redoc", "/openapi.json"):
        assert public.get(path).status_code == 404


def test_api_docs_can_be_enabled_for_development(monkeypatch, tmp_path):
    with make_client(monkeypatch, tmp_path, PUBLIC_API_DOCS="true") as client:
        assert client.get("/openapi.json").status_code == 200
        assert client.get("/docs").status_code == 200
