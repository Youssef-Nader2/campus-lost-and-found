import uuid
from datetime import date, datetime, timezone

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import inspect, null, text
from sqlalchemy.exc import IntegrityError

from app.database import transaction
from app.models import Report
from app.repositories.reports import (
    create_report,
    get_report,
    list_reports,
    update_status,
)


def sample(**overrides):
    data = dict(
        title="Blue notebook",
        description="Found near the library",
        kind="found",
        category="stationery",
        location="Library",
        event_date=date(2026, 11, 1),
    )
    data.update(overrides)
    return data


def test_create_retrieve_and_reopen(factory):
    with transaction(factory) as session:
        first = create_report(session, **sample(kind="lost"))
        second = create_report(
            session, **sample(title="Keys", photo_key="reports/abc/photo")
        )
        ids = (first.id, second.id)
        assert first.status == "open" and first.photo_key is None
        assert first.created_at.tzinfo is not None
    with transaction(factory) as session:
        assert get_report(session, ids[0]).kind == "lost"
        assert get_report(session, ids[1]).photo_key == "reports/abc/photo"
        assert get_report(session, uuid.uuid4()) is None


def test_filters_search_literal_wildcards_and_pagination(factory):
    with transaction(factory) as session:
        create_report(
            session,
            **sample(
                title="100% Useful_Notes", description="Slash " + chr(92) + " marker"
            ),
        )
        create_report(session, **sample(title="100x UsefulXNotes", kind="lost"))
        create_report(session, **sample(title="Different", category="other"))
        assert (
            list_reports(
                session, kind="found", category="stationery", status="open"
            ).total
            == 1
        )
        assert list_reports(session, keyword="USEFUL").total == 2
        for query in ("%", "_", chr(92)):
            assert list_reports(session, keyword=query).total == 1
        assert list_reports(session, keyword="%' OR 1=1 --").total == 0
        page = list_reports(session, limit=1, offset=1)
        assert len(page.items) == 1 and page.total == 3
        assert list_reports(session, limit=2, offset=3).items == []


def test_order_tie_breaker(factory):
    stamp = datetime(2026, 1, 1, tzinfo=timezone.utc)
    with transaction(factory) as session:
        a = create_report(session, **sample(title="a"))
        b = create_report(session, **sample(title="b"))
        a.created_at = b.created_at = stamp
        session.flush()
        assert [r.id for r in list_reports(session).items] == sorted(
            [a.id, b.id], reverse=True
        )


def test_status_and_absence(factory):
    with transaction(factory) as session:
        report = create_report(session, **sample())
        assert update_status(session, report.id, "resolved").status == "resolved"
        assert update_status(session, report.id, "resolved").status == "resolved"
        assert update_status(session, report.id, "open").status == "open"
        assert update_status(session, uuid.uuid4(), "open") is None
        with pytest.raises(ValueError):
            update_status(session, report.id, "invalid")


@pytest.mark.parametrize(
    "changes",
    [
        {"title": "  "},
        {"description": "x" * 5001},
        {"category": "\t"},
        {"location": ""},
        {"kind": "other"},
        {"event_date": "2026-01-01"},
        {"photo_key": "https://example.invalid/file"},
    ],
)
def test_repository_rejects_invalid_input(factory, changes):
    with transaction(factory) as session:
        with pytest.raises(ValueError):
            create_report(session, **sample(**changes))


@pytest.mark.parametrize(
    "kwargs",
    [
        {"kind": "bad"},
        {"status": "bad"},
        {"kind": []},
        {"limit": 0},
        {"limit": 101},
        {"offset": -1},
        {"limit": True},
        {"keyword": " "},
    ],
)
def test_rejects_invalid_filters(factory, kwargs):
    with transaction(factory) as session:
        with pytest.raises(ValueError):
            list_reports(session, **kwargs)


@pytest.mark.parametrize(
    "column,value",
    [
        ("title", "  "),
        ("description", "\t"),
        ("description", "x" * 5001),
        ("category", ""),
        ("location", " "),
        ("kind", "bad"),
        ("status", "bad"),
        ("photo_key", "https://example.invalid/x"),
        ("photo_key", "  https://example.invalid/x"),
        ("title", None),
        ("description", None),
        ("kind", None),
        ("category", None),
        ("location", None),
        ("status", None),
        ("event_date", None),
    ],
)
def test_database_constraints_independent_of_repository(factory, column, value):
    data = sample()
    data[column] = null() if value is None else value
    with pytest.raises(IntegrityError):
        with transaction(factory) as session:
            session.add(Report(**data))
            session.flush()


def test_unique_photo_key_and_rollback(factory):
    with transaction(factory) as session:
        create_report(session, **sample(photo_key="reports/unique/photo"))
    with pytest.raises(IntegrityError):
        with transaction(factory) as session:
            create_report(session, **sample(title="rollback marker"))
            create_report(session, **sample(photo_key="reports/unique/photo"))
    with transaction(factory) as session:
        assert list_reports(session).total == 1
        assert list_reports(session, keyword="rollback marker").total == 0


def test_migration_round_trip_and_metadata(engine):
    cfg = Config("alembic.ini")
    with engine.begin() as connection:
        cfg.attributes["connection"] = connection
        command.downgrade(cfg, "base")
    assert "reports" not in inspect(engine).get_table_names()
    with engine.begin() as connection:
        cfg.attributes["connection"] = connection
        command.upgrade(cfg, "head")
    inspector = inspect(engine)
    assert "reports" in inspector.get_table_names()
    assert "mcp_report_owners" in inspector.get_table_names()
    assert {i["name"] for i in inspector.get_indexes("reports")} >= {
        "ix_reports_filters",
        "ix_reports_created_id",
    }
    assert len(inspector.get_check_constraints("reports")) == 7
    with engine.connect() as connection:
        assert (
            connection.scalar(text("SELECT version_num FROM alembic_version"))
            == "20261217_01"
        )
