"""Place administration: editing rules, the editorial workflow and the publish checklist (ADR-33).

Who may change a place:
  draft       -> holders of places.edit (content) / media.manage (photos)
  in_review   -> nobody; the approver approves, or rejects with a note (back to draft)
  published   -> holders of places.review only: urgent factual updates (e.g. opening hours), audited per field
  archived    -> nobody; restore to draft first

Workflow (four eyes): draft --submit--> in_review --approve--> published. An approver can never approve their own
submission. Submit and approve both require the publish checklist to have no blocking issues.
"""

import re
import unicodedata
import uuid
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.auth import StaffPrincipal
from app.core.config import Settings
from app.core.errors import BusinessRuleError, ConflictError, ForbiddenError, NotFoundError
from app.core.permissions import MEDIA_MANAGE, PLACES_EDIT, PLACES_REVIEW
from app.knowledge.indexer import reindex_place
from app.models import (
    Category,
    OpeningHours,
    OpeningHoursException,
    Place,
    PlaceMedia,
    PlaceTranslation,
    User,
)
from app.models.business import Business
from app.models.enums import REQUIRED_LOCALES, ContentStatus, MediaKind, OpeningHoursMode
from app.schemas.admin_places import (
    CategoryOption,
    HoursExceptionOut,
    Issue,
    MediaAdminOut,
    OpeningHoursAdminOut,
    OpeningHoursIn,
    PersonRef,
    PlaceAdminDetail,
    PlaceAdminSummary,
    PlaceCreateIn,
    PlaceUpdateIn,
    TranslationIn,
    WeeklyHoursOut,
)
from app.schemas.common import Page
from app.services.audit import record_audit
from app.services.storage import get_storage

# Rough bounding box of the municipality. Coordinates outside it are almost always typos (e.g. swapped lat/lng).
GJAKOVA_BOUNDS = (Decimal("42.20"), Decimal("42.60"), Decimal("20.15"), Decimal("20.70"))
TRANSLATED_FIELDS = (
    "name",
    "short_description",
    "description",
    "history",
    "address",
    "price_notes",
    "accessibility_notes",
    "opening_notes",
)
CORE_FIELDS = (
    "category_id",
    "latitude",
    "longitude",
    "visit_duration_minutes",
    "phone",
    "email",
    "website",
    "is_free",
    "admission_fee",
    "wheelchair_access",
    "verification_source",
)


def utcnow() -> datetime:
    return datetime.now(UTC)


def slugify(text: str) -> str:
    folded = unicodedata.normalize("NFKD", text.lower()).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^a-z0-9]+", "-", folded).strip("-")
    return slug[:100] or "place"


MODEL_SIZE_WARNING_BYTES = 8 * 1024 * 1024  # heavier models are slow on mobile data (ADR-38)


def media_urls(settings: Settings, media: PlaceMedia) -> dict[str, str]:
    storage = get_storage(settings)
    if media.kind == MediaKind.MODEL_3D:
        return {"model": storage.url(f"{media.storage_key}/model.glb")}
    return {size: storage.url(f"{media.storage_key}/{size}.webp") for size in ("sm", "md", "lg")}


def publish_issues(place: Place) -> list[Issue]:
    """The publish checklist. Blocking issues prevent submit and approve; warnings are shown to staff."""
    issues: list[Issue] = []
    texts = {t.locale: t for t in place.translations}
    for locale in REQUIRED_LOCALES:
        text = texts.get(locale)
        if text is None:
            issues.append(Issue(code="missing_translation", severity="blocking", locale=locale))
        elif not text.description:
            issues.append(Issue(code="missing_description", severity="blocking", locale=locale))
    if not place.verification_source:
        issues.append(Issue(code="missing_verification_source", severity="blocking"))
    if place.opening_hours_mode == OpeningHoursMode.UNKNOWN:
        issues.append(Issue(code="opening_hours_unknown", severity="blocking"))
    elif place.opening_hours_mode == OpeningHoursMode.REGULAR and not place.opening_hours:
        issues.append(Issue(code="opening_hours_missing", severity="blocking"))
    lat_min, lat_max, lng_min, lng_max = GJAKOVA_BOUNDS
    if not (lat_min <= place.latitude <= lat_max and lng_min <= place.longitude <= lng_max):
        issues.append(Issue(code="outside_gjakova", severity="warning"))
    if place.is_demo:
        issues.append(Issue(code="demo_content", severity="warning"))
    visible_photos = [m for m in place.media if m.kind == MediaKind.IMAGE and m.rights_confirmed]
    if not visible_photos:
        issues.append(Issue(code="no_public_photo", severity="warning"))
    if any(not m.rights_confirmed for m in place.media if m.kind == MediaKind.IMAGE):
        issues.append(Issue(code="photo_rights_unconfirmed", severity="warning"))
    for model in (m for m in place.media if m.kind == MediaKind.MODEL_3D):
        if not model.rights_confirmed:
            issues.append(Issue(code="model_rights_unconfirmed", severity="warning"))
        if model.size_bytes > MODEL_SIZE_WARNING_BYTES:
            issues.append(Issue(code="model_large", severity="warning"))
        for locale in REQUIRED_LOCALES:
            if not model.alt_text.get(locale):
                issues.append(Issue(code="model_missing_alt_text", severity="warning", locale=locale))
    for locale in REQUIRED_LOCALES:
        if any(m.kind == MediaKind.IMAGE and m.rights_confirmed and not m.alt_text.get(locale) for m in place.media):
            issues.append(Issue(code="photo_missing_alt_text", severity="warning", locale=locale))
    return issues


