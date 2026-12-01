"""Private owner proposals. This service never writes the public place projection."""

import logging
import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.core.config import Settings
from app.core.errors import BusinessRuleError, ConflictError, ForbiddenError, NotFoundError
from app.models import Business, BusinessAsset, BusinessSubmission, BusinessSubmissionVersion, Category, OwnerSession
from app.models.enums import OpeningHoursMode
from app.schemas.admin_places import CategoryOption
from app.schemas.common import Page
from app.schemas.owner_business import (
    MAX_PHOTOS,
    BusinessDetail,
    BusinessDraft,
    BusinessOptions,
    BusinessPhoto,
    BusinessSummary,
    SubmissionDetail,
    SubmissionSummary,
    SubmissionVersion,
)
from app.services.auth_service import utcnow
from app.services.business_access import owned_business, owned_submission
from app.services.images import ProcessedImage
from app.services.storage import get_private_storage

EDITABLE = {"draft", "returned"}
OPEN = EDITABLE | {"submitted", "under_review"}
MAX_ASSETS_PER_BUSINESS = 64
logger = logging.getLogger(__name__)


def image_limit(settings: Settings) -> int:
    return min(settings.max_image_mb, 8) * 1024 * 1024


def snapshot(row: BusinessSubmissionVersion) -> SubmissionVersion:
    return SubmissionVersion(
        id=row.id, revision=row.revision, created_at=row.created_at, draft=BusinessDraft.model_validate(row.payload)
    )


def asset_prefix(business_id: uuid.UUID, asset_id: uuid.UUID) -> str:
    return f"owner-assets/{business_id}/{asset_id}"


def missing_business_fields(settings: Settings, draft: BusinessDraft) -> list[str]:
    fields = {
        "name": bool(draft.name),
        "category": draft.category_id is not None,
        "sq": bool(draft.sq.short_description and draft.sq.description),
        "en": bool(draft.en.short_description and draft.en.description),
        "address": bool(draft.address),
        "location": draft.latitude is not None and draft.longitude is not None,
        "phone": bool(draft.phone),
        "publicEmail": draft.public_email is not None,
        "hours": draft.hours.mode != OpeningHoursMode.UNKNOWN,
        "photos": draft.primary_photo_id is not None and all(p.credit and p.rights_confirmed for p in draft.photos),
        "declaration": draft.owner_declaration,
        "registrationId": not settings.business_registration_number_required or bool(draft.registration_identifier),
    }
    return [field for field, valid in fields.items() if not valid]


