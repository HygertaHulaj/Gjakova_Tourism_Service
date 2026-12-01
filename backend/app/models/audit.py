"""Append-only audit trail of administrative changes (written by services from Phase 4 on).

`details` holds non-sensitive metadata only (ids, changed field names, status transitions).
Never passwords, tokens or personal data beyond the acting user's id.
"""

import uuid
from typing import Any

from sqlalchemy import ForeignKey, Index, String, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, CreatedAtMixin, UUIDPrimaryKeyMixin


class AuditLog(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("ix_audit_logs_entity", "entity_type", "entity_id"),
        Index("ix_audit_logs_created_at", "created_at"),
    )

    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    action: Mapped[str] = mapped_column(String(64), nullable=False)  # e.g. place.publish, qr.deactivate
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)  # no FK: the entity may be deleted later
    # The column is named "metadata"; the attribute can't be (reserved by Declarative).
    details: Mapped[dict[str, Any] | None] = mapped_column("metadata", JSONB)
