"""Received source material (documents, photographs, links) and items for municipal content review.

Review items are staff-only: discrepancies between sources, proposed changes to existing (possibly approved)
records, missing information and possible duplicates. Imports never overwrite reviewed content; they add items here.
"""

import uuid
from datetime import date, datetime

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class ContentSource(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "content_sources"
    __table_args__ = (
        CheckConstraint("kind IN ('document', 'photo', 'link')", name="kind"),
        CheckConstraint("rights_status IN ('unreviewed', 'permitted', 'restricted')", name="rights_status"),
        CheckConstraint("sha256 IS NULL OR sha256 ~ '^[0-9a-f]{64}$'", name="sha256"),
    )

    key: Mapped[str] = mapped_column(String(160), unique=True)
    kind: Mapped[str] = mapped_column(String(20))
    title: Mapped[str] = mapped_column(String(300))
    filename: Mapped[str | None] = mapped_column(String(255))
    sha256: Mapped[str | None] = mapped_column(String(64), index=True)
    url: Mapped[str | None] = mapped_column(String(500))
    provider: Mapped[str] = mapped_column(String(200))
    received_on: Mapped[date | None] = mapped_column(Date)
    rights_status: Mapped[str] = mapped_column(String(20), default="unreviewed", server_default="unreviewed")
    notes: Mapped[str | None] = mapped_column(Text)


class ContentReviewItem(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "content_review_items"
    __table_args__ = (
        CheckConstraint("kind IN ('discrepancy', 'proposal', 'missing', 'duplicate', 'translation')", name="kind"),
        CheckConstraint("status IN ('open', 'resolved', 'dismissed')", name="status"),
    )

    key: Mapped[str] = mapped_column(String(200), unique=True)  # stable: re-running an import adds nothing twice
    source_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("content_sources.id", ondelete="SET NULL"))
    place_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("places.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(20))
    field: Mapped[str | None] = mapped_column(String(60))
    message: Mapped[str] = mapped_column(Text)
    current_value: Mapped[str | None] = mapped_column(Text)
    proposed_value: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="open", server_default="open", index=True)
    resolved_by_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    resolution_note: Mapped[str | None] = mapped_column(Text)
