"""Editorial actions and visitor-qualified events."""

import uuid
from datetime import date, datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import Select, and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import StaffPrincipal
from app.core.config import Settings
from app.core.errors import BusinessRuleError, ConflictError, ForbiddenError, NotFoundError
from app.core.permissions import EVENTS_EDIT
from app.models import Category as PlaceCategory
from app.models import Event, EventDecision, EventPhoto, EventRevision, EventTranslation, Place
from app.repositories.public_content import visible_places_filter
from app.schemas.events import Action, ActionWrite, Category, EventPhotoOut, EventWrite, Locale, PublicEvent
from app.services.audit import record_audit
from app.services.auth_service import utcnow
from app.services.business_access import require_event_review
from app.services.place_admin_service import slugify

WRITE_FIELDS = tuple(EventWrite.model_fields.keys() - {"revision", "translations", "windows"})
REVIEW_TRANSITIONS = {
    "begin-review": ("submitted", "under_review"),
    "approve": ("under_review", "approved"),
    "return": ("under_review", "returned"),
    "reject": ("under_review", "rejected"),
}


def require_editor(staff: StaffPrincipal) -> None:
    if not staff.can(EVENTS_EDIT):
        raise ForbiddenError("Event editing requires the events.edit permission.")


def photo_key(event_id: uuid.UUID, storage_id: uuid.UUID) -> str:
    return f"event-assets/{event_id}/{storage_id}.webp"


def public_query(settings: Settings) -> Select[Event, EventRevision]:
    query = (
        select(Event, EventRevision)
        .join(EventRevision, and_(EventRevision.event_id == Event.id, EventRevision.number == Event.published_version))
        .where(EventRevision.approved_at.is_not(None), Event.status.not_in(("cancelled", "unpublished")))
    )
    if not settings.demo_content_visible:
        query = query.where(EventRevision.is_demo.is_(False))
    return query


