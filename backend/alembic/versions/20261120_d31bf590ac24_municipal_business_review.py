"""municipal business review

Revision ID: d31bf590ac24
Revises: e8c07a1f2953
Create Date: 2026-11-20 13:32:38.635118
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "d31bf590ac24"
down_revision: str | Sequence[str] | None = "e8c07a1f2953"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "business_review_decisions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("submission_id", sa.Uuid(), nullable=False),
        sa.Column("version_id", sa.Uuid(), nullable=False),
        sa.Column("reviewer_id", sa.Uuid(), nullable=False),
        sa.Column("action", sa.String(length=15), nullable=False),
        sa.Column("publication_status", sa.String(length=20), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("verification_reference", sa.String(length=500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "action IN ('begin-review', 'approve', 'return', 'reject', 'suspend', 'unpublish', 'restore')",
            name=op.f("ck_business_review_decisions_action"),
        ),
        sa.CheckConstraint(
            "publication_status IN ('unpublished', 'published', 'suspended')",
            name=op.f("ck_business_review_decisions_publication_status"),
        ),
        sa.ForeignKeyConstraint(
            ["business_id"],
            ["businesses.id"],
            name=op.f("fk_business_review_decisions_business_id_businesses"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["reviewer_id"],
            ["users.id"],
            name=op.f("fk_business_review_decisions_reviewer_id_users"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["submission_id"],
            ["business_submissions.id"],
            name=op.f("fk_business_review_decisions_submission_id_business_submissions"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["version_id"],
            ["business_submission_versions.id"],
            name=op.f("fk_business_review_decisions_version_id_business_submission_versions"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_business_review_decisions")),
    )
    op.create_index(
        op.f("ix_business_review_decisions_business_id"), "business_review_decisions", ["business_id"], unique=False
    )
    op.create_index(
        op.f("ix_business_review_decisions_submission_id"), "business_review_decisions", ["submission_id"], unique=False
    )
    op.create_table(
        "business_version_contributors",
        sa.Column("version_id", sa.Uuid(), nullable=False),
        sa.Column("staff_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["staff_id"],
            ["users.id"],
            name=op.f("fk_business_version_contributors_staff_id_users"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["version_id"],
            ["business_submission_versions.id"],
            name=op.f("fk_business_version_contributors_version_id_business_submission_versions"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("version_id", "staff_id", name=op.f("pk_business_version_contributors")),
    )
    op.add_column(
        "businesses",
        sa.Column("publication_status", sa.String(length=20), server_default="unpublished", nullable=False),
    )
    op.add_column("businesses", sa.Column("revision", sa.Integer(), server_default="1", nullable=False))
    op.add_column("businesses", sa.Column("approved_version_id", sa.Uuid(), nullable=True))
    op.create_index(op.f("ix_businesses_publication_status"), "businesses", ["publication_status"], unique=False)
    op.create_foreign_key(
        op.f("fk_businesses_approved_version_id_business_submission_versions"),
        "businesses",
        "business_submission_versions",
        ["approved_version_id"],
        ["id"],
        ondelete="RESTRICT",
        use_alter=True,
    )
    op.add_column("place_translations", sa.Column("services", sa.Text(), nullable=True))
    op.create_check_constraint(
        op.f("ck_businesses_publication_status"),
        "businesses",
        "publication_status IN ('unpublished', 'published', 'suspended')",
    )
    op.create_check_constraint(
        op.f("ck_businesses_publication_has_approval"),
        "businesses",
        "publication_status = 'unpublished' OR (place_id IS NOT NULL AND approved_version_id IS NOT NULL)",
    )
    op.create_check_constraint(op.f("ck_businesses_revision_positive"), "businesses", "revision > 0")
    op.create_check_constraint(
        op.f("ck_businesses_place_has_approval"), "businesses", "place_id IS NULL OR approved_version_id IS NOT NULL"
    )
    op.create_check_constraint(
        op.f("ck_businesses_approval_has_place"), "businesses", "approved_version_id IS NULL OR place_id IS NOT NULL"
    )

    op.execute("""
        CREATE TRIGGER business_review_decisions_immutable
        BEFORE UPDATE OR DELETE ON business_review_decisions
        FOR EACH ROW EXECUTE FUNCTION protect_business_submission_version()
    """)


def downgrade() -> None:
    op.execute(
        "LOCK TABLE businesses, business_review_decisions, business_version_contributors IN ACCESS EXCLUSIVE MODE"
    )
    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM business_review_decisions)
               OR EXISTS (SELECT 1 FROM business_version_contributors)
               OR EXISTS (SELECT 1 FROM businesses WHERE approved_version_id IS NOT NULL) THEN
                RAISE EXCEPTION 'Cannot downgrade while municipal business review data exists';
            END IF;
        END;
        $$
    """)
    op.drop_constraint(op.f("ck_businesses_publication_status"), "businesses", type_="check")
    op.drop_constraint(op.f("ck_businesses_publication_has_approval"), "businesses", type_="check")
    op.drop_constraint(op.f("ck_businesses_revision_positive"), "businesses", type_="check")
    op.drop_constraint(op.f("ck_businesses_place_has_approval"), "businesses", type_="check")
    op.drop_constraint(op.f("ck_businesses_approval_has_place"), "businesses", type_="check")

    op.drop_column("place_translations", "services")
    op.drop_constraint(
        op.f("fk_businesses_approved_version_id_business_submission_versions"), "businesses", type_="foreignkey"
    )
    op.drop_index(op.f("ix_businesses_publication_status"), table_name="businesses")
    op.drop_column("businesses", "approved_version_id")
    op.drop_column("businesses", "revision")
    op.drop_column("businesses", "publication_status")
    op.drop_table("business_version_contributors")
    op.drop_index(op.f("ix_business_review_decisions_submission_id"), table_name="business_review_decisions")
    op.drop_index(op.f("ix_business_review_decisions_business_id"), table_name="business_review_decisions")
    op.drop_table("business_review_decisions")
