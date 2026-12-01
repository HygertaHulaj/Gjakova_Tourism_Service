"""guided tours: administrable bilingual tours with ordered stops and an approved, frozen public version

* tours: workflow status (same values as places), revision counter, timing, source, and `published_snapshot`, the
  approved version visitors read. Editing never changes the public version until a second person approves again.
* tour_translations: title, summary and description per locale.
* tour_stops: ordered stops; a stop links a place or, when the official stop has no verified place yet, carries its
  own names and a "missing information" note (never silently omitted).

Revision ID: c41f8a9d6e15
Revises: b7d3e2f41a08
Create Date: 2026-11-30 10:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "c41f8a9d6e15"
down_revision: str | Sequence[str] | None = "b7d3e2f41a08"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SLUG = r"^[a-z0-9]+(-[a-z0-9]+)*$"


def upgrade() -> None:
    op.create_table(
        "tours",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("slug", sa.String(120), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="draft"),
        sa.Column("revision", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("min_minutes", sa.SmallInteger(), nullable=True),
        sa.Column("max_minutes", sa.SmallInteger(), nullable=True),
        sa.Column("source_id", sa.Uuid(), nullable=True),
        sa.Column("import_key", sa.String(120), nullable=True),
        sa.Column("published_snapshot", postgresql.JSONB(), nullable=True),
        sa.Column("published_revision", sa.Integer(), nullable=True),
        sa.Column("review_note", sa.Text(), nullable=True),
        sa.Column("created_by_id", sa.Uuid(), nullable=True),
        sa.Column("updated_by_id", sa.Uuid(), nullable=True),
        sa.Column("submitted_by_id", sa.Uuid(), nullable=True),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("approved_by_id", sa.Uuid(), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(f"slug ~ '{SLUG}'", name=op.f("ck_tours_slug")),
        sa.CheckConstraint("status IN ('draft', 'in_review', 'published', 'archived')", name=op.f("ck_tours_status")),
        sa.CheckConstraint("revision > 0", name=op.f("ck_tours_revision")),
        sa.CheckConstraint(
            "min_minutes IS NULL OR max_minutes IS NULL OR (min_minutes > 0 AND max_minutes >= min_minutes)",
            name=op.f("ck_tours_duration"),
        ),
        sa.CheckConstraint(
            "status <> 'published' OR published_snapshot IS NOT NULL", name=op.f("ck_tours_published_snapshot")
        ),
        sa.ForeignKeyConstraint(
            ["source_id"], ["content_sources.id"], name=op.f("fk_tours_source_id_content_sources"), ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["created_by_id"], ["users.id"], name=op.f("fk_tours_created_by_id_users"), ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["updated_by_id"], ["users.id"], name=op.f("fk_tours_updated_by_id_users"), ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["submitted_by_id"], ["users.id"], name=op.f("fk_tours_submitted_by_id_users"), ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["approved_by_id"], ["users.id"], name=op.f("fk_tours_approved_by_id_users"), ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_tours")),
        sa.UniqueConstraint("slug", name=op.f("uq_tours_slug")),
        sa.UniqueConstraint("import_key", name=op.f("uq_tours_import_key")),
    )
    op.create_index(op.f("ix_tours_status"), "tours", ["status"])

    op.create_table(
        "tour_translations",
        sa.Column("tour_id", sa.Uuid(), nullable=False),
        sa.Column("locale", sa.String(2), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("summary", sa.String(400), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.CheckConstraint("locale IN ('sq', 'en')", name=op.f("ck_tour_translations_locale")),
        sa.ForeignKeyConstraint(
            ["tour_id"], ["tours.id"], name=op.f("fk_tour_translations_tour_id_tours"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("tour_id", "locale", name=op.f("pk_tour_translations")),
    )

    op.create_table(
        "tour_stops",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("tour_id", sa.Uuid(), nullable=False),
        sa.Column("position", sa.SmallInteger(), nullable=False),
        sa.Column("place_id", sa.Uuid(), nullable=True),
        sa.Column("name_sq", sa.String(200), nullable=False),
        sa.Column("name_en", sa.String(200), nullable=False),
        sa.Column("location_sq", sa.String(400), nullable=True),
        sa.Column("location_en", sa.String(400), nullable=True),
        sa.Column("highlights_sq", sa.Text(), nullable=True),
        sa.Column("highlights_en", sa.Text(), nullable=True),
        sa.Column("start_minute", sa.SmallInteger(), nullable=True),
        sa.Column("planned_minutes", sa.SmallInteger(), nullable=True),
        sa.Column("outside_city", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("missing_info", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("position >= 1", name=op.f("ck_tour_stops_position")),
        sa.CheckConstraint("start_minute IS NULL OR start_minute >= 0", name=op.f("ck_tour_stops_start_minute")),
        sa.CheckConstraint(
            "planned_minutes IS NULL OR planned_minutes > 0", name=op.f("ck_tour_stops_planned_minutes")
        ),
        sa.ForeignKeyConstraint(
            ["tour_id"], ["tours.id"], name=op.f("fk_tour_stops_tour_id_tours"), ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["place_id"], ["places.id"], name=op.f("fk_tour_stops_place_id_places"), ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_tour_stops")),
        sa.UniqueConstraint("tour_id", "position", name=op.f("uq_tour_stops_tour_id_position")),
    )
    op.create_index(op.f("ix_tour_stops_place_id"), "tour_stops", ["place_id"])


def downgrade() -> None:
    op.drop_index(op.f("ix_tour_stops_place_id"), table_name="tour_stops")
    op.drop_table("tour_stops")
    op.drop_table("tour_translations")
    op.drop_index(op.f("ix_tours_status"), table_name="tours")
    op.drop_table("tours")
