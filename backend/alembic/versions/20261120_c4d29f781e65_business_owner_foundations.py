"""business owner foundations

Revision ID: c4d29f781e65
Revises: 5a8d2c7e4b19
Create Date: 2026-11-20 10:36:03.707698
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c4d29f781e65"
down_revision: str | Sequence[str] | None = "5a8d2c7e4b19"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("users", sa.Column("account_kind", sa.String(length=10), server_default="staff", nullable=False))
    op.add_column("users", sa.Column("email_verified_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("users", sa.Column("phone", sa.String(length=40), nullable=True))
    op.create_unique_constraint(op.f("uq_users_id_account_kind"), "users", ["id", "account_kind"])
    op.create_check_constraint(op.f("ck_users_account_kind"), "users", "account_kind IN ('staff', 'owner')")
    op.execute("""
        CREATE FUNCTION reject_account_kind_change() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF NEW.account_kind IS DISTINCT FROM OLD.account_kind THEN
                RAISE EXCEPTION 'Account kind cannot be changed' USING ERRCODE = '23514';
            END IF;
            RETURN NEW;
        END;
        $$
    """)
    op.execute("""
        CREATE TRIGGER users_account_kind_immutable
        BEFORE UPDATE OF account_kind ON users
        FOR EACH ROW EXECUTE FUNCTION reject_account_kind_change()
    """)
    op.create_table(
        "business_review_conflicts",
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("staff_id", sa.Uuid(), nullable=False),
        sa.Column("owner_kind", sa.String(length=10), server_default="owner", nullable=False),
        sa.Column("staff_kind", sa.String(length=10), server_default="staff", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("owner_kind = 'owner'", name=op.f("ck_business_review_conflicts_owner_only")),
        sa.CheckConstraint("staff_kind = 'staff'", name=op.f("ck_business_review_conflicts_staff_only")),
        sa.ForeignKeyConstraint(
            ["owner_id", "owner_kind"],
            ["users.id", "users.account_kind"],
            name=op.f("fk_business_review_conflicts_owner_id_users"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["staff_id", "staff_kind"],
            ["users.id", "users.account_kind"],
            name=op.f("fk_business_review_conflicts_staff_id_users"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("owner_id", "staff_id", name=op.f("pk_business_review_conflicts")),
    )
    op.create_index(
        op.f("ix_business_review_conflicts_staff_id"), "business_review_conflicts", ["staff_id"], unique=False
    )
    op.create_table(
        "owner_account_tokens",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("account_kind", sa.String(length=10), server_default="owner", nullable=False),
        sa.Column("purpose", sa.String(length=20), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("account_kind = 'owner'", name=op.f("ck_owner_account_tokens_owner_only")),
        sa.CheckConstraint(
            "purpose IN ('verify_email', 'reset_password')", name=op.f("ck_owner_account_tokens_purpose")
        ),
        sa.CheckConstraint("char_length(token_hash) = 64", name=op.f("ck_owner_account_tokens_token_hash_sha256")),
        sa.CheckConstraint("expires_at > created_at", name=op.f("ck_owner_account_tokens_expires_after_created")),
        sa.ForeignKeyConstraint(
            ["user_id", "account_kind"],
            ["users.id", "users.account_kind"],
            name=op.f("fk_owner_account_tokens_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_owner_account_tokens")),
        sa.UniqueConstraint("token_hash", name=op.f("uq_owner_account_tokens_token_hash")),
    )
    op.create_index(op.f("ix_owner_account_tokens_user_id"), "owner_account_tokens", ["user_id"], unique=False)
    op.create_index(
        "uq_owner_account_tokens_unconsumed",
        "owner_account_tokens",
        ["user_id", "purpose"],
        unique=True,
        postgresql_where=sa.text("consumed_at IS NULL"),
    )
    op.create_table(
        "owner_sessions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("account_kind", sa.String(length=10), server_default="owner", nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("csrf_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("account_kind = 'owner'", name=op.f("ck_owner_sessions_owner_only")),
        sa.CheckConstraint("char_length(csrf_hash) = 64", name=op.f("ck_owner_sessions_csrf_hash_sha256")),
        sa.CheckConstraint("char_length(token_hash) = 64", name=op.f("ck_owner_sessions_token_hash_sha256")),
        sa.CheckConstraint("expires_at > created_at", name=op.f("ck_owner_sessions_expires_after_created")),
        sa.ForeignKeyConstraint(
            ["user_id", "account_kind"],
            ["users.id", "users.account_kind"],
            name=op.f("fk_owner_sessions_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_owner_sessions")),
        sa.UniqueConstraint("token_hash", name=op.f("uq_owner_sessions_token_hash")),
    )
    op.create_index(
        "ix_owner_sessions_user_active",
        "owner_sessions",
        ["user_id"],
        unique=False,
        postgresql_where=sa.text("revoked_at IS NULL"),
    )
    op.create_table(
        "businesses",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("owner_kind", sa.String(length=10), server_default="owner", nullable=False),
        sa.Column("place_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("owner_kind = 'owner'", name=op.f("ck_businesses_owner_only")),
        sa.ForeignKeyConstraint(
            ["owner_id", "owner_kind"],
            ["users.id", "users.account_kind"],
            name=op.f("fk_businesses_owner_id_users"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["place_id"], ["places.id"], name=op.f("fk_businesses_place_id_places"), ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_businesses")),
        sa.UniqueConstraint("place_id", name=op.f("uq_businesses_place_id")),
    )
    op.create_index(op.f("ix_businesses_owner_id"), "businesses", ["owner_id"], unique=False)
    op.create_table(
        "business_submissions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["business_id"],
            ["businesses.id"],
            name=op.f("fk_business_submissions_business_id_businesses"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_business_submissions")),
    )
    op.create_index(op.f("ix_business_submissions_business_id"), "business_submissions", ["business_id"], unique=False)
    op.add_column("user_roles", sa.Column("account_kind", sa.String(length=10), server_default="staff", nullable=False))
    op.create_check_constraint(op.f("ck_user_roles_staff_only"), "user_roles", "account_kind = 'staff'")
    op.drop_constraint(op.f("fk_user_roles_user_id_users"), "user_roles", type_="foreignkey")
    op.create_foreign_key(
        op.f("fk_user_roles_user_id_users"),
        "user_roles",
        "users",
        ["user_id", "account_kind"],
        ["id", "account_kind"],
        ondelete="CASCADE",
    )


def downgrade() -> None:
    # A legacy API would interpret every retained account as staff.
    op.execute("LOCK TABLE users IN ACCESS EXCLUSIVE MODE")
    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM users WHERE account_kind = 'owner') THEN
                RAISE EXCEPTION 'Cannot downgrade while owner accounts exist';
            END IF;
        END;
        $$
    """)
    op.drop_table("business_submissions")
    op.drop_table("businesses")
    op.drop_table("business_review_conflicts")
    op.drop_table("owner_sessions")
    op.drop_table("owner_account_tokens")
    op.drop_constraint(op.f("fk_user_roles_user_id_users"), "user_roles", type_="foreignkey")
    op.create_foreign_key(
        op.f("fk_user_roles_user_id_users"), "user_roles", "users", ["user_id"], ["id"], ondelete="CASCADE"
    )
    op.drop_constraint(op.f("ck_user_roles_staff_only"), "user_roles", type_="check")
    op.drop_column("user_roles", "account_kind")
    op.execute("DROP TRIGGER users_account_kind_immutable ON users")
    op.execute("DROP FUNCTION reject_account_kind_change()")
    op.drop_constraint(op.f("uq_users_id_account_kind"), "users", type_="unique")
    op.drop_constraint(op.f("ck_users_account_kind"), "users", type_="check")
    op.drop_column("users", "phone")
    op.drop_column("users", "email_verified_at")
    op.drop_column("users", "account_kind")
