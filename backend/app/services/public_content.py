"""Visitor-facing read service: picks the language, applies visibility rules and maps rows to public schemas."""

import math
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import NotFoundError
from app.heritage.public import heritage_place_ids
from app.models import Category, PlaceMedia
from app.repositories import public_content as repo
from app.schemas.common import Page
from app.schemas.public import (
    CategoryOut,
    CategoryRef,
    HoursException,
    ImageOut,
    LocationKind,
    MapMarker,
    Model3DOut,
    NearbyPlace,
    OpeningHoursOut,
    PlaceDetail,
    PlaceSummary,
    WeeklyHours,
)
from app.services.business_publication import BUSINESS_MEDIA_PREFIX

EXCEPTION_WINDOW_DAYS = 30
NEARBY_RADIUS_METERS = 3000
NEARBY_LIMIT = 4
EARTH_RADIUS_METERS = 6_371_000
MAP_MARKER_LIMIT = 500  # far above the pilot's needs; protects the endpoint if content grows


def distance_meters(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Great-circle (haversine) distance. A straight line, never presented as a walking distance."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_RADIUS_METERS * math.asin(math.sqrt(a))


def image_out(media: PlaceMedia, locale: str, settings: Settings) -> ImageOut:
    base = f"{settings.media_url.rstrip('/')}/{media.storage_key}"
    urls = {size: f"{base}/{size}.webp" for size in ("sm", "md", "lg")}
    if media.storage_key.startswith(BUSINESS_MEDIA_PREFIX):
        asset_id = media.storage_key.removeprefix(BUSINESS_MEDIA_PREFIX)
        urls = {size: f"/api/v1/public/business-assets/{asset_id}?variant={size}" for size in urls}
    return ImageOut(
        urls=urls,
        width=media.width,
        height=media.height,
        alt=str(media.alt_text.get(locale) or ""),
        caption=media.caption.get(locale),
        credit=media.credit,
    )


def category_name(category: Category, locale: str) -> str:
    """Name in the requested language, falling back to Albanian, English, then the slug."""
    names = {t.locale: t.name for t in category.translations}
    return names.get(locale) or names.get("sq") or names.get("en") or category.slug


def _summary(row: repo.PlaceRow, image: ImageOut | None = None, has_model: bool = False) -> dict[str, object]:
    place, text = row.place, row.translation
    return {
        "slug": place.slug,
        "kind": "business" if row.managed else "attraction",
        "locale": text.locale,
        "name": text.name,
        "short_description": text.short_description,
        "category": CategoryRef(slug=place.category.slug, name=category_name(place.category, text.locale)),
        "latitude": float(place.latitude),
        "longitude": float(place.longitude),
        "visit_duration_minutes": place.visit_duration_minutes,
        "is_free": place.is_free,
        "admission_fee": place.admission_fee,
        "currency": place.currency,
        "wheelchair_access": place.wheelchair_access,
        "is_demo": place.is_demo,
        "image": image,
        "has_model_3d": has_model,
    }


class PublicContentService:
    def __init__(self, db: AsyncSession, settings: Settings) -> None:
        self.db = db
        self.settings = settings

    async def categories(self, locale: str, kind: LocationKind | None = None) -> list[CategoryOut]:
        rows = await repo.list_categories(
            self.db, include_demo=self.settings.demo_content_visible, locale=locale, kind=kind
        )
        return [
            CategoryOut(slug=c.slug, name=category_name(c, locale), icon=c.icon, place_count=count) for c, count in rows
        ]

    async def places(
        self,
        *,
        locale: str,
        category: str | None,
        search: str | None,
        page: int,
        size: int,
        kind: LocationKind | None = None,
    ) -> Page[PlaceSummary]:
        filters = repo.PlaceFilters(
            locale=locale,
            include_demo=self.settings.demo_content_visible,
            category_slug=category,
            kind=kind,
            search=search.strip() if search and search.strip() else None,
        )
        rows, total = await repo.list_places(self.db, filters, offset=(page - 1) * size, limit=size)
        ids = [r.place.id for r in rows]
        images = await repo.public_images(self.db, ids)
        models = await repo.public_models(self.db, ids)
        items = [
            PlaceSummary(**_summary(r, self._cover(images.get(r.place.id), locale), r.place.id in models)) for r in rows
        ]
        return Page[PlaceSummary].build(items, total, page, size)

    async def map_markers(self, locale: str, category: str | None, kind: LocationKind | None = None) -> list[MapMarker]:
        """All visible places for the map in one response (no paging), sorted by name."""
        rows = await repo.all_visible_places(
            self.db, locale=locale, include_demo=self.settings.demo_content_visible, kind=kind
        )
        if category:
            rows = [r for r in rows if r.place.category.slug == category]
        rows = sorted(rows, key=lambda r: r.translation.name.lower())[:MAP_MARKER_LIMIT]
        ids = [r.place.id for r in rows]
        images = await repo.public_images(self.db, ids)
        models = await repo.public_models(self.db, ids)
        stories = await heritage_place_ids(self.db, self.settings, ids)
        markers = []
        for row in rows:
            place, text = row.place, row.translation
            cover = self._cover(images.get(place.id), locale)
            markers.append(
                MapMarker(
                    slug=place.slug,
                    kind="business" if row.managed else "attraction",
                    name=text.name,
                    short_description=text.short_description,
                    category=CategoryRef(slug=place.category.slug, name=category_name(place.category, locale)),
                    category_icon=place.category.icon,
                    latitude=float(place.latitude),
                    longitude=float(place.longitude),
                    visit_duration_minutes=place.visit_duration_minutes,
                    is_free=place.is_free,
                    wheelchair_access=place.wheelchair_access,
                    is_demo=place.is_demo,
                    thumbnail=cover.urls["sm"] if cover else None,
                    thumbnail_alt=cover.alt if cover else "",
                    has_model_3d=place.id in models,
                    has_heritage=place.id in stories,
                )
            )
        return markers

    def _cover(self, media: list[PlaceMedia] | None, locale: str) -> ImageOut | None:
        return image_out(media[0], locale, self.settings) if media else None

    async def _nearby(self, row: repo.PlaceRow, locale: str) -> list[NearbyPlace]:
        here = (float(row.place.latitude), float(row.place.longitude))
        others = await repo.all_visible_places(self.db, locale=locale, include_demo=self.settings.demo_content_visible)
        candidates = []
        for other in others:
            if other.place.id == row.place.id:
                continue
            meters = distance_meters(*here, float(other.place.latitude), float(other.place.longitude))
            if meters <= NEARBY_RADIUS_METERS:
                candidates.append((meters, other))
        candidates.sort(key=lambda pair: (pair[0], pair[1].translation.name))
        chosen = candidates[:NEARBY_LIMIT]
        images = await repo.public_images(self.db, [o.place.id for _, o in chosen])
        return [
            NearbyPlace(
                slug=o.place.slug,
                kind="business" if o.managed else "attraction",
                name=o.translation.name,
                category=CategoryRef(slug=o.place.category.slug, name=category_name(o.place.category, locale)),
                distance_meters=round(meters / 10) * 10,
                image=self._cover(images.get(o.place.id), locale),
            )
            for meters, o in chosen
        ]

    async def place(self, slug: str, locale: str) -> PlaceDetail:
        row = await repo.get_place(self.db, slug, locale=locale, include_demo=self.settings.demo_content_visible)
        if row is None:
            # Same answer for "does not exist" and "not published": unpublished content is not disclosed.
            raise NotFoundError("Place not found.", code="place_not_found")

        place, text = row.place, row.translation
        tz = ZoneInfo(self.settings.timezone)
        today = datetime.now(tz).date()
        exceptions = await repo.upcoming_exceptions(
            self.db, place.id, start=today, end=today + timedelta(days=EXCEPTION_WINDOW_DAYS)
        )
        hours = OpeningHoursOut(
            mode=place.opening_hours_mode,
            timezone=self.settings.timezone,
            weekly=[
                WeeklyHours(weekday=h.weekday, opens_at=h.opens_at, closes_at=h.closes_at)
                for h in repo.hours_valid_on(place.opening_hours, today)
            ],
            exceptions=[
                HoursException(
                    date=e.date, is_closed=e.is_closed, opens_at=e.opens_at, closes_at=e.closes_at, note=e.note
                )
                for e in exceptions
            ],
            notes=text.opening_notes,
        )
        photos = (await repo.public_images(self.db, [place.id])).get(place.id, [])
        images = [image_out(m, locale, self.settings) for m in photos]
        model = (await repo.public_models(self.db, [place.id])).get(place.id)
        return PlaceDetail(
            **_summary(row, images[0] if images else None, model is not None),
            description=text.description,
            services=text.services if row.managed else None,
            history=text.history,
            address=text.address,
            price_notes=text.price_notes,
            accessibility_notes=text.accessibility_notes,
            phone=place.phone,
            email=place.email,
            website=place.website,
            opening_hours=hours,
            images=images,
            model_3d=Model3DOut(
                url=f"{self.settings.media_url.rstrip('/')}/{model.storage_key}/model.glb",
                size_bytes=model.size_bytes,
                alt=str(model.alt_text.get(locale) or ""),
                caption=model.caption.get(locale),
                credit=model.credit,
                is_placeholder=model.is_demo,
            )
            if model
            else None,
            nearby=await self._nearby(row, locale),
            has_heritage=bool(await heritage_place_ids(self.db, self.settings, [place.id])),
            verified_at=place.verified_at,
            updated_at=max(place.updated_at, text.updated_at),
        )
