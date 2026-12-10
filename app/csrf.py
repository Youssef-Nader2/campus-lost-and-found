"""Signed, expiring double-submit cookies and configured-origin checks."""

import hashlib
import hmac
import os
import secrets
import time
from urllib.parse import urlsplit

from fastapi import HTTPException, Request, Response

from app.security import is_weak_secret


def signing_key() -> bytes:
    """HMAC key for form tokens.

    With CSRF_SECRET set, every process derives the same key, so open forms
    survive restarts and work across workers. Without it, each process uses a
    random key: tokens then die on restart (fine for a single local process).
    """
    value = os.environ.get("CSRF_SECRET", "")
    if not value:
        return secrets.token_bytes(32)
    if is_weak_secret(value, 32):
        raise ValueError(
            "CSRF_SECRET must be at least 32 non-placeholder characters, or unset"
        )
    return hashlib.sha256(b"campus-lost-and-found csrf\0" + value.encode()).digest()


def configured_origin(admin: bool) -> str:
    setting = "ADMIN_ORIGIN" if admin else "PUBLIC_ORIGIN"
    default = "http://127.0.0.1:8001" if admin else "http://127.0.0.1:8000"
    value = os.getenv(setting, default)
    parsed = urlsplit(value)
    try:
        valid = (
            parsed.scheme in {"http", "https"}
            and parsed.hostname
            and parsed.port is not None
            and parsed.username is None
            and parsed.password is None
            and parsed.path in {"", "/"}
            and not parsed.query
            and not parsed.fragment
        )
    except ValueError:
        valid = False
    if not valid or (
        admin
        and parsed.scheme == "http"
        and parsed.hostname not in {"127.0.0.1", "localhost", "::1"}
    ):
        raise ValueError(f"{setting} must be an explicit trusted origin with port")
    return f"{parsed.scheme}://{parsed.netloc.lower()}"


def check_host(request: Request, origin: str) -> None:
    parsed = urlsplit(origin)
    if (
        request.headers.get("host", "").lower() != parsed.netloc
        or request.url.scheme != parsed.scheme
    ):
        raise HTTPException(status_code=403, detail="Invalid host")


def _signature(request: Request, scope: str, nonce: str, timestamp: str) -> str:
    credential = request.app.state.admin_secret if scope == "admin" else "anonymous"
    message = (scope + "\0" + credential + "\0" + nonce + "\0" + timestamp).encode(
        "utf8"
    )
    return hmac.new(request.app.state.csrf_key, message, hashlib.sha256).hexdigest()


def issue(request: Request, response: Response, scope: str, origin: str) -> str:
    check_host(request, origin)
    nonce = secrets.token_urlsafe(32)
    stamp = str(int(time.time()))
    value = f"{nonce}.{stamp}.{_signature(request, scope, nonce, stamp)}"
    response.set_cookie(
        f"campus_{scope}_csrf",
        value,
        max_age=3600,
        httponly=True,
        samesite="strict",
        secure=origin.startswith("https://"),
        path="/",
    )
    return nonce


def verify(request: Request, scope: str, token: str, origin: str) -> None:
    check_host(request, origin)
    presented_origin = request.headers.get("origin")
    if presented_origin is None:
        try:
            ref = urlsplit(request.headers.get("referer", ""))
            presented_origin = (
                f"{ref.scheme}://{ref.netloc.lower()}"
                if ref.scheme and ref.netloc
                else ""
            )
        except ValueError:
            presented_origin = ""
    if presented_origin != origin:
        raise HTTPException(status_code=403, detail="Invalid origin")
    parts = request.cookies.get(f"campus_{scope}_csrf", "").split(".")
    if len(parts) != 3:
        raise HTTPException(status_code=403, detail="Invalid form token")
    nonce, stamp, signature = parts
    if (
        len(nonce) > 128
        or len(stamp) > 12
        or not stamp.isdecimal()
        or abs(time.time() - int(stamp)) > 3600
    ):
        raise HTTPException(status_code=403, detail="Invalid form token")
    expected = _signature(request, scope, nonce, stamp)
    if not (
        hmac.compare_digest(signature.encode("utf8"), expected.encode("ascii"))
        and hmac.compare_digest(token.encode("utf8"), nonce.encode("utf8"))
    ):
        raise HTTPException(status_code=403, detail="Invalid form token")
