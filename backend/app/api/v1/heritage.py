"""Heritage storytelling, festivals and the staff draft import."""

from typing import Annotated

from fastapi import APIRouter, Depends, Path, Response

from app.core.auth import StaffPrincipal, require_permission
from app.core.dependencies import AppSettings, DbSession, RequestLocale
from app.core.errors import NotFoundError
from app.core.permissions import PLACES_EDIT
from app.heritage import public as heritage
from app.heritage.importer import import_heritage
from app.schemas.common import ERROR_RESPONSES
from app.schemas.heritage import (
    FestivalOut,
    FestivalSummaryOut,
    HeritageImportIn,
    HeritageImportOut,
    PlaceHeritageOut,
)

public_router = APIRouter(prefix="/public", tags=["public"], responses=ERROR_RESPONSES)
admin_router = APIRouter(prefix="/admin/knowledge", tags=["admin: knowledge"])

Slug = Annotated[str, Path(pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$", max_length=120)]
Editor = Annotated[StaffPrincipal, Depends(require_permission(PLACES_EDIT))]


@public_router.get(
    "/places/{slug}/heritage",
    response_model=PlaceHeritageOut,
    summary="Approved heritage storytelling sections of a published place",
)
async def place_heritage(
    slug: Slug, response: Response, db: DbSession, settings: AppSettings, locale: RequestLocale
) -> PlaceHeritageOut:
    response.headers["Cache-Control"] = "no-store"  # approvals and withdrawals must show at once
    return await heritage.place_heritage(db, settings, slug, locale)


@public_router.get("/festivals", response_model=list[FestivalSummaryOut], summary="Festivals with an approved overview")
async def list_festivals(
    response: Response, db: DbSession, settings: AppSettings, locale: RequestLocale
) -> list[FestivalSummaryOut]:
    response.headers["Cache-Control"] = "no-store"
    return await heritage.festivals(db, settings, locale)


@public_router.get(
    "/festivals/{series}",
    response_model=FestivalOut,
    summary="A festival: approved overview plus its published editions and sessions (upcoming, ongoing and past)",
)
async def get_festival(
    series: Slug, response: Response, db: DbSession, settings: AppSettings, locale: RequestLocale
) -> FestivalOut:
    response.headers["Cache-Control"] = "no-store"
    return await heritage.festival(db, settings, series, locale)


@admin_router.post(
    "/heritage-import",
    response_model=HeritageImportOut,
    summary="Import the reviewed museum sections and festival overview as drafts (idempotent, never publishes)",
)
async def heritage_import(body: HeritageImportIn, staff: Editor, db: DbSession) -> HeritageImportOut:
    try:
        report = await import_heritage(
            db,
            staff.user.id,
            scopes=tuple(dict.fromkeys(body.scopes)),
            place_slug=body.place_slug,
            dry_run=body.dry_run,
        )
    except LookupError:
        raise NotFoundError("No place with that slug.", code="place_not_found") from None
    return HeritageImportOut(**report.__dict__)
