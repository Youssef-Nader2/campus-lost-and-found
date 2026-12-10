"""Photo URLs: presigned S3 links, no photo downloads, no I/O inside DB sessions."""

import uuid
from datetime import date, datetime, timezone
from types import SimpleNamespace
from urllib.parse import parse_qs, urlsplit

import pytest
from fastapi.testclient import TestClient

from app.main import create_public_app
from app.schemas.reports import ReportCreate
from app.services.report_creation import create, report_response
from app.storage.local import LocalStorage
from app.storage.s3 import S3Storage

PNG = b"\x89PNG\r\n\x1a\nsynthetic-png"


class RecordingS3:
    """In-memory S3 double. Downloading photo bytes fails the test."""

    def __init__(self):
        self.objects = {}
        self.calls = []
        self.presign_count = 0
        self.last_presign = None
        self.before_presign = None

    def put_object(self, **kwargs):
        self.calls.append("put")
        self.objects[kwargs["Key"]] = kwargs

    def get_object(self, **kwargs):
        raise AssertionError("photo bytes must not be downloaded")

    def head_object(self, **kwargs):
        self.calls.append("head")
        stored = self.objects.get(kwargs["Key"])
        if stored is None:
            error = RuntimeError("missing")
            error.response = {
                "Error": {"Code": "404"},
                "ResponseMetadata": {"HTTPStatusCode": 404},
            }
            raise error
        return {
            "ContentType": stored["ContentType"],
            "ContentLength": len(stored["Body"]),
        }

    def delete_object(self, **kwargs):
        self.objects.pop(kwargs["Key"], None)

    def generate_presigned_url(self, ClientMethod, Params, ExpiresIn):
        if self.before_presign:
            self.before_presign()
        self.presign_count += 1
        self.last_presign = {
            "ClientMethod": ClientMethod,
            "Params": Params,
            "ExpiresIn": ExpiresIn,
        }
        return (
            f"https://bucket.s3.amazonaws.com/{Params['Key']}?sig={self.presign_count}"
        )


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


def row(photo_key, **overrides):
    values = dict(
        id=uuid.uuid4(),
        title="Blue notebook",
        description="Synthetic",
        kind="lost",
        category="stationery",
        location="Library",
        event_date=date(2026, 11, 1),
        status="open",
        photo_key=photo_key,
        created_at=datetime.now(timezone.utc),
    )
    values.update(overrides)
    return SimpleNamespace(**values)


def payload():
    return ReportCreate.model_validate(
        {
            "title": "Synthetic",
            "description": "Example",
            "kind": "lost",
            "category": "other",
            "location": "Library",
            "event_date": "2026-11-01",
        }
    )


@pytest.fixture
def s3():
    client = RecordingS3()
    clock = Clock()
    storage = S3Storage("project-bucket", "us-east-1", client=client, clock=clock)
    return storage, client, clock


def test_s3_photo_url_is_presigned_without_downloading(s3):
    storage, client, _ = s3
    key = storage.put(PNG)
    url = report_response(row(key), storage).photo_url
    assert url.startswith("https://bucket.s3.amazonaws.com/" + key)
    assert client.last_presign["ClientMethod"] == "get_object"
    params = client.last_presign["Params"]
    assert params["Bucket"] == "project-bucket" and params["Key"] == key
    assert "max-age" in params["ResponseCacheControl"]
    assert client.last_presign["ExpiresIn"] == 900


def test_presigned_url_is_reused_within_window_so_browsers_can_cache(s3):
    storage, client, clock = s3
    key = storage.put(PNG)
    first = storage.direct_url(key)
    clock.now += 299
    assert storage.direct_url(key) == first
    assert client.presign_count == 1


def test_presigned_url_is_refreshed_after_window(s3):
    storage, client, clock = s3
    key = storage.put(PNG)
    first = storage.direct_url(key)
    clock.now += 301
    assert storage.direct_url(key) != first
    assert client.presign_count == 2


def test_presign_failure_hides_photo_instead_of_failing_page(s3):
    storage, client, _ = s3
    key = storage.put(PNG)

    def broken():
        raise RuntimeError("credentials unavailable")

    client.before_presign = broken
    assert report_response(row(key), storage).photo_url is None


def test_malformed_key_is_never_exposed_or_signed(s3):
    storage, client, _ = s3
    assert report_response(row("reports/private/photo"), storage).photo_url is None
    assert client.presign_count == 0 and client.calls == []


