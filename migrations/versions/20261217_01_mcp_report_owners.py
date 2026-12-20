"""Add ownership for the optional local MCP report API."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "20261217_01"
down_revision = "20261129_01"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "mcp_report_owners",
        sa.Column(
            "report_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("reports.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("owner", sa.String(64), nullable=False),
    )
    op.create_index("ix_mcp_report_owners_owner", "mcp_report_owners", ["owner"])


def downgrade():
    op.drop_table("mcp_report_owners")