def has_blocking(issues: list[Issue]) -> bool:
    return any(i.severity == "blocking" for i in issues)


def can_edit_content(place: Place, staff: StaffPrincipal) -> bool:
    if place.status == ContentStatus.DRAFT:
        return staff.can(PLACES_EDIT)
    if place.status == ContentStatus.PUBLISHED:
        return staff.can(PLACES_REVIEW)
    return False


def can_edit_media(place: Place, staff: StaffPrincipal) -> bool:
    if place.status == ContentStatus.DRAFT:
        return staff.can(MEDIA_MANAGE)
    if place.status == ContentStatus.PUBLISHED:
        return staff.can(PLACES_REVIEW)
    return False


def allowed_actions(place: Place, staff: StaffPrincipal) -> list[str]:
    actions: list[str] = []
    status = place.status
    if status == ContentStatus.DRAFT and staff.can(PLACES_EDIT):
        actions.append("submit")
    if staff.can(PLACES_REVIEW):
        if status == ContentStatus.IN_REVIEW:
            if place.submitted_by_id != staff.user.id:
                actions.append("approve")
            actions.append("reject")
        elif status == ContentStatus.PUBLISHED:
            actions.append("unpublish")
        if status in (ContentStatus.DRAFT, ContentStatus.PUBLISHED):
            actions.append("archive")
        if status == ContentStatus.ARCHIVED:
            actions.append("restore")
    return actions


