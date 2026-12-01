"""Events API for the municipal desk and visitors."""

import uuid
from datetime import date
from typing import Annotated, Any, get_args

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy import func, select
from starlette.concurrency import run_in_threadpool

from app.core.auth import StaffPrincipal, require_any_permission
from app.core.dependencies import AppSettings, DbSession, RequestLocale
from app.core.errors import BusinessRuleError, ConflictError, NotFoundError
from app.core.permissions import EVENTS_EDIT, EVENTS_REVIEW
from app.models import Event, EventPhoto, EventRevision, EventTranslation
from app.schemas.events import Action, ActionWrite, Category, EventWrite, PublicEvent
from app.services.audit import record_audit
from app.services.events import EventService, photo_key, public_query, require_editor
from app.services.images import process_image
from app.services.storage import get_private_storage

admin_router = APIRouter(prefix="/admin/events", tags=["admin: events"])
public_router = APIRouter(prefix="/public/events", tags=["public"])
Staff = Annotated[StaffPrincipal, Depends(require_any_permission(EVENTS_EDIT, EVENTS_REVIEW))]
Page = Annotated[int, Query(ge=1, le=1000)]
Size = Annotated[int, Query(ge=1, le=100)]


@admin_router.get("")
async def list_admin(
    staff: Staff,
    db: DbSession,
    settings: AppSettings,
    page: Page = 1,
    size: Size = 20,
    status: str | None = None,
    category: Category | None = None,
    q: Annotated[str | None, Query(max_length=200)] = None,
) -> list[dict[str, Any]]:
    service = EventService(db, settings)
    latest_number = select(func.max(EventRevision.number)).where(EventRevision.event_id == Event.id).correlate(Event)
    query = (
        select(Event, EventRevision)
        .join(EventRevision, EventRevision.event_id == Event.id)
        .where(EventRevision.number == latest_number.scalar_subquery())
        .order_by(Event.updated_at.desc(), Event.id)
    )
    if status:
        query = query.where(Event.status == status)
    if category:
        query = query.where(EventRevision.category == category)
    if q and q.strip():
        matching_title = (
            select(EventTranslation.revision_id)
            .where(
                EventTranslation.revision_id == EventRevision.id,
                EventTranslation.title.icontains(q.strip(), autoescape=True),
            )
            .correlate(EventRevision)
            .exists()
        )
        query = query.where(matching_title)
    rows = await db.execute(query.offset((page - 1) * size).limit(size))
    return [
        {
            "id": event.id,
            "slug": event.slug,
            "status": event.status,
            "start_at": version.start_at,
            "timezone": version.timezone,
            "titles": {locale: content["title"] for locale, content in (await service.translations(version)).items()},
        }
        for event, version in rows
    ]


@admin_router.post("", status_code=201)
async def create(body: EventWrite, staff: Staff, db: DbSession, settings: AppSettings) -> dict[str, Any]:
    return await EventService(db, settings).save(staff, body)


@admin_router.get("/{event_id}")
async def detail(event_id: uuid.UUID, staff: Staff, db: DbSession, settings: AppSettings) -> dict[str, Any]:
    service = EventService(db, settings)
    return await service.detail(await service.event(event_id))


@admin_router.put("/{event_id}")
async def update(
    event_id: uuid.UUID, body: EventWrite, staff: Staff, db: DbSession, settings: AppSettings
) -> dict[str, Any]:
    return await EventService(db, settings).save(staff, body, event_id)


@admin_router.post("/{event_id}/actions/{action}")
async def workflow(
    event_id: uuid.UUID, action: Action, body: ActionWrite, staff: Staff, db: DbSession, settings: AppSettings
) -> dict[str, Any]:
    return await EventService(db, settings).action(staff, event_id, action, body)


async def editable_photo_version(
    service: EventService, event_id: uuid.UUID, revision: int, staff: StaffPrincipal
) -> tuple[Event, EventRevision]:
    require_editor(staff)
    event = await service.event(event_id, revision)
    if event.status != "draft":
        raise ConflictError("Photos can only change in a draft.", code="event_locked")
    return event, (await service.versions(event))[0]


