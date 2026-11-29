import os
import re
import secrets
import uuid
from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

from app.main import create_admin_app, create_public_app
from app.models import Report
from app.repositories import reports
from app.storage.local import StorageError


def metadata(**overrides):
    result = {
        "title": "Blue notebook",
        "description": "Synthetic example",
        "kind": "lost",
        "category": "stationery",
        "location": "Library",
        "event_date": "2026-11-01",
    }
    result.update(overrides)
    return result


def picture():
    stream = BytesIO()
    Image.new("RGB", (24, 24), "teal").save(stream, format="PNG")
    return stream.getvalue()


def token(html):
    match = re.search(r'name="csrf_token" value="([^"]+)"', html)
    assert match
    return match.group(1)


@pytest.fixture
def public_ui(factory, monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", os.environ["TEST_DATABASE_URL"])
    monkeypatch.setenv("LOCAL_STORAGE_DIR", str(tmp_path / "photos"))
    monkeypatch.setenv("PUBLIC_ORIGIN", "http://127.0.0.1:8000")
    with TestClient(
        create_public_app(),
        base_url="http://127.0.0.1:8000",
        client=("127.0.0.1", 5000),
    ) as client:
        client.app.state.session_factory = factory
        yield client


@pytest.fixture
def admin_ui(factory, monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", os.environ["TEST_DATABASE_URL"])
    monkeypatch.setenv("LOCAL_STORAGE_DIR", str(tmp_path / "photos"))
    monkeypatch.setenv("ADMIN_ENABLED", "true")
    monkeypatch.setenv("ADMIN_ORIGIN", "http://127.0.0.1:8001")
    secret = secrets.token_urlsafe(32)
    monkeypatch.setenv("ADMIN_PASSWORD", secret)
    with TestClient(
        create_admin_app(), base_url="http://127.0.0.1:8001", client=("127.0.0.1", 5000)
    ) as client:
        client.app.state.session_factory = factory
        yield client, secret


def photo_files():
    return {"photo": ("sample.png", picture(), "image/png")}


def test_browse_empty_and_invalid_detail(public_ui):
    response = public_ui.get("/")
    assert response.status_code == 200 and "No reports found" in response.text
    assert 'href="/static/favicon.svg"' in response.text
    icon = public_ui.get("/static/favicon.svg")
    assert icon.status_code == 200 and icon.headers["content-type"].startswith(
        "image/svg+xml"
    )
    assert public_ui.get(f"/ui/reports/{uuid.uuid4()}").status_code == 404
    assert public_ui.get("/static/app.css").status_code == 200


def test_browser_form_photo_redirect_persistence_and_escape(public_ui, factory):
    form = public_ui.get("/ui/new")
    assert form.status_code == 200 and "httponly" in form.headers["set-cookie"].lower()
    fields = metadata(title="<script>alert(1)</script>")
    fields["csrf_token"] = token(form.text)
    response = public_ui.post(
        "/ui/reports",
        data=fields,
        files=photo_files(),
        headers={"Origin": "http://127.0.0.1:8000"},
        follow_redirects=False,
    )
    assert response.status_code == 303
    detail = public_ui.get(response.headers["location"])
    assert (
        detail.status_code == 200
        and "&lt;script&gt;" in detail.text
        and "<script>alert" not in detail.text
    )
    listing = public_ui.get("/", params={"q": "ALERT", "category": "stationery"})
    assert "&lt;script&gt;" in listing.text
    with factory() as session:
        assert session.scalar(select(func.count()).select_from(Report)) == 1
    assert public_ui.get(response.headers["location"]).status_code == 200
    with factory() as session:
        assert session.scalar(select(func.count()).select_from(Report)) == 1
    report_id = response.headers["location"].split("/")[-1]
    result = public_ui.get(f"/reports/{report_id}").json()
    assert (
        result["photo_url"] == f"/reports/{report_id}/photo"
        and "photo_key" not in result
    )
    photo = public_ui.get(result["photo_url"])
    assert photo.status_code == 200 and photo.headers["content-type"].startswith(
        "image/png"
    )
    assert (
        photo.headers["x-content-type-options"] == "nosniff"
        and photo.headers["cache-control"] == "no-store"
    )


def test_browser_validation_preserves_escaped_fields(public_ui):
    form = public_ui.get("/ui/new")
    values = metadata(title="<b>safe</b>", description="")
    values["csrf_token"] = token(form.text)
    result = public_ui.post(
        "/ui/reports",
        data=values,
        files={"photo": ("", b"", "application/octet-stream")},
        headers={"Origin": "http://127.0.0.1:8000"},
    )
    assert (
        result.status_code == 422
        and "&lt;b&gt;safe&lt;/b&gt;" in result.text
        and "<b>safe</b>" not in result.text
    )
    assert public_ui.get("/reports").json()["total"] == 0


def test_public_csrf_origin_host_and_referer(public_ui):
    first = public_ui.get("/ui/new")
    fields = metadata(csrf_token=token(first.text))
    assert (
        public_ui.post(
            "/ui/reports",
            data=fields,
            files={"photo": ("", b"", "application/octet-stream")},
        ).status_code
        == 403
    )
    assert (
        public_ui.post(
            "/ui/reports",
            data=fields,
            files={"photo": ("", b"", "application/octet-stream")},
            headers={"Origin": "http://evil.invalid"},
        ).status_code
        == 403
    )
    assert (
        public_ui.post(
            "/ui/reports",
            data={**fields, "csrf_token": "incorrect"},
            files={"photo": ("", b"", "application/octet-stream")},
            headers={"Origin": "http://127.0.0.1:8000"},
        ).status_code
        == 403
    )
    assert (
        public_ui.get(
            "/ui/new",
            headers={"Host": "evil.invalid", "X-Forwarded-Host": "127.0.0.1:8000"},
        ).status_code
        == 403
    )
    ok = public_ui.post(
        "/ui/reports",
        data=fields,
        files={"photo": ("", b"", "application/octet-stream")},
        headers={"Referer": "http://127.0.0.1:8000/ui/new"},
        follow_redirects=False,
    )
    assert ok.status_code == 303, (
        ok.status_code,
        "validation form" if "We couldn’t save" in ok.text else ok.text[:180],
    )


def test_multipart_json_contract_and_restart(public_ui, factory):
    plain = public_ui.post("/reports", json=metadata(kind="found"))
    assert plain.status_code == 201 and plain.json()["photo_url"] is None
    added = public_ui.post("/reports/with-photo", data=metadata(), files=photo_files())
    assert added.status_code == 201
    report = added.json()
    assert report["photo_url"] and "photo_key" not in report
    app = create_public_app()
    with TestClient(
        app, base_url="http://127.0.0.1:8000", client=("127.0.0.1", 5001)
    ) as restarted:
        app.state.session_factory = factory
        assert restarted.get(report["photo_url"]).status_code == 200
    empty = public_ui.post(
        "/reports/with-photo",
        data=metadata(),
        files={"photo": ("", b"", "application/octet-stream")},
    )
    assert empty.status_code == 201 and empty.json()["photo_url"] is None


@pytest.mark.parametrize(
    "filename,data,mime,expected",
    [
        ("x.png", b"", "image/png", 422),
        ("x.png", b"bad image", "image/png", 422),
        ("x.svg", b"<svg></svg>", "image/svg+xml", 415),
        ("x.jpg", picture(), "image/jpeg", 415),
        ("x.png", picture(), "image/jpeg", 415),
        pytest.param(
            "x.png", b"x" * (5 * 1024 * 1024 + 1), "image/png", 413, id="oversize"
        ),
    ],
)
def test_multipart_bad_files_do_not_persist(
    public_ui, factory, filename, data, mime, expected
):
    response = public_ui.post(
        "/reports/with-photo", data=metadata(), files={"photo": (filename, data, mime)}
    )
    assert response.status_code == expected
    with factory() as session:
        assert session.scalar(select(func.count()).select_from(Report)) == 0
    root = public_ui.app.state.storage.root
    assert not root.exists() or not list(root.rglob("photo"))


def test_request_size_limit_uses_actual_bytes(public_ui):
    body = b"x" * (5 * 1024 * 1024 + 65537)
    response = public_ui.post(
        "/reports/with-photo",
        content=body,
        headers={
            "content-type": "multipart/form-data; boundary=z",
            "content-length": "1",
        },
    )
    assert response.status_code == 413
    response = public_ui.post(
        "/reports/with-photo",
        content=iter([body[:100], body[100:]]),
        headers={"content-type": "multipart/form-data; boundary=z"},
    )
    assert response.status_code == 413


def test_storage_write_failure_does_not_create_report(public_ui, factory, monkeypatch):
    def fail(data):
        raise StorageError("hidden storage path")

    monkeypatch.setattr(public_ui.app.state.storage, "put", fail)
    response = public_ui.post(
        "/reports/with-photo", data=metadata(), files=photo_files()
    )
    assert response.status_code == 503 and "hidden" not in response.text
    with factory() as session:
        assert session.scalar(select(func.count()).select_from(Report)) == 0


def test_insert_failure_compensates_uploaded_file(public_ui, factory, monkeypatch):
    def fail(*args, **kwargs):
        raise OperationalError("hidden SQL", {}, Exception("hidden"))

    monkeypatch.setattr(reports, "create_report", fail)
    response = public_ui.post(
        "/reports/with-photo", data=metadata(), files=photo_files()
    )
    assert response.status_code == 503
    assert not list(public_ui.app.state.storage.root.rglob("photo"))
    with factory() as session:
        assert session.scalar(select(func.count()).select_from(Report)) == 0


def test_cleanup_failure_logs_sanitized_orphan(public_ui, monkeypatch, caplog):
    def fail_insert(*args, **kwargs):
        raise OperationalError("hidden SQL", {}, Exception("hidden"))

    def fail_delete(key):
        raise StorageError("hidden file path")

    monkeypatch.setattr(reports, "create_report", fail_insert)
    monkeypatch.setattr(public_ui.app.state.storage, "delete", fail_delete)
    response = public_ui.post(
        "/reports/with-photo", data=metadata(), files=photo_files()
    )
    assert (
        response.status_code == 503
        and len(list(public_ui.app.state.storage.root.rglob("photo"))) == 1
    )
    assert (
        "reconcile local storage inventory" in caplog.text
        and "reports/" not in caplog.text
    )


def test_ambiguous_commit_retains_file_even_if_row_committed(public_ui, engine, caplog):
    class CommitThenFail(Session):
        def commit(self):
            super().commit()
            raise OperationalError("hidden SQL", {}, Exception("connection lost"))

    public_ui.app.state.session_factory = sessionmaker(
        bind=engine, class_=CommitThenFail, expire_on_commit=False
    )
    response = public_ui.post(
        "/reports/with-photo", data=metadata(), files=photo_files()
    )
    assert response.status_code == 503
    assert len(list(public_ui.app.state.storage.root.rglob("photo"))) == 1
    with Session(engine) as session:
        assert session.scalar(select(func.count()).select_from(Report)) == 1
    assert "outcome uncertain" in caplog.text and "reports/" not in caplog.text


def test_admin_browser_auth_csrf_and_public_isolation(public_ui, admin_ui):
    admin, secret = admin_ui
    created = public_ui.post("/reports", json=metadata()).json()
    path = f"/admin/reports/{created['id']}/status"
    assert public_ui.get("/admin", auth=("admin", secret)).status_code == 404
    assert (
        public_ui.post(
            path, data={"status": "resolved"}, auth=("admin", secret)
        ).status_code
        == 404
    )
    assert admin.get("/admin").status_code == 401
    form = admin.get("/admin", auth=("admin", secret))
    assert form.status_code == 200 and "httponly" in form.headers["set-cookie"].lower()
    fields = {"status": "resolved", "csrf_token": token(form.text)}
    assert admin.post(path, data=fields, auth=("admin", secret)).status_code == 403
    assert (
        admin.post(
            path,
            data=fields,
            auth=("admin", secret),
            headers={"Origin": "http://evil.invalid"},
        ).status_code
        == 403
    )
    assert (
        admin.post(
            path,
            data={**fields, "csrf_token": "wrong"},
            auth=("admin", secret),
            headers={"Origin": "http://127.0.0.1:8001"},
        ).status_code
        == 403
    )
    assert (
        admin.post(
            path,
            data=fields,
            auth=("admin", secret),
            headers={
                "Origin": "http://127.0.0.1:8001",
                "Host": "evil.invalid",
                "X-Forwarded-Host": "127.0.0.1:8001",
            },
        ).status_code
        == 403
    )
    assert public_ui.get(f"/reports/{created['id']}").json()["status"] == "open"
    good = admin.post(
        path,
        data=fields,
        auth=("admin", secret),
        headers={"Origin": "http://127.0.0.1:8001"},
        follow_redirects=False,
    )
    assert (
        good.status_code == 303
        and public_ui.get(f"/reports/{created['id']}").json()["status"] == "resolved"
    )
    api = admin.patch(
        f"/reports/{created['id']}/status",
        json={"status": "open"},
        auth=("admin", secret),
    )
    assert api.status_code == 200 and api.json()["status"] == "open"


def test_found_form_without_photo_and_pagination(public_ui):
    for index in range(13):
        assert (
            public_ui.post(
                "/reports", json=metadata(title=f"Synthetic {index}")
            ).status_code
            == 201
        )
    first = public_ui.get("/")
    assert (
        first.status_code == 200
        and 'aria-label="Report pages"' in first.text
        and "Next" in first.text
    )
    second = public_ui.get("/", params={"offset": 12})
    assert second.status_code == 200 and "Previous" in second.text
    form = public_ui.get("/ui/new?kind=found")
    values = metadata(title="Found item", kind="found", csrf_token=token(form.text))
    result = public_ui.post(
        "/ui/reports",
        data=values,
        files={"photo": ("", b"", "application/octet-stream")},
        headers={"Origin": "http://127.0.0.1:8000"},
        follow_redirects=False,
    )
    assert result.status_code == 303
    detail = public_ui.get(result.headers["location"])
    assert "Found item" in detail.text and "No photo is available" in detail.text


def test_admin_absent_token_cookie_and_referer_policy(public_ui, admin_ui):
    admin, secret = admin_ui
    item = public_ui.post("/reports", json=metadata()).json()
    path = f"/admin/reports/{item['id']}/status"
    form = admin.get("/admin", auth=("admin", secret))
    cookie = form.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=strict" in cookie
    nonce = token(form.text)
    assert (
        admin.post(
            path,
            data={"status": "resolved"},
            auth=("admin", secret),
            headers={"Origin": "http://127.0.0.1:8001"},
        ).status_code
        == 403
    )
    admin.cookies.clear()
    assert (
        admin.post(
            path,
            data={"status": "resolved", "csrf_token": nonce},
            auth=("admin", secret),
            headers={"Origin": "http://127.0.0.1:8001"},
        ).status_code
        == 403
    )
    again = admin.get("/admin", auth=("admin", secret))
    values = {"status": "resolved", "csrf_token": token(again.text)}
    ok = admin.post(
        path,
        data=values,
        auth=("admin", secret),
        headers={"Referer": "http://127.0.0.1:8001/admin"},
        follow_redirects=False,
    )
    assert ok.status_code == 303


def test_admin_ui_rejects_nonloopback_even_with_forged_headers(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", os.environ["TEST_DATABASE_URL"])
    monkeypatch.setenv("ADMIN_ENABLED", "true")
    secret = secrets.token_urlsafe(32)
    monkeypatch.setenv("ADMIN_PASSWORD", secret)
    app = create_admin_app()
    with TestClient(
        app, base_url="http://127.0.0.1:8001", client=("203.0.113.9", 55000)
    ) as remote:
        result = remote.get(
            "/admin",
            auth=("admin", secret),
            headers={"X-Forwarded-For": "127.0.0.1", "X-Forwarded-Proto": "https"},
        )
        assert result.status_code == 403


def test_ambiguous_commit_without_visible_row_retains_photo(public_ui, engine, caplog):
    class FailBeforeCommit(Session):
        def commit(self):
            raise OperationalError("hidden SQL", {}, Exception("connection lost"))

    public_ui.app.state.session_factory = sessionmaker(
        bind=engine, class_=FailBeforeCommit, expire_on_commit=False
    )
    result = public_ui.post("/reports/with-photo", data=metadata(), files=photo_files())
    assert (
        result.status_code == 503
        and len(list(public_ui.app.state.storage.root.rglob("photo"))) == 1
    )
    with Session(engine) as session:
        assert session.scalar(select(func.count()).select_from(Report)) == 0
    assert "outcome uncertain" in caplog.text


def test_unreadable_uploaded_photo_does_not_create_report(
    public_ui, factory, monkeypatch
):
    monkeypatch.setattr(public_ui.app.state.storage, "exists", lambda key: False)
    result = public_ui.post("/reports/with-photo", data=metadata(), files=photo_files())
    assert result.status_code == 503
    assert not list(public_ui.app.state.storage.root.rglob("photo"))
    with factory() as session:
        assert session.scalar(select(func.count()).select_from(Report)) == 0


def test_https_origin_sets_secure_admin_cookie(factory, monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", os.environ["TEST_DATABASE_URL"])
    monkeypatch.setenv("LOCAL_STORAGE_DIR", str(tmp_path / "photos"))
    monkeypatch.setenv("ADMIN_ENABLED", "true")
    monkeypatch.setenv("ADMIN_ORIGIN", "https://admin.local:8443")
    secret = secrets.token_urlsafe(32)
    monkeypatch.setenv("ADMIN_PASSWORD", secret)
    with TestClient(
        create_admin_app(),
        base_url="https://admin.local:8443",
        client=("127.0.0.1", 5000),
    ) as client:
        client.app.state.session_factory = factory
        response = client.get("/admin", auth=("admin", secret))
        assert (
            response.status_code == 200
            and "secure" in response.headers["set-cookie"].lower()
        )
