"""Municipal review of frozen versions and their published projections."""

import re
import unicodedata
import uuid
from urllib.parse import urlsplit

from sqlalchemy import Select, func, select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.core.auth import StaffPrincipal
from app.core.config import Settings
from app.core.errors import BusinessRuleError, ConflictError, NotFoundError
from app.models import (
    Business,
    BusinessAsset,
    BusinessReviewDecision,
    BusinessSubmission,
    BusinessSubmissionVersion,
    BusinessVersionContributor,
    Category,
    Place,
    User,
)
from app.models.business import BusinessStatus, SubmissionStatus
from app.models.enums import ContentStatus
from app.schemas.business_review import (
    DecisionOut,
    DuplicateOut,
    ListingDetail,
    ListingOut,
    PublicationAction,
    ReviewAction,
    ReviewDetail,
    ReviewItem,
    ReviewVersion,
    ReviewWrite,
)
from app.schemas.common import Page
from app.schemas.owner_business import BusinessDraft
from app.services.audit import record_audit
from app.services.business_access import require_business_review
from app.services.business_publication import project_business
from app.services.owner_business import asset_prefix, missing_business_fields
from app.services.public_content import distance_meters
from app.services.storage import get_private_storage

REVIEW_ACTIONS: dict[str, list[ReviewAction]] = {
    "submitted": ["begin-review"],
    "under_review": ["approve", "return", "reject"],
}
LISTING_ACTIONS: dict[str, list[PublicationAction]] = {
    "published": ["suspend", "unpublish"],
    "suspended": ["restore", "unpublish"],
    "unpublished": ["restore"],
}


def folded(value: str) -> str:
    return "".join(ch for ch in unicodedata.normalize("NFKD", value.casefold()) if not unicodedata.combining(ch))


def domain(value: str | None) -> str:
    try:
        return ((urlsplit(value).hostname or "").casefold().removeprefix("www.")) if value else ""
    except ValueError:
        return ""


def registration_key(value: str) -> str:
    return "".join(ch for ch in value.casefold() if ch.isalnum())


def item(request: BusinessSubmission, payload: dict) -> ReviewItem:
    return ReviewItem(
        id=request.id,
        business_id=request.business_id,
        name=payload.get("name", ""),
        category_id=payload.get("category_id"),
        status=request.status,
        revision=request.revision,
        submitted_at=request.submitted_at,
    )


