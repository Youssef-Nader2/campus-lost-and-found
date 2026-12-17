from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Request, Response, status
from fastapi.responses import RedirectResponse
from starlette.concurrency import run_in_threadpool

from app import csrf
from app.constants import MAX_OFFSET, photo_media_type
from app.database import transaction
from app.forms import parse_report_form
from app.repositories import reports
from app.schemas.reports import (
    Kind,
    ReportCreate,
    ReportPageResponse,
    ReportResponse,
    Status,
)
from app.services.report_creation import create, report_response
from app.storage.local import StorageError

router = APIRouter()
metadata_router = APIRouter()


@metadata_router.get("/reports", response_model=ReportPageResponse)
def list_route(
    request: Request,
    q: Annotated[str | None, Query(min_length=1, max_length=200)] = None,
    kind: Kind | None = None,
    category: Annotated[str | None, Query(min_length=1, max_length=80)] = None,
    status: Status | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0, le=MAX_OFFSET)] = 0,
):
    if (q is not None and (not q.strip() or "\x00" in q)) or (
        category is not None and (not category.strip() or "\x00" in category)
    ):
        raise HTTPException(status_code=422, detail="Invalid request")
    with transaction(request.app.state.session_factory) as session:
        page = reports.list_reports(
            session,
            kind=kind,
            category=category,
            status=status,
            keyword=q,
            limit=limit,
            offset=offset,
            owner=getattr(request.state, "report_owner", None),
        )
    # Build photo URLs only after the pooled connection is released.
    storage = request.app.state.storage
    items = [report_response(item, storage) for item in page.items]
    return ReportPageResponse(items=items, total=page.total, limit=limit, offset=offset)


@metadata_router.get("/reports/{report_id}", response_model=ReportResponse)
def detail_route(report_id: UUID, request: Request):
    with transaction(request.app.state.session_factory) as session:
        report = reports.get_report(
            session, report_id, owner=getattr(request.state, "report_owner", None)
        )
    if report is None:
        raise HTTPException(status_code=404, detail="Report not found")
    return report_response(report, request.app.state.storage)


@router.get("/reports/{report_id}/photo")
def photo_route(report_id: UUID, request: Request):
    with transaction(request.app.state.session_factory) as session:
        report = reports.get_report(session, report_id)
        key = report.photo_key if report else None
    if not key:
        raise HTTPException(status_code=404, detail="Photo not found")
    storage = request.app.state.storage
    try:
        url = storage.direct_url(key)
    except StorageError:
        raise HTTPException(status_code=404, detail="Photo not found") from None
    if url:
        # S3 mode: the browser fetches the private object with a short-lived URL.
        return RedirectResponse(
            url, status_code=307, headers={"Cache-Control": "no-store"}
        )
    try:
        data = storage.read(key)
    except StorageError:
        raise HTTPException(status_code=404, detail="Photo not found") from None
    if not data:
        raise HTTPException(status_code=404, detail="Photo not found")
    media_type = photo_media_type(data)
    if media_type is None:
        raise HTTPException(status_code=404, detail="Photo not found")
    return Response(
        content=data,
        media_type=media_type,
        headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "no-store"},
    )


@metadata_router.post(
    "/reports", response_model=ReportResponse, status_code=status.HTTP_201_CREATED
)
def create_route(payload: ReportCreate, request: Request, response: Response):
    result = create(
        request.app.state.session_factory,
        request.app.state.storage,
        payload,
        None,
        owner=getattr(request.state, "report_owner", None),
    )
    response.headers["Location"] = f"/reports/{result.id}"
    return result


router.include_router(metadata_router)


@router.post(
    "/reports/with-photo",
    response_model=ReportResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_multipart(request: Request, response: Response):
    if request.headers.get("origin") is not None:
        csrf.check_host(request, request.app.state.origin)
        if request.headers["origin"] != request.app.state.origin:
            raise HTTPException(status_code=403, detail="Invalid origin")
    payload, photo, _, failure = await parse_report_form(request, browser=False)
    if failure or payload is None:
        raise HTTPException(status_code=422, detail="Invalid request")
    result = await run_in_threadpool(
        create,
        request.app.state.session_factory,
        request.app.state.storage,
        payload,
        photo,
    )
    response.headers["Location"] = f"/reports/{result.id}"
    return result
