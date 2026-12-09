"""Local-only administrative authentication; network isolation is also required."""

import ipaddress
import os
import secrets

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPBasic, HTTPBasicCredentials

basic = HTTPBasic(auto_error=False)

# Words that mark a copied example value rather than a real secret.
PLACEHOLDER_WORDS = (
    "replace",
    "changeme",
    "change_me",
    "placeholder",
    "example",
    "password",
)


def is_weak_secret(value: str, minimum: int) -> bool:
    normalized = value.strip().lower()
    return (
        len(value) < minimum
        or value != value.strip()
        or any(part in normalized for part in PLACEHOLDER_WORDS)
    )


def admin_secret() -> str:
    value = os.environ.get("ADMIN_PASSWORD", "")
    if is_weak_secret(value, 16):
        raise ValueError(
            "A non-placeholder ADMIN_PASSWORD of at least 16 characters is required"
        )
    return value


def admin_enabled() -> bool:
    return os.environ.get("ADMIN_ENABLED", "").lower() == "true"


def loopback_peer(request: Request) -> bool:
    try:
        return bool(
            request.client and ipaddress.ip_address(request.client.host).is_loopback
        )
    except ValueError:
        return False


def require_admin(
    request: Request, credentials: HTTPBasicCredentials | None = Depends(basic)
) -> None:
    secret = request.app.state.admin_secret
    username = credentials.username if credentials else ""
    password = credentials.password if credentials else ""
    valid_user = secrets.compare_digest(username.encode("utf8"), b"admin")
    valid_pass = secrets.compare_digest(password.encode("utf8"), secret.encode("utf8"))
    if not (valid_user & valid_pass):
        raise HTTPException(
            status_code=401,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Basic"},
        )
