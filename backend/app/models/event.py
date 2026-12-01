"""Events, versioned editorial content and privately stored photos."""

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, CreatedAtMixin, TimestampMixin, UUIDPrimaryKeyMixin


class Event(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "events"
    __table_args__ = (
        CheckConstraint(
            "status IN ('draft','submitted','under_review','returned','rejected','approved','unpublished','cancelled')",
            name="status",
        ),
        CheckConstraint("revision > 0", name="revision"),
        CheckConstraint("slug ~ '^[a-z0-9]+(-[a-z0-9]+)*$'", name="slug"),
        ForeignKeyConstraint(
            ["id", "published_version"], ["event_revisions.event_id", "event_revisions.number"], use_alter=True
        ),
    )

    slug: Mapped[str] = mapped_column(String(120), unique=True)
    status: Mapped[str] = mapped_column(String(20), default="draft", server_default="draft", index=True)
    revision: Mapped[int] = mapped_column(default=1, server_default="1")
    published_version: Mapped[int | None]
    created_by_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))


class EventRevision(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "event_revisions"
    __table_args__ = (
        UniqueConstraint("event_id", "number"),
        CheckConstraint("end_at > start_at", name="time_order"),
        CheckConstraint("parent_event_id <> event_id", name="different_parent"),
        CheckConstraint("latitude BETWEEN -90 AND 90 AND longitude BETWEEN -180 AND 180", name="coordinates"),
        CheckConstraint("price IS NULL OR (price >= 0 AND NOT free)", name="price"),
        CheckConstraint(
            "attendance IN ('fixed','flexible') AND (attendance <> 'flexible' OR visit_minutes IS NOT NULL)",
            name="attendance",
        ),
        CheckConstraint(r"series IS NULL OR series ~ '^[a-z0-9]+(-[a-z0-9]+)*$'", name="series"),
        Index("ix_event_revisions_discovery", "category", "start_at", "end_at"),
    )

    event_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("events.id", ondelete="RESTRICT"))
    parent_event_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("events.id", ondelete="RESTRICT"))
    number: Mapped[int]
    category: Mapped[str] = mapped_column(String(30))
    start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    end_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    timezone: Mapped[str] = mapped_column(String(80))
    venue: Mapped[str] = mapped_column(String(200))
    place_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("places.id", ondelete="RESTRICT"))
    latitude: Mapped[float]
    longitude: Mapped[float]
    organizer: Mapped[str] = mapped_column(String(200))
    contact: Mapped[str | None] = mapped_column(String(254))
    accessibility: Mapped[str] = mapped_column(String(12))
    free: Mapped[bool]
    price: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    verification_source: Mapped[str] = mapped_column(String(500))
    attendance: Mapped[str] = mapped_column(String(10))
    visit_minutes: Mapped[int | None]
    windows: Mapped[list[dict[str, str]]] = mapped_column(JSONB, default=list)
    contributors: Mapped[list[str]] = mapped_column(JSONB, default=list)
    is_demo: Mapped[bool] = mapped_column(default=False, server_default="false")
    # Festival series this event belongs to (e.g. "ditet-e-nentorit"); reviewed with the rest of the revision.
    series: Mapped[str | None] = mapped_column(String(120), index=True)
    approved_by_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class EventTranslation(Base):
    __tablename__ = "event_translations"
    __table_args__ = (CheckConstraint("locale IN ('sq','en')", name="locale"),)

    revision_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("event_revisions.id", ondelete="CASCADE"), primary_key=True
    )
    locale: Mapped[str] = mapped_column(String(2), primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    summary: Mapped[str] = mapped_column(String(300))
    description: Mapped[str] = mapped_column(Text)
    accessibility_notes: Mapped[str | None] = mapped_column(Text)


class EventPhoto(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "event_photos"

    revision_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("event_revisions.id", ondelete="RESTRICT"), index=True)
    storage_id: Mapped[uuid.UUID]
    credit: Mapped[str] = mapped_column(String(200))
    rights_confirmed: Mapped[bool]


class EventDecision(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    __tablename__ = "event_decisions"

    event_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("events.id", ondelete="RESTRICT"), index=True)
    version_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("event_revisions.id", ondelete="RESTRICT"))
    officer_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    action: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(20))
    note: Mapped[str | None] = mapped_column(Text)