class BusinessReviewService:
    def __init__(self, db: AsyncSession, settings: Settings, staff: StaffPrincipal) -> None:
        self.db, self.settings, self.staff = db, settings, staff

    async def _business(self, business_id: uuid.UUID, *, lock: bool = False) -> Business:
        query = select(Business).where(Business.id == business_id)
        if lock:
            query = query.with_for_update().execution_options(populate_existing=True)
        business = await self.db.scalar(query)
        if business is None:
            raise NotFoundError("Business not found.")
        return business

    async def _request(self, request_id: uuid.UUID, *, lock: bool = False) -> BusinessSubmission:
        query = select(BusinessSubmission).where(
            BusinessSubmission.id == request_id, BusinessSubmission.status != "draft"
        )
        if lock:
            query = query.with_for_update().execution_options(populate_existing=True)
        request = await self.db.scalar(query)
        if request is None:
            raise NotFoundError("Business request not found.")
        return request

    def _version_query(self, request_id: uuid.UUID) -> Select[BusinessSubmissionVersion]:
        return (
            select(BusinessSubmissionVersion)
            .where(BusinessSubmissionVersion.submission_id == request_id)
            .order_by(BusinessSubmissionVersion.revision.desc())
        )

    async def _current(self, request_id: uuid.UUID) -> BusinessSubmissionVersion:
        version = await self.db.scalar(self._version_query(request_id).limit(1))
        if version is None:
            raise ConflictError("This request has no frozen submission.", code="missing_business_snapshot")
        return version

    async def _approved(self, business: Business) -> BusinessSubmissionVersion | None:
        return (
            await self.db.get(BusinessSubmissionVersion, business.approved_version_id)
            if business.approved_version_id
            else None
        )

    async def _decisions(self, business: Business) -> list[DecisionOut]:
        rows = await self.db.scalars(
            select(BusinessReviewDecision)
            .where(BusinessReviewDecision.business_id == business.id)
            .order_by(BusinessReviewDecision.created_at.desc(), BusinessReviewDecision.id)
        )
        return [DecisionOut.model_validate(row) for row in rows]

    async def queue(
        self, status: str | None, category: uuid.UUID | None, search: str | None, page: int, size: int
    ) -> Page[ReviewItem]:
        version = (
            select(BusinessSubmissionVersion)
            .ext(distinct_on(BusinessSubmissionVersion.submission_id))
            .order_by(BusinessSubmissionVersion.submission_id, BusinessSubmissionVersion.revision.desc())
            .subquery()
        )
        query = select(BusinessSubmission, version.c.payload).join(
            version, version.c.submission_id == BusinessSubmission.id
        )
        query = query.where(BusinessSubmission.status != "draft")
        if status == "pending":
            query = query.where(BusinessSubmission.status.in_(("submitted", "under_review")))
        elif status:
            query = query.where(BusinessSubmission.status == status)
        if category:
            query = query.where(version.c.payload["category_id"].astext == str(category))
        if search:
            term = folded(search.strip())
            query = query.where(
                func.translate(func.lower(version.c.payload["name"].astext), "ëç", "ec").contains(term, autoescape=True)
            )
        count = await self.db.scalar(select(func.count()).select_from(query.subquery()))
        rows = await self.db.execute(
            query.order_by(BusinessSubmission.submitted_at.desc().nulls_last(), BusinessSubmission.id)
            .offset((page - 1) * size)
            .limit(size)
        )
        return Page[ReviewItem].build([item(request, payload) for request, payload in rows], count or 0, page, size)

    async def counts(self) -> dict[str, int]:
        rows = await self.db.execute(
            select(BusinessSubmission.status, func.count()).group_by(BusinessSubmission.status)
        )
        counts = {status: count for status, count in rows}
        return {
            "pending": counts.get("submitted", 0) + counts.get("under_review", 0),
            **{
                status: counts.get(status, 0)
                for status in ("submitted", "under_review", "returned", "approved", "rejected")
            },
            "suspended": int(
                await self.db.scalar(
                    select(func.count()).select_from(Business).where(Business.publication_status == "suspended")
                )
                or 0
            ),
        }

    async def _duplicates(self, business: Business, draft: BusinessDraft) -> list[DuplicateOut]:
        hits: list[DuplicateOut] = []
        name = re.sub(r"\W+", " ", folded(draft.name)).strip()
        website = domain(draft.website)
        identifier = registration_key(draft.registration_identifier)

        def signals(other_name: str, lat: float | None, lng: float | None, site: str | None) -> list[str]:
            matches = []
            if name and name == re.sub(r"\W+", " ", folded(other_name)).strip():
                matches.append("name")
            if website and website == domain(site):
                matches.append("website")
            if (
                lat is not None
                and lng is not None
                and draft.latitude is not None
                and draft.longitude is not None
                and distance_meters(draft.latitude, draft.longitude, lat, lng) <= 75
            ):
                matches.append("nearby")
            return matches

        for place in await self.db.scalars(select(Place).order_by(Place.slug)):
            if place.id == business.place_id:
                continue
            place_names = [text.name for text in place.translations]
            label = place_names[0] if place_names else place.slug
            matched = signals(label, float(place.latitude), float(place.longitude), place.website)
            if "name" not in matched and any("name" in signals(label, None, None, None) for label in place_names[1:]):
                matched.append("name")
            if matched:
                hits.append(DuplicateOut(name=label, slug=place.slug, signals=matched))

        latest = (
            select(BusinessSubmissionVersion)
            .ext(distinct_on(BusinessSubmissionVersion.submission_id))
            .order_by(BusinessSubmissionVersion.submission_id, BusinessSubmissionVersion.revision.desc())
            .subquery()
        )
        rows = await self.db.execute(
            select(BusinessSubmission.id, latest.c.payload)
            .join(latest, latest.c.submission_id == BusinessSubmission.id)
            .where(
                BusinessSubmission.business_id != business.id,
                BusinessSubmission.status.in_(("submitted", "under_review", "returned", "approved")),
            )
            .order_by(BusinessSubmission.id)
        )
        for request_id, payload in rows:
            other = BusinessDraft.model_validate(payload)
            matched = signals(other.name, other.latitude, other.longitude, other.website)
            if identifier and identifier == registration_key(other.registration_identifier):
                matched.append("registration_identifier")
            if matched:
                hits.append(DuplicateOut(name=other.name, request_id=request_id, signals=matched))
        return sorted(hits, key=lambda hit: (-len(hit.signals), hit.name, hit.slug or str(hit.request_id)))[:30]

    async def _listing(self, business: Business, approved: BusinessSubmissionVersion) -> ListingOut:
        place = await self.db.get(Place, business.place_id)
        if place is None:
            raise NotFoundError("Approved place not found.")
        return ListingOut(
            id=business.id,
            slug=place.slug,
            name=approved.payload["name"],
            publication_status=business.publication_status,
            revision=business.revision,
        )

    async def detail(self, request_id: uuid.UUID) -> ReviewDetail:
        request = await self._request(request_id)
        business = await self._business(request.business_id)
        versions = list(await self.db.scalars(self._version_query(request.id)))
        if not versions:
            raise ConflictError("This request has no frozen submission.", code="missing_business_snapshot")
        version = versions[0]
        draft = BusinessDraft.model_validate(version.payload)
        approved = await self._approved(business)
        old = BusinessDraft.model_validate(approved.payload) if approved else None
        changed = [key for key, value in version.payload.items() if not approved or value != approved.payload.get(key)]
        return ReviewDetail(
            **item(request, version.payload).model_dump(),
            proposed=draft,
            approved=old,
            changed_fields=changed,
            owner_contact=version.owner_contact,
            current_version_id=version.id,
            versions=[
                ReviewVersion(
                    id=v.id,
                    revision=v.revision,
                    submitted_at=v.created_at,
                    draft=BusinessDraft.model_validate(v.payload),
                    owner_contact=v.owner_contact,
                )
                for v in versions
            ],
            decisions=await self._decisions(business),
            duplicates=await self._duplicates(business, draft),
            listing=await self._listing(business, approved) if approved else None,
            allowed_actions=REVIEW_ACTIONS.get(request.status, []) if self.settings.business_workflow_enabled else [],
        )

    async def listings(self, page: int, size: int) -> Page[ListingOut]:
        query = select(Business).where(Business.approved_version_id.is_not(None))
        count = await self.db.scalar(select(func.count()).select_from(query.subquery()))
        items = []
        for business in await self.db.scalars(
            query.order_by(Business.updated_at.desc(), Business.id).offset((page - 1) * size).limit(size)
        ):
            approved = await self._approved(business)
            if approved is None:
                raise ConflictError("Approved version not found.")
            items.append(await self._listing(business, approved))
        return Page[ListingOut].build(items, count or 0, page, size)

    async def listing(self, business_id: uuid.UUID) -> ListingDetail:
        business = await self._business(business_id)
        approved = await self._approved(business)
        if approved is None:
            raise NotFoundError("Approved business not found.")
        requests = await self.db.scalars(
            select(BusinessSubmission)
            .where(BusinessSubmission.business_id == business.id, BusinessSubmission.status != "draft")
            .order_by(BusinessSubmission.submitted_at.desc().nulls_last())
        )
        return ListingDetail(
            **(await self._listing(business, approved)).model_dump(),
            approved=BusinessDraft.model_validate(approved.payload),
            decisions=await self._decisions(business),
            requests=[item(request, (await self._current(request.id)).payload) for request in requests],
            allowed_actions=LISTING_ACTIONS[business.publication_status]
            if self.settings.business_workflow_enabled
            else [],
        )

    async def _authorize(self, business: Business, version: BusinessSubmissionVersion, body: ReviewWrite) -> None:
        contributors = await self.db.scalars(
            select(BusinessVersionContributor.staff_id).where(BusinessVersionContributor.version_id == version.id)
        )
        await require_business_review(self.db, self.settings, self.staff, business, list(contributors))
        if not body.conflict_attested:
            raise BusinessRuleError(
                "Confirm that you have no conflict of interest.", code="business_conflict_attestation_required"
            )

    def _record(self, business: Business, version: BusinessSubmissionVersion, action: str, body: ReviewWrite) -> None:
        decision_id = uuid.uuid4()
        self.db.add(
            BusinessReviewDecision(
                id=decision_id,
                business_id=business.id,
                submission_id=version.submission_id,
                version_id=version.id,
                reviewer_id=self.staff.user.id,
                action=action,
                publication_status=business.publication_status,
                note=body.note or None,
                verification_reference=body.verification_reference or None,
            )
        )
        record_audit(
            self.db,
            action=f"business.{action}",
            entity_type="business_submission",
            entity_id=version.submission_id,
            user_id=self.staff.user.id,
            details={
                "decision_id": str(decision_id),
                "version_id": str(version.id),
                "business_id": str(business.id),
                "publication_status": business.publication_status,
            },
        )

    async def _verified(
        self, business: Business, version: BusinessSubmissionVersion
    ) -> tuple[BusinessDraft, dict[BusinessAsset, int]]:
        draft = BusinessDraft.model_validate(version.payload)
        if version.schema_version != 1 or missing_business_fields(self.settings, draft):
            raise BusinessRuleError("The frozen proposal is incomplete.", code="incomplete_business_submission")
        owner = await self.db.get(User, business.owner_id)
        if (
            owner is None
            or not owner.is_active
            or owner.email_verified_at is None
            or version.owner_contact.get("email") != owner.email
        ):
            raise BusinessRuleError("The owner email must be verified.", code="owner_email_unverified")
        category = await self.db.get(Category, draft.category_id) if draft.category_id else None
        if (
            category is None
            or not category.is_active
            or not {"sq", "en"} <= {text.locale for text in category.translations}
            or (self.settings.business_category_slugs and category.slug not in self.settings.business_category_slugs)
        ):
            raise BusinessRuleError("The category is unavailable.", code="invalid_business_category")
        if not draft.photos or draft.primary_photo_id not in {photo.id for photo in draft.photos}:
            raise BusinessRuleError("Choose a main photo.", code="invalid_business_photos")
        sizes = {}
        storage = get_private_storage(self.settings)
        for photo in draft.photos:
            asset = await self.db.get(BusinessAsset, photo.id)
            if asset is None or asset.business_id != business.id:
                raise BusinessRuleError("A photo is unavailable.", code="business_photo_not_found")
            try:
                for variant in ("sm", "md", "lg"):
                    size = len(
                        await run_in_threadpool(storage.read, f"{asset_prefix(business.id, asset.id)}/{variant}.webp")
                    )
                    if not size:
                        raise FileNotFoundError
            except FileNotFoundError:
                raise BusinessRuleError("A photo is unavailable.", code="business_photo_not_found") from None
            sizes[asset] = size
        return draft, sizes

    async def review(self, request_id: uuid.UUID, action: ReviewAction, body: ReviewWrite) -> ReviewDetail:
        original = await self._request(request_id)
        business = await self._business(original.business_id, lock=True)
        request = await self._request(request_id, lock=True)
        if body.revision != request.revision or action not in REVIEW_ACTIONS.get(request.status, []):
            raise ConflictError("The request has changed or the action is unavailable.", code="stale_business_revision")
        version = await self._current(request.id)
        await self._authorize(business, version, body)
        if action in ("return", "reject") and not body.note:
            raise BusinessRuleError("A reason is required.", code="business_review_note_required")
        if action == "approve":
            if request.base_version_id != business.approved_version_id:
                raise ConflictError("The approved version has changed.", code="stale_business_revision")
            if not body.verification_reference or body.visit_duration_minutes is None:
                raise BusinessRuleError(
                    "Record the verification reference and visit duration.", code="business_verification_required"
                )
            draft, photos = await self._verified(business, version)
            publish = business.approved_version_id is None or business.publication_status == "published"
            place = await project_business(
                self.db, business, draft, photos, self.staff.user.id, body.visit_duration_minutes, publish=publish
            )
            if publish:
                business.publication_status = "published"
            business.place_id, business.approved_version_id = place.id, version.id
            business.revision += 1
        statuses: dict[str, SubmissionStatus] = {
            "begin-review": "under_review",
            "approve": "approved",
            "return": "returned",
            "reject": "rejected",
        }
        request.status = statuses[action]
        request.revision += 1
        request.owner_feedback = body.note if action in ("return", "reject") else None
        self._record(business, version, action, body)
        await self.db.commit()
        return await self.detail(request.id)

    async def publication(self, business_id: uuid.UUID, action: PublicationAction, body: ReviewWrite) -> ListingDetail:
        business = await self._business(business_id, lock=True)
        version = await self._approved(business)
        if version is None or business.place_id is None:
            raise NotFoundError("Approved business not found.")
        if body.revision != business.revision or action not in LISTING_ACTIONS[business.publication_status]:
            raise ConflictError("The listing has changed or the action is unavailable.", code="stale_business_revision")
        await self._authorize(business, version, body)
        if not body.note:
            raise BusinessRuleError("A reason is required.", code="business_review_note_required")
        place = await self.db.get(Place, business.place_id)
        if place is None:
            raise NotFoundError("Approved place not found.")
        if action == "restore":
            await self._verified(business, version)
        states: dict[str, BusinessStatus] = {"suspend": "suspended", "unpublish": "unpublished", "restore": "published"}
        business.publication_status = states[action]
        business.revision += 1
        place.status = ContentStatus.PUBLISHED if action == "restore" else ContentStatus.ARCHIVED
        self._record(business, version, action, body)
        await self.db.commit()
        return await self.listing(business.id)

    async def preview(self, request_id: uuid.UUID, asset_id: uuid.UUID, variant: str) -> bytes:
        request = await self._request(request_id)
        versions = await self.db.scalars(self._version_query(request.id))
        if not any(any(p["id"] == str(asset_id) for p in version.payload.get("photos", [])) for version in versions):
            raise NotFoundError("Photo not found.")
        try:
            return await run_in_threadpool(
                get_private_storage(self.settings).read, f"{asset_prefix(request.business_id, asset_id)}/{variant}.webp"
            )
        except FileNotFoundError:
            raise NotFoundError("Photo not found.") from None
