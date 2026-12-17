"""Small report repository. Transaction ownership stays with the caller."""

from dataclasses import dataclass
from datetime import date, datetime
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models import Report
from app.models.report import mcp_report_owners
from app.schemas.reports import KINDS, STATUSES


def _text(value: str, name: str, maximum: int) -> str:
    if not isinstance(value, str) or not 1 <= len(value.strip()) <= maximum:
        raise ValueError(
            f"{name} must be a nonblank string of at most {maximum} characters"
        )
    return value.strip()


def _choice(value: str, choices: frozenset[str], name: str) -> str:
    if not isinstance(value, str) or value not in choices:
        raise ValueError(f"invalid {name}")
    return value


@dataclass(frozen=True)
class ReportPage:
    items: list[Report]
    total: int


def create_report(
    session: Session,
    *,
    title: str,
    description: str,
    kind: str,
    category: str,
    location: str,
    event_date: date,
    photo_key: str | None = None,
) -> Report:
    if not isinstance(event_date, date) or isinstance(event_date, datetime):
        raise ValueError("event_date must be a date")
    if photo_key is not None:
        photo_key = _text(photo_key, "photo_key", 1024)
        if photo_key.lower().startswith(("http://", "https://")):
            raise ValueError("photo_key must be an object key, not a URL")
    report = Report(
        title=_text(title, "title", 120),
        description=_text(description, "description", 5000),
        kind=_choice(kind, KINDS, "kind"),
        category=_text(category, "category", 80),
        location=_text(location, "location", 160),
        event_date=event_date,
        photo_key=photo_key,
    )
    session.add(report)
    session.flush()
    return report


def get_report(
    session: Session, report_id: UUID, *, owner: str | None = None
) -> Report | None:
    if owner is None:
        return session.get(Report, report_id)
    return session.scalar(
        select(Report).where(Report.id == report_id, _owned_by(owner))
    )


def _owned_by(owner: str):
    return (
        select(mcp_report_owners.c.report_id)
        .where(
            mcp_report_owners.c.report_id == Report.id,
            mcp_report_owners.c.owner == owner,
        )
        .exists()
    )


def list_reports(
    session: Session,
    *,
    kind: str | None = None,
    category: str | None = None,
    status: str | None = None,
    keyword: str | None = None,
    limit: int = 50,
    offset: int = 0,
    owner: str | None = None,
) -> ReportPage:
    if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 100:
        raise ValueError("limit must be between 1 and 100")
    if not isinstance(offset, int) or isinstance(offset, bool) or offset < 0:
        raise ValueError("offset must be nonnegative")
    filters = []
    if owner is not None:
        filters.append(_owned_by(owner))
    if kind is not None:
        filters.append(Report.kind == _choice(kind, KINDS, "kind"))
    if status is not None:
        filters.append(Report.status == _choice(status, STATUSES, "status"))
    if category is not None:
        # Free-text categories: "Keys", "keys" and " KEYS " are the same filter.
        # Both sides are lowered by PostgreSQL so case rules cannot disagree.
        wanted = _text(category, "category", 80)
        filters.append(func.lower(Report.category) == func.lower(wanted))
    if keyword is not None:
        keyword = _text(keyword, "keyword", 200)
        filters.append(
            or_(
                Report.title.icontains(keyword, autoescape=True),
                Report.description.icontains(keyword, autoescape=True),
            )
        )
    total = session.scalar(select(func.count()).select_from(Report).where(*filters))
    stmt = (
        select(Report)
        .where(*filters)
        .order_by(Report.created_at.desc(), Report.id.desc())
        .limit(limit)
        .offset(offset)
    )
    return ReportPage(list(session.scalars(stmt)), total or 0)


def category_suggestions(session: Session, limit: int = 20) -> list[str]:
    """Existing categories, spellings merged ignoring case, most used first.

    Each entry is its group's most common spelling, so suggestions steer people
    toward the spelling most reports already use.
    """
    group = func.lower(Report.category)
    stmt = (
        select(func.mode().within_group(Report.category))
        .group_by(group)
        .order_by(func.count().desc(), group)
        .limit(limit)
    )
    return list(session.scalars(stmt))


def update_status(session: Session, report_id: UUID, status: str) -> Report | None:
    _choice(status, STATUSES, "status")
    report = get_report(session, report_id)
    if report is not None:
        report.status = status
        session.flush()
    return report