class OwnerBusinessService:
    def __init__(self, db: AsyncSession, settings: Settings, owner: OwnerSession) -> None:
        self.db = db
        self.settings = settings
        self.owner = owner

    async def options(self) -> BusinessOptions:
        query = select(Category).where(Category.is_active.is_(True)).order_by(Category.sort_order, Category.slug)
        if self.settings.business_category_slugs:
            query = query.where(Category.slug.in_(self.settings.business_category_slugs))
        options: list[CategoryOption] = []
        for category in await self.db.scalars(query):
            names = {item.locale: item.name for item in category.translations}
            if "sq" in names and "en" in names:
                options.append(
                    CategoryOption(id=category.id, slug=category.slug, name_sq=names["sq"], name_en=names["en"])
                )
        return BusinessOptions(
            categories=options,
            registration_number_required=self.settings.business_registration_number_required,
            max_image_bytes=image_limit(self.settings),
            max_photos=MAX_PHOTOS,
        )

    async def _category_allowed(self, draft: BusinessDraft) -> None:
        if draft.category_id is not None and not any(
            category.id == draft.category_id for category in (await self.options()).categories
        ):
            raise BusinessRuleError("Choose an available category.", code="invalid_business_category")

    async def _requests(self, business_ids: list[uuid.UUID]) -> dict[uuid.UUID, list[BusinessSubmission]]:
        grouped: dict[uuid.UUID, list[BusinessSubmission]] = {}
        if business_ids:
            query = (
                select(BusinessSubmission)
                .where(BusinessSubmission.business_id.in_(business_ids))
                .order_by(BusinessSubmission.created_at.desc(), BusinessSubmission.id.desc())
            )
            for item in await self.db.scalars(query):
                grouped.setdefault(item.business_id, []).append(item)
        return grouped

    def _summary(self, business: Business, requests: list[BusinessSubmission]) -> BusinessSummary:
        latest = requests[0] if requests else None
        return BusinessSummary(
            id=business.id,
            name=str(latest.draft.get("name", "")) if latest else "",
            latest=SubmissionSummary.model_validate(latest) if latest else None,
            has_approved_listing=business.approved_version_id is not None,
        )

    async def list_businesses(self, page: int, size: int) -> Page[BusinessSummary]:
        owner_filter = Business.owner_id == self.owner.user_id
        total = await self.db.scalar(select(func.count()).select_from(Business).where(owner_filter))
        rows = list(
            await self.db.scalars(
                select(Business)
                .where(owner_filter)
                .order_by(Business.created_at.desc(), Business.id.desc())
                .offset((page - 1) * size)
                .limit(size)
            )
        )
        grouped = await self._requests([item.id for item in rows])
        return Page[BusinessSummary].build(
            [self._summary(row, grouped.get(row.id, [])) for row in rows], total or 0, page, size
        )

    async def _approved(self, business: Business) -> BusinessSubmissionVersion | None:
        if business.approved_version_id is None:
            return None
        return await self.db.get(BusinessSubmissionVersion, business.approved_version_id)

    async def business(self, business_id: uuid.UUID) -> BusinessDetail:
        business = await owned_business(self.db, self.owner, business_id)
        requests = (await self._requests([business.id])).get(business.id, [])
        current = await self._approved(business)
        summary = self._summary(business, requests)
        return BusinessDetail(
            **summary.model_dump(exclude={"latest"}),
            latest=summary.latest,
            approved=snapshot(current) if current else None,
            submissions=[SubmissionSummary.model_validate(item) for item in requests],
        )

    async def _detail(self, request: BusinessSubmission) -> SubmissionDetail:
        versions = await self.db.scalars(
            select(BusinessSubmissionVersion)
            .where(BusinessSubmissionVersion.submission_id == request.id)
            .order_by(BusinessSubmissionVersion.revision.desc())
        )
        return SubmissionDetail(
            **SubmissionSummary.model_validate(request).model_dump(),
            draft=BusinessDraft.model_validate(request.draft),
            history=[snapshot(row) for row in versions],
        )

    async def get(self, request_id: uuid.UUID) -> SubmissionDetail:
        return await self._detail(await owned_submission(self.db, self.owner, request_id))

    async def create(self) -> SubmissionDetail:
        business = Business(owner_id=self.owner.user_id)
        self.db.add(business)
        await self.db.flush()
        request = BusinessSubmission(business_id=business.id)
        self.db.add(request)
        await self.db.commit()
        return await self._detail(request)

    async def propose(self, business_id: uuid.UUID) -> SubmissionDetail:
        business = await owned_business(self.db, self.owner, business_id, lock=True)
        requests = (await self._requests([business.id])).get(business.id, [])
        if any(item.status in OPEN for item in requests):
            raise ConflictError("This listing already has an open proposal.", code="open_business_submission")
        approved = await self._approved(business)
        data = BusinessDraft.model_validate(approved.payload if approved else requests[0].draft if requests else {})
        request = BusinessSubmission(
            business_id=business.id,
            draft=data.model_dump(mode="json"),
            category_id=data.category_id,
            base_version_id=approved.id if approved else None,
        )
        self.db.add(request)
        await self.db.commit()
        return await self._detail(request)

    async def editable(self, request_id: uuid.UUID, revision: int, *, lock: bool = True) -> BusinessSubmission:
        request = await owned_submission(self.db, self.owner, request_id, lock=lock)
        if request.revision != revision:
            raise ConflictError(
                "This proposal has changed. Reload it before continuing.", code="stale_business_revision"
            )
        if request.status not in EDITABLE:
            raise ConflictError("This proposal is currently read-only.", code="business_submission_read_only")
        return request

    async def _save(
        self, request: BusinessSubmission, draft: BusinessDraft, *, after_commit: bool = True
    ) -> SubmissionDetail:
        request.draft = draft.model_dump(mode="json")
        request.category_id = draft.category_id
        request.revision += 1
        if after_commit:
            await self.db.commit()
        else:
            await self.db.flush()
        await self.db.refresh(request, ["updated_at"])
        return await self._detail(request)

    async def update(self, request_id: uuid.UUID, revision: int, draft: BusinessDraft) -> SubmissionDetail:
        request = await self.editable(request_id, revision)
        await self._category_allowed(draft)
        previous = BusinessDraft.model_validate(request.draft)
        photo_ids = {photo.id for photo in draft.photos}
        if (
            photo_ids != {photo.id for photo in previous.photos}
            or len(photo_ids) != len(draft.photos)
            or (draft.primary_photo_id is not None and draft.primary_photo_id not in photo_ids)
        ):
            raise BusinessRuleError("Use the photo controls to add or remove photos.", code="invalid_business_photos")
        return await self._save(request, draft)

    async def submit(self, request_id: uuid.UUID, revision: int) -> SubmissionDetail:
        request = await self.editable(request_id, revision)
        if self.owner.user.email_verified_at is None:
            raise ForbiddenError("Verify your account email before submitting.", code="owner_email_unverified")
        draft = BusinessDraft.model_validate(request.draft)
        await self._category_allowed(draft)
        if missing := missing_business_fields(self.settings, draft):
            raise BusinessRuleError(
                "Complete the required information before submitting.",
                code="incomplete_business_submission",
                details=missing,
            )
        owner = self.owner.user
        request.status = "submitted"
        request.submitted_at = utcnow()
        request.revision += 1
        self.db.add(
            BusinessSubmissionVersion(
                submission_id=request.id,
                revision=request.revision,
                created_at=request.submitted_at,
                payload=draft.model_dump(mode="json"),
                owner_contact={"name": owner.full_name, "email": owner.email, "phone": owner.phone},
            )
        )
        await self.db.commit()
        await self.db.refresh(request, ["updated_at"])
        return await self._detail(request)

    async def upload(self, request_id: uuid.UUID, revision: int, image: ProcessedImage) -> SubmissionDetail:
        request = await self.editable(request_id, revision)
        draft = BusinessDraft.model_validate(request.draft)
        count = await self.db.scalar(
            select(func.count()).select_from(BusinessAsset).where(BusinessAsset.business_id == request.business_id)
        )
        if len(draft.photos) >= MAX_PHOTOS or (count or 0) >= MAX_ASSETS_PER_BUSINESS:
            raise BusinessRuleError("This listing has reached its photo limit.", code="business_photo_limit")
        asset = BusinessAsset(id=uuid.uuid4(), business_id=request.business_id, width=image.width, height=image.height)
        storage = get_private_storage(self.settings)
        prefix = asset_prefix(asset.business_id, asset.id)
        try:
            for variant, data in image.variants.items():
                await run_in_threadpool(storage.save, f"{prefix}/{variant}.webp", data)
            self.db.add(asset)
            draft.photos.append(BusinessPhoto(id=asset.id))
            draft.primary_photo_id = draft.primary_photo_id or asset.id
            result = await self._save(request, draft, after_commit=False)
            await self.db.commit()
        except Exception:
            await self._cleanup(prefix)
            raise
        return result

    async def _cleanup(self, prefix: str) -> None:
        try:
            await run_in_threadpool(get_private_storage(self.settings).delete_prefix, prefix)
        except OSError:
            logger.warning("Private business photo cleanup failed")

    async def unlink(self, request_id: uuid.UUID, asset_id: uuid.UUID, revision: int) -> SubmissionDetail:
        request = await self.editable(request_id, revision)
        draft = BusinessDraft.model_validate(request.draft)
        if not any(photo.id == asset_id for photo in draft.photos):
            raise NotFoundError("Photo not found.", code="business_photo_not_found")
        draft.photos = [photo for photo in draft.photos if photo.id != asset_id]
        if draft.primary_photo_id == asset_id:
            draft.primary_photo_id = draft.photos[0].id if draft.photos else None
        historical = await self.db.scalar(
            select(BusinessSubmissionVersion.id)
            .join(BusinessSubmission, BusinessSubmission.id == BusinessSubmissionVersion.submission_id)
            .where(
                BusinessSubmission.business_id == request.business_id,
                BusinessSubmissionVersion.payload.contains({"photos": [{"id": str(asset_id)}]}),
            )
            .limit(1)
        )
        if historical is None and (asset := await self.db.get(BusinessAsset, asset_id)) is not None:
            await self.db.delete(asset)
        result = await self._save(request, draft)
        if historical is None:
            await self._cleanup(asset_prefix(request.business_id, asset_id))
        return result

    async def read_image(self, request_id: uuid.UUID, asset_id: uuid.UUID, variant: str) -> bytes:
        request = await owned_submission(self.db, self.owner, request_id)
        asset = await self.db.get(BusinessAsset, asset_id)
        if asset and asset.business_id == request.business_id:
            key = f"{asset_prefix(request.business_id, asset_id)}/{variant}.webp"
            try:
                return await run_in_threadpool(get_private_storage(self.settings).read, key)
            except FileNotFoundError:
                pass
        raise NotFoundError("Photo not found.", code="business_photo_not_found")
