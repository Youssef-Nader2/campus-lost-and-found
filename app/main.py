"""Application factories: public and isolated local admin are separate ASGI apps."""

import os
from contextlib import ExitStack, asynccontextmanager
from ipaddress import IPv4Address
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.database import create_database_engine, create_session_factory
from app.error_pages import error_response
from app.failures import DATABASE_UNAVAILABLE, log_failure
from app.mcp_access import (
    api_token,
    authenticated_owner,
    create_demo_engine,
    create_mcp_engine,
)
from app.routes import admin, health, reports, ui, admin_ui
from app.security import admin_enabled, admin_secret, loopback_peer
from app.csrf import configured_origin, signing_key
from app.constants import (
    MAX_FORM_OVERHEAD_BYTES,
    MAX_NON_MULTIPART_BODY_BYTES,
    MAX_PHOTO_BYTES,
)
from app.storage.local import LocalStorage, make_storage, StorageError


_DOC_PAGES = ("/docs", "/redoc")


def harden(request: Request, response) -> None:
    """Browser hardening headers on every response; a strict CSP on HTML pages.

    The pages load only same-origin CSS, images and one small deferred script
    (/static/app.js), with no inline scripts or styles. In S3 mode photos come
    from the bucket host, taken from the signed URLs themselves so it is right
    for AWS and for custom endpoints alike.
    """
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers["X-Frame-Options"] = "DENY"
    # Keeps the same-origin Referer that the CSRF check falls back on.
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    is_html = response.headers.get("content-type", "").startswith("text/html")
    if not is_html or request.url.path in _DOC_PAGES:
        return
    storage = getattr(request.app.state, "storage", None)
    photo_host = getattr(storage, "image_origin", None)
    # blob: shows the chosen photo's preview in the form before upload.
    img_src = "'self' blob:" + (f" {photo_host}" if photo_host else "")
    response.headers["Content-Security-Policy"] = (
        f"default-src 'none'; script-src 'self'; style-src 'self'; "
        f"img-src {img_src}; form-action 'self'; frame-ancestors 'none'; "
        "base-uri 'none'"
    )


def make_app(
    *, admin_mode: bool = False, mcp_mode: Literal["local", "demo"] | None = None
) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if admin_mode:
            if not admin_enabled():
                raise ValueError(
                    "Admin mode is disabled; explicitly set ADMIN_ENABLED=true"
                )
            app.state.admin_secret = admin_secret()
        with ExitStack() as cleanup:
            if mcp_mode:
                demo = mcp_mode == "demo"
                app.state.mcp_token = api_token(demo=demo)
                if demo:
                    app.state.mcp_peer = str(
                        IPv4Address(os.environ["MCP_DEMO_API_PEER"])
                    )
                engine = create_demo_engine() if demo else create_mcp_engine()
                cleanup.callback(engine.dispose)
                storage_dir = cleanup.enter_context(
                    TemporaryDirectory(prefix="campus-mcp-")
                )
                app.state.storage = LocalStorage(Path(storage_dir))
            else:
                app.state.origin = configured_origin(admin_mode)
                app.state.csrf_key = signing_key()
                app.state.storage = make_storage()
                engine = create_database_engine()
                cleanup.callback(engine.dispose)
            app.state.session_factory = create_session_factory(engine)
            yield

    # Interactive API docs are off on the public app unless explicitly enabled
    # for development; the loopback-only admin app keeps them.
    docs = admin_mode or (
        not mcp_mode and os.getenv("PUBLIC_API_DOCS", "").lower() == "true"
    )
    title = (
        "private MCP API" if mcp_mode else "local admin" if admin_mode else "public API"
    )
    app = FastAPI(
        title=f"Campus Lost & Found — {title}",
        lifespan=lifespan,
        docs_url="/docs" if docs else None,
        redoc_url="/redoc" if docs else None,
        openapi_url="/openapi.json" if docs else None,
    )

    def error(request, status, code, message, headers=None):
        return error_response(
            request, status, code, message, is_admin=admin_mode, headers=headers
        )

    @app.middleware("http")
    async def guard_and_sanitize(request: Request, call_next):
        response = await _guard_and_sanitize(request, call_next)
        harden(request, response)
        return response

    async def _guard_and_sanitize(request: Request, call_next):
        if (admin_mode or mcp_mode == "local") and not loopback_peer(request):
            return error(request, 403, "forbidden", "Access denied")
        if mcp_mode:
            if mcp_mode == "demo" and not (
                (request.client and request.client.host == app.state.mcp_peer)
                or (request.url.path == "/health" and loopback_peer(request))
            ):
                return error(request, 403, "forbidden", "Access denied")
            owner = authenticated_owner(request, app.state.mcp_token)
            if owner is None:
                return error(
                    request,
                    401,
                    "unauthorized",
                    "Authentication required",
                    headers={"WWW-Authenticate": "Bearer"},
                )
            request.state.report_owner = owner
        elif "x-campus-mcp-user" in request.headers:
            # Reject a misconfigured MCP client before its request reaches an ordinary app.
            return error(request, 403, "forbidden", "Access denied")
        try:
            if request.method in {"POST", "PATCH"}:
                content_type = request.headers.get("content-type", "").lower()
                limit = (
                    MAX_PHOTO_BYTES + MAX_FORM_OVERHEAD_BYTES
                    if content_type.startswith("multipart/form-data")
                    else MAX_NON_MULTIPART_BODY_BYTES
                )
                declared = request.headers.get("content-length")
                if declared is not None:
                    try:
                        length = int(declared)
                    except ValueError:
                        return error(request, 400, "invalid_request", "Invalid request")
                    if length < 0:
                        return error(request, 400, "invalid_request", "Invalid request")
                    if length > limit:
                        return error(request, 413, "too_large", "Request too large")
                chunks = []
                total = 0
                async for chunk in request.stream():
                    total += len(chunk)
                    if total > limit:
                        return error(request, 413, "too_large", "Request too large")
                    chunks.append(chunk)
                # Starlette's cached request forwards this bounded body downstream.
                request._body = b"".join(chunks)
            return await call_next(request)
        except Exception as exc:
            # Full traceback goes to the server log only; the client gets the
            # generic body.
            log_failure(request, exc)
            return error(request, 500, "internal_error", "Internal server error")

    @app.exception_handler(RequestValidationError)
    async def invalid_input(request, exc):
        return error(request, 422, "invalid_request", "Invalid request")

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
        return error(request, exc.status_code, code, message, headers=exc.headers)

    async def unavailable(request, exc):
        log_failure(request, exc)
        return error(request, 503, "unavailable", "Database unavailable")

    for cls in DATABASE_UNAVAILABLE:
        app.add_exception_handler(cls, unavailable)

    @app.exception_handler(SQLAlchemyError)
    async def database_error(request, exc):
        log_failure(request, exc)
        return error(request, 500, "internal_error", "Internal server error")

    @app.exception_handler(StorageError)
    async def storage_error(request, exc):
        log_failure(request, exc)
        return error(request, 503, "unavailable", "Photo storage unavailable")

    if not mcp_mode:
        app.mount(
            "/static",
            StaticFiles(directory=str(Path(__file__).parent / "static")),
            name="static",
        )
    if mcp_mode:
        app.include_router(health.router)
        app.include_router(reports.metadata_router)
    elif admin_mode:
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


def create_mcp_app() -> FastAPI:
    return make_app(mcp_mode="local")


def create_mcp_demo_app() -> FastAPI:
    return make_app(mcp_mode="demo")


app = create_public_app()
