"""Guided tours: staff editing and review, and the approved public version for visitors (no account needed)."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Response

from app.core.auth import StaffPrincipal, require_any_permission
from app.core.dependencies import AppSettings, DbSession, RequestLocale
from app.core.permissions import PLACES_EDIT, PLACES_REVIEW
from app.schemas.common import ERROR_RESPONSES
from app.schemas.tours import (
    AdminTourOut,
    AdminTourSummary,
    PublicTour,
    PublicTourSummary,
    TourAction,
    TourActionIn,
    TourIn,
)
from app.services.tours import TourService

admin_router = APIRouter(prefix="/admin/tours", tags=["admin: tours"], responses=ERROR_RESPONSES)
public_router = APIRouter(prefix="/public/tours", tags=["public"], responses=ERROR_RESPONSES)
Staff = Annotated[StaffPrincipal, Depends(require_any_permission(PLACES_EDIT, PLACES_REVIEW))]
Slug = Annotated[str, Path(pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$", max_length=120)]


@admin_router.get("", response_model=list[AdminTourSummary], summary="All tours (any status)")
async def list_tours(staff: Staff, db: DbSession, settings: AppSettings) -> list[AdminTourSummary]:
    return await TourService(db, settings, staff).listing()


@admin_router.get("/{tour_id}", response_model=AdminTourOut, summary="One tour with stops and readiness issues")
async def get_tour(tour_id: uuid.UUID, staff: Staff, db: DbSession, settings: AppSettings) -> AdminTourOut:
    return await TourService(db, settings, staff).detail(tour_id)


@admin_router.put("/{tour_id}", response_model=AdminTourOut, summary="Save texts, timing and stops (editors)")
async def save_tour(
    tour_id: uuid.UUID, body: TourIn, staff: Staff, db: DbSession, settings: AppSettings
) -> AdminTourOut:
    return await TourService(db, settings, staff).update(tour_id, body)


@admin_router.post(
    "/{tour_id}/{action}",
    response_model=AdminTourOut,
    summary="submit (editor) · approve / return (another reviewer) · archive · restore",
)
async def tour_action(
    tour_id: uuid.UUID, action: TourAction, body: TourActionIn, staff: Staff, db: DbSession, settings: AppSettings
) -> AdminTourOut:
    return await TourService(db, settings, staff).transition(tour_id, action, body.revision, body.note)


@public_router.get("", response_model=list[PublicTourSummary], summary="Published guided tours")
async def public_tours(
    response: Response, db: DbSession, settings: AppSettings, locale: RequestLocale
) -> list[PublicTourSummary]:
    response.headers["Cache-Control"] = "no-store"
    return await TourService(db, settings).public_list(locale)


@public_router.get("/{slug}", response_model=PublicTour, summary="A published tour with its stops")
async def public_tour(
    slug: Slug, response: Response, db: DbSession, settings: AppSettings, locale: RequestLocale
) -> PublicTour:
    response.headers["Cache-Control"] = "no-store"
    return await TourService(db, settings).public_detail(slug, locale)
