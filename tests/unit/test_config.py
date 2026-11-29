import pytest

from app.config import database_url
from tests.conftest import checked_test_url


def test_missing_configuration_does_not_connect(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(ValueError, match="required"):
        database_url()


@pytest.mark.parametrize(
    "raw",
    [
        "sqlite:///db",
        "postgresql+psycopg://user:secret@/db",
        "not-a-url",
        "postgresql://host/db",
    ],
)
def test_invalid_url_errors_do_not_disclose_value(raw):
    with pytest.raises(ValueError) as error:
        database_url(raw)
    assert raw not in str(error.value)
    assert "secret" not in str(error.value)


@pytest.mark.parametrize(
    "url,consent",
    [
        ("postgresql+psycopg://u:p@127.0.0.1:5432/campus_phase02_test", ""),
        ("postgresql+psycopg://u:p@db.example:5432/campus_phase02_test", "1"),
        ("postgresql+psycopg://u:p@127.0.0.1:5432/production", "1"),
        (
            "postgresql+psycopg://u:p@127.0.0.1:5432/campus_phase02_test?host=remote",
            "1",
        ),
        ("postgresql+psycopg://u:p@localhost:5432/campus_phase02_test", "1"),
    ],
)
def test_test_database_guard_rejects_unsafe_targets(url, consent):
    with pytest.raises(ValueError):
        checked_test_url(url, consent)


def test_test_database_guard_accepts_explicit_loopback():
    url = checked_test_url(
        "postgresql+psycopg://u:p@127.0.0.1:5432/campus_phase02_test", "1"
    )
    assert url.database == "campus_phase02_test"
