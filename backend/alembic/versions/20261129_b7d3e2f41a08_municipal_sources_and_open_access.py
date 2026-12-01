"""municipal sources: source register, review items, media hashes and the open-access hours mode

* opening_hours_mode gains 'open_access': publicly accessible without staffed opening hours (e.g. a park or canyon
  the Municipality describes as "e hapur"). Unlike 'always_open' it does not claim verified 24-hour availability.
* content_sources: every received document, photograph or link, with its SHA-256, receipt date and rights status.
* content_review_items: discrepancies, proposals and missing information for municipal review (staff only).
* place_media: content_sha256 (exact duplicate / idempotent import), perceptual_hash (visual similarity) and an
  optional link to the content source.

Additive only; existing rows keep their values.

Revision ID: b7d3e2f41a08
Revises: a4c19e7d2b30
Create Date: 2026-11-29 22:30:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "b7d3e2f41a08"
down_revision: str | Sequence[str] | None = "a4c19e7d2b30"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OLD_MODES = "'regular', 'always_open', 'by_appointment', 'unknown'"
NEW_MODES = "'regular', 'always_open', 'open_access', 'by_appointment', 'unknown'"


def upgrade() -> None:
    op.drop_constraint(op.f("ck_places_opening_hours_mode"), "places", type_="check")
    op.create_check_constraint(op.f("ck_places_opening_hours_mode"), "places", f"opening_hours_mode IN ({NEW_MODES})")

    op.create_table(
        "content_sources",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("key", sa.String(160), nullable=False),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("title", sa.String(300), nullable=False),
        sa.Column("filename", sa.String(255), nullable=True),
        sa.Column("sha256", sa.String(64), nullable=True),
        sa.Column("url", sa.String(500), nullable=True),
        sa.Column("provider", sa.String(200), nullable=False),
        sa.Column("received_on", sa.Date(), nullable=True),
        sa.Column("rights_status", sa.String(20), nullable=False, server_default="unreviewed"),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("kind IN ('document', 'photo', 'link')", name=op.f("ck_content_sources_kind")),
        sa.CheckConstraint(
            "rights_status IN ('unreviewed', 'permitted', 'restricted')", name=op.f("ck_content_sources_rights_status")
        ),
        sa.CheckConstraint("sha256 IS NULL OR sha256 ~ '^[0-9a-f]{64}$'", name=op.f("ck_content_sources_sha256")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_content_sources")),
        sa.UniqueConstraint("key", name=op.f("uq_content_sources_key")),
    )
    op.create_index(op.f("ix_content_sources_sha256"), "content_sources", ["sha256"])

    op.create_table(
        "content_review_items",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("key", sa.String(200), nullable=False),
        sa.Column("source_id", sa.Uuid(), nullable=True),
        sa.Column("place_id", sa.Uuid(), nullable=True),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("field", sa.String(60), nullable=True),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("current_value", sa.Text(), nullable=True),
        sa.Column("proposed_value", sa.Text(), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="open"),
        sa.Column("resolved_by_id", sa.Uuid(), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolution_note", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "kind IN ('discrepancy', 'proposal', 'missing', 'duplicate', 'translation')",
            name=op.f("ck_content_review_items_kind"),
        ),
        sa.CheckConstraint("status IN ('open', 'resolved', 'dismissed')", name=op.f("ck_content_review_items_status")),
        sa.ForeignKeyConstraint(
            ["source_id"],
            ["content_sources.id"],
            name=op.f("fk_content_review_items_source_id_content_sources"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["place_id"], ["places.id"], name=op.f("fk_content_review_items_place_id_places"), ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["resolved_by_id"],
            ["users.id"],
            name=op.f("fk_content_review_items_resolved_by_id_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_content_review_items")),
        sa.UniqueConstraint("key", name=op.f("uq_content_review_items_key")),
    )
    op.create_index(op.f("ix_content_review_items_place_id"), "content_review_items", ["place_id"])
    op.create_index(op.f("ix_content_review_items_status"), "content_review_items", ["status"])

    op.add_column("place_media", sa.Column("content_sha256", sa.String(64), nullable=True))
    op.add_column("place_media", sa.Column("perceptual_hash", sa.String(16), nullable=True))
    op.add_column("place_media", sa.Column("source_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        op.f("fk_place_media_source_id_content_sources"),
        "place_media",
        "content_sources",
        ["source_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index(op.f("ix_place_media_content_sha256"), "place_media", ["content_sha256"])
    op.create_check_constraint(
        op.f("ck_place_media_content_sha256"),
        "place_media",
        "content_sha256 IS NULL OR content_sha256 ~ '^[0-9a-f]{64}$'",
    )


def downgrade() -> None:
    op.drop_constraint(op.f("ck_place_media_content_sha256"), "place_media", type_="check")
    op.drop_index(op.f("ix_place_media_content_sha256"), table_name="place_media")
    op.drop_constraint(op.f("fk_place_media_source_id_content_sources"), "place_media", type_="foreignkey")
    for column in ("source_id", "perceptual_hash", "content_sha256"):
        op.drop_column("place_media", column)
    op.drop_index(op.f("ix_content_review_items_status"), table_name="content_review_items")
    op.drop_index(op.f("ix_content_review_items_place_id"), table_name="content_review_items")
    op.drop_table("content_review_items")
    op.drop_index(op.f("ix_content_sources_sha256"), table_name="content_sources")
    op.drop_table("content_sources")
    op.execute("UPDATE places SET opening_hours_mode = 'unknown' WHERE opening_hours_mode = 'open_access'")
    op.drop_constraint(op.f("ck_places_opening_hours_mode"), "places", type_="check")
    op.create_check_constraint(op.f("ck_places_opening_hours_mode"), "places", f"opening_hours_mode IN ({OLD_MODES})")
