"""ai usage per day (Phase 11): aggregate token counts for limits and cost

Revision ID: 3c6e1f0a9d42
Revises: b81b70abfc50
Create Date: 2026-11-14 22:58:13.591447
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "3c6e1f0a9d42"
down_revision: str | Sequence[str] | None = "b81b70abfc50"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "ai_usage_daily",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column("task", sa.String(length=60), nullable=False),
        sa.Column("provider", sa.String(length=40), nullable=False),
        sa.Column("model", sa.String(length=200), nullable=False),
        sa.Column("requests", sa.Integer(), server_default="0", nullable=False),
        sa.Column("failures", sa.Integer(), server_default="0", nullable=False),
        sa.Column("input_tokens", sa.BigInteger(), server_default="0", nullable=False),
        sa.Column("output_tokens", sa.BigInteger(), server_default="0", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "requests >= 0 AND failures >= 0 AND failures <= requests AND input_tokens >= 0 AND output_tokens >= 0",
            name=op.f("ck_ai_usage_daily_non_negative"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_ai_usage_daily")),
        sa.UniqueConstraint("day", "task", "provider", "model", name=op.f("uq_ai_usage_daily_day_task_provider_model")),
    )
    op.create_index(op.f("ix_ai_usage_daily_day"), "ai_usage_daily", ["day"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_ai_usage_daily_day"), table_name="ai_usage_daily")
    op.drop_table("ai_usage_daily")
