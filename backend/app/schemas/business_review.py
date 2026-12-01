"""Municipal business review contracts."""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.models.business import BusinessStatus, SubmissionStatus
from app.schemas.owner_business import BusinessDraft

ReviewAction = Literal["begin-review", "approve", "return", "reject"]
PublicationAction = Literal["suspend", "unpublish", "restore"]


class ReviewWrite(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    revision: int = Field(ge=1)
    note: str | None = Field(default=None, max_length=2000)
    conflict_attested: bool = False
    verification_reference: str | None = Field(default=None, max_length=500)
    visit_duration_minutes: int | None = Field(default=None, ge=5, le=600)


class DecisionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    action: str
    reviewer_id: uuid.UUID
    submission_id: uuid.UUID
    version_id: uuid.UUID
    created_at: datetime
    publication_status: BusinessStatus
    note: str | None
    verification_reference: str | None


class ReviewItem(BaseModel):
    id: uuid.UUID
    business_id: uuid.UUID
    name: str
    category_id: uuid.UUID | None
    status: SubmissionStatus
    revision: int
    submitted_at: datetime | None


class DuplicateOut(BaseModel):
    name: str
    slug: str | None = None
    request_id: uuid.UUID | None = None
    signals: list[str]


class ReviewVersion(BaseModel):
    id: uuid.UUID
    revision: int
    submitted_at: datetime
    draft: BusinessDraft
    owner_contact: dict[str, str | None]


class ListingOut(BaseModel):
    id: uuid.UUID
    slug: str
    name: str
    publication_status: BusinessStatus
    revision: int


class ReviewDetail(ReviewItem):
    proposed: BusinessDraft
    approved: BusinessDraft | None
    current_version_id: uuid.UUID
    changed_fields: list[str]
    owner_contact: dict[str, str | None]
    versions: list[ReviewVersion]
    decisions: list[DecisionOut]
    duplicates: list[DuplicateOut]
    listing: ListingOut | None
    allowed_actions: list[ReviewAction]


class ListingDetail(ListingOut):
    approved: BusinessDraft
    requests: list[ReviewItem]
    decisions: list[DecisionOut]
    allowed_actions: list[PublicationAction]
