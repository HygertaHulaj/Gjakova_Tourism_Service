"""Demo seed: idempotent, clearly marked, never touches real data."""

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Category, OpeningHours, Place, PlaceTranslation, QRCode
from app.models.enums import ContentStatus
from app.seed.demo import CATEGORIES, DEMO_PLACES, DEMO_PREFIX, DEMO_SOURCE, reset_demo, seed_demo
from tests.conftest import make_place


async def _count(db: AsyncSession, model: type) -> int:
    return int(await db.scalar(select(func.count()).select_from(model)) or 0)


async def test_seed_is_idempotent(db: AsyncSession) -> None:
    await seed_demo(db)
    first = [await _count(db, m) for m in (Category, Place, PlaceTranslation, OpeningHours, QRCode)]
    await seed_demo(db)
    second = [await _count(db, m) for m in (Category, Place, PlaceTranslation, OpeningHours, QRCode)]
    assert first == second
    assert first[0] == len(CATEGORIES)
    assert first[1] == len(DEMO_PLACES)


async def test_demo_data_is_clearly_marked(db: AsyncSession) -> None:
    await seed_demo(db)
    places = (await db.scalars(select(Place))).all()
    assert places
    for place in places:
        assert place.is_demo
        assert place.verification_source == DEMO_SOURCE  # labelled, never presented as verified
        assert place.verified_at is None
        assert {t.locale for t in place.translations} == {"sq", "en"}
        assert all(t.name.startswith(DEMO_PREFIX) for t in place.translations)
    assert all((await db.scalars(select(QRCode.is_demo))).all())


async def test_demo_covers_every_workflow_state(db: AsyncSession) -> None:
    await seed_demo(db)
    statuses = set((await db.scalars(select(Place.status))).all())
    assert {ContentStatus.DRAFT, ContentStatus.IN_REVIEW, ContentStatus.PUBLISHED} <= statuses


async def test_seeded_published_places_pass_the_publish_checklist(db: AsyncSession) -> None:
    from sqlalchemy.orm import selectinload

    from app.services.place_admin_service import publish_issues

    await seed_demo(db)
    published = (
        await db.scalars(
            select(Place)
            .where(Place.status == ContentStatus.PUBLISHED)
            .options(selectinload(Place.translations), selectinload(Place.opening_hours), selectinload(Place.media))
            .execution_options(populate_existing=True)
        )
    ).all()
    assert published
    for place in published:
        blocking = [i.code for i in publish_issues(place) if i.severity == "blocking"]
        assert blocking == [], (place.slug, blocking)


async def test_reset_removes_only_demo_rows(db: AsyncSession) -> None:
    await seed_demo(db)
    heritage = await db.scalar(select(Category).where(Category.slug == "heritage"))
    real = await make_place(db, category=heritage, slug="real-place")

    result = await reset_demo(db)

    assert result == {"places": len(DEMO_PLACES), "qr_codes": len(DEMO_PLACES)}
    remaining = (await db.scalars(select(Place.slug))).all()
    assert remaining == [real.slug]
    assert await _count(db, Category) == len(CATEGORIES)  # taxonomy is kept
