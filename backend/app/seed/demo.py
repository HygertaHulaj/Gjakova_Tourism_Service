"""Development seed data.

    python -m app.seed.demo            # create or update the baseline categories and the demo places
    python -m app.seed.demo --reset    # delete demo places and demo QR codes (categories are kept)

Rules:
  * NOTHING here is real tourism information. Demo places have invented names prefixed "[DEMO]", invented
    descriptions, placeholder coordinates scattered around the town centre and invented hours/prices.
    Every demo row has is_demo = true so it can be found and removed.
  * Categories are a *proposed* baseline taxonomy (no facts), to be confirmed with the Municipality.
  * Refuses to run when ENVIRONMENT=production.
  * Idempotent: running it twice gives the same result (rows are matched by slug / code).
"""

import argparse
import asyncio
import logging
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime, time
from decimal import Decimal

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.db.session import get_engine, get_sessionmaker
from app.knowledge.indexer import rebuild_all
from app.models import Category, CategoryTranslation, OpeningHours, Place, PlaceMedia, PlaceTranslation, QRCode
from app.models.enums import ContentStatus, MediaKind, OpeningHoursMode, WheelchairAccess
from app.seed.placeholder_model import build_glb
from app.services.storage import get_storage

logger = logging.getLogger("stacknova.seed")

DEMO_PREFIX = "[DEMO]"
DEMO_SOURCE = "DEMO DATA - not verified (development only)"
# The demo place that gets the generated placeholder 3D model (Phase 9).
PLACEHOLDER_MODEL_PLACE = "demo-heritage-site-1"

# slug, icon, sq name, en name
CATEGORIES: tuple[tuple[str, str, str, str], ...] = (
    ("heritage", "landmark", "Trashëgimi kulturore", "Cultural heritage"),
    ("religious-sites", "church", "Objekte fetare", "Religious sites"),
    ("museums", "museum", "Muze", "Museums"),
    ("nature", "trees", "Natyrë", "Nature"),
    ("food-and-drink", "utensils", "Ushqim dhe pije", "Food and drink"),
    ("crafts-and-shopping", "shopping-bag", "Zeje dhe blerje", "Crafts and shopping"),
)

# Placeholder reference point for demo coordinates (approximate town centre). Not a verified location.
_CENTRE_LAT = Decimal("42.380300")
_CENTRE_LNG = Decimal("20.430800")

_WEEKDAYS = range(5)  # Monday to Friday
_ALL_DAYS = range(7)


@dataclass(frozen=True)
class DemoPlace:
    slug: str
    category: str
    number: int
    d_lat: str  # offset from the reference point, degrees
    d_lng: str
    duration: int
    status: ContentStatus
    hours_mode: OpeningHoursMode
    wheelchair: WheelchairAccess
    is_free: bool
    fee: Decimal | None
    hours: list[tuple[int, time, time]] = field(default_factory=list)
    qr_code: str | None = None


DEMO_PLACES: tuple[DemoPlace, ...] = (
    DemoPlace(
        "demo-heritage-site-1",
        "heritage",
        1,
        "0.0012",
        "-0.0015",
        30,
        ContentStatus.PUBLISHED,
        OpeningHoursMode.ALWAYS_OPEN,
        WheelchairAccess.LIMITED,
        True,
        None,
        qr_code="demx22",
    ),
    DemoPlace(
        "demo-museum-2",
        "museums",
        2,
        "-0.0008",
        "0.0010",
        60,
        ContentStatus.PUBLISHED,
        OpeningHoursMode.REGULAR,
        WheelchairAccess.YES,
        False,
        Decimal("2.00"),
        hours=[(d, time(9), time(17)) for d in _WEEKDAYS] + [(5, time(10), time(14))],
        qr_code="demx33",
    ),
    DemoPlace(
        "demo-religious-site-3",
        "religious-sites",
        3,
        "0.0020",
        "0.0005",
        20,
        ContentStatus.PUBLISHED,
        OpeningHoursMode.REGULAR,
        WheelchairAccess.NO,
        True,
        None,
        hours=[(d, s, e) for d in _ALL_DAYS for s, e in ((time(8), time(12)), (time(14), time(18)))],
        qr_code="demx44",
    ),
    DemoPlace(
        "demo-craft-workshop-4",
        "crafts-and-shopping",
        4,
        "-0.0015",
        "-0.0020",
        45,
        ContentStatus.IN_REVIEW,
        OpeningHoursMode.BY_APPOINTMENT,
        WheelchairAccess.UNKNOWN,
        False,
        None,
        qr_code="demx55",
    ),
    DemoPlace(
        "demo-park-5",
        "nature",
        5,
        "0.0035",
        "-0.0040",
        40,
        ContentStatus.DRAFT,
        OpeningHoursMode.UNKNOWN,
        WheelchairAccess.UNKNOWN,
        True,
        None,
        qr_code="demx66",
    ),
)


def _texts(p: DemoPlace) -> dict[str, dict[str, str]]:
    return {
        "sq": {
            "name": f"{DEMO_PREFIX} Vend shembull {p.number}",
            "short_description": "Të dhëna demonstruese për zhvillim. Nuk është informacion i verifikuar.",
            "description": "Ky tekst është i shpikur dhe shërben vetëm për testimin e platformës.",
            "address": "Adresë demonstruese",
        },
        "en": {
            "name": f"{DEMO_PREFIX} Sample place {p.number}",
            "short_description": "Demonstration data for development. Not verified information.",
            "description": "This text is invented and exists only to test the platform.",
            "address": "Demo address",
        },
    }


