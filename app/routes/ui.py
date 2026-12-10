from uuid import UUID

from fastapi import APIRouter, HTTPException, Request
from pydantic import ValidationError
from fastapi.responses import RedirectResponse
from sqlalchemy.exc import SQLAlchemyError
from starlette.concurrency import run_in_threadpool

from app.database import transaction
from app.constants import MAX_OFFSET
from app.failures import log_failure
from app.forms import parse_report_form
from app.repositories import reports
from app.schemas.reports import (
    EARLIEST_EVENT_DATE,
    KINDS,
    ReportCreate,
    STATUSES,
    latest_event_date,
)
from app.services.report_creation import create, report_response
from app.ui_templates import page, pagination_url
from app.storage.local import StorageError

router = APIRouter()
PAGE_SIZE = 12


# Messages shown next to the field that failed; never derived from input.
FIELD_MESSAGES = {
    "kind": "Choose whether you lost or found the item.",
    "title": "Give the item a short title, up to 120 characters.",
    "description": "Describe the item, up to 5,000 characters.",
    "category": "Add a category, for example Keys or Bags.",
    "location": "Say where it was lost or found.",
    "event_date": "Choose a date between 1 January 2020 and tomorrow.",
}


def _field_errors(values: dict, failure: str | None) -> dict[str, str]:
    """Which fields to mark, and why. A failure with valid fields is the photo."""
    try:
        ReportCreate.model_validate(values)
    except ValidationError as exc:
        fields = {str(e["loc"][0]) for e in exc.errors() if e.get("loc")}
        return {f: FIELD_MESSAGES[f] for f in FIELD_MESSAGES if f in fields}
    return {"photo": failure} if failure else {}


def _form(
    request: Request,
    values: dict,
    error: str | None = None,
    *,
    status=200,
    suggestions=(),
    field_errors=None,
):
    return page(
        request,
        "form.html",
        {
            "values": values,
            "error": error,
            "field_errors": field_errors or {},
            "date_min": EARLIEST_EVENT_DATE.isoformat(),
            "date_max": latest_event_date().isoformat(),
            "suggestions": suggestions,
        },
        status=status,
        csrf_scope="public",
    )


def _filters(request: Request):
    q = request.query_params.get("q", "").strip()
    category = request.query_params.get("category", "").strip()
    kind = request.query_params.get("kind", "").strip()
    status = request.query_params.get("status", "").strip()
    try:
        offset = int(request.query_params.get("offset", "0"))
    except ValueError:
        raise HTTPException(status_code=422, detail="Invalid filter") from None
    if (
        len(q) > 200
        or len(category) > 80
        or "\x00" in q + category
        or (kind and kind not in KINDS)
        or (status and status not in STATUSES)
        or not 0 <= offset <= MAX_OFFSET
    ):
        raise HTTPException(status_code=422, detail="Invalid filter")
    return {
        "q": q,
        "category": category,
        "kind": kind,
        "status": status,
        "offset": offset,
    }


@router.get("/", include_in_schema=False)
def home(request: Request):
    filters = _filters(request)
    try:
        with transaction(request.app.state.session_factory) as session:
            found = reports.list_reports(
                session,
                keyword=filters["q"] or None,
                category=filters["category"] or None,
                kind=filters["kind"] or None,
                status=filters["status"] or None,
                limit=PAGE_SIZE,
                offset=filters["offset"],
            )
            suggestions = reports.category_suggestions(session)
    except SQLAlchemyError as exc:
        log_failure(request, exc)
        return page(
            request,
            "error.html",
            {
                "heading": "Reports are temporarily unavailable",
                "message": "Please try again shortly.",
            },
            status=503,
        )
    # Build photo URLs only after the pooled connection is released.
    items = [report_response(item, request.app.state.storage) for item in found.items]
    total = found.total
    params = {k: v for k, v in filters.items() if k != "offset"}
    previous = (
        pagination_url("/", params, max(0, filters["offset"] - PAGE_SIZE))
        if filters["offset"]
        else None
    )
    following = (
        pagination_url("/", params, filters["offset"] + PAGE_SIZE)
        if filters["offset"] + PAGE_SIZE < total
        else None
    )
    return page(
        request,
        "home.html",
        {
            "items": items,
            "total": total,
            "filters": filters,
            "chips": _filter_chips(params),
            "suggestions": suggestions,
            "previous": previous,
            "following": following,
        },
    )


FILTER_LABELS = {
    "kind": {"lost": "Lost", "found": "Found"},
    "status": {"open": "Open", "resolved": "Returned"},
}


def _filter_chips(params: dict) -> list[dict]:
    """Each active filter with a link that removes just that filter."""
    chips = []
    for key, value in params.items():
        if not value:
            continue
        label = FILTER_LABELS.get(key, {}).get(value, value)
        if key == "q":
            label = f"\u201c{value}\u201d"
        rest = {k: v for k, v in params.items() if k != key}
        chips.append({"label": label, "url": pagination_url("/", rest, 0)})
    return chips


@router.get("/ui/new", include_in_schema=False)
def new_report(request: Request):
    kind = request.query_params.get("kind", "lost")
    return _form(
        request,
        {"kind": kind if kind in KINDS else "lost"},
        suggestions=_category_suggestions(request),
    )


def _category_suggestions(request: Request) -> list[str]:
    # Suggestions are a convenience: without the database the form still works.
    try:
        with transaction(request.app.state.session_factory) as session:
            return reports.category_suggestions(session)
    except SQLAlchemyError as exc:
        log_failure(request, exc)
        return []


@router.post("/ui/reports", include_in_schema=False)
async def submit_report(request: Request):
    payload, photo, values, failure = await parse_report_form(request, browser=True)
    if failure or payload is None:
        return _form(
            request,
            values,
            failure or "Check the form and try again.",
            status=422,
            field_errors=_field_errors(values, failure),
        )
    try:
        report = await run_in_threadpool(
            create,
            request.app.state.session_factory,
            request.app.state.storage,
            payload,
            photo,
        )
    except (SQLAlchemyError, StorageError) as exc:
        log_failure(request, exc)
        return _form(
            request,
            values,
            "Reports are temporarily unavailable. Try again.",
            status=503,
        )
    return RedirectResponse(f"/ui/reports/{report.id}", status_code=303)


@router.get("/ui/reports/{report_id}", include_in_schema=False)
def detail(request: Request, report_id: UUID):
    try:
        with transaction(request.app.state.session_factory) as session:
            report = reports.get_report(session, report_id)
    except SQLAlchemyError as exc:
        log_failure(request, exc)
        return page(
            request,
            "error.html",
            {
                "heading": "Report temporarily unavailable",
                "message": "Please try again shortly.",
            },
            status=503,
        )
    item = report_response(report, request.app.state.storage) if report else None
    if item is None:
        return page(
            request,
            "error.html",
            {
                "heading": "Report not found",
                "message": "This report may no longer be available.",
            },
            status=404,
        )
    return page(request, "detail.html", {"item": item})
