"""Separate business owner sessions and single-use account tokens."""

import uuid
from datetime import datetime
from typing import Literal

from sqlalchemy import CheckConstraint, DateTime, ForeignKeyConstraint, Index, String, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, CreatedAtMixin, UUIDPrimaryKeyMixin
from app.models.user import User

OwnerTokenPurpose = Literal["verify_email", "reset_password"]


class OwnerSession(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    __tablename__ = "owner_sessions"
    __table_args__ = (
        CheckConstraint("account_kind = 'owner'", name="owner_only"),
        CheckConstraint("char_length(token_hash) = 64", name="token_hash_sha256"),
        CheckConstraint("char_length(csrf_hash) = 64", name="csrf_hash_sha256"),
        CheckConstraint("expires_at > created_at", name="expires_after_created"),
        ForeignKeyConstraint(["user_id", "account_kind"], ["users.id", "users.account_kind"], ondelete="CASCADE"),
        Index("ix_owner_sessions_user_active", "user_id", postgresql_where=text("revoked_at IS NULL")),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
    account_kind: Mapped[str] = mapped_column(String(10), server_default="owner", nullable=False)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    csrf_hash: Mapped[str] = mapped_column(String(64))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    user: Mapped[User] = relationship(lazy="joined")


class OwnerAccountToken(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    __tablename__ = "owner_account_tokens"
    __table_args__ = (
        CheckConstraint("account_kind = 'owner'", name="owner_only"),
        CheckConstraint("purpose IN ('verify_email', 'reset_password')", name="purpose"),
        CheckConstraint("char_length(token_hash) = 64", name="token_hash_sha256"),
        CheckConstraint("expires_at > created_at", name="expires_after_created"),
        ForeignKeyConstraint(["user_id", "account_kind"], ["users.id", "users.account_kind"], ondelete="CASCADE"),
        Index(
            "uq_owner_account_tokens_unconsumed",
            "user_id",
            "purpose",
            unique=True,
            postgresql_where=text("consumed_at IS NULL"),
        ),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(index=True)
    account_kind: Mapped[str] = mapped_column(String(10), server_default="owner", nullable=False)
    purpose: Mapped[OwnerTokenPurpose] = mapped_column(String(20))
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
