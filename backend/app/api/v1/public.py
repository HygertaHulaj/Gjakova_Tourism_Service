"""Public read-only API for visitors. No authentication; published content only (see repositories/public_content)."""

import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Path, Query, Request, Response
from sqlalchemy import select
from starlette.concurrency import run_in_threadpool

from app.ai.dependencies import AI
from app.core.client_ip import client_ip
from app.core.dependencies import AppSettings, DbSession, RequestLocale
from app.core.errors import NotFoundError, RateLimitedError
from app.core.rate_limit import SlidingWindowLimiter
from app.knowledge.assistant import AssistantService
from app.models import Business, Category, Place, PlaceMedia
from app.repositories.public_content import visible_places_filter
from app.schemas.common import ERROR_RESPONSES, NOT_FOUND_RESPONSE, Page
from app.schemas.knowledge import AssistantIn, AssistantOut, AssistantSourceOut
from app.schemas.planner import (
    EventPlanOut,
    FeaturesOut,
    NarrativeOut,
    NarrativeStopOut,
    PlanNarrativeOut,
    PlanOut,
    PlanRequest,
)
from app.schemas.public import CategoryOut, LocationKind, MapMarker, PlaceDetail, PlaceSummary
from app.services.business_publication import BUSINESS_MEDIA_PREFIX
from app.services.owner_business import asset_prefix
from app.services.planner.narrative import NarrativeCache, NarrativeService
from app.services.planner.service import PlannerService
from app.services.public_content import PublicContentService
from app.services.storage import get_private_storage

router = APIRouter(prefix="/public", tags=["public"], responses=ERROR_RESPONSES)

