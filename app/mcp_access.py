"""Internal HTTP authorization and database guard for the local MCP API."""

import os
import re
from secrets import compare_digest
from pathlib import Path

from fastapi import Request
from sqlalchemy import text
from sqlalchemy.engine import Engine, URL

from app.config import database_url
from app.database import create_database_engine

OWNER = re.compile(r"[A-Za-z0-9_-]{1,64}")
TOKEN = re.compile(r"[A-Za-z0-9_-]{32,128}")


def demo_secret(name: str) -> str:
    return (Path("/run/secrets") / name).read_text(encoding="utf-8").strip()


def api_token(*, demo: bool = False) -> str:
    token = demo_secret("mcp_api_token") if demo else os.getenv("MCP_API_TOKEN", "")
    if not TOKEN.fullmatch(token):
        raise ValueError("Set MCP_API_TOKEN to a generated URL-safe token")
    return token


def authenticated_owner(request: Request, token: str) -> str | None:
    authorization = request.headers.getlist("authorization")
    owners = request.headers.getlist("x-campus-mcp-user")
    if len(authorization) != 1 or len(owners) != 1:
        return None
    scheme, _, supplied = authorization[0].partition(" ")
    if (
        scheme.lower() == "bearer"
        and TOKEN.fullmatch(supplied)
        and compare_digest(supplied, token)
        and OWNER.fullmatch(owners[0])
    ):
        return owners[0]
    return None


def create_mcp_engine() -> Engine:
    raw = os.getenv("MCP_DATABASE_URL", "")
    cluster_id = os.getenv("MCP_DATABASE_CLUSTER_ID", "")
    if not raw or not cluster_id.isascii() or not cluster_id.isdecimal():
        raise ValueError("Set MCP_DATABASE_URL and MCP_DATABASE_CLUSTER_ID")
    url = database_url(raw)
    if (
        url.host != "127.0.0.1"
        or not url.port
        or url.database != "campus_mcp_test"
        or url.query
    ):
        raise ValueError("MCP requires a dedicated loopback campus_mcp_test database")
    # Pin the address so libpq environment defaults cannot redirect the connection.
    pinned = url.update_query_dict({"hostaddr": url.host})
    engine = create_database_engine(pinned.render_as_string(hide_password=False))
    try:
        with engine.connect() as connection:
            actual_id = connection.scalar(
                text("SELECT system_identifier FROM pg_control_system()")
            )
        if str(actual_id) != cluster_id:
            raise ValueError("MCP database cluster identifier mismatch")
    except BaseException:
        engine.dispose()
        raise
    return engine


def create_demo_engine(*, migrating: bool = False) -> Engine:
    """Connect only to the isolated Compose demo database and its dedicated role."""
    role = "mcp_migrator" if migrating else "mcp_runtime"
    url = URL.create(
        "postgresql+psycopg",
        username=role,
        password=demo_secret(f"{role}_password"),
        host="mcp-db",
        port=5432,
        database="campus_mcp_demo",
    )
    engine = create_database_engine(url.render_as_string(hide_password=False))
    try:
        with engine.connect() as connection:
            identity = connection.execute(
                text("SELECT current_database(), current_user")
            ).one()
        if tuple(identity) != ("campus_mcp_demo", role):
            raise ValueError("MCP demo database identity mismatch")
    except BaseException:
        engine.dispose()
        raise
    return engine


def migrate(*, demo: bool = False) -> None:
    """Run the existing migrations only against the verified disposable database."""
    from alembic import command
    from alembic.config import Config

    engine = create_demo_engine(migrating=True) if demo else create_mcp_engine()
    try:
        with engine.begin() as connection:
            config = Config("alembic.ini")
            config.attributes["connection"] = connection
            command.upgrade(config, "head")
            if demo:
                connection.execute(
                    text(
                        "GRANT SELECT, INSERT ON reports, mcp_report_owners TO mcp_runtime"
                    )
                )
    finally:
        engine.dispose()


if __name__ == "__main__":
    migrate()
