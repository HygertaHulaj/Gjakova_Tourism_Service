"""Tourist places and everything that describes them.

Language-neutral facts (coordinates, contacts, prices, duration, accessibility level) live on `places`;
everything a visitor reads lives on `place_translations`, one row per locale.

Verification and approval (ADR-5):
  * `verified_*` records where the facts were confirmed (e.g. "Municipality tourism office, 2026-11-20").
  * `submitted_*` / `approved_*` record the editorial workflow; approver != submitter is enforced in the
    service layer (Phase 6), because it depends on who performs the action.
  * `is_demo` marks development data. Demo rows must never be published on a production deployment.
"""

import uuid
from datetime import date, datetime, time
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    Time,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.category import Category

if TYPE_CHECKING:
    from app.models.media import PlaceMedia

from app.models.enums import (
    LOCALE_PATTERN,
    ContentStatus,
    OpeningHoursMode,
    TravelMode,
    WheelchairAccess,
    str_enum,
)


class Place(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "places"
    __table_args__ = (
        CheckConstraint(r"slug ~ '^[a-z0-9]+(-[a-z0-9]+)*$'", name="slug_format"),
        CheckConstraint("latitude BETWEEN -90 AND 90", name="latitude_range"),
        CheckConstraint("longitude BETWEEN -180 AND 180", name="longitude_range"),
        CheckConstraint("visit_duration_minutes BETWEEN 5 AND 600", name="visit_duration_range"),
        CheckConstraint("admission_fee IS NULL OR admission_fee >= 0", name="admission_fee_non_negative"),
        CheckConstraint("NOT (is_free AND admission_fee > 0)", name="free_has_no_fee"),
        # A published place must have been approved and have a publication time.
        CheckConstraint(
            "status <> 'published' OR (approved_at IS NOT NULL AND published_at IS NOT NULL)",
            name="published_requires_approval",
        ),
        # Public queries filter on status and category; nearby search uses the coordinates.
        Index("ix_places_status_category", "status", "category_id"),
        Index("ix_places_lat_lng", "latitude", "longitude"),
    )

    slug: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)  # stable public URL segment
    category_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("categories.id", ondelete="RESTRICT"), nullable=False)

    # WGS84. Numeric(9,6) ≈ 0.1 m precision; no PostGIS needed at this scale (ADR-11).
    latitude: Mapped[Decimal] = mapped_column(Numeric(9, 6), nullable=False)
    longitude: Mapped[Decimal] = mapped_column(Numeric(9, 6), nullable=False)

    visit_duration_minutes: Mapped[int] = mapped_column(SmallInteger, nullable=False)

    phone: Mapped[str | None] = mapped_column(String(40))
    email: Mapped[str | None] = mapped_column(String(254))
    website: Mapped[str | None] = mapped_column(String(500))

    is_free: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    admission_fee: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))  # adult price; details in price_notes
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="EUR", server_default="EUR")

    wheelchair_access: Mapped[WheelchairAccess] = mapped_column(
        str_enum(WheelchairAccess, "wheelchair_access"),
        nullable=False,
        default=WheelchairAccess.UNKNOWN,
        server_default=WheelchairAccess.UNKNOWN.value,
    )
    opening_hours_mode: Mapped[OpeningHoursMode] = mapped_column(
        str_enum(OpeningHoursMode, "opening_hours_mode"),
        nullable=False,
        default=OpeningHoursMode.UNKNOWN,
        server_default=OpeningHoursMode.UNKNOWN.value,
    )

    status: Mapped[ContentStatus] = mapped_column(
        str_enum(ContentStatus, "content_status"),
        nullable=False,
        default=ContentStatus.DRAFT,
        server_default=ContentStatus.DRAFT.value,
    )
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")

    verification_source: Mapped[str | None] = mapped_column(String(500))
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    verified_by_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))

    created_by_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    updated_by_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    submitted_by_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    approved_by_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Approver's note when sending a submission back to the editor (shown in the admin editor).
    review_note: Mapped[str | None] = mapped_column(Text)

    category: Mapped[Category] = relationship(lazy="joined")
    translations: Mapped[list["PlaceTranslation"]] = relationship(
        back_populates="place", cascade="all, delete-orphan", passive_deletes=True, lazy="selectin"
    )
    opening_hours: Mapped[list["OpeningHours"]] = relationship(
        back_populates="place",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="[OpeningHours.weekday, OpeningHours.opens_at]",
    )
    opening_exceptions: Mapped[list["OpeningHoursException"]] = relationship(
        back_populates="place", cascade="all, delete-orphan", passive_deletes=True
    )
    media: Mapped[list["PlaceMedia"]] = relationship(
        cascade="all, delete-orphan", passive_deletes=True, order_by="PlaceMedia.sort_order"
    )


