"""Input rules for report fields (L1: event date bounds)."""

from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.main import create_public_app
from app.schemas.reports import ReportCreate
from tests.unit.fakes import database_down


def report(event_date: str) -> dict:
    return {
        "title": "Synthetic",
        "description": "Example",
        "kind": "lost",
        "category": "other",
        "location": "Library",
        "event_date": event_date,
    }


@pytest.mark.parametrize(
    "value",
    [
        "2020-01-01",
        "2026-11-01",
        date.today().isoformat(),
        # Users ahead of UTC (e.g. Egypt, UTC+2) can be a day ahead of the server.
        (date.today() + timedelta(days=1)).isoformat(),
    ],
)
def test_plausible_event_dates_are_accepted(value):
    assert ReportCreate.model_validate(report(value)).event_date.isoformat() == value


@pytest.mark.parametrize(
    "value",
    [
        "0202-11-01",  # year typo
        "1026-11-01",
        "2019-12-31",
        (date.today() + timedelta(days=2)).isoformat(),
        "9999-12-31",
    ],
)
def test_implausible_event_dates_are_rejected(value):
    with pytest.raises(ValidationError):
        ReportCreate.model_validate(report(value))


def test_form_date_picker_offers_only_the_allowed_range(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u@127.0.0.1:5432/never")
    monkeypatch.setenv("LOCAL_STORAGE_DIR", str(tmp_path / "photos"))
    monkeypatch.setenv("PUBLIC_ORIGIN", "http://127.0.0.1:8000")
    with TestClient(create_public_app(), base_url="http://127.0.0.1:8000") as client:
        client.app.state.session_factory = database_down
        html = client.get("/ui/new").text
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    assert f'min="2020-01-01" max="{tomorrow}"' in html
