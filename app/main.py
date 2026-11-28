"""Application factories: public and isolated local admin are separate ASGI apps."""

import logging
import secrets
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import InterfaceError, OperationalError, SQLAlchemyError
from sqlalchemy.exc import TimeoutError as SATimeoutError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.database import create_database_engine, create_session_factory
from app.routes import admin, health, reports, ui, admin_ui
from app.security import admin_enabled, admin_secret, loopback_peer
from app.csrf import configured_origin
from app.storage.local import make_storage, StorageError

logger = logging.getLogger("campus.api")


def error(status: int, code: str, message: str, headers=None):
    return JSONResponse(
        status_code=status,
        content={"error": {"code": code, "message": message}},
        headers=headers,
    )


def make_app(*, admin_mode: bool = False) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if admin_mode:
            if not admin_enabled():
                raise ValueError(
                    "Admin mode is disabled; explicitly set ADMIN_ENABLED=true"
                )
            app.state.admin_secret = admin_secret()
        app.state.origin = configured_origin(admin_mode)
        app.state.csrf_key = secrets.token_bytes(32)
        app.state.storage = make_storage()
        engine = create_database_engine()
        app.state.session_factory = create_session_factory(engine)
        try:
            yield
        finally:
            engine.dispose()

    app = FastAPI(
        title="Campus Lost & Found — "
        + ("local admin" if admin_mode else "public API"),
        lifespan=lifespan,
    )

    @app.middleware("http")
    async def guard_and_sanitize(request: Request, call_next):
        if admin_mode and not loopback_peer(request):
            return error(403, "forbidden", "Access denied")
        try:
            if request.method in {"POST", "PATCH"}:
                content_type = request.headers.get("content-type", "").lower()
                limit = (
                    5 * 1024 * 1024 + 65536
                    if content_type.startswith("multipart/form-data")
                    else 65536
                )
                declared = request.headers.get("content-length")
                if declared is not None:
                    try:
                        length = int(declared)
                    except ValueError:
                        return error(400, "invalid_request", "Invalid request")
                    if length < 0:
                        return error(400, "invalid_request", "Invalid request")
                    if length > limit:
                        return error(413, "too_large", "Request too large")
                chunks = []
                total = 0
                async for chunk in request.stream():
                    total += len(chunk)
                    if total > limit:
                        return error(413, "too_large", "Request too large")
                    chunks.append(chunk)
                # Starlette's cached request forwards this bounded body downstream.
                request._body = b"".join(chunks)
            return await call_next(request)
        except Exception as exc:
            logger.error("Unhandled API failure (%s)", type(exc).__name__)
            return error(500, "internal_error", "Internal server error")

    @app.exception_handler(RequestValidationError)
    async def invalid_input(request, exc):
        return error(422, "invalid_request", "Invalid request")

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request, exc):
        messages = {
            401: ("unauthorized", "Authentication required"),
            403: ("forbidden", "Access denied"),
            404: ("not_found", "Not found"),
            405: ("method_not_allowed", "Method not allowed"),
            413: ("too_large", "Request too large"),
            415: ("unsupported_media", "Unsupported image type"),
            422: ("invalid_request", "Invalid request"),
        }
        code, message = messages.get(exc.status_code, ("http_error", "Request failed"))
        return error(exc.status_code, code, message, headers=exc.headers)

    async def unavailable(request, exc):
        logger.warning("Database unavailable (%s)", type(exc).__name__)
        return error(503, "unavailable", "Database unavailable")

    for cls in (OperationalError, InterfaceError, SATimeoutError):
        app.add_exception_handler(cls, unavailable)

    @app.exception_handler(SQLAlchemyError)
    async def database_error(request, exc):
        logger.error("Database operation failed (%s)", type(exc).__name__)
        return error(500, "internal_error", "Internal server error")

    @app.exception_handler(StorageError)
    async def storage_error(request, exc):
        logger.error("Local storage operation failed")
        return error(503, "unavailable", "Photo storage unavailable")

    app.mount(
        "/static",
        StaticFiles(directory=str(Path(__file__).parent / "static")),
        name="static",
    )
    if admin_mode:
        app.include_router(admin.router)
        app.include_router(admin_ui.router)
    else:
        app.include_router(health.router)
        app.include_router(reports.router)
        app.include_router(ui.router)
    return app


def create_public_app() -> FastAPI:
    return make_app()


def create_admin_app() -> FastAPI:
    return make_app(admin_mode=True)


app = create_public_app()
