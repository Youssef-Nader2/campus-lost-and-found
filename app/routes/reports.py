from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Request, Response, status

from app.database import transaction
from app.repositories import reports
from app.schemas.reports import (
    Kind,
    ReportCreate,
    ReportPageResponse,
    ReportResponse,
    Status,
)

router = APIRouter()


@router.get("/reports", response_model=ReportPageResponse)
def list_route(
    request: Request,
    q: Annotated[str | None, Query(min_length=1, max_length=200)] = None,
    kind: Kind | None = None,
    category: Annotated[str | None, Query(min_length=1, max_length=80)] = None,
    status: Status | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0, le=9223372036854775807)] = 0,
):
    # Reject blank strings before acquiring a database session.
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
        )
        items = [ReportResponse.model_validate(item) for item in page.items]
        result = ReportPageResponse(
            items=items, total=page.total, limit=limit, offset=offset
        )
    return result


@router.get("/reports/{report_id}", response_model=ReportResponse)
def detail_route(report_id: UUID, request: Request):
    with transaction(request.app.state.session_factory) as session:
        report = reports.get_report(session, report_id)
        if report is None:
            raise HTTPException(status_code=404, detail="Report not found")
        result = ReportResponse.model_validate(report)
    return result


@router.post(
    "/reports", response_model=ReportResponse, status_code=status.HTTP_201_CREATED
)
def create_route(payload: ReportCreate, request: Request, response: Response):
    with transaction(request.app.state.session_factory) as session:
        report = reports.create_report(session, **payload.model_dump(), photo_key=None)
        result = ReportResponse.model_validate(report)
    response.headers["Location"] = f"/reports/{result.id}"
    return result
