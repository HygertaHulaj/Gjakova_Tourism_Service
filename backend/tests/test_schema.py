"""Database schema: migrations, constraints, cascades. These run against real PostgreSQL."""

import uuid
from datetime import UTC, date, datetime, time
from decimal import Decimal

import pytest
from alembic import command
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    Category,
    OpeningHours,
    OpeningHoursException,
    Place,
    PlaceMedia,
    PlaceTranslation,
    PlaceTravelTime,
    QRCode,
    Role,
    User,
)
from app.models.enums import ContentStatus, MediaKind, TravelMode
from tests.conftest import alembic_config, make_category, make_place


async def expect_integrity_error(db: AsyncSession, *objects: object, constraint: str) -> None:
    """Adds the objects, expects the database to reject them with the named constraint, then rolls back."""
    db.add_all(objects)
    with pytest.raises(IntegrityError) as excinfo:
        await db.flush()
    assert constraint in str(excinfo.value.orig)
    await db.rollback()


FAKE_HASH = "not-a-real-bcrypt-hash"  # schema tests never authenticate


def translation(place: Place, locale: str = "sq", **kw: object) -> PlaceTranslation:
    return PlaceTranslation(place_id=place.id, locale=locale, name="Name", short_description="Short", **kw)


def media(place: Place, **kw: object) -> PlaceMedia:
    values: dict[str, object] = {
        "place_id": place.id,
        "kind": MediaKind.IMAGE,
        "storage_key": f"places/{uuid.uuid4().hex}.webp",
        "mime_type": "image/webp",
        "size_bytes": 1000,
    }
    values.update(kw)
    return PlaceMedia(**values)


# --- migrations ----------------------------------------------------------------------------------------------


def test_models_match_migrations() -> None:
    """Fails if a model was changed without a migration (alembic autogenerate finds a difference)."""
    command.check(alembic_config())


def test_migration_downgrade_and_upgrade_roundtrip() -> None:
    config = alembic_config()
    command.downgrade(config, "base")
    command.upgrade(config, "head")


async def test_reference_roles_created_by_migration(db: AsyncSession) -> None:
    codes = set((await db.scalars(select(Role.code))).all())
    assert codes == {"admin", "editor", "approver"}


# --- places --------------------------------------------------------------------------------------------------


async def test_defaults_are_safe(db: AsyncSession) -> None:
    place = await make_place(db)
    await db.refresh(place)
    assert place.status == ContentStatus.DRAFT
    assert place.is_demo is False
    assert place.wheelchair_access.value == "unknown"
    assert place.opening_hours_mode.value == "unknown"
    assert place.currency == "EUR"


async def test_place_slug_is_unique(db: AsyncSession) -> None:
    first = await make_place(db)
    await expect_integrity_error(
        db,
        Place(slug=first.slug, category_id=first.category_id, latitude=1, longitude=1, visit_duration_minutes=30),
        constraint="uq_places_slug",
    )


@pytest.mark.parametrize("slug", ["Has Caps", "trailing-", "under_score", "a--b"])
async def test_place_slug_format(db: AsyncSession, slug: str) -> None:
    category = await make_category(db)
    await expect_integrity_error(
        db,
        Place(slug=slug, category_id=category.id, latitude=1, longitude=1, visit_duration_minutes=30),
        constraint="ck_places_slug_format",
    )


@pytest.mark.parametrize(
    ("field", "value", "constraint"),
    [
        ("latitude", Decimal("91"), "ck_places_latitude_range"),
        ("longitude", Decimal("-181"), "ck_places_longitude_range"),
        ("visit_duration_minutes", 0, "ck_places_visit_duration_range"),
        ("admission_fee", Decimal("-1"), "ck_places_admission_fee_non_negative"),
    ],
)
async def test_place_value_ranges(db: AsyncSession, field: str, value: object, constraint: str) -> None:
    category = await make_category(db)
    values: dict[str, object] = {
        "slug": "range-test",
        "category_id": category.id,
        "latitude": Decimal("42.38"),
        "longitude": Decimal("20.43"),
        "visit_duration_minutes": 30,
        field: value,
    }
    await expect_integrity_error(db, Place(**values), constraint=constraint)


