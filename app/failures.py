"""One place that decides how a request failure is logged.

Clients only ever receive sanitized messages; the server log gets what an
operator needs. Expected outages (the database is down or unreachable) are a
one-line warning; anything else is logged with its full traceback and cause.

Logs must never contain presigned URLs (bearer secrets) and, by contract, no
photo object keys or upload temp names (docs/integration-contracts.md). The
filter below redacts them from messages and tracebacks; requests are named by
route, not by URL path. SQL parameters are hidden by the engine.
"""

import logging
import re

from fastapi import Request
from sqlalchemy.exc import InterfaceError, OperationalError
from sqlalchemy.exc import TimeoutError as SATimeoutError

from app.storage.local import StorageError

DATABASE_UNAVAILABLE = (OperationalError, InterfaceError, SATimeoutError)

_REDACTIONS = (
    (re.compile(r"\?[^\s\"']*X-Amz-[^\s\"']*"), "?<signed-query>"),
    (re.compile(r"[\w./:-]*reports/[0-9a-f]{32}/photo"), "<photo-key>"),
    (re.compile(r"\.upload-[0-9a-f]{32}"), "<upload-temp>"),
)


def redact(text: str) -> str:
    for pattern, replacement in _REDACTIONS:
        text = pattern.sub(replacement, text)
    return text


class _RedactStorageIdentifiers(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.msg = redact(record.getMessage())
        record.args = None
        if record.exc_info and not record.exc_text:
            record.exc_text = logging.Formatter().formatException(record.exc_info)
        if record.exc_text:
            record.exc_text = redact(record.exc_text)
        return True


logger = logging.getLogger("campus.api")
logger.addFilter(_RedactStorageIdentifiers())


def _where(request: Request) -> str:
    route = request.scope.get("route")
    name = getattr(route, "name", None) or "unmatched route"
    return f"{name} ({request.method})"


def log_failure(request: Request, exc: BaseException) -> None:
    where = _where(request)
    if isinstance(exc, DATABASE_UNAVAILABLE):
        logger.warning("Database unavailable in %s: %s", where, type(exc).__name__)
    elif isinstance(exc, StorageError):
        logger.error("Photo storage operation failed in %s", where, exc_info=exc)
    else:
        logger.error("Request failed in %s", where, exc_info=exc)
