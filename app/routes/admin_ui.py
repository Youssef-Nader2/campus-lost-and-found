from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.exc import SQLAlchemyError
from starlette.concurrency import run_in_threadpool

from app import csrf
from app.database import transaction
from app.constants import MAX_OFFSET
from app.schemas.reports import STATUSES
from app.failures import log_failure
from app.repositories import reports
from app.security import require_admin
from app.ui_templates import page, pagination_url

router = APIRouter(dependencies=[Depends(require_admin)])


@router.get("/admin", include_in_schema=False)
def admin_home(request: Request):
    csrf.check_host(request, request.app.state.origin)
    try:
        offset = int(request.query_params.get("offset", "0"))
        if not 0 <= offset <= MAX_OFFSET:
            raise ValueError
    except ValueError:
        raise HTTPException(status_code=422, detail="Invalid offset") from None
    try:
        with transaction(request.app.state.session_factory) as session:
            result = reports.list_reports(session, limit=25, offset=offset)
            items = result.items
            total = result.total
    except SQLAlchemyError as exc:
        log_failure(request, exc)
        return page(
            request,
            "error.html",
            {
                "heading": "Reports are temporarily unavailable",
                "message": "Please try again shortly.",
                "is_admin": True,
            },
            status=503,
        )
    return page(
        request,
        "admin.html",
        {
            "items": items,
            "is_admin": True,
            "previous": pagination_url("/admin", {}, max(0, offset - 25))
            if offset
            else None,
            "following": pagination_url("/admin", {}, offset + 25)
            if offset + 25 < total
            else None,
        },
        csrf_scope="admin",
    )


def _update(factory, report_id: UUID, status: str):
    with transaction(factory) as session:
        result = reports.update_status(session, report_id, status)
        return result is not None


@router.post("/admin/reports/{report_id}/status", include_in_schema=False)
async def update_form(request: Request, report_id: UUID):
    async with request.form(max_fields=2, max_files=0, max_part_size=1024) as form:
        if set(form.keys()) != {"csrf_token", "status"} or any(
            len(form.getlist(k)) != 1 for k in form
        ):
            raise HTTPException(status_code=403, detail="Invalid form")
        token = form.get("csrf_token")
        status = form.get("status")
        if not isinstance(token, str) or not isinstance(status, str):
            raise HTTPException(status_code=403, detail="Invalid form")
        csrf.verify(request, "admin", token, request.app.state.origin)
        if status not in STATUSES:
            raise HTTPException(status_code=422, detail="Invalid status")
    try:
        found = await run_in_threadpool(
            _update, request.app.state.session_factory, report_id, status
        )
    except SQLAlchemyError as exc:
        log_failure(request, exc)
        return page(
            request,
            "error.html",
            {
                "heading": "Update temporarily unavailable",
                "message": "Please try again shortly.",
                "is_admin": True,
            },
            status=503,
        )
    if not found:
        return page(
            request,
            "error.html",
            {
                "heading": "Report not found",
                "message": "This report may no longer be available.",
                "is_admin": True,
            },
            status=404,
        )
    return RedirectResponse("/admin", status_code=303)
