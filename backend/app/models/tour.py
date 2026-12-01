"""Official guided tours: editable bilingual tours with ordered stops, published as an approved frozen snapshot.

Editors change the live rows (tour, translations, stops). Approval by a second person copies them into
`published_snapshot`, which is the only thing visitors read; later edits do not reach visitors until approved again.
"""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Tour(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "tours"
    __table_args__ = (
        CheckConstraint(r"slug ~ '^[a-z0-9]+(-[a-z0-9]+)*$'", name="slug"),
        CheckConstraint("status IN ('draft', 'in_review', 'published', 'archived')", name="status"),
        CheckConstraint("revision > 0", name="revision"),
        CheckConstraint(
            "min_minutes IS NULL OR max_minutes IS NULL OR (min_minutes > 0 AND max_minutes >= min_minutes)",
            name="duration",
        ),
        CheckConstraint("status <> 'published' OR published_snapshot IS NOT NULL", name="published_snapshot"),
    )

    slug: Mapped[str] = mapped_column(String(120), unique=True)
    status: Mapped[str] = mapped_column(String(20), default="draft", server_default="draft", index=True)
    revision: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    min_minutes: Mapped[int | None] = mapped_column(SmallInteger)
    max_minutes: Mapped[int | None] = mapped_column(SmallInteger)
    source_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("content_sources.id", ondelete="SET NULL"))
    import_key: Mapped[str | None] = mapped_column(String(120), unique=True)
    published_snapshot: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    published_revision: Mapped[int | None] = mapped_column(Integer)
    review_note: Mapped[str | None] = mapped_column(Text)
    created_by_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    updated_by_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    submitted_by_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    approved_by_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    translations: Mapped[list["TourTranslation"]] = relationship(
        cascade="all, delete-orphan", passive_deletes=True, lazy="selectin"
    )
    stops: Mapped[list["TourStop"]] = relationship(
        cascade="all, delete-orphan", passive_deletes=True, lazy="selectin", order_by="TourStop.position"
    )


class TourTranslation(Base):
    __tablename__ = "tour_translations"
    __table_args__ = (CheckConstraint("locale IN ('sq', 'en')", name="locale"),)

    tour_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tours.id", ondelete="CASCADE"), primary_key=True)
    locale: Mapped[str] = mapped_column(String(2), primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    summary: Mapped[str] = mapped_column(String(400))
    description: Mapped[str | None] = mapped_column(Text)


class TourStop(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "tour_stops"
    __table_args__ = (
        UniqueConstraint("tour_id", "position"),
        CheckConstraint("position >= 1", name="position"),
        CheckConstraint("start_minute IS NULL OR start_minute >= 0", name="start_minute"),
        CheckConstraint("planned_minutes IS NULL OR planned_minutes > 0", name="planned_minutes"),
    )

    tour_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tours.id", ondelete="CASCADE"))
    position: Mapped[int] = mapped_column(SmallInteger)
    place_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("places.id", ondelete="SET NULL"), index=True)
    name_sq: Mapped[str] = mapped_column(String(200))
    name_en: Mapped[str] = mapped_column(String(200))
    location_sq: Mapped[str | None] = mapped_column(String(400))
    location_en: Mapped[str | None] = mapped_column(String(400))
    highlights_sq: Mapped[str | None] = mapped_column(Text)
    highlights_en: Mapped[str | None] = mapped_column(Text)
    start_minute: Mapped[int | None] = mapped_column(SmallInteger)  # minutes from the tour start (official schedule)
    planned_minutes: Mapped[int | None] = mapped_column(SmallInteger)  # None: open-ended final visit
    outside_city: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    missing_info: Mapped[str | None] = mapped_column(Text)  # what still needs verifying (staff and visitor notice)
