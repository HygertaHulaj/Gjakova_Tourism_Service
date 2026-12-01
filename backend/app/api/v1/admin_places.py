"""Admin API for places, opening hours, photos and the editorial workflow (ADR-33)."""

import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status

from app.core.auth import StaffPrincipal, require_any_permission
from app.core.dependencies import AppSettings, DbSession
from app.core.errors import BusinessRuleError
from app.core.permissions import MEDIA_MANAGE, PLACES_EDIT, PLACES_REVIEW
from app.models.enums import ContentStatus
from app.schemas.admin_places import (
    CategoryOption,
    MediaUpdateIn,
    OpeningHoursIn,
    PlaceAdminDetail,
    PlaceAdminSummary,
    PlaceCreateIn,
    PlaceUpdateIn,
    WorkflowIn,
)
from app.schemas.common import ERROR_RESPONSES, Page
from app.services.media_service import MediaService
from app.services.place_admin_service import PlaceAdminService

router = APIRouter(prefix="/admin", tags=["admin: places"], responses=ERROR_RESPONSES)

# Anyone working on content may read places; what they may change is decided per place and status.
ContentStaff = Annotated[StaffPrincipal, Depends(require_any_permission(PLACES_EDIT, PLACES_REVIEW, MEDIA_MANAGE))]
WorkflowAction = Literal["submit", "approve", "reject", "unpublish", "archive", "restore"]


@router.get("/categories", response_model=list[CategoryOption], summary="Categories for the place form")
async def categories(staff: ContentStaff, db: DbSession, settings: AppSettings) -> list[CategoryOption]:
    return await PlaceAdminService(db, settings, staff).categories()


