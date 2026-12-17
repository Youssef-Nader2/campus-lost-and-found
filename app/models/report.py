"""Report metadata; photos remain in object storage."""

import uuid
from datetime import date, datetime

from sqlalchemy import (
    CheckConstraint,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Index,
    String,
    Table,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Report(Base):
    __tablename__ = "reports"
    __table_args__ = (
        CheckConstraint("title ~ '[^[:space:]]'", name="ck_reports_title_nonblank"),
        CheckConstraint(
            "description ~ '[^[:space:]]' AND char_length(description) <= 5000",
            name="ck_reports_description",
        ),
        CheckConstraint(
            "category ~ '[^[:space:]]'", name="ck_reports_category_nonblank"
        ),
        CheckConstraint(
            "location ~ '[^[:space:]]'", name="ck_reports_location_nonblank"
        ),
        CheckConstraint("kind IN ('lost', 'found')", name="ck_reports_kind"),
        CheckConstraint("status IN ('open', 'resolved')", name="ck_reports_status"),
        CheckConstraint(
            "photo_key IS NULL OR (photo_key ~ '[^[:space:]]' AND photo_key !~* '^[[:space:]]*https?://')",
            name="ck_reports_photo_key",
        ),
        UniqueConstraint("photo_key", name="uq_reports_photo_key"),
        Index("ix_reports_filters", "kind", "category", "status"),
        Index("ix_reports_created_id", "created_at", "id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    kind: Mapped[str] = mapped_column(String(5), nullable=False)
    category: Mapped[str] = mapped_column(String(80), nullable=False)
    location: Mapped[str] = mapped_column(String(160), nullable=False)
    event_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(
        String(8), nullable=False, server_default=text("'open'")
    )
    photo_key: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


mcp_report_owners = Table(
    "mcp_report_owners",
    Base.metadata,
    Column(
        "report_id",
        UUID(as_uuid=True),
        ForeignKey("reports.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column("owner", String(64), nullable=False, index=True),
)