class EventService:
    def __init__(self, db: AsyncSession, settings: Settings) -> None:
        self.db, self.settings = db, settings

    async def event(self, event_id: uuid.UUID, revision: int | None = None) -> Event:
        query = select(Event).where(Event.id == event_id)
        if revision is not None:
            query = query.with_for_update().execution_options(populate_existing=True)
        event = await self.db.scalar(query)
        if event is None:
            raise NotFoundError("Event not found.", code="event_not_found")
        if revision is not None and event.revision != revision:
            raise ConflictError("This event changed. Reload before continuing.", code="stale_event_revision")
        return event

    async def versions(self, event: Event) -> list[EventRevision]:
        return list(
            await self.db.scalars(
                select(EventRevision).where(EventRevision.event_id == event.id).order_by(EventRevision.number.desc())
            )
        )

    async def translations(self, version: EventRevision) -> dict[str, dict[str, Any]]:
        rows = await self.db.scalars(select(EventTranslation).where(EventTranslation.revision_id == version.id))
        return {
            row.locale: {key: getattr(row, key) for key in ("title", "summary", "description", "accessibility_notes")}
            for row in rows
        }

    async def photos(self, version: EventRevision) -> list[EventPhoto]:
        return list(
            await self.db.scalars(
                select(EventPhoto)
                .where(EventPhoto.revision_id == version.id)
                .order_by(EventPhoto.created_at, EventPhoto.id)
            )
        )

    async def detail(self, event: Event) -> dict[str, Any]:
        versions = await self.versions(event)
        current = versions[0]
        decisions = await self.db.scalars(
            select(EventDecision)
            .where(EventDecision.event_id == event.id)
            .order_by(EventDecision.created_at.desc(), EventDecision.id)
        )
        history = [
            {
                "id": row.id,
                "action": row.action,
                "status": row.status,
                "note": row.note,
                "officer_id": row.officer_id,
                "version_id": row.version_id,
                "created_at": row.created_at,
            }
            for row in decisions
        ]
        return {
            "history": history,
            "id": event.id,
            "slug": event.slug,
            "status": event.status,
            "revision": event.revision,
            "published_version": event.published_version,
            "versions": [
                {
                    "number": v.number,
                    "approved_at": v.approved_at,
                    "created_at": v.created_at,
                    "titles": {locale: value["title"] for locale, value in (await self.translations(v)).items()},
                }
                for v in versions
            ],
            "data": {
                **{key: getattr(current, key) for key in WRITE_FIELDS},
                "windows": current.windows,
                "translations": await self.translations(current),
            },
            "images": [EventPhotoOut.model_validate(p) for p in await self.photos(current)],
        }

    async def _save_version(self, version: EventRevision, data: EventWrite, staff: StaffPrincipal) -> None:
        fields = {key: getattr(data, key) for key in WRITE_FIELDS}
        if data.parent_event_id is not None and (
            data.parent_event_id == version.event_id or await self.db.get(Event, data.parent_event_id) is None
        ):
            raise BusinessRuleError("Choose a different existing event.", code="event_parent_invalid")
        if data.place_id:
            place = await self.db.get(Place, data.place_id)
            if place is None:
                raise BusinessRuleError("Choose an existing place.", code="invalid_event_venue")
            fields.update(latitude=float(place.latitude), longitude=float(place.longitude))
        for key, value in fields.items():
            setattr(version, key, value)
        version.contributors = sorted(set(version.contributors or []) | {str(staff.user.id)})
        version.windows = [window.model_dump(mode="json") for window in data.windows]
        self.db.add(version)
        await self.db.flush()
        for locale, content in data.translations.items():
            row = await self.db.get(EventTranslation, (version.id, locale))
            if row is None:
                row = EventTranslation(revision_id=version.id, locale=locale)
                self.db.add(row)
            for key, value in content.model_dump().items():
                setattr(row, key, value)
        for omitted_locale in {"sq", "en"} - data.translations.keys():
            row = await self.db.get(EventTranslation, (version.id, omitted_locale))
            if row is not None:
                await self.db.delete(row)

    async def save(self, staff: StaffPrincipal, data: EventWrite, event_id: uuid.UUID | None = None) -> dict[str, Any]:
        require_editor(staff)
        editing = event_id is not None
        if event_id:
            event = await self.event(event_id, data.revision)
            if event.status != "draft":
                raise ConflictError("Start a new draft before editing.", code="event_locked")
            version = (await self.versions(event))[0]
        else:
            event_id = uuid.uuid4()
            title = next(iter(data.translations.values())).title
            slug = (slugify(title) or "event")[:85].rstrip("-") + "-" + event_id.hex
            event = Event(id=event_id, slug=slug, created_by_id=staff.user.id, revision=1)
            self.db.add(event)
            await self.db.flush()
            version = EventRevision(event_id=event.id, number=1)
        await self._save_version(version, data, staff)
        if editing:
            event.revision += 1
        record_audit(
            self.db,
            action="event.save",
            entity_type="event",
            entity_id=event.id,
            user_id=staff.user.id,
            details={"version": version.number},
        )
        await self.db.commit()
        return await self.detail(event)

    async def action(
        self, staff: StaffPrincipal, event_id: uuid.UUID, action: Action, body: ActionWrite
    ) -> dict[str, Any]:
        event = await self.event(event_id, body.revision)
        versions = await self.versions(event)
        current = versions[0]
        relevant = current
        if action in ("revise", "submit"):
            require_editor(staff)
        else:
            if action in ("cancel", "unpublish") and event.published_version:
                relevant = next(v for v in versions if v.number == event.published_version)
            require_event_review(staff, [uuid.UUID(value) for value in relevant.contributors])
        if action == "revise" and event.status in ("returned", "rejected", "approved", "unpublished", "cancelled"):
            version = EventRevision(
                event_id=event.id,
                number=current.number + 1,
                **{key: getattr(current, key) for key in WRITE_FIELDS},
                contributors=[str(staff.user.id)],
                windows=current.windows,
            )
            self.db.add(version)
            await self.db.flush()
            self.db.add_all(
                EventTranslation(revision_id=version.id, locale=locale, **data)
                for locale, data in (await self.translations(current)).items()
            )
            self.db.add_all(
                EventPhoto(
                    revision_id=version.id,
                    storage_id=p.storage_id,
                    credit=p.credit,
                    rights_confirmed=p.rights_confirmed,
                )
                for p in await self.photos(current)
            )
            event.status = "draft"
        elif action == "submit" and event.status == "draft":
            current.contributors = sorted(set(current.contributors) | {str(staff.user.id)})
            event.status = "submitted"
        elif action in REVIEW_TRANSITIONS and event.status == REVIEW_TRANSITIONS[action][0]:
            if action in ("return", "reject") and not body.note:
                raise BusinessRuleError("A review note is required.", code="event_note_required")
            if action == "approve":
                if set(await self.translations(current)) != {"sq", "en"} or not current.verification_source:
                    raise BusinessRuleError(
                        "Both translations and a verification source are required.", code="event_incomplete"
                    )
                if current.is_demo and self.settings.environment == "production":
                    raise BusinessRuleError("Demo events cannot be approved in production.", code="event_incomplete")
                if any(not photo.rights_confirmed for photo in await self.photos(current)):
                    raise BusinessRuleError("Confirm image rights before approval.", code="event_incomplete")
                current.approved_at, current.approved_by_id = utcnow(), staff.user.id
                event.published_version = current.number
            event.status = REVIEW_TRANSITIONS[action][1]
        elif action in ("cancel", "unpublish") and event.published_version is not None:
            if not body.note:
                raise BusinessRuleError("A review note is required.", code="event_note_required")
            event.published_version = None
            event.status = "cancelled" if action == "cancel" else "unpublished"
        else:
            raise ConflictError("The event cannot take this action.", code="event_locked")
        event.revision += 1
        self.db.add(
            EventDecision(
                event_id=event.id,
                version_id=relevant.id,
                officer_id=staff.user.id,
                action=action,
                status=event.status,
                note=body.note,
                created_at=utcnow(),
            )
        )
        record_audit(
            self.db,
            action=f"event.{action}",
            entity_type="event",
            entity_id=event.id,
            user_id=staff.user.id,
            details={"status": event.status, "version": current.number},
        )
        await self.db.commit()
        return await self.detail(event)

    async def listing(
        self, locale: Locale, category: Category | None, start: date | None, end: date | None, page: int, size: int
    ) -> list[PublicEvent]:
        if start and end and end < start:
            raise BusinessRuleError("End date must be on or after start date.", code="invalid_event_dates")
        zone = ZoneInfo(self.settings.timezone)
        query = public_query(self.settings).where(EventRevision.end_at > utcnow())
        if start:
            query = query.where(EventRevision.end_at > datetime.combine(start, time.min, tzinfo=zone))
        if end and end < date.max:
            query = query.where(
                EventRevision.start_at < datetime.combine(end + timedelta(days=1), time.min, tzinfo=zone)
            )
        if category:
            query = query.where(EventRevision.category == category)
        rows = await self.db.execute(
            query.order_by(EventRevision.start_at, Event.slug).offset((page - 1) * size).limit(size)
        )
        return [await self.public_item(event, version, locale) for event, version in rows]

    async def public_item(self, event: Event, version: EventRevision, locale: Locale) -> PublicEvent:
        text = (await self.translations(version)).get(locale)
        if text is None:
            raise NotFoundError("Event not found.", code="event_not_found")
        slug = None
        if version.place_id:
            slug = await self.db.scalar(
                select(Place.slug)
                .join(PlaceCategory)
                .where(
                    Place.id == version.place_id,
                    PlaceCategory.is_active.is_(True),
                    visible_places_filter(include_demo=self.settings.demo_content_visible),
                )
            )
        parent = None
        if version.parent_event_id:
            parent_row = (
                await self.db.execute(public_query(self.settings).where(Event.id == version.parent_event_id))
            ).first()
            if parent_row:
                parent = parent_row[0].slug
        return PublicEvent(
            slug=event.slug,
            locale=locale,
            place_slug=slug,
            parent_slug=parent,
            **text,
            **{
                key: getattr(version, key)
                for key in (
                    "category",
                    "start_at",
                    "end_at",
                    "timezone",
                    "venue",
                    "latitude",
                    "longitude",
                    "organizer",
                    "contact",
                    "accessibility",
                    "free",
                    "price",
                    "attendance",
                    "visit_minutes",
                    "windows",
                    "is_demo",
                    "series",
                )
            },
            images=[EventPhotoOut.model_validate(p) for p in await self.photos(version) if p.rights_confirmed],
        )
