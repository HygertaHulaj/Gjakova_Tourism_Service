"""The ONLY path by which public endpoints read places (ADR-5).

Every query here applies `visible_places_filter`: published status, plus demo rows hidden when demo content is
not visible (always in production). A place is returned in a language only if it has a translation in that
language. Admin code must not use this module, and public code must not query `Place` directly.
"""

import uuid
from dataclasses import dataclass
from datetime import date

from sqlalchemy import ColumnElement, Select, and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute, selectinload

from app.models import Business, Category, OpeningHours, OpeningHoursException, Place, PlaceMedia, PlaceTranslation
from app.models.enums import ContentStatus, MediaKind
from app.schemas.public import LocationKind

# Albanian letters folded for search, so "gjakove" finds "Gjakovë" and "car" finds "çar" (applied after lower()).
_FOLD_FROM = "ëç"
_FOLD_TO = "ec"


def managed_place(
    place_id: ColumnElement[uuid.UUID] | InstrumentedAttribute[uuid.UUID] | InstrumentedAttribute[uuid.UUID | None],
) -> ColumnElement[bool]:
    return select(Business.id).where(Business.place_id == place_id).correlate_except(Business).exists()


def visible_places_filter(*, include_demo: bool) -> ColumnElement[bool]:
    withdrawn = (
        select(Business.id)
        .where(
            Business.place_id == Place.id,
            or_(
                Business.publication_status != "published",
                Business.approved_version_id.is_(None),
                Place.verified_at.is_(None),
            ),
        )
        .correlate(Place)
        .exists()
    )
    condition = and_(Place.status == ContentStatus.PUBLISHED, ~withdrawn)
    if not include_demo:
        condition = and_(condition, Place.is_demo.is_(False))
    return condition


def _fold(
    expression: ColumnElement[str] | InstrumentedAttribute[str] | InstrumentedAttribute[str | None],
) -> ColumnElement[str]:
    return func.translate(func.lower(expression), _FOLD_FROM, _FOLD_TO)


def _escape_like(text: str) -> str:
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


@dataclass(frozen=True)
class PlaceRow:
    place: Place
    translation: PlaceTranslation
    managed: bool


@dataclass(frozen=True)
class PlaceFilters:
    locale: str
    include_demo: bool
    category_slug: str | None = None
    search: str | None = None
    kind: LocationKind | None = None


def _places_query(filters: PlaceFilters) -> Select[Place, PlaceTranslation, bool]:
    managed = managed_place(Place.id)
    query = (
        select(Place, PlaceTranslation, managed)
        .join(PlaceTranslation, and_(PlaceTranslation.place_id == Place.id, PlaceTranslation.locale == filters.locale))
        .join(Category, Category.id == Place.category_id)
        .where(visible_places_filter(include_demo=filters.include_demo), Category.is_active.is_(True))
    )
    if filters.kind:
        query = query.where(managed if filters.kind == "business" else ~managed)
    if filters.category_slug:
        query = query.where(Category.slug == filters.category_slug)
    if filters.search:
        pattern = f"%{_escape_like(filters.search.lower())}%"
        folded = func.translate(pattern, _FOLD_FROM, _FOLD_TO)
        query = query.where(
            or_(
                _fold(PlaceTranslation.name).like(folded, escape="\\"),
                _fold(PlaceTranslation.short_description).like(folded, escape="\\"),
                and_(managed, _fold(PlaceTranslation.description).like(folded, escape="\\")),
            )
        )
    return query


async def list_places(
    db: AsyncSession, filters: PlaceFilters, *, offset: int, limit: int
) -> tuple[list[PlaceRow], int]:
    query = _places_query(filters)
    total = await db.scalar(select(func.count()).select_from(query.order_by(None).subquery()))
    rows = await db.execute(query.order_by(func.lower(PlaceTranslation.name), Place.slug).offset(offset).limit(limit))
    return [PlaceRow(place, translation, managed) for place, translation, managed in rows], int(total or 0)