class PlaceTranslation(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "place_translations"
    __table_args__ = (
        UniqueConstraint("place_id", "locale"),
        CheckConstraint(f"locale ~ '{LOCALE_PATTERN}'", name="locale_format"),
    )

    place_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("places.id", ondelete="CASCADE"), nullable=False)
    locale: Mapped[str] = mapped_column(String(10), nullable=False)

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    short_description: Mapped[str] = mapped_column(String(300), nullable=False)  # cards, map popups, QR landing
    description: Mapped[str | None] = mapped_column(Text)
    history: Mapped[str | None] = mapped_column(Text)
    address: Mapped[str | None] = mapped_column(String(300))  # street names differ between sq and en
    price_notes: Mapped[str | None] = mapped_column(String(500))  # e.g. "Students 1 €; free on Sundays"
    accessibility_notes: Mapped[str | None] = mapped_column(String(1000))
    services: Mapped[str | None] = mapped_column(Text)
    opening_notes: Mapped[str | None] = mapped_column(String(500))  # e.g. "Closed during prayers"

    place: Mapped[Place] = relationship(back_populates="translations")


class OpeningHours(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Weekly schedule. Several rows per weekday express split hours (09:00-12:00, 14:00-18:00).

    Optional `valid_from`/`valid_to` express seasonal schedules. Opening past midnight is not supported in the MVP.
    """

    __tablename__ = "opening_hours"
    __table_args__ = (
        CheckConstraint("weekday BETWEEN 0 AND 6", name="weekday_range"),  # 0 = Monday (ISO weekday - 1)
        CheckConstraint("closes_at > opens_at", name="closes_after_opens"),
        CheckConstraint("valid_to IS NULL OR valid_from IS NULL OR valid_to >= valid_from", name="valid_range"),
        Index("ix_opening_hours_place_weekday", "place_id", "weekday"),
    )

    place_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("places.id", ondelete="CASCADE"), nullable=False)
    weekday: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    opens_at: Mapped[time] = mapped_column(Time, nullable=False)
    closes_at: Mapped[time] = mapped_column(Time, nullable=False)
    valid_from: Mapped[date | None] = mapped_column(Date)
    valid_to: Mapped[date | None] = mapped_column(Date)

    place: Mapped[Place] = relationship(back_populates="opening_hours")


class OpeningHoursException(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A specific date that differs from the weekly schedule (public holiday, event, renovation)."""

    __tablename__ = "opening_hours_exceptions"
    __table_args__ = (
        UniqueConstraint("place_id", "date"),
        CheckConstraint(
            "(is_closed AND opens_at IS NULL AND closes_at IS NULL)"
            " OR (NOT is_closed AND opens_at IS NOT NULL AND closes_at IS NOT NULL AND closes_at > opens_at)",
            name="closed_or_valid_hours",
        ),
    )

    place_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("places.id", ondelete="CASCADE"), nullable=False)
    date: Mapped[date] = mapped_column(Date, nullable=False)
    is_closed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="true")
    opens_at: Mapped[time | None] = mapped_column(Time)
    closes_at: Mapped[time | None] = mapped_column(Time)
    note: Mapped[str | None] = mapped_column(String(300))

    place: Mapped[Place] = relationship(back_populates="opening_exceptions")


class PlaceTravelTime(Base):
    """Precomputed travel time between two places (ADR-11). Filled by a script in Phase 10, never at runtime."""

    __tablename__ = "place_travel_times"
    __table_args__ = (
        CheckConstraint("from_place_id <> to_place_id", name="distinct_places"),
        CheckConstraint("duration_seconds > 0", name="duration_positive"),
        CheckConstraint("distance_meters >= 0", name="distance_non_negative"),
    )

    from_place_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("places.id", ondelete="CASCADE"), primary_key=True)
    to_place_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("places.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    mode: Mapped[TravelMode] = mapped_column(str_enum(TravelMode, "travel_mode"), primary_key=True)
    duration_seconds: Mapped[int] = mapped_column(Integer, nullable=False)
    distance_meters: Mapped[int] = mapped_column(Integer, nullable=False)
    source: Mapped[str] = mapped_column(String(100), nullable=False)  # e.g. "osrm-2026-11", "manual"
    computed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