class PlaceAdminService:
    def __init__(self, db: AsyncSession, settings: Settings, staff: StaffPrincipal) -> None:
        self.db = db
        self.settings = settings
        self.staff = staff

    # --- reading -------------------------------------------------------------------------------------------

    async def categories(self) -> list[CategoryOption]:
        rows = (await self.db.scalars(select(Category).order_by(Category.sort_order, Category.slug))).all()
        out = []
        for c in rows:
            names = {t.locale: t.name for t in c.translations}
            out.append(
                CategoryOption(id=c.id, slug=c.slug, name_sq=names.get("sq", c.slug), name_en=names.get("en", c.slug))
            )
        return out

    async def list(
        self, *, status: ContentStatus | None, q: str | None, category: str | None, page: int, size: int
    ) -> Page[PlaceAdminSummary]:
        sq_name = (
            select(PlaceTranslation.name)
            .where(PlaceTranslation.place_id == Place.id)
            .order_by((PlaceTranslation.locale != "sq"), PlaceTranslation.locale)
            .limit(1)
            .scalar_subquery()
        )
        query = select(Place, sq_name.label("name")).join(Category, Category.id == Place.category_id)
        if status:
            query = query.where(Place.status == status)
        if category:
            query = query.where(Category.slug == category)
        if q and q.strip():
            pattern = f"%{q.strip().lower().replace('%', r'\%').replace('_', r'\_')}%"
            matching = select(PlaceTranslation.place_id).where(func.lower(PlaceTranslation.name).like(pattern, "\\"))
            query = query.where(or_(Place.id.in_(matching), Place.slug.like(pattern, "\\")))
        total = int(await self.db.scalar(select(func.count()).select_from(query.order_by(None).subquery())) or 0)
        rows = await self.db.execute(
            query.options(selectinload(Place.media))
            .order_by(Place.updated_at.desc(), Place.id)
            .offset((page - 1) * size)
            .limit(size)
        )
        items = [
            PlaceAdminSummary(
                id=p.id,
                slug=p.slug,
                name=name or p.slug,
                category=p.category.slug,
                status=p.status,
                is_demo=p.is_demo,
                has_photo=any(m.kind == MediaKind.IMAGE for m in p.media),
                updated_at=p.updated_at,
                submitted_at=p.submitted_at,
                published_at=p.published_at,
            )
            for p, name in rows
        ]
        return Page[PlaceAdminSummary].build(items, total, page, size)

    async def _load(self, place_id: uuid.UUID) -> Place:
        place = await self.db.scalar(
            select(Place)
            .where(Place.id == place_id)
            .options(
                selectinload(Place.translations),
                selectinload(Place.opening_hours),
                selectinload(Place.opening_exceptions),
                selectinload(Place.media),
            )
            .execution_options(populate_existing=True)
        )
        if place is None:
            raise NotFoundError("Place not found.", code="place_not_found")
        return place

    async def _person(self, user_id: uuid.UUID | None) -> PersonRef | None:
        if user_id is None:
            return None
        user = await self.db.get(User, user_id)
        return PersonRef(id=user.id, full_name=user.full_name) if user else None

    async def detail(self, place_id: uuid.UUID) -> PlaceAdminDetail:
        place = await self._load(place_id)
        return await self._detail(place)

    async def _detail(self, place: Place) -> PlaceAdminDetail:
        media = sorted(place.media, key=lambda m: (not m.is_primary, m.sort_order, m.created_at))
        managed = await self._managed(place.id)
        return PlaceAdminDetail(
            id=place.id,
            slug=place.slug,
            slug_locked=place.published_at is not None,
            category_id=place.category_id,
            latitude=place.latitude,
            longitude=place.longitude,
            visit_duration_minutes=place.visit_duration_minutes,
            phone=place.phone,
            email=place.email,
            website=place.website,
            is_free=place.is_free,
            admission_fee=place.admission_fee,
            currency=place.currency,
            wheelchair_access=place.wheelchair_access,
            verification_source=place.verification_source,
            verified_at=place.verified_at,
            status=place.status,
            is_demo=place.is_demo,
            review_note=place.review_note,
            submitted_at=place.submitted_at,
            submitted_by=await self._person(place.submitted_by_id),
            approved_at=place.approved_at,
            approved_by=await self._person(place.approved_by_id),
            published_at=place.published_at,
            created_at=place.created_at,
            updated_at=place.updated_at,
            translations={
                t.locale: TranslationIn.model_validate({f: getattr(t, f) for f in TRANSLATED_FIELDS})
                for t in place.translations
            },
            opening_hours=OpeningHoursAdminOut(
                mode=place.opening_hours_mode,
                weekly=[
                    WeeklyHoursOut(
                        weekday=h.weekday,
                        opens_at=h.opens_at,
                        closes_at=h.closes_at,
                        valid_from=h.valid_from,
                        valid_to=h.valid_to,
                    )
                    for h in place.opening_hours
                ],
                exceptions=[
                    HoursExceptionOut(
                        date=e.date, is_closed=e.is_closed, opens_at=e.opens_at, closes_at=e.closes_at, note=e.note
                    )
                    for e in sorted(place.opening_exceptions, key=lambda e: e.date)
                ],
            ),
            media=[
                MediaAdminOut(
                    id=m.id,
                    kind=m.kind.value,
                    urls=media_urls(self.settings, m),
                    size_bytes=m.size_bytes,
                    width=m.width,
                    height=m.height,
                    is_primary=m.is_primary,
                    sort_order=m.sort_order,
                    alt_text=m.alt_text,
                    caption=m.caption,
                    credit=m.credit,
                    license=m.license,
                    rights_confirmed=m.rights_confirmed,
                    original_filename=m.original_filename,
                    is_demo=m.is_demo,
                )
                for m in media
            ],
            issues=publish_issues(place),
            editable=not managed and can_edit_content(place, self.staff),
            media_editable=not managed and can_edit_media(place, self.staff),
            allowed_actions=[] if managed else allowed_actions(place, self.staff),
        )

    # --- writing -------------------------------------------------------------------------------------------

    async def _unique_slug(self, wanted: str, *, exclude: uuid.UUID | None = None) -> str:
        candidate, n = wanted, 2
        while True:
            query = select(Place.id).where(Place.slug == candidate)
            if exclude:
                query = query.where(Place.id != exclude)
            if await self.db.scalar(query) is None:
                return candidate
            candidate, n = f"{wanted}-{n}", n + 1

    async def _check_category(self, category_id: uuid.UUID) -> None:
        if await self.db.get(Category, category_id) is None:
            raise BusinessRuleError("Unknown category.", code="unknown_category")

    async def create(self, data: PlaceCreateIn) -> PlaceAdminDetail:
        if not self.staff.can(PLACES_EDIT):
            raise ForbiddenError("You do not have permission to do this.", code="insufficient_permission")
        await self._check_category(data.category_id)
        if data.slug:
            if await self.db.scalar(select(Place.id).where(Place.slug == data.slug)):
                raise ConflictError("This web address is already used by another place.", code="slug_taken")
            slug = data.slug
        else:
            first = data.translations.get("sq") or next(iter(data.translations.values()))
            slug = await self._unique_slug(slugify(first.name))

        place = Place(slug=slug, created_by_id=self.staff.user.id, updated_by_id=self.staff.user.id)
        for field in CORE_FIELDS:
            setattr(place, field, getattr(data, field))
        place.translations = [
            PlaceTranslation(locale=locale, **text.model_dump()) for locale, text in data.translations.items()
        ]
        self.db.add(place)
        await self.db.flush()
        record_audit(
            self.db, action="place.create", entity_type="place", entity_id=place.id, user_id=self.staff.user.id,
            details={"locales": sorted(data.translations)},
        )  # fmt: skip
        await self.db.commit()
        return await self.detail(place.id)

    async def _managed(self, place_id: uuid.UUID) -> bool:
        return await self.db.scalar(select(Business.id).where(Business.place_id == place_id)) is not None

    async def _require_unmanaged(self, place: Place) -> None:
        if await self._managed(place.id):
            raise ForbiddenError("Use the business review workspace.", code="managed_business_place")

    async def _require_content_edit(self, place: Place) -> None:
        await self._require_unmanaged(place)
        if not can_edit_content(place, self.staff):
            raise ForbiddenError(self._locked_message(place), code=self._locked_code(place))

    async def _require_media_edit(self, place: Place) -> None:
        await self._require_unmanaged(place)
        if not can_edit_media(place, self.staff):
            raise ForbiddenError(self._locked_message(place), code=self._locked_code(place))

    @staticmethod
    def _locked_code(place: Place) -> str:
        return {
            ContentStatus.IN_REVIEW: "locked_in_review",
            ContentStatus.ARCHIVED: "locked_archived",
            ContentStatus.PUBLISHED: "published_requires_approver",
        }.get(place.status, "insufficient_permission")

    @staticmethod
    def _locked_message(place: Place) -> str:
        return {
            ContentStatus.IN_REVIEW: "The place is waiting for review and cannot be changed.",
            ContentStatus.ARCHIVED: "Archived places cannot be changed. Restore it first.",
            ContentStatus.PUBLISHED: "Only approvers can change a published place.",
        }.get(place.status, "You do not have permission to do this.")

    async def update(self, place_id: uuid.UUID, data: PlaceUpdateIn) -> PlaceAdminDetail:
        place = await self._load(place_id)
        await self._require_content_edit(place)
        if data.category_id != place.category_id:
            await self._check_category(data.category_id)

        changed: list[str] = []
        if data.slug and data.slug != place.slug:
            if place.published_at is not None:
                raise BusinessRuleError("The web address of a published place cannot change.", code="slug_locked")
            if await self.db.scalar(select(Place.id).where(Place.slug == data.slug, Place.id != place.id)):
                raise ConflictError("This web address is already used by another place.", code="slug_taken")
            place.slug = data.slug
            changed.append("slug")
        for field in CORE_FIELDS:
            new = getattr(data, field)
            if getattr(place, field) != new:
                setattr(place, field, new)
                changed.append(field)

        texts = {t.locale: t for t in place.translations}
        for locale, text in data.translations.items():
            existing = texts.get(locale)
            if text is None:
                if existing is not None:
                    place.translations.remove(existing)
                    changed.append(f"translation.{locale}.removed")
                continue
            if existing is None:
                place.translations.append(PlaceTranslation(locale=locale, **text.model_dump()))
                changed.append(f"translation.{locale}.added")
                continue
            for field, value in text.model_dump().items():
                if getattr(existing, field) != value:
                    setattr(existing, field, value)
                    changed.append(f"translation.{locale}.{field}")

        if place.status == ContentStatus.PUBLISHED and not place.translations:
            raise BusinessRuleError("A published place needs its translations.", code="translation_required")

        if changed:
            place.updated_by_id = self.staff.user.id
            place.updated_at = utcnow()
            action = "place.update_published" if place.status == ContentStatus.PUBLISHED else "place.update"
            record_audit(
                self.db, action=action, entity_type="place", entity_id=place.id, user_id=self.staff.user.id,
                details={"fields": changed},
            )  # fmt: skip
            if place.status == ContentStatus.PUBLISHED and has_blocking(publish_issues(place)):
                blocking = [i.model_dump() for i in publish_issues(place) if i.severity == "blocking"]
                await self.db.rollback()  # discard the half-applied change in this session too
                raise BusinessRuleError(
                    "This change would leave the published place incomplete.",
                    code="publish_requirements",
                    details=blocking,
                )
            await reindex_place(self.db, place.id)  # the assistant only ever sees what visitors see (ADR-41)
            await self.db.commit()
        return await self.detail(place.id)

    async def set_hours(self, place_id: uuid.UUID, data: OpeningHoursIn) -> PlaceAdminDetail:
        place = await self._load(place_id)
        await self._require_content_edit(place)
        await self.db.execute(delete(OpeningHours).where(OpeningHours.place_id == place.id))
        await self.db.execute(delete(OpeningHoursException).where(OpeningHoursException.place_id == place.id))
        place.opening_hours_mode = data.mode
        self.db.add_all(OpeningHours(place_id=place.id, **slot.model_dump()) for slot in data.weekly)
        self.db.add_all(OpeningHoursException(place_id=place.id, **e.model_dump()) for e in data.exceptions)
        place.updated_by_id = self.staff.user.id
        place.updated_at = utcnow()
        action = "place.hours_published" if place.status == ContentStatus.PUBLISHED else "place.hours"
        record_audit(
            self.db, action=action, entity_type="place", entity_id=place.id, user_id=self.staff.user.id,
            details={"mode": data.mode.value, "weekly": len(data.weekly), "exceptions": len(data.exceptions)},
        )  # fmt: skip
        await reindex_place(self.db, place.id)
        await self.db.commit()
        return await self.detail(place.id)

    # --- workflow ------------------------------------------------------------------------------------------

    async def transition(self, place_id: uuid.UUID, action: str, note: str | None) -> PlaceAdminDetail:
        place = await self._load(place_id)
        await self._require_unmanaged(place)
        if action not in allowed_actions(place, self.staff):
            if action == "approve" and place.submitted_by_id == self.staff.user.id:
                raise BusinessRuleError("Another approver must review your own submission.", code="own_submission")
            raise BusinessRuleError(
                f"'{action}' is not possible for a place that is {place.status.value}.", code="invalid_transition"
            )
        before = place.status
        now = utcnow()
        actor = self.staff.user.id

        if action in ("submit", "approve"):
            issues = [i for i in publish_issues(place) if i.severity == "blocking"]
            if issues:
                raise BusinessRuleError(
                    "Complete the checklist before continuing.",
                    code="publish_requirements",
                    details=[i.model_dump() for i in issues],
                )

        if action == "submit":
            place.status = ContentStatus.IN_REVIEW
            place.submitted_at, place.submitted_by_id = now, actor
            place.review_note = None
        elif action == "approve":
            place.status = ContentStatus.PUBLISHED
            place.approved_at, place.approved_by_id, place.published_at = now, actor, now
            place.verified_at, place.verified_by_id = now, actor
            place.review_note = None
        elif action == "reject":
            if not note or not note.strip():
                raise BusinessRuleError("Tell the editor what to change.", code="note_required")
            place.status = ContentStatus.DRAFT
            place.review_note = note.strip()
            place.submitted_at = None
        elif action == "unpublish":
            place.status = ContentStatus.DRAFT
            place.approved_at = place.approved_by_id = None
            place.review_note = note.strip() if note else None
        elif action == "archive":
            place.status = ContentStatus.ARCHIVED
            place.approved_at = place.approved_by_id = None
        elif action == "restore":
            place.status = ContentStatus.DRAFT

        record_audit(
            self.db, action=f"place.{action}", entity_type="place", entity_id=place.id, user_id=actor,
            details={"from": before.value, "to": place.status.value, **({"note": True} if note else {})},
        )  # fmt: skip
        await reindex_place(self.db, place.id)  # publishing adds it to the assistant's knowledge, others remove it
        await self.db.commit()
        return await self.detail(place.id)
