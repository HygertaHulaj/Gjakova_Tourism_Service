"""Staff-only register of received source material and the items it raised for municipal review."""

import uuid
from datetime import date, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.core.auth import StaffPrincipal, require_any_permission, require_permission
from app.core.dependencies import DbSession
from app.core.errors import NotFoundError
from app.core.permissions import PLACES_EDIT, PLACES_REVIEW
from app.models import ContentReviewItem, ContentSource, Place, PlaceTranslation
from app.schemas.common import ERROR_RESPONSES
from app.services.audit import record_audit
from app.services.auth_service import utcnow

router = APIRouter(prefix="/admin/content-review", tags=["admin: content review"], responses=ERROR_RESPONSES)
Reader = Annotated[StaffPrincipal, Depends(require_any_permission(PLACES_EDIT, PLACES_REVIEW))]
Reviewer = Annotated[StaffPrincipal, Depends(require_permission(PLACES_REVIEW))]


class SourceOut(BaseModel):
    id: uuid.UUID
    kind: str
    title: str
    filename: str | None
    sha256: str | None
    provider: str
    received_on: date | None
    rights_status: str
    notes: str | None


class ReviewItemOut(BaseModel):
    id: uuid.UUID
    kind: str
    field: str | None
    message: str
    current_value: str | None
    proposed_value: str | None
    status: str
    place_id: uuid.UUID | None
    place_slug: str | None
    place_name: str | None
    source_title: str | None
    resolution_note: str | None
    resolved_at: datetime | None
    created_at: datetime


class ReviewOverview(BaseModel):
    sources: list[SourceOut]
    items: list[ReviewItemOut]


class ResolveIn(BaseModel):
    action: Literal["resolve", "dismiss", "reopen"]
    note: str | None = Field(default=None, max_length=2000)


async def _item_out(db: DbSession, item: ContentReviewItem) -> ReviewItemOut:
    slug = name = source_title = None
    if item.place_id:
        slug = await db.scalar(select(Place.slug).where(Place.id == item.place_id))
        name = await db.scalar(
            select(PlaceTranslation.name)
            .where(PlaceTranslation.place_id == item.place_id)
            .order_by(PlaceTranslation.locale.desc())  # "sq" before "en"
            .limit(1)
        )
    if item.source_id:
        source_title = await db.scalar(select(ContentSource.title).where(ContentSource.id == item.source_id))
    return ReviewItemOut(
        id=item.id, kind=item.kind, field=item.field, message=item.message, current_value=item.current_value,
        proposed_value=item.proposed_value, status=item.status, place_id=item.place_id, place_slug=slug,
        place_name=name, source_title=source_title, resolution_note=item.resolution_note,
        resolved_at=item.resolved_at, created_at=item.created_at,
    )  # fmt: skip


@router.get("", response_model=ReviewOverview, summary="Received sources and open/closed review items")
async def overview(
    _: Reader,
    db: DbSession,
    status: Annotated[Literal["open", "resolved", "dismissed"] | None, Query()] = None,
) -> ReviewOverview:
    sources = (await db.scalars(select(ContentSource).order_by(ContentSource.kind, ContentSource.title))).all()
    query = select(ContentReviewItem).order_by(ContentReviewItem.status, ContentReviewItem.created_at)
    if status:
        query = query.where(ContentReviewItem.status == status)
    items = [await _item_out(db, item) for item in (await db.scalars(query)).all()]
    return ReviewOverview(
        sources=[
            SourceOut(
                id=s.id,
                kind=s.kind,
                title=s.title,
                filename=s.filename,
                sha256=s.sha256,
                provider=s.provider,
                received_on=s.received_on,
                rights_status=s.rights_status,
                notes=s.notes,
            )
            for s in sources
        ],
        items=items,
    )


@router.post("/{item_id}", response_model=ReviewItemOut, summary="Resolve, dismiss or reopen a review item")
async def resolve(item_id: uuid.UUID, body: ResolveIn, staff: Reviewer, db: DbSession) -> ReviewItemOut:
    item = await db.get(ContentReviewItem, item_id)
    if item is None:
        raise NotFoundError("Review item not found.", code="review_item_not_found")
    before = item.status
    item.status = {"resolve": "resolved", "dismiss": "dismissed", "reopen": "open"}[body.action]
    item.resolution_note = (body.note or "").strip() or None if body.action != "reopen" else None
    item.resolved_by_id, item.resolved_at = (None, None) if body.action == "reopen" else (staff.user.id, utcnow())
    record_audit(
        db, action=f"content_review.{body.action}", entity_type="content_review_item", entity_id=item.id,
        user_id=staff.user.id, details={"from": before, "to": item.status},
    )  # fmt: skip
    await db.commit()
    await db.refresh(item)
    return await _item_out(db, item)
