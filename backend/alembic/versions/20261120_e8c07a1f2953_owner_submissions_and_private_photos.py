"""owner submissions and private photos

Revision ID: e8c07a1f2953
Revises: c4d29f781e65
Create Date: 2026-11-20 10:53:19.560451
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "e8c07a1f2953"
down_revision: str | Sequence[str] | None = "c4d29f781e65"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "business_assets",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("width", sa.Integer(), nullable=False),
        sa.Column("height", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("width > 0 AND height > 0", name=op.f("ck_business_assets_positive_dimensions")),
        sa.ForeignKeyConstraint(
            ["business_id"],
            ["businesses.id"],
            name=op.f("fk_business_assets_business_id_businesses"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_business_assets")),
    )
    op.create_index(op.f("ix_business_assets_business_id"), "business_assets", ["business_id"], unique=False)
    op.create_table(
        "business_submission_versions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("submission_id", sa.Uuid(), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("schema_version", sa.Integer(), server_default="1", nullable=False),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("owner_contact", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "revision > 0 AND schema_version > 0", name=op.f("ck_business_submission_versions_versions_positive")
        ),
        sa.ForeignKeyConstraint(
            ["submission_id"],
            ["business_submissions.id"],
            name=op.f("fk_business_submission_versions_submission_id_business_submissions"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_business_submission_versions")),
        sa.UniqueConstraint(
            "submission_id", "revision", name=op.f("uq_business_submission_versions_submission_id_revision")
        ),
    )
    op.add_column(
        "business_submissions", sa.Column("status", sa.String(length=20), server_default="draft", nullable=False)
    )
    op.add_column("business_submissions", sa.Column("revision", sa.Integer(), server_default="1", nullable=False))
    op.add_column(
        "business_submissions",
        sa.Column("draft", postgresql.JSONB(astext_type=sa.Text()), server_default="{}", nullable=False),
    )
    op.add_column("business_submissions", sa.Column("category_id", sa.Uuid(), nullable=True))
    op.add_column("business_submissions", sa.Column("base_version_id", sa.Uuid(), nullable=True))
    op.add_column("business_submissions", sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("business_submissions", sa.Column("owner_feedback", sa.Text(), nullable=True))
    op.create_index(
        "ix_business_submissions_queue", "business_submissions", ["status", "category_id", "submitted_at"], unique=False
    )
    op.create_index(
        "uq_business_submissions_open",
        "business_submissions",
        ["business_id"],
        unique=True,
        postgresql_where=sa.text("status IN ('draft', 'submitted', 'under_review', 'returned')"),
    )
    op.create_foreign_key(
        op.f("fk_business_submissions_category_id_categories"),
        "business_submissions",
        "categories",
        ["category_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_foreign_key(
        op.f("fk_business_submissions_base_version_id_business_submission_versions"),
        "business_submissions",
        "business_submission_versions",
        ["base_version_id"],
        ["id"],
        ondelete="RESTRICT",
        use_alter=True,
    )
    op.create_check_constraint(
        op.f("ck_business_submissions_status"),
        "business_submissions",
        "status IN ('draft', 'submitted', 'under_review', 'returned', 'approved', 'rejected')",
    )
    op.create_check_constraint(
        op.f("ck_business_submissions_revision_positive"), "business_submissions", "revision > 0"
    )
    op.execute("""
        CREATE FUNCTION protect_business_submission_version() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'Submitted business versions are immutable' USING ERRCODE = '23514';
        END;
        $$
    """)
    op.execute("""
        CREATE TRIGGER business_submission_versions_immutable
        BEFORE UPDATE OR DELETE ON business_submission_versions
        FOR EACH ROW EXECUTE FUNCTION protect_business_submission_version()
    """)


def downgrade() -> None:
    op.execute(
        "LOCK TABLE business_submissions, business_submission_versions, business_assets IN ACCESS EXCLUSIVE MODE"
    )
    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM business_submissions WHERE draft <> '{}'::jsonb OR status <> 'draft')
                OR EXISTS (SELECT 1 FROM business_submission_versions)
                OR EXISTS (SELECT 1 FROM business_assets) THEN
                RAISE EXCEPTION 'Cannot downgrade while business proposals or private photos exist';
            END IF;
        END;
        $$
    """)
    op.drop_constraint(op.f("ck_business_submissions_revision_positive"), "business_submissions", type_="check")
    op.drop_constraint(op.f("ck_business_submissions_status"), "business_submissions", type_="check")
    op.drop_constraint(
        op.f("fk_business_submissions_base_version_id_business_submission_versions"),
        "business_submissions",
        type_="foreignkey",
    )
    op.drop_constraint(
        op.f("fk_business_submissions_category_id_categories"), "business_submissions", type_="foreignkey"
    )
    op.drop_index(
        "uq_business_submissions_open",
        table_name="business_submissions",
        postgresql_where=sa.text("status IN ('draft', 'submitted', 'under_review', 'returned')"),
    )
    op.drop_index("ix_business_submissions_queue", table_name="business_submissions")
    op.drop_column("business_submissions", "owner_feedback")
    op.drop_column("business_submissions", "submitted_at")
    op.drop_column("business_submissions", "base_version_id")
    op.drop_column("business_submissions", "category_id")
    op.drop_column("business_submissions", "draft")
    op.drop_column("business_submissions", "revision")
    op.drop_column("business_submissions", "status")
    op.drop_table("business_submission_versions")
    op.drop_index(op.f("ix_business_assets_business_id"), table_name="business_assets")
    op.drop_table("business_assets")
    op.execute("DROP FUNCTION protect_business_submission_version()")
