"""Create report metadata.

Revision ID: 20261129_01
Revises: none
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "20261129_01"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "reports",
        sa.Column(
            "id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False
        ),
        sa.Column("title", sa.String(120), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("kind", sa.String(5), nullable=False),
        sa.Column("category", sa.String(80), nullable=False),
        sa.Column("location", sa.String(160), nullable=False),
        sa.Column("event_date", sa.Date(), nullable=False),
        sa.Column(
            "status", sa.String(8), nullable=False, server_default=sa.text("'open'")
        ),
        sa.Column("photo_key", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint("title ~ '[^[:space:]]'", name="ck_reports_title_nonblank"),
        sa.CheckConstraint(
            "description ~ '[^[:space:]]' AND char_length(description) <= 5000",
            name="ck_reports_description",
        ),
        sa.CheckConstraint(
            "category ~ '[^[:space:]]'", name="ck_reports_category_nonblank"
        ),
        sa.CheckConstraint(
            "location ~ '[^[:space:]]'", name="ck_reports_location_nonblank"
        ),
        sa.CheckConstraint("kind IN ('lost', 'found')", name="ck_reports_kind"),
        sa.CheckConstraint("status IN ('open', 'resolved')", name="ck_reports_status"),
        sa.CheckConstraint(
            "photo_key IS NULL OR (photo_key ~ '[^[:space:]]' AND photo_key !~* '^[[:space:]]*https?://')",
            name="ck_reports_photo_key",
        ),
        sa.UniqueConstraint("photo_key", name="uq_reports_photo_key"),
    )
    op.create_index("ix_reports_filters", "reports", ["kind", "category", "status"])
    op.create_index("ix_reports_created_id", "reports", ["created_at", "id"])


def downgrade():
    op.drop_index("ix_reports_created_id", table_name="reports")
    op.drop_index("ix_reports_filters", table_name="reports")
    op.drop_table("reports")
