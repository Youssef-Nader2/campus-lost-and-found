import os

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, delete, text

from app.config import database_url
from app.database import create_session_factory
from app.models import Report


def checked_test_url(raw: str, allow: str):
    """Reject non-disposable targets before any connection or destructive command."""
    url = database_url(raw)
    if (
        allow != "1"
        or url.host not in {"127.0.0.1", "::1"}
        or url.database != "campus_phase02_test"
        or url.query
        or not url.port
    ):
        raise ValueError(
            "Tests require explicit opt-in and the dedicated loopback campus_phase02_test database"
        )
    return url


@pytest.fixture(scope="session")
def engine():
    raw = os.getenv("TEST_DATABASE_URL")
    if not raw:
        pytest.skip("TEST_DATABASE_URL not set; PostgreSQL integration not run")
    try:
        url = checked_test_url(raw, os.getenv("ALLOW_TEST_DATABASE_DESTRUCTION", ""))
    except ValueError as exc:
        pytest.fail(str(exc), pytrace=False)
    # Explicit hostaddr prevents libpq environment defaults from redirecting a loopback URL.
    engine = create_engine(
        url, connect_args={"hostaddr": url.host}, hide_parameters=True
    )
    expected_id = os.getenv("TEST_DATABASE_CLUSTER_ID", "")
    if not expected_id.isdecimal():
        engine.dispose()
        pytest.fail(
            "TEST_DATABASE_CLUSTER_ID from the newly initialized cluster is required",
            pytrace=False,
        )
    with engine.connect() as connection:
        actual_id = str(
            connection.scalar(text("SELECT system_identifier FROM pg_control_system()"))
        )
    if actual_id != expected_id:
        engine.dispose()
        pytest.fail(
            "Test cluster identifier mismatch; destructive operations refused",
            pytrace=False,
        )
    cfg = Config("alembic.ini")
    with engine.begin() as connection:
        cfg.attributes["connection"] = connection
        command.upgrade(cfg, "head")
    yield engine
    engine.dispose()


@pytest.fixture
def factory(engine):
    with engine.begin() as connection:
        connection.execute(delete(Report))
    yield create_session_factory(engine)
    with engine.begin() as connection:
        connection.execute(delete(Report))
