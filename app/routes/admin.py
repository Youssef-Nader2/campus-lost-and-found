from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request

from app.database import transaction
from app.repositories import reports
from app.schemas.reports import ReportResponse, StatusUpdate
from app.security import require_admin

router = APIRouter(dependencies=[Depends(require_admin)])


@router.patch("/reports/{report_id}/status", response_model=ReportResponse)
def status_route(report_id: UUID, payload: StatusUpdate, request: Request):
    if request.headers.get("origin") is not None:
        raise HTTPException(
            status_code=403, detail="Browser requests are not supported"
        )
    with transaction(request.app.state.session_factory) as session:
        report = reports.update_status(session, report_id, payload.status)
        if report is None:
            raise HTTPException(status_code=404, detail="Report not found")
        result = ReportResponse.model_validate(report)
    return result
