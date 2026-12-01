"""Verified knowledge for the assistant (ADR-41).

* `KnowledgeDocument`: text the Municipality provides beyond place pages (leaflets, festival programmes, practical
  information). Written or pasted by an editor, published only after a second person approves it.
* `KnowledgeChunk`: the search index, *derived* from published places and approved documents. It is rebuilt
  whenever that content changes and can be rebuilt from scratch at any time (`app.scripts.reindex_knowledge`).
  It never holds anything that is not already public.
"""

import uuid
from datetime import datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Integer, SmallInteger, String, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, CreatedAtMixin, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import LOCALE_PATTERN, str_enum


class DocumentStatus(StrEnum):
    DRAFT = "draft"  # being written or changed; not used by the assistant
    APPROVED = "approved"  # checked by a second person; indexed
    ARCHIVED = "archived"  # no longer valid; kept for the record


# Heritage sections (museum storytelling) and the festival overview. A document with a section is shown on the
# visitor heritage / festival pages once approved, in addition to being searchable by the assistant.
HERITAGE_SECTIONS: tuple[str, ...] = (
    "history",
    "architecture",
    "exhibitions",
    "crafts",
    "artifacts",
    "textiles",
    "household",
)
DOCUMENT_SECTIONS: tuple[str, ...] = (*HERITAGE_SECTIONS, "festival")
SLUG_PATTERN = r"^[a-z0-9]+(-[a-z0-9]+)*$"


class ChunkKind(StrEnum):
    OVERVIEW = "overview"  # place: name, category, descriptions
    HISTORY = "history"
    VISIT = "visit"  # place: hours, prices, address, accessibility, contact (from structured fields)
    DOCUMENT = "document"


class KnowledgeDocument(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "knowledge_documents"
    __table_args__ = (
        CheckConstraint(f"locale ~ '{LOCALE_PATTERN}'", name="locale_format"),
        CheckConstraint("length(body) BETWEEN 1 AND 50000", name="body_length"),
        CheckConstraint(
            "section IS NULL OR section IN ({})".format(",".join(f"'{s}'" for s in DOCUMENT_SECTIONS)),
            name="section",
        ),
        CheckConstraint(f"series_slug IS NULL OR series_slug ~ '{SLUG_PATTERN}'", name="series_slug"),
        CheckConstraint("section IS DISTINCT FROM 'festival' OR series_slug IS NOT NULL", name="festival_series"),
        CheckConstraint("jsonb_typeof(highlights) = 'array'", name="highlights_array"),
    )

    title: Mapped[str] = mapped_column(String(200), nullable=False)
    locale: Mapped[str] = mapped_column(String(10), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    # Where the information comes from, shown to visitors with every answer that uses it.
    source_label: Mapped[str] = mapped_column(String(300), nullable=False)
    source_url: Mapped[str | None] = mapped_column(String(500))
    place_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("places.id", ondelete="SET NULL"), index=True)
    status: Mapped[DocumentStatus] = mapped_column(
        str_enum(DocumentStatus, "document_status"), nullable=False, default=DocumentStatus.DRAFT
    )
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    created_by_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    updated_by_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    approved_by_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # --- heritage metadata (all optional; plain assistant documents leave them empty) ---
    section: Mapped[str | None] = mapped_column(String(30))
    series_slug: Mapped[str | None] = mapped_column(String(120), index=True)  # festival the document describes
    import_key: Mapped[str | None] = mapped_column(String(120), unique=True)  # stable key of an imported draft
    source_pages: Mapped[str | None] = mapped_column(String(100))  # e.g. "pp. 16-17"
    rights_note: Mapped[str | None] = mapped_column(String(500))
    # Highlighted objects or facts: [{"title": "...", "detail": "...", "pages": "p. 115"}]
    highlights: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    sort_order: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0, server_default="0")


class KnowledgeChunk(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    __tablename__ = "knowledge_chunks"
    __table_args__ = (
        CheckConstraint("(place_id IS NULL) <> (document_id IS NULL)", name="one_source"),
        CheckConstraint(f"locale ~ '{LOCALE_PATTERN}'", name="locale_format"),
    )

    place_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("places.id", ondelete="CASCADE"), index=True)
    document_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("knowledge_documents.id", ondelete="CASCADE"), index=True
    )
    locale: Mapped[str] = mapped_column(String(10), nullable=False, index=True)
    kind: Mapped[ChunkKind] = mapped_column(str_enum(ChunkKind, "chunk_kind"), nullable=False)
    position: Mapped[int] = mapped_column(Integer, nullable=False, default=0)  # order within the source
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
