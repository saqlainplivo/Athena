"""Initial schema

Revision ID: 001_initial
Revises:
Create Date: 2025-01-01 00:00:00.000000
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "pipeline_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), primary_key=True),
        sa.Column("run_id", sa.String(), nullable=False, unique=True),
        sa.Column("status", sa.String(), nullable=False, server_default="PENDING"),
        sa.Column("file_path", sa.String()),
        sa.Column("progress_pct", sa.Integer(), server_default="0"),
        sa.Column("stats", postgresql.JSONB()),
        sa.Column("error", sa.Text()),
        sa.Column("drift_report", postgresql.JSONB()),
        sa.Column("started_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
    )

    op.create_table(
        "tickets",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("external_id", sa.String()),
        sa.Column("requester", sa.String()),
        sa.Column("requester_email", sa.String()),
        sa.Column("requester_domain", sa.String()),
        sa.Column("assignee", sa.String()),
        sa.Column("group_name", sa.String()),
        sa.Column("subject", sa.Text()),
        sa.Column("tags", postgresql.ARRAY(sa.String())),
        sa.Column("status", sa.String()),
        sa.Column("priority", sa.String()),
        sa.Column("product", sa.String()),
        sa.Column("issue_type", sa.String()),
        sa.Column("country", sa.String()),
        sa.Column("shift", sa.String()),
        sa.Column("segment", sa.String()),
        sa.Column("support_tier", sa.String()),
        sa.Column("satisfaction", sa.String()),
        sa.Column("carrier_ticket", sa.Boolean()),
        sa.Column("organization", sa.String()),
        sa.Column("risk_status", sa.String()),
        sa.Column("revenue_tier", sa.String()),
        sa.Column("created_at", sa.DateTime(timezone=True)),
        sa.Column("updated_at", sa.DateTime(timezone=True)),
        sa.Column("solved_at", sa.DateTime(timezone=True)),
        sa.Column("first_reply_minutes", sa.Integer()),
        sa.Column("full_resolution_minutes", sa.Integer()),
        sa.Column("agent_wait_minutes", sa.Integer()),
        sa.Column("requester_wait_minutes", sa.Integer()),
        sa.Column("raw_data", postgresql.JSONB()),
        sa.Column("ingested_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("row_hash", sa.String(), nullable=False),
    )

    op.create_index("idx_tickets_product", "tickets", ["product"])
    op.create_index("idx_tickets_assignee", "tickets", ["assignee"])
    op.create_index("idx_tickets_created_at", "tickets", ["created_at"])
    op.create_index("idx_tickets_issue_type", "tickets", ["issue_type"])
    op.create_index("idx_tickets_shift", "tickets", ["shift"])

    op.create_table(
        "ticket_hashes",
        sa.Column("ticket_id", sa.BigInteger(), sa.ForeignKey("tickets.id"), primary_key=True),
        sa.Column("row_hash", sa.String(), nullable=False),
        sa.Column("embedding_model", sa.String(), nullable=False),
        sa.Column("chunk_count", sa.Integer()),
        sa.Column("indexed_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )


def downgrade() -> None:
    op.drop_table("ticket_hashes")
    op.drop_index("idx_tickets_shift", table_name="tickets")
    op.drop_index("idx_tickets_issue_type", table_name="tickets")
    op.drop_index("idx_tickets_created_at", table_name="tickets")
    op.drop_index("idx_tickets_assignee", table_name="tickets")
    op.drop_index("idx_tickets_product", table_name="tickets")
    op.drop_table("tickets")
    op.drop_table("pipeline_runs")