async def test_free_place_cannot_have_fee(db: AsyncSession) -> None:
    category = await make_category(db)
    place = Place(
        slug="free-fee", category_id=category.id, latitude=1, longitude=1, visit_duration_minutes=30,
        is_free=True, admission_fee=Decimal("2.00"),
    )  # fmt: skip
    await expect_integrity_error(db, place, constraint="ck_places_free_has_no_fee")


async def test_cannot_publish_without_approval(db: AsyncSession) -> None:
    category = await make_category(db)
    place = Place(
        slug="unapproved", category_id=category.id, latitude=1, longitude=1, visit_duration_minutes=30,
        status=ContentStatus.PUBLISHED,
    )  # fmt: skip
    await expect_integrity_error(db, place, constraint="ck_places_published_requires_approval")


async def test_publish_with_approval_succeeds(db: AsyncSession) -> None:
    now = datetime.now(UTC)
    place = await make_place(db, status=ContentStatus.PUBLISHED, approved_at=now, published_at=now)
    assert place.status == ContentStatus.PUBLISHED


async def test_unknown_status_rejected(db: AsyncSession) -> None:
    """Enum values are enforced by the database too, not only by Python."""
    place = await make_place(db)
    from sqlalchemy import text

    with pytest.raises(IntegrityError, match="ck_places_content_status"):
        await db.execute(text("UPDATE places SET status = 'live' WHERE id = :id"), {"id": place.id})
    await db.rollback()


async def test_category_with_places_cannot_be_deleted(db: AsyncSession) -> None:
    place = await make_place(db)
    category = await db.get(Category, place.category_id)
    await db.delete(category)
    with pytest.raises(IntegrityError, match="fk_places_category_id_categories"):
        await db.flush()
    await db.rollback()


# --- translations --------------------------------------------------------------------------------------------


async def test_one_translation_per_locale(db: AsyncSession) -> None:
    place = await make_place(db)
    db.add(translation(place, "sq"))
    await db.flush()
    await expect_integrity_error(db, translation(place, "sq"), constraint="uq_place_translations_place_id_locale")


@pytest.mark.parametrize("locale", ["SQ", "english", "s", "sq_AL"])
async def test_translation_locale_format(db: AsyncSession, locale: str) -> None:
    place = await make_place(db)
    await expect_integrity_error(db, translation(place, locale), constraint="ck_place_translations_locale_format")


async def test_future_locale_accepted_without_migration(db: AsyncSession) -> None:
    place = await make_place(db)
    db.add_all([translation(place, "sr-Latn"), translation(place, "de")])
    await db.flush()


# --- opening hours -------------------------------------------------------------------------------------------


async def test_opening_hours_must_close_after_opening(db: AsyncSession) -> None:
    place = await make_place(db)
    hours = OpeningHours(place_id=place.id, weekday=0, opens_at=time(18), closes_at=time(9))
    await expect_integrity_error(db, hours, constraint="ck_opening_hours_closes_after_opens")


async def test_opening_hours_weekday_range(db: AsyncSession) -> None:
    place = await make_place(db)
    hours = OpeningHours(place_id=place.id, weekday=7, opens_at=time(9), closes_at=time(17))
    await expect_integrity_error(db, hours, constraint="ck_opening_hours_weekday_range")


async def test_split_hours_allowed(db: AsyncSession) -> None:
    place = await make_place(db)
    db.add_all(
        [
            OpeningHours(place_id=place.id, weekday=0, opens_at=time(9), closes_at=time(12)),
            OpeningHours(place_id=place.id, weekday=0, opens_at=time(14), closes_at=time(18)),
        ]
    )
    await db.flush()


async def test_closed_exception_cannot_have_hours(db: AsyncSession) -> None:
    place = await make_place(db)
    exception = OpeningHoursException(
        place_id=place.id, date=date(2026, 12, 25), is_closed=True, opens_at=time(9), closes_at=time(12)
    )
    await expect_integrity_error(db, exception, constraint="ck_opening_hours_exceptions_closed_or_valid_hours")


# --- media ---------------------------------------------------------------------------------------------------