@admin_router.post("/{event_id}/assets", status_code=201)
async def upload(
    event_id: uuid.UUID,
    request: Request,
    staff: Staff,
    db: DbSession,
    settings: AppSettings,
    revision: Annotated[int, Query(ge=1)],
    credit: Annotated[str, Query(min_length=1, max_length=200)],
    rights_confirmed: bool = False,
) -> dict[str, Any]:
    service = EventService(db, settings)
    event, current = await editable_photo_version(service, event_id, revision, staff)
    if len(await service.photos(current)) >= 8 or not credit.strip():
        raise BusinessRuleError("Provide a photo credit and keep at most eight photos.", code="event_incomplete")
    maximum = min(settings.max_image_mb, 8) * 1024 * 1024
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > maximum:
            raise BusinessRuleError("Photo exceeds the upload limit.", code="file_too_large")
        data.extend(chunk)
    image = await run_in_threadpool(process_image, bytes(data), max_bytes=maximum)
    key = uuid.uuid4()
    storage = get_private_storage(settings)
    path = photo_key(event.id, key)
    await run_in_threadpool(storage.save, path, image.variants["lg"])
    db.add(EventPhoto(revision_id=current.id, storage_id=key, credit=credit.strip(), rights_confirmed=rights_confirmed))
    current.contributors = sorted(set(current.contributors) | {str(staff.user.id)})
    event.revision += 1
    record_audit(db, action="event.photo_added", entity_type="event", entity_id=event.id, user_id=staff.user.id)
    try:
        await db.commit()
    except Exception:
        await run_in_threadpool(storage.delete_prefix, path)
        raise
    return await service.detail(event)


@admin_router.delete("/{event_id}/assets/{asset_id}")
async def remove(
    event_id: uuid.UUID,
    asset_id: uuid.UUID,
    staff: Staff,
    db: DbSession,
    settings: AppSettings,
    revision: Annotated[int, Query(ge=1)],
) -> dict[str, Any]:
    service = EventService(db, settings)
    event, current = await editable_photo_version(service, event_id, revision, staff)
    photo = await db.get(EventPhoto, asset_id)
    if not photo or photo.revision_id != current.id:
        raise NotFoundError("Event photo not found.")
    await db.delete(photo)
    current.contributors = sorted(set(current.contributors) | {str(staff.user.id)})
    event.revision += 1
    record_audit(db, action="event.photo_removed", entity_type="event", entity_id=event.id, user_id=staff.user.id)
    await db.commit()
    return await service.detail(event)


async def image_response(settings: AppSettings, event_id: uuid.UUID, storage_id: uuid.UUID) -> Response:
    try:
        data = await run_in_threadpool(get_private_storage(settings).read, photo_key(event_id, storage_id))
    except FileNotFoundError:
        raise NotFoundError("Event photo not found.") from None
    return Response(
        data, media_type="image/webp", headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"}
    )


@admin_router.get("/{event_id}/assets/{asset_id}")
async def preview(
    event_id: uuid.UUID, asset_id: uuid.UUID, staff: Staff, db: DbSession, settings: AppSettings
) -> Response:
    photo = await db.scalar(
        select(EventPhoto)
        .join(EventRevision)
        .where(
            EventPhoto.id == asset_id,
            EventRevision.event_id == event_id,
        )
    )
    if photo is None:
        raise NotFoundError("Event photo not found.")
    return await image_response(settings, event_id, photo.storage_id)


@public_router.get("")
@public_router.get("/map")
async def discovery(
    response: Response,
    db: DbSession,
    settings: AppSettings,
    locale: RequestLocale,
    category: Category | None = None,
    date_from: Annotated[date | None, Query(alias="from")] = None,
    date_to: Annotated[date | None, Query(alias="to")] = None,
    page: Page = 1,
    size: Size = 20,
) -> list[PublicEvent]:
    response.headers["Cache-Control"] = "no-store"
    return await EventService(db, settings).listing(locale, category, date_from, date_to, page, size)


@public_router.get("/categories")
async def categories() -> list[str]:
    return list(get_args(Category))


@public_router.get("/assets/{asset_id}")
async def photo(asset_id: uuid.UUID, db: DbSession, settings: AppSettings) -> Response:
    row = (
        await db.execute(
            public_query(settings)
            .join(EventPhoto, EventPhoto.revision_id == EventRevision.id)
            .where(
                EventPhoto.id == asset_id,
                EventPhoto.rights_confirmed.is_(True),
            )
            .add_columns(EventPhoto.storage_id)
        )
    ).first()
    if not row:
        raise NotFoundError("Event photo not found.")
    return await image_response(settings, row[0].id, row[2])


@public_router.get("/{slug}")
async def public_detail(
    slug: str, response: Response, db: DbSession, settings: AppSettings, locale: RequestLocale
) -> PublicEvent:
    row = (await db.execute(public_query(settings).where(Event.slug == slug))).first()
    if not row:
        raise NotFoundError("Event not found.", code="event_not_found")
    response.headers["Cache-Control"] = "no-store"
    return await EventService(db, settings).public_item(row[0], row[1], locale)
