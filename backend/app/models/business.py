"""Ownership, request identity and recorded reviewer conflicts."""

import uuid
from datetime import datetime
from typing import Any, Literal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, CreatedAtMixin, TimestampMixin, UUIDPrimaryKeyMixin

BusinessStatus = Literal["unpublished", "published", "suspended"]
SubmissionStatus = Literal["draft", "submitted", "under_review", "returned", "approved", "rejected"]
OPEN_SUBMISSIONS = "status IN ('draft', 'submitted', 'under_review', 'returned')"


class Business(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "businesses"
    __table_args__ = (
        CheckConstraint("publication_status IN ('unpublished', 'published', 'suspended')", name="publication_status"),
        CheckConstraint(
            "publication_status = 'unpublished' OR (place_id IS NOT NULL AND approved_version_id IS NOT NULL)",
            name="publication_has_approval",
        ),
        CheckConstraint("revision > 0", name="revision_positive"),
        CheckConstraint("place_id IS NULL OR approved_version_id IS NOT NULL", name="place_has_approval"),
        CheckConstraint("approved_version_id IS NULL OR place_id IS NOT NULL", name="approval_has_place"),
        CheckConstraint("owner_kind = 'owner'", name="owner_only"),
        ForeignKeyConstraint(["owner_id", "owner_kind"], ["users.id", "users.account_kind"], ondelete="RESTRICT"),
    )

    owner_id: Mapped[uuid.UUID] = mapped_column(index=True)
    owner_kind: Mapped[str] = mapped_column(String(10), server_default="owner", nullable=False)
    publication_status: Mapped[BusinessStatus] = mapped_column(
        String(20), default="unpublished", server_default="unpublished", index=True
    )
    revision: Mapped[int] = mapped_column(default=1, server_default="1")
    approved_version_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("business_submission_versions.id", ondelete="RESTRICT", use_alter=True)
    )
    place_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("places.id", ondelete="RESTRICT"), unique=True)


class BusinessSubmission(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "business_submissions"
    __table_args__ = (
        CheckConstraint(
            "status IN ('draft', 'submitted', 'under_review', 'returned', 'approved', 'rejected')", name="status"
        ),
        CheckConstraint("revision > 0", name="revision_positive"),
        Index("uq_business_submissions_open", "business_id", unique=True, postgresql_where=text(OPEN_SUBMISSIONS)),
        Index("ix_business_submissions_queue", "status", "category_id", "submitted_at"),
    )

    status: Mapped[SubmissionStatus] = mapped_column(
        String(20), nullable=False, default="draft", server_default="draft"
    )
    revision: Mapped[int] = mapped_column(nullable=False, default=1, server_default="1")
    draft: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict, server_default="{}")
    category_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("categories.id", ondelete="RESTRICT"))
    base_version_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("business_submission_versions.id", ondelete="RESTRICT", use_alter=True)
    )
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    owner_feedback: Mapped[str | None] = mapped_column(Text)

    business_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("businesses.id", ondelete="RESTRICT"), index=True)


class BusinessSubmissionVersion(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    __tablename__ = "business_submission_versions"
    __table_args__ = (
        UniqueConstraint("submission_id", "revision"),
        CheckConstraint("revision > 0 AND schema_version > 0", name="versions_positive"),
    )

    submission_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("business_submissions.id", ondelete="RESTRICT"))
    revision: Mapped[int]
    schema_version: Mapped[int] = mapped_column(default=1, server_default="1")
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB)
    owner_contact: Mapped[dict[str, Any]] = mapped_column(JSONB)


class BusinessAsset(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    __tablename__ = "business_assets"
    __table_args__ = (CheckConstraint("width > 0 AND height > 0", name="positive_dimensions"),)

    business_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("businesses.id", ondelete="RESTRICT"), index=True)
    width: Mapped[int]
    height: Mapped[int]


class BusinessReviewConflict(CreatedAtMixin, Base):
    __tablename__ = "business_review_conflicts"
    __table_args__ = (
        CheckConstraint("owner_kind = 'owner'", name="owner_only"),
        CheckConstraint("staff_kind = 'staff'", name="staff_only"),
        ForeignKeyConstraint(["owner_id", "owner_kind"], ["users.id", "users.account_kind"], ondelete="RESTRICT"),
        ForeignKeyConstraint(["staff_id", "staff_kind"], ["users.id", "users.account_kind"], ondelete="RESTRICT"),
    )

    owner_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    staff_id: Mapped[uuid.UUID] = mapped_column(primary_key=True, index=True)
    owner_kind: Mapped[str] = mapped_column(String(10), server_default="owner", nullable=False)
    staff_kind: Mapped[str] = mapped_column(String(10), server_default="staff", nullable=False)


class BusinessVersionContributor(Base):
    __tablename__ = "business_version_contributors"

    version_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("business_submission_versions.id", ondelete="RESTRICT"), primary_key=True
    )
    staff_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), primary_key=True)


class BusinessReviewDecision(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    __tablename__ = "business_review_decisions"
    __table_args__ = (
        CheckConstraint(
            "action IN ('begin-review', 'approve', 'return', 'reject', 'suspend', 'unpublish', 'restore')",
            name="action",
        ),
        CheckConstraint("publication_status IN ('unpublished', 'published', 'suspended')", name="publication_status"),
    )

    business_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("businesses.id", ondelete="RESTRICT"), index=True)
    submission_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("business_submissions.id", ondelete="RESTRICT"), index=True
    )
    version_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("business_submission_versions.id", ondelete="RESTRICT"))
    reviewer_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    action: Mapped[str] = mapped_column(String(15))
    publication_status: Mapped[BusinessStatus] = mapped_column(String(20))
    note: Mapped[str | None] = mapped_column(Text)
    verification_reference: Mapped[str | None] = mapped_column(String(500))