@router.get("/places", response_model=Page[PlaceAdminSummary], summary="All places, any status")
async def list_places(
    staff: ContentStaff,
    db: DbSession,
    settings: AppSettings,
    status_filter: Annotated[ContentStatus | None, Query(alias="status")] = None,
    category: Annotated[str | None, Query(max_length=80)] = None,
    q: Annotated[str | None, Query(max_length=100)] = None,
    page: Annotated[int, Query(ge=1, le=1000)] = 1,
    size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> Page[PlaceAdminSummary]:
    return await PlaceAdminService(db, settings, staff).list(
        status=status_filter, q=q, category=category, page=page, size=size
    )


@router.post(
    "/places", response_model=PlaceAdminDetail, status_code=status.HTTP_201_CREATED, summary="Create a draft place"
)
async def create_place(
    staff: ContentStaff, body: PlaceCreateIn, db: DbSession, settings: AppSettings
) -> PlaceAdminDetail:
    return await PlaceAdminService(db, settings, staff).create(body)


@router.get("/places/{place_id}", response_model=PlaceAdminDetail, summary="Place with checklist and allowed actions")
async def get_place(staff: ContentStaff, place_id: uuid.UUID, db: DbSession, settings: AppSettings) -> PlaceAdminDetail:
    return await PlaceAdminService(db, settings, staff).detail(place_id)


@router.put("/places/{place_id}", response_model=PlaceAdminDetail, summary="Update details and translations")
async def update_place(
    staff: ContentStaff, place_id: uuid.UUID, body: PlaceUpdateIn, db: DbSession, settings: AppSettings
) -> PlaceAdminDetail:
    return await PlaceAdminService(db, settings, staff).update(place_id, body)


@router.put("/places/{place_id}/hours", response_model=PlaceAdminDetail, summary="Replace opening hours")
async def set_hours(
    staff: ContentStaff, place_id: uuid.UUID, body: OpeningHoursIn, db: DbSession, settings: AppSettings
) -> PlaceAdminDetail:
    return await PlaceAdminService(db, settings, staff).set_hours(place_id, body)


@router.post(
    "/places/{place_id}/media",
    response_model=PlaceAdminDetail,
    status_code=status.HTTP_201_CREATED,
    summary="Upload a photo (JPEG, PNG or WebP)",
)
async def upload_media(
    staff: ContentStaff,
    place_id: uuid.UUID,
    db: DbSession,
    settings: AppSettings,
    file: Annotated[UploadFile, File()],
    rights_confirmed: Annotated[bool, Form()] = False,
    alt_sq: Annotated[str | None, Form(max_length=300)] = None,
    alt_en: Annotated[str | None, Form(max_length=300)] = None,
    credit: Annotated[str | None, Form(max_length=200)] = None,
    license: Annotated[str | None, Form(max_length=100)] = None,
) -> PlaceAdminDetail:
    limit = settings.max_image_mb * 1024 * 1024
    data = await file.read(limit + 1)  # never read more than the limit into memory
    if len(data) > limit:
        raise BusinessRuleError(f"The file is larger than {settings.max_image_mb} MB.", code="file_too_large")
    return await MediaService(db, settings, staff).upload(
        place_id,
        data,
        filename=file.filename,
        alt_sq=alt_sq,
        alt_en=alt_en,
        credit=credit,
        license=license,
        rights_confirmed=rights_confirmed,
    )


@router.post(
    "/places/{place_id}/model",
    response_model=PlaceAdminDetail,
    status_code=status.HTTP_201_CREATED,
    summary="Upload the 3D model (.glb, self-contained, no CDN-decoded compression)",
)
async def upload_model(
    staff: ContentStaff,
    place_id: uuid.UUID,
    db: DbSession,
    settings: AppSettings,
    file: Annotated[UploadFile, File()],
    rights_confirmed: Annotated[bool, Form()] = False,
    alt_sq: Annotated[str | None, Form(max_length=300)] = None,
    alt_en: Annotated[str | None, Form(max_length=300)] = None,
    caption_sq: Annotated[str | None, Form(max_length=300)] = None,
    caption_en: Annotated[str | None, Form(max_length=300)] = None,
    credit: Annotated[str | None, Form(max_length=200)] = None,
    license: Annotated[str | None, Form(max_length=100)] = None,
) -> PlaceAdminDetail:
    limit = settings.max_model_mb * 1024 * 1024
    data = await file.read(limit + 1)
    if len(data) > limit:
        raise BusinessRuleError(f"The model is larger than {settings.max_model_mb} MB.", code="file_too_large")
    return await MediaService(db, settings, staff).upload_model(
        place_id,
        data,
        filename=file.filename,
        alt_sq=alt_sq,
        alt_en=alt_en,
        caption_sq=caption_sq,
        caption_en=caption_en,
        credit=credit,
        license=license,
        rights_confirmed=rights_confirmed,
    )


@router.patch("/media/{media_id}", response_model=PlaceAdminDetail, summary="Edit photo details, order or cover")
async def update_media(
    staff: ContentStaff, media_id: uuid.UUID, body: MediaUpdateIn, db: DbSession, settings: AppSettings
) -> PlaceAdminDetail:
    return await MediaService(db, settings, staff).update(media_id, body)


@router.delete("/media/{media_id}", response_model=PlaceAdminDetail, summary="Remove a photo")
async def delete_media(
    staff: ContentStaff, media_id: uuid.UUID, db: DbSession, settings: AppSettings
) -> PlaceAdminDetail:
    return await MediaService(db, settings, staff).delete(media_id)


# Registered last: "/places/{id}/{action}" would otherwise shadow "/places/{id}/media".
@router.post("/places/{place_id}/{action}", response_model=PlaceAdminDetail, summary="Workflow step")
async def workflow(
    staff: ContentStaff,
    place_id: uuid.UUID,
    action: WorkflowAction,
    db: DbSession,
    settings: AppSettings,
    body: WorkflowIn | None = None,
) -> PlaceAdminDetail:
    """submit (editor) · approve / reject (approver, not own submission) · unpublish · archive · restore."""
    return await PlaceAdminService(db, settings, staff).transition(place_id, action, body.note if body else None)
