"""Operability: bounded image work (H5), bounded S3 calls (M7), useful error logs (M3)."""

import logging
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from PIL import Image, UnidentifiedImageError
from sqlalchemy.exc import OperationalError, ProgrammingError

from app.main import create_admin_app, create_public_app
from app.storage import images
from app.storage.images import ImageError, normalize_image
from app.storage.local import StorageError
from app.storage.s3 import S3Storage
from tests.unit.fakes import database_down


def test_image_decoding_runs_at_most_two_at_a_time(monkeypatch):
    active = 0
    peak = 0
    lock = threading.Lock()

    def slow_open(*args, **kwargs):
        nonlocal active, peak
        with lock:
            active += 1
            peak = max(peak, active)
        time.sleep(0.2)
        with lock:
            active -= 1
        raise UnidentifiedImageError("synthetic")

    monkeypatch.setattr(images.Image, "open", slow_open)

    def attempt():
        with pytest.raises(ImageError):
            normalize_image(b"synthetic", "item.png", "image/png")

    with ThreadPoolExecutor(max_workers=6) as pool:
        for future in [pool.submit(attempt) for _ in range(6)]:
            future.result()
    assert peak == 2


def test_s3_client_has_bounded_timeouts_and_retries(monkeypatch):
    for name in ("AWS_PROFILE", "AWS_SESSION_TOKEN", "AWS_CONFIG_FILE"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "offline-test-access-key")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "offline-test-secret-key")
    monkeypatch.setenv("AWS_EC2_METADATA_DISABLED", "true")

    config = S3Storage("project-bucket", "us-east-1").client.meta.config

    assert config.connect_timeout == 3
    assert config.read_timeout == 5
    assert config.retries == {"total_max_attempts": 3, "mode": "standard"}