async def test_only_one_primary_image_per_place(db: AsyncSession) -> None:
    place = await make_place(db)
    db.add(media(place, is_primary=True))
    await db.flush()
    await expect_integrity_error(db, media(place, is_primary=True), constraint="uq_place_media_one_primary")


async def test_primary_media_must_be_an_image(db: AsyncSession) -> None:
    place = await make_place(db)
    model = media(place, kind=MediaKind.MODEL_3D, mime_type="model/gltf-binary", is_primary=True)
    await expect_integrity_error(db, model, constraint="ck_place_media_primary_is_image")


async def test_media_rights_not_confirmed_by_default(db: AsyncSession) -> None:
    place = await make_place(db)
    item = media(place)
    db.add(item)
    await db.flush()
    await db.refresh(item)
    assert item.rights_confirmed is False
    assert item.alt_text == {}


async def test_alt_text_must_be_an_object(db: AsyncSession) -> None:
    place = await make_place(db)
    await expect_integrity_error(db, media(place, alt_text=["not", "an", "object"]), constraint="alt_text_object")


# --- QR codes ------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("code", ["abc", "ABCDEF", "abcde0", "abcdel", "abc-de"])
async def test_qr_code_format(db: AsyncSession, code: str) -> None:
    await expect_integrity_error(db, QRCode(code=code), constraint="ck_qr_codes_code_format")


async def test_qr_code_is_unique(db: AsyncSession) -> None:
    db.add(QRCode(code="abc234"))
    await db.flush()
    await expect_integrity_error(db, QRCode(code="abc234"), constraint="uq_qr_codes_code")


# --- users ---------------------------------------------------------------------------------------------------


async def test_user_email_unique_case_insensitive(db: AsyncSession) -> None:
    db.add(User(email="Ana@Example.org", full_name="Ana", password_hash=FAKE_HASH))
    await db.flush()
    await expect_integrity_error(
        db, User(email="ana@example.org", full_name="Ana 2", password_hash=FAKE_HASH), constraint="uq_users_email_lower"
    )


async def test_user_roles_relationship(db: AsyncSession) -> None:
    roles = (await db.scalars(select(Role).where(Role.code.in_(["editor", "approver"])))).all()
    user = User(email="multi@example.org", full_name="Multi", password_hash=FAKE_HASH, roles=list(roles))
    db.add(user)
    await db.flush()
    assert user.role_codes == {"editor", "approver"}


# --- cascades ------------------------------------------------------------------------------------------------


async def test_deleting_place_cascades_but_keeps_qr_code(db: AsyncSession) -> None:
    place = await make_place(db)
    other = await make_place(db)
    db.add_all(
        [
            translation(place, "sq"),
            translation(place, "en"),
            OpeningHours(place_id=place.id, weekday=0, opens_at=time(9), closes_at=time(17)),
            OpeningHoursException(place_id=place.id, date=date(2026, 12, 25)),
            media(place),
            PlaceTravelTime(
                from_place_id=place.id,
                to_place_id=other.id,
                mode=TravelMode.WALKING,
                duration_seconds=300,
                distance_meters=350,
                source="test",
                computed_at=datetime.now(UTC),
            ),
            QRCode(code="cascad", place_id=place.id),
        ]
    )
    await db.flush()
    place_id = place.id

    await db.delete(place)
    await db.flush()
    db.expunge_all()

    for model in (PlaceTranslation, OpeningHours, OpeningHoursException, PlaceMedia):
        rows = (await db.scalars(select(model).where(model.place_id == place_id))).all()  # type: ignore[attr-defined]
        assert rows == [], model.__name__
    assert (await db.scalars(select(PlaceTravelTime))).all() == []

    qr = await db.scalar(select(QRCode).where(QRCode.code == "cascad"))
    assert qr is not None
    assert qr.place_id is None  # the printed sign keeps working and shows a friendly page


async def test_deleting_user_keeps_their_content(db: AsyncSession) -> None:
    user = User(email="leaver@example.org", full_name="Leaver", password_hash=FAKE_HASH)
    db.add(user)
    await db.flush()
    place = await make_place(db, created_by_id=user.id)
    await db.delete(user)
    await db.flush()
    await db.refresh(place)
    assert place.created_by_id is None