async def seed_categories(db: AsyncSession) -> dict[str, Category]:
    existing = {c.slug: c for c in (await db.scalars(select(Category))).all()}
    for order, (slug, icon, sq, en) in enumerate(CATEGORIES):
        category = existing.get(slug)
        if category is None:
            category = Category(slug=slug, icon=icon, sort_order=order)
            db.add(category)
            existing[slug] = category
        by_locale = {t.locale: t for t in category.translations}
        for locale, name in (("sq", sq), ("en", en)):
            if locale in by_locale:
                by_locale[locale].name = name
            else:
                category.translations.append(CategoryTranslation(locale=locale, name=name))
    await db.flush()
    return existing


async def seed_demo(db: AsyncSession) -> dict[str, int]:
    categories = await seed_categories(db)
    now = datetime.now(UTC)
    existing = {p.slug: p for p in (await db.scalars(select(Place).where(Place.is_demo.is_(True)))).all()}

    for spec in DEMO_PLACES:
        place = existing.get(spec.slug)
        if place is None:
            place = Place(slug=spec.slug, is_demo=True)
            db.add(place)
        place.category_id = categories[spec.category].id
        place.latitude = _CENTRE_LAT + Decimal(spec.d_lat)
        place.longitude = _CENTRE_LNG + Decimal(spec.d_lng)
        place.visit_duration_minutes = spec.duration
        place.is_free = spec.is_free
        place.admission_fee = spec.fee
        place.wheelchair_access = spec.wheelchair
        place.opening_hours_mode = spec.hours_mode
        # An honest source label, so seeded published places satisfy the publish checklist (Phase 6) and the
        # workflow can be demonstrated. The admin checklist still warns "demo content"; verified_at stays empty.
        place.verification_source = DEMO_SOURCE
        place.status = spec.status
        published = spec.status == ContentStatus.PUBLISHED
        place.approved_at = (place.approved_at or now) if published else None
        place.published_at = (place.published_at or now) if published else None
        place.submitted_at = (place.submitted_at or now) if spec.status != ContentStatus.DRAFT else None

        by_locale = {t.locale: t for t in place.translations}
        for locale, fields in _texts(spec).items():
            translation = by_locale.get(locale)
            if translation is None:
                translation = PlaceTranslation(locale=locale, **fields)
                place.translations.append(translation)
            else:
                for key, value in fields.items():
                    setattr(translation, key, value)
        await db.flush()

        # Hours are replaced wholesale so the seed always converges to the spec.
        await db.execute(delete(OpeningHours).where(OpeningHours.place_id == place.id))
        db.add_all(OpeningHours(place_id=place.id, weekday=d, opens_at=s, closes_at=e) for d, s, e in spec.hours)

        if spec.qr_code:
            qr = await db.scalar(select(QRCode).where(QRCode.code == spec.qr_code))
            if qr is None:
                db.add(QRCode(code=spec.qr_code, place_id=place.id, label=f"{DEMO_PREFIX} sign", is_demo=True))
            else:
                qr.place_id = place.id

        if spec.slug == PLACEHOLDER_MODEL_PLACE:
            await _seed_placeholder_model(db, place)

    await rebuild_all(db)  # demo places become searchable for the assistant (ADR-41)
    await db.commit()
    return {"categories": len(CATEGORIES), "places": len(DEMO_PLACES)}


async def _seed_placeholder_model(db: AsyncSession, place: Place) -> None:
    """Attaches the generated placeholder bridge (clearly flagged, not a real landmark) unless a model exists."""
    existing = await db.scalar(
        select(PlaceMedia).where(PlaceMedia.place_id == place.id, PlaceMedia.kind == MediaKind.MODEL_3D)
    )
    if existing is not None:
        return
    data = build_glb()
    media_id = uuid.uuid4()
    prefix = f"places/{place.id}/{media_id}"
    get_storage(get_settings()).save(f"{prefix}/model.glb", data)
    db.add(
        PlaceMedia(
            id=media_id,
            place_id=place.id,
            kind=MediaKind.MODEL_3D,
            storage_key=prefix,
            mime_type="model/gltf-binary",
            size_bytes=len(data),
            original_filename="placeholder-bridge.glb",
            alt_text={
                "sq": "Model zëvendësues: urë guri me hark mbi ujë. Nuk është modeli i një monumenti real.",
                "en": "Placeholder model: a stone arch bridge over water. Not a model of a real landmark.",
            },
            caption={
                "sq": "Model zëvendësues për zhvillim",
                "en": "Placeholder model for development",
            },
            credit="StackNova (generated placeholder)",
            license="Development placeholder",
            rights_confirmed=True,
            is_demo=True,
        )
    )


async def reset_demo(db: AsyncSession) -> dict[str, int]:
    """Deletes demo places (translations, hours and media rows cascade), their media files, and demo QR codes.
    Real data is never touched."""
    prefixes = (
        await db.scalars(
            select(PlaceMedia.storage_key).join(Place, Place.id == PlaceMedia.place_id).where(Place.is_demo.is_(True))
        )
    ).all()
    qr_ids = (await db.scalars(delete(QRCode).where(QRCode.is_demo.is_(True)).returning(QRCode.id))).all()
    place_ids = (await db.scalars(delete(Place).where(Place.is_demo.is_(True)).returning(Place.id))).all()
    await db.commit()
    storage = get_storage(get_settings())
    for prefix in prefixes:
        storage.delete_prefix(prefix)
    return {"places": len(place_ids), "qr_codes": len(qr_ids)}


async def _main(reset: bool) -> None:
    if get_settings().environment == "production":
        raise SystemExit("Refusing to seed demo data in production.")
    try:
        async with get_sessionmaker()() as db:
            result = await (reset_demo(db) if reset else seed_demo(db))
        print(("Removed" if reset else "Seeded"), result)
    finally:
        await get_engine().dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--reset", action="store_true", help="delete demo places and demo QR codes")
    asyncio.run(_main(parser.parse_args().reset))