def test_local_photo_url_is_app_route_without_storage_io(tmp_path, monkeypatch):
    storage = LocalStorage(tmp_path / "photos")
    key = storage.put(PNG)

    def forbidden(*args):
        raise AssertionError("rendering must not touch storage")

    monkeypatch.setattr(storage, "read", forbidden)
    monkeypatch.setattr(storage, "exists", forbidden)
    item = row(key)
    assert report_response(item, storage).photo_url == f"/reports/{item.id}/photo"


def test_s3_exists_uses_head_request_not_download(s3):
    storage, client, _ = s3
    key = storage.put(PNG)
    assert storage.exists(key)
    assert client.calls == ["put", "head"]
    assert not storage.exists("reports/" + "0" * 32 + "/photo")


def test_creating_report_with_photo_never_downloads_it(s3):
    storage, client, _ = s3

    class Session:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def add(self, obj):
            obj.id = uuid.uuid4()
            obj.status = "open"
            obj.created_at = datetime.now(timezone.utc)

        def flush(self):
            pass

        def commit(self):
            pass

        def rollback(self):
            pass

    result = create(Session, storage, payload(), PNG)
    assert result.photo_url.startswith("https://bucket.s3.amazonaws.com/")
    assert client.calls == ["put", "head"]


def test_real_boto3_presigned_url_uses_sigv4(monkeypatch):
    # boto3 presigns S3 with legacy SigV2 unless told otherwise, and buckets
    # created after June 2020 reject SigV2. Signing is offline: no AWS call.
    for name in ("AWS_PROFILE", "AWS_SESSION_TOKEN", "AWS_CONFIG_FILE"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "offline-test-access-key")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "offline-test-secret-key")
    monkeypatch.setenv("AWS_EC2_METADATA_DISABLED", "true")
    storage = S3Storage("project-bucket", "us-east-1")

    url = storage.direct_url("reports/" + "a" * 32 + "/photo")

    query = parse_qs(urlsplit(url).query)
    assert query["X-Amz-Algorithm"] == ["AWS4-HMAC-SHA256"]
    assert query["X-Amz-Expires"] == ["900"]


class FakeDatabase:
    """Session factory double that tracks how many sessions are open."""

    def __init__(self, rows):
        self.rows = rows
        self.open_sessions = 0

    def __call__(self):
        return FakeSession(self)


class FakeSession:
    def __init__(self, db):
        self.db = db

    def __enter__(self):
        self.db.open_sessions += 1
        return self

    def __exit__(self, *exc):
        self.db.open_sessions -= 1
        return False

    def get(self, model, ident):
        return next((r for r in self.db.rows if r.id == ident), None)

    def scalar(self, statement):
        return len(self.db.rows)

    def scalars(self, statement):
        return iter(self.db.rows)

    def commit(self):
        pass

    def rollback(self):
        pass


@pytest.fixture
def public(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u@127.0.0.1:5432/never")
    monkeypatch.setenv("LOCAL_STORAGE_DIR", str(tmp_path / "photos"))
    monkeypatch.setenv("PUBLIC_ORIGIN", "http://127.0.0.1:8000")
    with TestClient(create_public_app(), base_url="http://127.0.0.1:8000") as client:
        yield client


@pytest.mark.parametrize(
    "path,is_json",
    [
        ("/reports", True),
        ("/reports/{id}", True),
        ("/", False),
        ("/ui/reports/{id}", False),
    ],
)
def test_photo_urls_are_built_after_db_session_closes(public, path, is_json):
    client = RecordingS3()
    storage = S3Storage("project-bucket", "us-east-1", client=client, clock=Clock())
    key = storage.put(PNG)
    item = row(key)
    db = FakeDatabase([item])
    signed_while_open = []
    client.before_presign = lambda: signed_while_open.append(db.open_sessions > 0)
    public.app.state.session_factory = db
    public.app.state.storage = storage

    response = public.get(path.format(id=item.id))

    assert response.status_code == 200
    assert signed_while_open == [False]
    if is_json:
        body = response.json()
        photo_url = (
            body["items"][0]["photo_url"] if "items" in body else body["photo_url"]
        )
        assert photo_url.startswith("https://bucket.s3.amazonaws.com/")
    else:
        assert "https://bucket.s3.amazonaws.com/" in response.text


def test_photo_route_redirects_to_presigned_url_in_s3_mode(public):
    client = RecordingS3()
    storage = S3Storage("project-bucket", "us-east-1", client=client, clock=Clock())
    key = storage.put(PNG)
    item = row(key)
    public.app.state.session_factory = FakeDatabase([item])
    public.app.state.storage = storage

    response = public.get(f"/reports/{item.id}/photo", follow_redirects=False)

    assert response.status_code == 307
    assert response.headers["location"].startswith("https://bucket.s3.amazonaws.com/")
    assert response.headers["cache-control"] == "no-store"