SlugParam = Annotated[str, Path(pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$", max_length=120)]


def _cacheable(response: Response, settings: AppSettings) -> None:
    if settings.public_cache_seconds:
        response.headers["Cache-Control"] = f"public, max-age={settings.public_cache_seconds}"
    # The language can come from Accept-Language, so caches must keep one copy per language.
    response.headers["Vary"] = "Accept-Language"


async def _place_cache(response: Response, settings: AppSettings, db: DbSession) -> None:
    _cacheable(response, settings)
    if await db.scalar(select(Business.id).where(Business.place_id.is_not(None)).limit(1)):
        response.headers["Cache-Control"] = "no-store"


@router.get("/business-assets/{asset_id}")
async def business_asset(
    asset_id: uuid.UUID,
    db: DbSession,
    settings: AppSettings,
    variant: Literal["sm", "md", "lg"] = "md",
) -> Response:
    business_id = await db.scalar(
        select(Business.id)
        .join(Place, Place.id == Business.place_id)
        .join(Category, Category.id == Place.category_id)
        .join(PlaceMedia, PlaceMedia.place_id == Place.id)
        .where(
            visible_places_filter(include_demo=settings.demo_content_visible),
            Category.is_active.is_(True),
            Business.publication_status == "published",
            PlaceMedia.rights_confirmed.is_(True),
            PlaceMedia.storage_key == BUSINESS_MEDIA_PREFIX + str(asset_id),
        )
    )
    if business_id is not None:
        try:
            data = await run_in_threadpool(
                get_private_storage(settings).read, f"{asset_prefix(business_id, asset_id)}/{variant}.webp"
            )
            return Response(
                data,
                media_type="image/webp",
                headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"},
            )
        except FileNotFoundError:
            pass
    raise NotFoundError("Photo not found.", headers={"Cache-Control": "no-store"})


@router.get("/categories", response_model=list[CategoryOut], summary="List place categories")
async def list_categories(
    db: DbSession,
    settings: AppSettings,
    locale: RequestLocale,
    response: Response,
    kind: LocationKind | None = None,
) -> list[CategoryOut]:
    await _place_cache(response, settings, db)
    return await PublicContentService(db, settings).categories(locale, kind)


@router.get("/places", response_model=Page[PlaceSummary], summary="List published places")
async def list_places(
    db: DbSession,
    settings: AppSettings,
    locale: RequestLocale,
    response: Response,
    category: Annotated[str | None, Query(pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$", max_length=80)] = None,
    kind: LocationKind | None = None,
    q: Annotated[
        str | None, Query(max_length=100, description="Search names, short descriptions and business descriptions")
    ] = None,
    page: Annotated[int, Query(ge=1, le=1000)] = 1,
    size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> Page[PlaceSummary]:
    await _place_cache(response, settings, db)
    return await PublicContentService(db, settings).places(
        locale=locale, category=category, search=q, page=page, size=size, kind=kind
    )


@router.get("/map", response_model=list[MapMarker], summary="All published places as map markers")
async def map_markers(
    db: DbSession,
    settings: AppSettings,
    locale: RequestLocale,
    response: Response,
    category: Annotated[str | None, Query(pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$", max_length=80)] = None,
    kind: LocationKind | None = None,
) -> list[MapMarker]:
    """One request for the whole map (no paging). Coordinates come from the database (verified by staff)."""
    await _place_cache(response, settings, db)
    return await PublicContentService(db, settings).map_markers(locale, category, kind)


@router.get(
    "/places/{slug}",
    response_model=PlaceDetail,
    summary="Get a published place",
    responses=NOT_FOUND_RESPONSE,
)
async def get_place(
    slug: SlugParam, db: DbSession, settings: AppSettings, locale: RequestLocale, response: Response
) -> PlaceDetail:
    detail = await PublicContentService(db, settings).place(slug, locale)
    await _place_cache(response, settings, db)
    return detail


@router.post("/plan", response_model=EventPlanOut | PlanOut, summary="Plan a visit (deterministic, no AI)")
async def plan_visit(
    body: PlanRequest, db: DbSession, settings: AppSettings, locale: RequestLocale, response: Response
) -> EventPlanOut | PlanOut:
    """Selects and orders published places that fit the available time and are open at the time of the visit.

    Uses only verified data (opening hours, visit durations, verified walking times where available); every
    travel leg says whether it is a verified time or an estimate. Plans are not stored (ADR-12).
    """
    response.headers["Cache-Control"] = "no-store"  # depends on the current time
    return await PlannerService(db, settings).plan(body, locale)


def _limit_ai_requests(request: Request, settings: AppSettings) -> None:
    """Questions and plan descriptions share one per-IP budget (they may both cost AI tokens)."""
    limiter: SlidingWindowLimiter = request.app.state.assistant_limiter
    ip = client_ip(request, settings.trusted_proxy_ips)
    wait = limiter.retry_after(ip)
    if wait is not None:
        raise RateLimitedError(
            "Too many requests. Please wait a moment.", code="rate_limited", headers={"Retry-After": str(wait)}
        )
    limiter.hit(ip)


@router.get("/features", response_model=FeaturesOut, summary="Which optional features are available")
async def features(ai: AI, settings: AppSettings, response: Response) -> FeaturesOut:
    _cacheable(response, settings)
    return FeaturesOut(ai=ai.enabled)


@router.post(
    "/plan/narrative",
    response_model=PlanNarrativeOut,
    summary="Plan a visit and describe it in words (AI); the plan itself stays deterministic",
)
async def plan_narrative(
    body: PlanRequest, request: Request, db: DbSession, settings: AppSettings, locale: RequestLocale, ai: AI,
    response: Response,
) -> PlanNarrativeOut:  # fmt: skip
    """Recomputes the plan (never trusts a plan sent by the client) and asks the AI for an intro, one text per stop
    and a closing line. The text is returned only if it covers exactly the plan's stops in order, every number in
    it comes from the plan data, and it names no other place (ADR-42). Pass the plan's `start_at` to get the same
    plan as before.
    """
    response.headers["Cache-Control"] = "no-store"
    if not body.include_events:
        _limit_ai_requests(request, settings)
    plan = await PlannerService(db, settings).plan(body, locale)
    if isinstance(plan, EventPlanOut):
        return PlanNarrativeOut(plan=plan, narrative=None, notice="events_enabled")
    cache: NarrativeCache = request.app.state.narrative_cache
    result = await NarrativeService(db, ai, cache, include_demo=settings.demo_content_visible).narrate(
        plan, body, locale
    )
    narrative = None
    if result.narrative is not None:
        narrative = NarrativeOut(
            intro=result.narrative.intro,
            stops=[NarrativeStopOut(slug=slug, text=text) for slug, text in result.narrative.stops],
            closing=result.narrative.closing,
        )
    return PlanNarrativeOut(plan=plan, narrative=narrative, notice=result.notice)


@router.post(
    "/assistant", response_model=AssistantOut, summary="Ask about Gjakova (answers from verified content only)"
)
async def ask_assistant(
    body: AssistantIn, request: Request, db: DbSession, settings: AppSettings, locale: RequestLocale, ai: AI,
    response: Response,
) -> AssistantOut:  # fmt: skip
    """Finds verified content matching the question (published places, approved documents).

    With AI configured, a short answer is written from those sources only and checked (cited sources, every number
    present in them); otherwise the matching sources are returned. Questions are not stored or logged (ADR-41).
    """
    _limit_ai_requests(request, settings)
    response.headers["Cache-Control"] = "no-store"
    result = await AssistantService(db, ai, include_demo=settings.demo_content_visible).ask(body.question, locale)
    return AssistantOut(
        mode=result.mode,
        answer=result.answer,
        notice=result.notice,
        sources=[
            AssistantSourceOut(
                id=s.id,
                type=s.type,
                title=s.title,
                place_slug=s.place_slug,
                place_name=s.place_name,
                source_label=s.source_label,
                source_url=s.source_url,
                snippet=s.snippet,
                locale=s.locale,
                is_demo=s.is_demo,
            )
            for s in result.sources
        ],
    )
