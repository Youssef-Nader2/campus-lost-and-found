"""M5: free-text categories, matched without regard to case, with suggestions."""

import os
import re
from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.database import transaction
from app.main import create_public_app
from app.repositories.reports import category_suggestions, create_report, list_reports


def add(factory, category, title="Synthetic"):
    with transaction(factory) as session:
        create_report(
            session,
            title=title,
            description="Synthetic",
            kind="lost",
            category=category,
            location="Library",
            event_date=date(2026, 11, 1),
        )


def test_category_filter_ignores_case_and_spaces(factory):
    add(factory, "Keys", title="Keys A")
    add(factory, "keys", title="Keys B")
    add(factory, "Bags", title="Bag")

    for typed in ("keys", "KEYS", "  Keys "):
        with transaction(factory) as session:
            page = list_reports(session, category=typed)
        assert sorted(r.title for r in page.items) == ["Keys A", "Keys B"]
        assert page.total == 2


def test_suggestions_merge_spellings_and_put_common_first(factory):
    for category in ("Bags", "Keys", "keys", "KEYS", "Bags", "Phones"):
        add(factory, category)

    with transaction(factory) as session:
        suggestions = category_suggestions(session)

    assert [s.lower() for s in suggestions] == ["keys", "bags", "phones"]


@pytest.fixture
def public_ui(factory, monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", os.environ["TEST_DATABASE_URL"])
    monkeypatch.setenv("LOCAL_STORAGE_DIR", str(tmp_path / "photos"))
    monkeypatch.setenv("PUBLIC_ORIGIN", "http://127.0.0.1:8000")
    with TestClient(create_public_app(), base_url="http://127.0.0.1:8000") as client:
        client.app.state.session_factory = factory
        yield client


def datalist(html):
    match = re.search(
        r'<datalist id="category-suggestions">(.*?)</datalist>', html, re.S
    )
    assert match, "category suggestions missing"
    return re.findall(r'<option value="([^"]*)">', match.group(1))


def test_form_and_filter_offer_existing_categories(public_ui, factory):
    add(factory, "Keys")
    add(factory, "<b>Bags</b>")  # user text must stay escaped

    form = public_ui.get("/ui/new").text
    home = public_ui.get("/").text

    for html in (form, home):
        assert datalist(html) == ["&lt;b&gt;Bags&lt;/b&gt;", "Keys"] or datalist(
            html
        ) == ["Keys", "&lt;b&gt;Bags&lt;/b&gt;"]
        assert 'list="category-suggestions"' in html
    assert "<b>Bags</b>" not in form


def test_home_page_filter_finds_any_capitalisation(public_ui, factory):
    add(factory, "Keys", title="Synthetic brass key")

    html = public_ui.get("/", params={"category": "keys"}).text

    assert "Synthetic brass key" in html
