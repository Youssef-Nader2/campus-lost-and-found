"""UI redesign guarantees: real icons, field-level errors, a local script only."""

import hashlib
import re
import uuid
from datetime import date, datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.main import create_public_app
from tests.unit.fakes import database_down

ORIGIN = "http://127.0.0.1:8000"
GLYPHS = "✦◇⌕✳‹"
STATIC = Path(__file__).resolve().parents[2] / "app" / "static"


class BoardDatabase:
    """Serves report rows to list queries and strings to the suggestion query."""

    def __init__(self, rows):
        self.rows = rows

    def __call__(self):
        return self

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def scalar(self, statement):
        return len(self.rows)

    def scalars(self, statement):
        if "mode()" in str(statement):
            return iter(sorted({r.category for r in self.rows}))
        return iter(self.rows)

    def get(self, model, ident):
        return next((r for r in self.rows if r.id == ident), None)

    def commit(self):
        pass


def row(**overrides):
    values = dict(
        id=uuid.uuid4(),
        title="Black backpack",
        description="Synthetic",
        kind="lost",
        category="Bags",
        location="Library",
        event_date=date(2026, 12, 8),
        status="open",
        photo_key=None,
        created_at=datetime.now(timezone.utc),
    )
    values.update(overrides)
    return SimpleNamespace(**values)


@pytest.fixture
def public(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u@127.0.0.1:5432/never")
    monkeypatch.setenv("LOCAL_STORAGE_DIR", str(tmp_path / "photos"))
    monkeypatch.setenv("PUBLIC_ORIGIN", ORIGIN)
    with TestClient(create_public_app(), base_url=ORIGIN) as client:
        client.app.state.session_factory = database_down
        yield client


def pages(public):
    lost, found = row(), row(kind="found", status="resolved", title="Silver keys")
    public.app.state.session_factory = BoardDatabase([lost, found])
    html = {
        "home": public.get("/").text,
        "detail": public.get(f"/ui/reports/{found.id}").text,
        "form": public.get("/ui/new").text,
        "error": public.get("/no-such-page", headers={"Accept": "text/html"}).text,
    }
    public.app.state.session_factory = BoardDatabase([])
    html["empty"] = public.get("/").text
    return html


def test_pages_use_real_svg_icons_not_text_glyphs(public):
    for name, html in pages(public).items():
        assert not any(g in html for g in GLYPHS), f"text glyph used as icon on {name}"
        assert '<use href="#i-' in html, f"no icon on {name}"
        for svg in re.findall(r'<svg class="icon[^"]*"[^>]*>', html):
            assert 'aria-hidden="true"' in svg, (
                f"icon not hidden from screen readers on {name}"
            )


def test_board_shows_lost_and_found_with_words_not_only_colour(public):
    html = pages(public)["home"]
    assert ">Lost<" in html and ">Found<" in html
    assert "Returned" in html  # a resolved report says so in text


def test_invalid_field_is_marked_and_explained_next_to_it(public):
    form = public.get("/ui/new")
    token = re.search(r'name="csrf_token" value="([^"]+)"', form.text).group(1)
    response = public.post(
        "/ui/reports",
        data={
            "csrf_token": token,
            "title": "",
            "description": "Synthetic",
            "kind": "lost",
            "category": "Bags",
            "location": "Library",
            "event_date": "2026-12-08",
        },
        files={"photo": ("", b"", "application/octet-stream")},
        headers={"Origin": ORIGIN},
    )
    html = response.text
    assert response.status_code == 422
    title_input = re.search(r'<input[^>]*name="title"[^>]*>', html).group(0)
    assert 'aria-invalid="true"' in title_input
    assert 'aria-describedby="title-error"' in title_input
    message = re.search(r'id="title-error"[^>]*>(.*?)</p>', html, re.S).group(1)
    assert re.sub(r"<[^>]+>", "", message).strip()  # the error explains itself in words
    location_input = re.search(r'<input[^>]*name="location"[^>]*>', html).group(0)
    assert "aria-invalid" not in location_input
    assert 'value="Library"' in location_input  # entered values are kept


def test_pages_load_only_the_local_deferred_script(public):
    html = public.get("/ui/new").text
    scripts = re.findall(r"<script[^>]*>", html)
    assert len(scripts) == 1
    assert re.fullmatch(
        r'<script src="/static/app\.js\?v=[0-9a-f]{10}" defer>', scripts[0]
    )
    script = public.get(re.search(r'src="([^"]+)"', scripts[0]).group(1))
    assert script.status_code == 200 and "javascript" in script.headers["content-type"]


def test_asset_urls_change_when_the_file_changes(public):
    # Browsers cache /static files heuristically; without a content version in
    # the URL, a deploy serves new HTML with yesterday's CSS.
    html = public.get("/ui/new").text
    for name in ("app.css", "app.js"):
        digest = hashlib.sha256((STATIC / name).read_bytes()).hexdigest()[:10]
        assert f"/static/{name}?v={digest}" in html


def test_filters_apply_from_the_filter_row(public):
    # The filters sat apart from the Search button with nothing of their own to
    # apply them, so choosing "Lost" changed nothing on screen. app.js applies a
    # change straight away; without the script the row needs its own button.
    public.app.state.session_factory = BoardDatabase([row()])
    html = public.get("/").text
    form = re.search(r'<form class="finder"[^>]*>.*?</form>', html, re.S).group(0)
    assert "data-auto-apply" in form.split(">", 1)[0]
    filters = re.search(r'<div class="filter-row">.*', form, re.S).group(0)
    assert re.search(r'<button[^>]*type="submit"[^>]*>Apply filters</button>', filters)
