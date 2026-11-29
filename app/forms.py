"""Bounded multipart form parsing; request size is limited by middleware."""

from fastapi import HTTPException, Request
from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile

from app import csrf
from app.schemas.reports import ReportCreate
from app.storage.images import ImageError, MAX_PHOTO, normalize_image

FIELDS = ("title", "description", "kind", "category", "location", "event_date")


async def parse_report_form(request: Request, *, browser: bool):
    if (
        not request.headers.get("content-type", "")
        .lower()
        .startswith("multipart/form-data")
    ):
        raise HTTPException(status_code=415, detail="Multipart form required")
    async with request.form(max_files=1, max_fields=8, max_part_size=24576) as form:
        allowed = set(FIELDS) | {"photo"} | ({"csrf_token"} if browser else set())
        if set(form.keys()) - allowed or any(
            len(form.getlist(k)) != 1 for k in form.keys()
        ):
            raise HTTPException(status_code=422, detail="Invalid fields")
        fields = {key: form.get(key, "") for key in FIELDS}
        if any(not isinstance(value, str) for value in fields.values()):
            raise HTTPException(status_code=422, detail="Invalid fields")
        if browser:
            token = form.get("csrf_token", "")
            if not isinstance(token, str):
                raise HTTPException(status_code=403, detail="Invalid token")
            csrf.verify(request, "public", token, request.app.state.origin)
        try:
            payload = ReportCreate.model_validate(fields)
        except ValidationError:
            return None, None, fields, "Check the required fields and date."
        upload = form.get("photo")
        if upload is None or upload == "":
            return payload, None, fields, None
        if not isinstance(upload, UploadFile):
            raise HTTPException(status_code=422, detail="Invalid photo")
        data = await upload.read(MAX_PHOTO + 1)
        if not upload.filename and not data:
            return payload, None, fields, None
        try:
            photo = await run_in_threadpool(
                normalize_image, data, upload.filename or "", upload.content_type or ""
            )
        except ImageError as exc:
            if browser:
                return None, None, fields, str(exc)
            raise HTTPException(
                status_code=exc.status, detail="Invalid photo"
            ) from None
        return payload, photo, fields, None
