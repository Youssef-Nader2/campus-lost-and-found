"""Read configuration explicitly; never print connection strings."""

import os

from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import ArgumentError


def database_url(value: str | None = None) -> URL:
    raw = value if value is not None else os.getenv("DATABASE_URL")
    if not raw or not raw.strip():
        raise ValueError("DATABASE_URL is required")
    try:
        url = make_url(raw)
        if url.drivername != "postgresql+psycopg" or not url.host or not url.database:
            raise ValueError
        # Force validation of the port before the engine is constructed.
        if url.port is not None and not 1 <= url.port <= 65535:
            raise ValueError
    except (ArgumentError, ValueError, TypeError):
        raise ValueError(
            "DATABASE_URL must be a valid postgresql+psycopg URL with host and database"
        ) from None
    return url
