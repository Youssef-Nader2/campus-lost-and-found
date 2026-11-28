"""Application factories: public and isolated local admin are separate ASGI apps."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import InterfaceError, OperationalError, SQLAlchemyError
from sqlalchemy.exc import TimeoutError as SATimeoutError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.database import create_database_engine, create_session_factory
from app.routes import admin, health, reports
from app.security import admin_enabled, admin_secret, loopback_peer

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

    if admin_mode:
        app.include_router(admin.router)
    else:
        app.include_router(health.router)
        app.include_router(reports.router)
    return app


def create_public_app() -> FastAPI:
    return make_app()


def create_admin_app() -> FastAPI:
    return make_app(admin_mode=True)


app = create_public_app()
