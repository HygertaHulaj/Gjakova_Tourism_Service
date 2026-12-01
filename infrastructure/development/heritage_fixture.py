"""Synthetic heritage fixtures for the disposable check stack only (never the development or production database).

Creates an editor and a reviewer, four published places that use the guided-tour slugs, and three published
events in the Ditët e Nëntorit series (past, ongoing, upcoming). Names say "Test fixture" and coordinates are
synthetic points inside the central extract; none of this is real tourism information. Idempotent per database.
The museum text itself is NOT created here: the browser journey imports it through the real staff import and
approves it through the real review workflow.
"""

import asyncio
import os
import re
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy import select

from app.core.security import hash_password
from app.db.session import get_engine, get_sessionmaker
from app.models import (
    Category,
    CategoryTranslation,
    Event,
    EventRevision,
    EventTranslation,
    Place,
    PlaceTranslation,
    Role,
    User,
)
from app.models.enums import ContentStatus, OpeningHoursMode

PLACES = (
    ("carshia-e-madhe", "Test fixture: Bazaar", "Pajisje prove: Çarshia", "42.38180", "20.43010"),
    ("xhamia-e-hadumit", "Test fixture: Mosque", "Pajisje prove: Xhamia", "42.38110", "20.43120"),
    (
        "muzeu-etnografik-gjakove",
        "Test fixture: Ethnographic Museum",
        "Pajisje prove: Muzeu Etnografik",
        "42.37990",
        "20.42890",
    ),
    ("kulla-e-sahatit", "Test fixture: Clock Tower", "Pajisje prove: Kulla e Sahatit", "42.38060", "20.43200"),
)


async def seed() -> None:
    run = os.environ["STACKNOVA_BROWSER_RUN"]
    if (
        os.environ.get("STACKNOVA_DISPOSABLE_DATABASE") != "1"
        or os.environ.get("PUBLIC_BASE_URL") not in {"http://localhost:5182", "http://localhost:5183"}
        or not re.fullmatch(r"[a-f0-9]{12}", run)
    ):
        raise SystemExit("Heritage fixtures require the disposable testing stack.")
    async with get_sessionmaker()() as db:
        password_hash = hash_password(os.environ["STACKNOVA_BROWSER_PASSWORD"])
        users = {}
        for name, code in (("heritage-editor", "editor"), ("heritage-reviewer", "approver")):
            role = (await db.scalars(select(Role).where(Role.code == code))).one()
            user = User(
                email=f"{name}-{run}@example.invalid",
                full_name=f"Heritage Test {name.split('-')[1].title()}",
                account_kind="staff",
                password_hash=password_hash,
                must_change_password=False,
                roles=[role],
            )
            db.add(user)
            users[name] = user
        await db.flush()

        category = await db.scalar(select(Category).where(Category.slug == "heritage-fixture"))
        if category is None:
            category = Category(
                slug="heritage-fixture",
                icon="landmark",
                translations=[
                    CategoryTranslation(locale="en", name="Heritage (test fixture)"),
                    CategoryTranslation(locale="sq", name="Trashëgimi (pajisje prove)"),
                ],
            )
            db.add(category)
            await db.flush()
        now = datetime.now(UTC)
        for slug, en, sq, lat, lng in PLACES:
            if await db.scalar(select(Place.id).where(Place.slug == slug)):
                continue
            db.add(
                Place(
                    slug=slug,
                    category_id=category.id,
                    latitude=Decimal(lat),
                    longitude=Decimal(lng),
                    opening_hours_mode=OpeningHoursMode.ALWAYS_OPEN,
                    visit_duration_minutes=30,
                    status=ContentStatus.PUBLISHED,
                    approved_at=now,
                    published_at=now,
                    is_demo=True,
                    translations=[
                        PlaceTranslation(locale="en", name=en, short_description="Synthetic browser fixture"),
                        PlaceTranslation(locale="sq", name=sq, short_description="Shembull sintetik"),
                    ],
                )
            )
        await db.flush()

        reviewer = users["heritage-reviewer"]
        for index, (label, start, hours) in enumerate(
            (
                ("past", now - timedelta(days=380), 3),
                ("ongoing", now - timedelta(hours=1), 6),
                ("upcoming", now + timedelta(days=2), 2),
            )
        ):
            event = Event(
                slug=f"fixture-festival-{label}-{run}",
                status="approved",
                revision=1,
                created_by_id=users["heritage-editor"].id,
            )
            db.add(event)
            await db.flush()
            version = EventRevision(
                event_id=event.id,
                number=1,
                category="concert" if label != "ongoing" else "exhibition",
                start_at=start,
                end_at=start + timedelta(hours=hours),
                timezone="Europe/Belgrade",
                venue="Test fixture venue",
                latitude=42.3800 + 0.0010 * index,  # synthetic points ~110 m apart
                longitude=20.4330 - 0.0012 * index,
                organizer="Test fixture organiser",
                accessibility="unknown",
                free=True,
                verification_source="Synthetic browser fixture",
                attendance="fixed",
                windows=[],
                contributors=[],
                is_demo=True,
                series="ditet-e-nentorit",
                approved_by_id=reviewer.id,
                approved_at=now,
            )
            db.add(version)
            await db.flush()
            for locale, title in (("en", f"Test {label} concert {run}"), ("sq", f"Koncert prove {label} {run}")):
                db.add(
                    EventTranslation(
                        revision_id=version.id,
                        locale=locale,
                        title=title,
                        summary="Synthetic fixture",
                        description="Synthetic fixture event for browser checks.",
                    )
                )
            event.published_version = 1
        await db.commit()
    await get_engine().dispose()


if __name__ == "__main__":
    asyncio.run(seed())