async def get_place(db: AsyncSession, slug: str, *, locale: str, include_demo: bool) -> PlaceRow | None:
    query = (
        _places_query(PlaceFilters(locale=locale, include_demo=include_demo))
        .where(Place.slug == slug)
        .options(selectinload(Place.opening_hours))
    )
    row = (await db.execute(query)).first()
    return PlaceRow(row[0], row[1], row[2]) if row else None


async def upcoming_exceptions(
    db: AsyncSession, place_id: uuid.UUID, *, start: date, end: date
) -> list[OpeningHoursException]:
    query = (
        select(OpeningHoursException)
        .where(
            OpeningHoursException.place_id == place_id,
            OpeningHoursException.date >= start,
            OpeningHoursException.date <= end,
        )
        .order_by(OpeningHoursException.date)
    )
    return list((await db.scalars(query)).all())


def hours_valid_on(hours: list[OpeningHours], day: date) -> list[OpeningHours]:
    return [
        h for h in hours if (h.valid_from is None or h.valid_from <= day) and (h.valid_to is None or h.valid_to >= day)
    ]


async def list_categories(
    db: AsyncSession, *, include_demo: bool, locale: str, kind: LocationKind | None = None
) -> list[tuple[Category, int]]:
    """Active categories with their number of visible places (0 included, so filters can show every category)."""
    count_query = select(Place.category_id, func.count().label("n")).where(
        visible_places_filter(include_demo=include_demo)
    )
    if kind:
        managed = managed_place(Place.id)
        count_query = count_query.join(
            PlaceTranslation, and_(PlaceTranslation.place_id == Place.id, PlaceTranslation.locale == locale)
        ).where(managed if kind == "business" else ~managed)
    counts = count_query.group_by(Place.category_id).subquery()
    query = (
        select(Category, func.coalesce(counts.c.n, 0))
        .outerjoin(counts, counts.c.category_id == Category.id)
        .where(Category.is_active.is_(True))
        .order_by(Category.sort_order, Category.slug)
    )
    return [(category, int(n)) for category, n in await db.execute(query)]


async def public_images(db: AsyncSession, place_ids: list[uuid.UUID]) -> dict[uuid.UUID, list[PlaceMedia]]:
    """Photos visitors may see (usage rights confirmed), per place, cover first then the editor's order."""
    if not place_ids:
        return {}
    query = (
        select(PlaceMedia)
        .where(
            PlaceMedia.place_id.in_(place_ids),
            PlaceMedia.kind == MediaKind.IMAGE,
            PlaceMedia.rights_confirmed.is_(True),
        )
        .order_by(PlaceMedia.place_id, PlaceMedia.is_primary.desc(), PlaceMedia.sort_order, PlaceMedia.created_at)
    )
    images: dict[uuid.UUID, list[PlaceMedia]] = {}
    for media in await db.scalars(query):
        images.setdefault(media.place_id, []).append(media)
    return images


async def all_visible_places(
    db: AsyncSession, *, locale: str, include_demo: bool, kind: LocationKind | None = None
) -> list[PlaceRow]:
    """Every visible place in a language (for nearby suggestions; tens of rows at municipal scale)."""
    rows = await db.execute(_places_query(PlaceFilters(locale=locale, include_demo=include_demo, kind=kind)))
    return [PlaceRow(place, translation, managed) for place, translation, managed in rows]


async def public_models(db: AsyncSession, place_ids: list[uuid.UUID]) -> dict[uuid.UUID, PlaceMedia]:
    """The 3D model per place that visitors may see (usage rights confirmed)."""
    if not place_ids:
        return {}
    query = select(PlaceMedia).where(
        PlaceMedia.place_id.in_(place_ids),
        PlaceMedia.kind == MediaKind.MODEL_3D,
        PlaceMedia.rights_confirmed.is_(True),
    )
    return {m.place_id: m for m in await db.scalars(query)}
