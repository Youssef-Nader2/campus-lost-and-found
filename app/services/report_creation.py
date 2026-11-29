"""Report/file coordination; storage and PostgreSQL do not share a transaction."""

import logging

from app.database import transaction
from app.repositories import reports
from app.schemas.reports import ReportCreate, ReportResponse
from app.storage.local import PhotoStorage, StorageError

logger = logging.getLogger("campus.storage")


def report_response(report, storage: PhotoStorage) -> ReportResponse:
    result = ReportResponse.model_validate(report)
    if report.photo_key and storage.exists(report.photo_key):
        result = result.model_copy(update={"photo_url": f"/reports/{report.id}/photo"})
    return result


def _cleanup(storage: PhotoStorage, key: str) -> None:
    try:
        storage.delete(key)
    except Exception:
        # Avoid logging keys or file paths. Inventory reconciliation is required.
        logger.error(
            "Photo cleanup failed; reconcile local storage inventory for orphans"
        )


def create(
    factory, storage: PhotoStorage, payload: ReportCreate, photo: bytes | None
) -> ReportResponse:
    if photo is None:
        with transaction(factory) as session:
            report = reports.create_report(
                session, **payload.model_dump(), photo_key=None
            )
            result = report_response(report, storage)
        return result

    key = storage.put(photo)
    try:
        if not storage.exists(key):
            raise StorageError("Stored photo could not be verified")
    except BaseException:
        _cleanup(storage, key)
        raise
    try:
        session = factory()
    except BaseException:
        _cleanup(storage, key)
        raise
    with session:
        try:
            report = reports.create_report(
                session, **payload.model_dump(), photo_key=key
            )
            result = report_response(report, storage)
            report_id = report.id
        except BaseException:
            try:
                session.rollback()
            except Exception:
                logger.error("Rollback after failed insert failed")
            _cleanup(storage, key)
            raise
        try:
            session.commit()
        except BaseException:
            # Commit may have reached the DB even when the client saw an error.
            try:
                session.rollback()
            except Exception:
                logger.error("Rollback after uncertain commit failed")
            try:
                with transaction(factory) as check:
                    row = reports.get_report(check, report_id)
                    found = row is not None and row.photo_key == key
                logger.error(
                    "Photo commit outcome uncertain; database readback present=%s; reconcile storage inventory",
                    found,
                )
            except Exception:
                logger.error(
                    "Photo commit outcome uncertain; readback unavailable; reconcile storage inventory"
                )
            # Even an absent row can be transient; retain the object for reconciliation.
            raise
    return result
