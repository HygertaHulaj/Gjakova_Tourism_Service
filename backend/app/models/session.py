"""Server-side staff sessions (ADR-28).

The browser holds an opaque random token in an httpOnly cookie; the database holds only its SHA-256 hash, the
hash of the session's CSRF token, and the session's lifetime. Revoking a row ends the session immediately.
"""

import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, CreatedAtMixin, UUIDPrimaryKeyMixin
from app.models.user import User


class StaffSession(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    __tablename__ = "staff_sessions"
    __table_args__ = (
        CheckConstraint("char_length(token_hash) = 64", name="token_hash_sha256"),
        CheckConstraint("char_length(csrf_hash) = 64", name="csrf_hash_sha256"),
        CheckConstraint("expires_at > created_at", name="expires_after_created"),
        # Active-session lookups per user (revoke all on password change / deactivation).
        Index("ix_staff_sessions_user_active", "user_id", postgresql_where=text("revoked_at IS NULL")),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    csrf_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)  # absolute limit
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)  # idle limit
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    user_agent: Mapped[str | None] = mapped_column(String(200))  # shown to the user in "active sessions" later

    user: Mapped[User] = relationship(lazy="joined")
