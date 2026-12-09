"""Error responses: an HTML page for browsers on page routes, JSON otherwise.

The JSON API (/reports..., /health, docs) always answers with the sanitized
JSON error body, whatever the client accepts. Page routes (/, /ui/..., /admin
and unknown URLs) show error.html when the client asks for text/html.
"""

from fastapi import Request
from fastapi.responses import JSONResponse, Response

_API_PATHS = ("/health", "/openapi.json", "/docs", "/redoc")

# Headings and messages shown to people; never derived from exception text.
_PAGE_COPY = {
    401: ("Sign-in required", "Enter the staff username and password to continue."),
    403: (
        "Access denied",
        "Your form may have expired or come from another site. "
        "Go back, reload the page and try again.",
    ),
    404: ("Page not found", "This page doesn't exist or may have moved."),
    405: ("Not allowed", "That action isn't available on this page."),
    413: ("Upload too large", "Photos must be 5 MiB or smaller."),
    415: ("Unsupported file", "Only JPEG and PNG photos are supported."),
    422: ("Invalid request", "Please check the link or form and try again."),
    500: ("Something went wrong", "Please try again shortly."),
    503: ("Temporarily unavailable", "Please try again shortly."),
}


def wants_page(request: Request) -> bool:
    path = request.url.path
    if path == "/reports" or path.startswith(("/reports/", "/static/")):
        return False
    if path in _API_PATHS:
        return False
    return "text/html" in request.headers.get("accept", "")


def json_error(status: int, code: str, message: str, headers=None) -> JSONResponse:
    return JSONResponse(
        status_code=status,
        content={"error": {"code": code, "message": message}},
        headers=headers,
    )


def error_response(
    request: Request,
    status: int,
    code: str,
    message: str,
    *,
    is_admin: bool,
    headers=None,
) -> Response:
    if not wants_page(request):
        return json_error(status, code, message, headers)
    from app.ui_templates import page  # templates load lazily, like the routes

    heading, text = _PAGE_COPY.get(status, ("Request failed", "Please try again."))
    try:
        response = page(
            request,
            "error.html",
            {"heading": heading, "message": text, "is_admin": is_admin},
            status=status,
        )
    except Exception:
        # Never let a template problem hide the real error status.
        return json_error(status, code, message, headers)
    for name, value in (headers or {}).items():
        response.headers[name] = value
    return response
