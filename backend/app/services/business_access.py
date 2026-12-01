"""Permission and ownership checks to use at the business workflow boundary."""

import uuid
from collections.abc import Collection

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import StaffPrincipal
from app.core.config import Settings
from app.core.errors import ForbiddenError, NotFoundError
from app.core.permissions import BUSINESSES_REVIEW, EVENTS_REVIEW
from app.models import Business, BusinessReviewConflict, BusinessSubmission, OwnerSession


async def owned_business(
    db: AsyncSession, owner: OwnerSession, business_id: uuid.UUID, *, lock: bool = False
) -> Business:
    query = select(Business).where(Business.id == business_id, Business.owner_id == owner.user_id)
    if lock:
        query = query.with_for_update(of=Business).execution_options(populate_existing=True)
    business = await db.scalar(query)
    if business is None:
        raise NotFoundError("Business not found.", code="business_not_found")
    return business


async def owned_submission(
    db: AsyncSession, owner: OwnerSession, submission_id: uuid.UUID, *, lock: bool = False
) -> BusinessSubmission:
    query = (
        select(BusinessSubmission)
        .join(Business, Business.id == BusinessSubmission.business_id)
        .where(BusinessSubmission.id == submission_id, Business.owner_id == owner.user_id)
    )
    if lock:
        query = query.with_for_update(of=BusinessSubmission).execution_options(populate_existing=True)
    submission = await db.scalar(query)
    if submission is None:
        raise NotFoundError("Submission not found.", code="business_submission_not_found")
    return submission


def require_independent_review(staff: StaffPrincipal, permission: str, contributors: Collection[uuid.UUID]) -> None:
    if staff.user.account_kind != "staff" or staff.user.must_change_password or not staff.can(permission):
        raise ForbiddenError("You do not have permission to review this request.", code="insufficient_permission")
    if staff.user.id in contributors:
        raise ForbiddenError("Another officer must review this request.", code="review_conflict")


async def require_business_review(
    db: AsyncSession, settings: Settings, staff: StaffPrincipal, business: Business, contributors: Collection[uuid.UUID]
) -> None:
    require_independent_review(staff, BUSINESSES_REVIEW, {*contributors, business.owner_id})
    if not settings.business_workflow_enabled:
        raise ForbiddenError("Business review is disabled.", code="business_workflow_disabled")
    if await db.get(BusinessReviewConflict, (business.owner_id, staff.user.id)) is not None:
        raise ForbiddenError("Another officer must review this request.", code="review_conflict")


def require_event_review(staff: StaffPrincipal, contributors: Collection[uuid.UUID]) -> None:
    require_independent_review(staff, EVENTS_REVIEW, contributors)
