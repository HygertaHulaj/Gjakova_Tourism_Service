"""staff sessions and password state (Phase 4): server-side sessions, forced password change

Revision ID: fdcf3f8fcfa4
Revises: deec839fd022
Create Date: 2026-11-14 17:15:47.970844
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "fdcf3f8fcfa4"
down_revision: str | Sequence[str] | None = "deec839fd022"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "staff_sessions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("csrf_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("user_agent", sa.String(length=200), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("char_length(csrf_hash) = 64", name=op.f("ck_staff_sessions_csrf_hash_sha256")),
        sa.CheckConstraint("char_length(token_hash) = 64", name=op.f("ck_staff_sessions_token_hash_sha256")),
        sa.CheckConstraint("expires_at > created_at", name=op.f("ck_staff_sessions_expires_after_created")),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_staff_sessions_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_staff_sessions")),
        sa.UniqueConstraint("token_hash", name=op.f("uq_staff_sessions_token_hash")),
    )
    op.create_index(
        "ix_staff_sessions_user_active",
        "staff_sessions",
        ["user_id"],
        unique=False,
        postgresql_where=sa.text("revoked_at IS NULL"),
    )
    op.add_column("users", sa.Column("must_change_password", sa.Boolean(), server_default="true", nullable=False))
    op.add_column("users", sa.Column("password_changed_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("users", "password_changed_at")
    op.drop_column("users", "must_change_password")
    op.drop_index(
        "ix_staff_sessions_user_active", table_name="staff_sessions", postgresql_where=sa.text("revoked_at IS NULL")
    )
    op.drop_table("staff_sessions")