@pytest.fixture
def public(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u@127.0.0.1:5432/never")
    monkeypatch.setenv("LOCAL_STORAGE_DIR", str(tmp_path / "photos"))
    monkeypatch.setenv("PUBLIC_ORIGIN", "http://127.0.0.1:8000")
    with TestClient(create_public_app(), base_url="http://127.0.0.1:8000") as client:
        client.app.state.session_factory = database_down
        yield client


def error_records(caplog):
    return [r for r in caplog.records if r.levelno >= logging.ERROR]


def test_unhandled_error_is_logged_with_traceback_but_not_returned(public, caplog):
    def broken_factory():
        raise RuntimeError("synthetic-internal-detail")

    public.app.state.session_factory = broken_factory

    response = public.get("/reports")

    assert response.status_code == 500
    assert "synthetic-internal-detail" not in response.text
    [record] = error_records(caplog)
    assert record.exc_info and record.exc_info[0] is RuntimeError


def test_database_error_is_logged_with_traceback(public, caplog):
    def broken_factory():
        raise ProgrammingError("SELECT synthetic", {}, Exception("synthetic-cause"))

    public.app.state.session_factory = broken_factory

    response = public.get("/reports")

    assert response.status_code == 500
    assert "synthetic" not in response.text
    [record] = error_records(caplog)
    assert record.exc_info and record.exc_info[0] is ProgrammingError


def test_storage_error_is_logged_with_its_cause(public, caplog):
    class BrokenStorage:
        def put(self, data):
            try:
                raise PermissionError("synthetic AccessDenied from the bucket")
            except PermissionError as exc:
                raise StorageError("Unable to store photo") from exc

    public.app.state.storage = BrokenStorage()
    photo = BytesIO()
    Image.new("RGB", (8, 8), "teal").save(photo, format="PNG")
    fields = {
        "title": "Synthetic",
        "description": "Example",
        "kind": "lost",
        "category": "other",
        "location": "Library",
        "event_date": "2026-11-01",
    }

    response = public.post(
        "/reports/with-photo",
        data=fields,
        files={"photo": ("item.png", photo.getvalue(), "image/png")},
    )

    assert response.status_code == 503
    assert "AccessDenied" not in response.text
    [record] = error_records(caplog)
    assert record.exc_info and record.exc_info[0] is StorageError
    assert "Local storage" not in record.getMessage()
    assert "AccessDenied" in logging.Formatter().format(record)


SYNTHETIC_KEY = "reports/" + "ab" * 16 + "/photo"


def test_logged_tracebacks_never_contain_storage_keys_or_signed_urls(public, caplog):
    class LeakyStorage:
        def put(self, data):
            try:
                raise OSError(
                    "Read timeout on endpoint URL: "
                    f'"https://bucket.s3.amazonaws.com/{SYNTHETIC_KEY}'
                    '?X-Amz-Signature=synthetic-signature" '
                    f"and file /data/photos/{SYNTHETIC_KEY}"
                )
            except OSError as exc:
                raise StorageError("Unable to store photo") from exc

    public.app.state.storage = LeakyStorage()

    response = public.post(
        "/reports/with-photo",
        data={
            "title": "Synthetic",
            "description": "Example",
            "kind": "lost",
            "category": "other",
            "location": "Library",
            "event_date": "2026-11-01",
        },
        files=png_upload(),
    )

    assert response.status_code == 503
    [record] = error_records(caplog)
    logged = logging.Formatter().format(record)
    assert "Read timeout" in logged  # the useful cause survives
    assert "ab" * 16 not in logged and "synthetic-signature" not in logged
    assert "reports/" not in logged


def png_upload():
    photo = BytesIO()
    Image.new("RGB", (8, 8), "teal").save(photo, format="PNG")
    return {"photo": ("item.png", photo.getvalue(), "image/png")}


def test_browser_form_storage_failure_is_logged_with_traceback(public, caplog):
    class BrokenStorage:
        def put(self, data):
            raise StorageError("Unable to store photo")

    public.app.state.storage = BrokenStorage()
    form = public.get("/ui/new")
    token = re.search(r'name="csrf_token" value="([^"]+)"', form.text).group(1)
    fields = {
        "title": "Synthetic",
        "description": "Example",
        "kind": "lost",
        "category": "other",
        "location": "Library",
        "event_date": "2026-11-01",
        "csrf_token": token,
    }

    response = public.post(
        "/ui/reports",
        data=fields,
        files=png_upload(),
        headers={"Origin": "http://127.0.0.1:8000"},
    )

    assert response.status_code == 503 and "temporarily unavailable" in response.text
    [record] = error_records(caplog)
    assert record.exc_info and record.exc_info[0] is StorageError


def test_browser_page_database_error_is_logged_with_traceback(public, caplog):
    def broken_factory():
        raise ProgrammingError("SELECT synthetic", {}, Exception("synthetic-cause"))

    public.app.state.session_factory = broken_factory

    response = public.get("/")

    assert response.status_code == 503 and "synthetic-cause" not in response.text
    [record] = error_records(caplog)
    assert record.exc_info and record.exc_info[0] is ProgrammingError


def test_browser_page_database_outage_logs_one_line_warning(public, caplog):
    def down_factory():
        raise OperationalError("connect", {}, Exception("synthetic-connection-detail"))

    public.app.state.session_factory = down_factory

    response = public.get("/")

    assert response.status_code == 503
    [record] = [r for r in caplog.records if r.levelno >= logging.WARNING]
    assert record.levelno == logging.WARNING and not record.exc_info
    assert "synthetic-connection-detail" not in record.getMessage()


def test_admin_page_database_error_is_logged_with_traceback(
    monkeypatch, tmp_path, caplog
):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u@127.0.0.1:5432/never")
    monkeypatch.setenv("LOCAL_STORAGE_DIR", str(tmp_path / "photos"))
    monkeypatch.setenv("ADMIN_ENABLED", "true")
    monkeypatch.setenv("ADMIN_ORIGIN", "http://127.0.0.1:8001")
    secret = "synthetic-admin-secret-" + "x" * 16
    monkeypatch.setenv("ADMIN_PASSWORD", secret)

    def broken_factory():
        raise ProgrammingError("SELECT synthetic", {}, Exception("synthetic-cause"))

    with TestClient(
        create_admin_app(),
        base_url="http://127.0.0.1:8001",
        client=("127.0.0.1", 5000),
    ) as admin:
        admin.app.state.session_factory = broken_factory
        response = admin.get("/admin", auth=("admin", secret))

    assert response.status_code == 503
    [record] = error_records(caplog)
    assert record.exc_info and record.exc_info[0] is ProgrammingError
