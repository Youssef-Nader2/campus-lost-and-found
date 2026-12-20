"""Report/file coordination; storage and PostgreSQL do not share a transaction."""

import logging

from app.database import transaction
from app.models.report import mcp_report_owners
from app.repositories import reports
from app.schemas.reports import ReportCreate, ReportResponse
from app.storage.local import PhotoStorage, StorageError, is_object_key

logger = logging.getLogger("campus.storage")


def report_response(report, storage: PhotoStorage) -> ReportResponse:
    """Build the public view of a report. Performs no photo download.

    Call it after the database session is closed: S3 signing may refresh
    credentials over the network.
    """
    result = ReportResponse.model_validate(report)
    if not is_object_key(report.photo_key):
        return result
    try:
        url = storage.direct_url(report.photo_key) or f"/reports/{report.id}/photo"
    except StorageError:
        return result
    return result.model_copy(update={"photo_url": url})


def _cleanup(storage: PhotoStorage, key: str) -> None:
    try:
        storage.delete(key)
    except Exception:
        # Avoid logging keys or file paths. Inventory reconciliation is required.
        logger.error(
            "Photo cleanup failed; reconcile local storage inventory for orphans"
        )


def create(
    factory,
    storage: PhotoStorage,
    payload: ReportCreate,
    photo: bytes | None,
    *,
    owner: str | None = None,
) -> ReportResponse:
    if owner is not None and photo is not None:
        raise ValueError("Private reports support metadata only")
    if photo is None:
        with transaction(factory) as session:
            report = reports.create_report(
                session, **payload.model_dump(), photo_key=None
            )
            if owner is not None:
                session.execute(
                    mcp_report_owners.insert().values(report_id=report.id, owner=owner)
                )
        return report_response(report, storage)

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
    return report_response(report, storage)
