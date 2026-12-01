"""heritage sections and festival series: structured, reviewable cultural content on existing workflows

Knowledge documents gain optional heritage metadata (section, festival series, catalogue pages, rights note,
highlighted objects, display order and an import key for idempotent imports). Event revisions gain an optional
festival series slug. Everything is additive and nullable or defaulted, so existing rows and clients are unchanged.

Revision ID: a4c19e7d2b30
Revises: 7e62b8a41f0d
Create Date: 2026-11-23 10:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "a4c19e7d2b30"
down_revision: str | Sequence[str] | None = "7e62b8a41f0d"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SECTIONS = "'history','architecture','exhibitions','crafts','artifacts','textiles','household','festival'"
SLUG = r"^[a-z0-9]+(-[a-z0-9]+)*$"


def upgrade() -> None:
    op.add_column("knowledge_documents", sa.Column("section", sa.String(30), nullable=True))
    op.add_column("knowledge_documents", sa.Column("series_slug", sa.String(120), nullable=True))
    op.add_column("knowledge_documents", sa.Column("import_key", sa.String(120), nullable=True))
    op.add_column("knowledge_documents", sa.Column("source_pages", sa.String(100), nullable=True))
    op.add_column("knowledge_documents", sa.Column("rights_note", sa.String(500), nullable=True))
    op.add_column(
        "knowledge_documents",
        sa.Column("highlights", postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
    )
    op.add_column("knowledge_documents", sa.Column("sort_order", sa.SmallInteger(), nullable=False, server_default="0"))
    op.create_check_constraint(
        op.f("ck_knowledge_documents_section"), "knowledge_documents", f"section IS NULL OR section IN ({SECTIONS})"
    )
    op.create_check_constraint(
        op.f("ck_knowledge_documents_series_slug"),
        "knowledge_documents",
        f"series_slug IS NULL OR series_slug ~ '{SLUG}'",
    )
    op.create_check_constraint(
        op.f("ck_knowledge_documents_festival_series"),
        "knowledge_documents",
        "section IS DISTINCT FROM 'festival' OR series_slug IS NOT NULL",
    )
    op.create_check_constraint(
        op.f("ck_knowledge_documents_highlights_array"), "knowledge_documents", "jsonb_typeof(highlights) = 'array'"
    )
    op.create_unique_constraint(op.f("uq_knowledge_documents_import_key"), "knowledge_documents", ["import_key"])
    op.create_index(op.f("ix_knowledge_documents_series_slug"), "knowledge_documents", ["series_slug"])

    op.add_column("event_revisions", sa.Column("series", sa.String(120), nullable=True))
    op.create_check_constraint(
        op.f("ck_event_revisions_series"), "event_revisions", f"series IS NULL OR series ~ '{SLUG}'"
    )
    op.create_index(op.f("ix_event_revisions_series"), "event_revisions", ["series"])


def downgrade() -> None:
    op.drop_index(op.f("ix_event_revisions_series"), table_name="event_revisions")
    op.drop_constraint(op.f("ck_event_revisions_series"), "event_revisions", type_="check")
    op.drop_column("event_revisions", "series")

    op.drop_index(op.f("ix_knowledge_documents_series_slug"), table_name="knowledge_documents")
    op.drop_constraint(op.f("uq_knowledge_documents_import_key"), "knowledge_documents", type_="unique")
    for name in ("highlights_array", "festival_series", "series_slug", "section"):
        op.drop_constraint(op.f(f"ck_knowledge_documents_{name}"), "knowledge_documents", type_="check")
    for column in ("sort_order", "highlights", "rights_note", "source_pages", "import_key", "series_slug", "section"):
        op.drop_column("knowledge_documents", column)
