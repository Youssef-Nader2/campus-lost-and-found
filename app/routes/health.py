from fastapi import APIRouter, Request
from sqlalchemy import text

from app.database import transaction

router = APIRouter()


@router.get("/health")
def health(request: Request):
    with transaction(request.app.state.session_factory) as session:
        session.execute(text("SELECT 1"))
    return {"status": "ready"}
