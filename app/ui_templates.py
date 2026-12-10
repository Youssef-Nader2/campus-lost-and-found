import hashlib
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlencode

from fastapi import Request
from fastapi.responses import Response
from fastapi.templating import Jinja2Templates

from app import csrf

STATIC_DIR = Path(__file__).parent / "static"
templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))


@lru_cache(maxsize=None)
def static_url(name: str) -> str:
    """URL of a static file with a content version.

    Browsers cache /static files heuristically. Without a version that changes
    with the content, a deploy would pair new HTML with yesterday's CSS/JS.
    Computed once per process; a deploy restarts the process.
    """
    digest = hashlib.sha256((STATIC_DIR / name).read_bytes()).hexdigest()[:10]
    return f"/static/{name}?v={digest}"


templates.env.globals["static_url"] = static_url


def page(
    request: Request,
    name: str,
    context: dict,
    *,
    status: int = 200,
    csrf_scope: str | None = None,
):
    context = {"request": request, **context}
    cookie = Response()
    if csrf_scope:
        context["csrf_token"] = csrf.issue(
            request, cookie, csrf_scope, request.app.state.origin
        )
    result = templates.TemplateResponse(
        request=request, name=name, context=context, status_code=status
    )
    if csrf_scope:
        result.headers.append("set-cookie", cookie.headers["set-cookie"])
        result.headers["Cache-Control"] = "no-store"
    return result


def pagination_url(path: str, params: dict, offset: int) -> str:
    clean = {k: v for k, v in params.items() if v not in (None, "")}
    clean["offset"] = offset
    return path + "?" + urlencode(clean)
