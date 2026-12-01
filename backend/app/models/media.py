"""Photos, 3D models and panoramas attached to places.

Files live in storage (ADR-7); the database stores the storage key and metadata only. Usage rights are
explicit: media without `rights_confirmed` must not be shown publicly (enforced in Phase 6).
"""

import uuid
from typing import Any

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Index, Integer, String, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import MediaKind, str_enum


class PlaceMedia(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "place_media"
    __table_args__ = (
        CheckConstraint("size_bytes > 0", name="size_positive"),
        CheckConstraint("(width IS NULL) = (height IS NULL)", name="width_height_together"),
        CheckConstraint("jsonb_typeof(alt_text) = 'object'", name="alt_text_object"),
        CheckConstraint("jsonb_typeof(caption) = 'object'", name="caption_object"),
        CheckConstraint("NOT is_primary OR kind = 'image'", name="primary_is_image"),
        Index("ix_place_media_place_sort", "place_id", "sort_order"),
        CheckConstraint("content_sha256 IS NULL OR content_sha256 ~ '^[0-9a-f]{64}$'", name="content_sha256"),
        # At most one primary (cover) image per place.
        Index(
            "uq_place_media_one_primary",
            "place_id",
            unique=True,
            postgresql_where=text("is_primary"),
        ),
        # At most one 3D model per place (the landmark viewer shows one model).
        Index(
            "uq_place_media_one_model",
            "place_id",
            unique=True,
            postgresql_where=text("kind = 'model_3d'"),
        ),
    )

    place_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("places.id", ondelete="CASCADE"), nullable=False)
    kind: Mapped[MediaKind] = mapped_column(str_enum(MediaKind, "media_kind"), nullable=False)

    storage_key: Mapped[str] = mapped_column(String(300), unique=True, nullable=False)  # never a client filename
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    width: Mapped[int | None] = mapped_column(Integer)
    height: Mapped[int | None] = mapped_column(Integer)
    original_filename: Mapped[str | None] = mapped_column(String(255))  # metadata only

    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    is_primary: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")

    # Short per-locale labels, e.g. {"sq": "...", "en": "..."}. Not queried, so JSONB instead of another table.
    alt_text: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict, server_default="{}")
    caption: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict, server_default="{}")

    credit: Mapped[str | None] = mapped_column(String(200))  # photographer / author
    license: Mapped[str | None] = mapped_column(String(100))  # e.g. "Municipality of Gjakova", "CC BY 4.0"
    rights_confirmed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")

    uploaded_by_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    # Provenance and duplicate detection for imported material (municipal photographs).
    content_sha256: Mapped[str | None] = mapped_column(String(64), index=True)  # of the original file
    perceptual_hash: Mapped[str | None] = mapped_column(String(16))  # 64-bit dHash, hex
    source_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("content_sources.id", ondelete="SET NULL"))
