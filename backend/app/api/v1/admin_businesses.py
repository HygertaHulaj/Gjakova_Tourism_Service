"""Municipal-only business review and publication controls."""

import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Response

from app.core.auth import StaffPrincipal, require_permission
from app.core.dependencies import AppSettings, DbSession
from app.core.permissions import BUSINESSES_REVIEW
from app.schemas.business_review import (
    ListingDetail,
    ListingOut,
    PublicationAction,
    ReviewAction,
    ReviewDetail,
    ReviewItem,
    ReviewWrite,
)
from app.schemas.common import Page
from app.services.business_review import BusinessReviewService

router = APIRouter(prefix="/admin", tags=["admin: businesses"])
Reviewer = Annotated[StaffPrincipal, Depends(require_permission(BUSINESSES_REVIEW))]
QueueStatus = Literal["pending", "submitted", "under_review", "returned", "approved", "rejected"]
PageNumber = Annotated[int, Query(ge=1, le=1000)]
PageSize = Annotated[int, Query(ge=1, le=100)]


def review_service(db: DbSession, settings: AppSettings, staff: Reviewer) -> BusinessReviewService:
    return BusinessReviewService(db, settings, staff)


Service = Annotated[BusinessReviewService, Depends(review_service)]


@router.get("/business-requests")
async def queue(
    service: Service,
    status: QueueStatus | None = None,
    category: uuid.UUID | None = None,
    q: Annotated[str | None, Query(max_length=100)] = None,
    page: PageNumber = 1,
    size: PageSize = 20,
) -> Page[ReviewItem]:
    return await service.queue(status, category, q, page, size)


@router.get("/business-requests/counts")
async def counts(service: Service) -> dict[str, int]:
    return await service.counts()


@router.get("/business-requests/{request_id}")
async def request_detail(request_id: uuid.UUID, service: Service) -> ReviewDetail:
    return await service.detail(request_id)


@router.post("/business-requests/{request_id}/actions/{action}")
async def review(request_id: uuid.UUID, action: ReviewAction, body: ReviewWrite, service: Service) -> ReviewDetail:
    return await service.review(request_id, action, body)


@router.get("/business-requests/{request_id}/assets/{asset_id}")
async def preview(
    request_id: uuid.UUID, asset_id: uuid.UUID, service: Service, variant: Literal["sm", "md", "lg"] = "md"
) -> Response:
    return Response(
        await service.preview(request_id, asset_id, variant),
        media_type="image/webp",
        headers={"X-Content-Type-Options": "nosniff"},
    )


@router.get("/businesses")
async def businesses(service: Service, page: PageNumber = 1, size: PageSize = 20) -> Page[ListingOut]:
    return await service.listings(page, size)


@router.get("/businesses/{business_id}")
async def business(business_id: uuid.UUID, service: Service) -> ListingDetail:
    return await service.listing(business_id)


@router.post("/businesses/{business_id}/actions/{action}")
async def publication(
    business_id: uuid.UUID, action: PublicationAction, body: ReviewWrite, service: Service
) -> ListingDetail:
    return await service.publication(business_id, action, body)
