"""Create synthetic browser fixtures on the explicitly disposable Compose stack."""

import asyncio
import os
import re
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import select

from app.core.security import hash_password
from app.db.session import get_engine, get_sessionmaker
from app.models import (
    Category,
    CategoryTranslation,
    Place,
    PlaceTranslation,
    QRCode,
    Role,
    User,
)
from app.models.enums import ContentStatus, OpeningHoursMode


async def seed() -> None:
    run = os.environ["STACKNOVA_BROWSER_RUN"]
    if (
        os.environ.get("STACKNOVA_DISPOSABLE_DATABASE") != "1"
        or os.environ.get("PUBLIC_BASE_URL") not in {"http://localhost:5182", "http://localhost:5183"}
        or not re.fullmatch(r"[a-f0-9]{12}", run)
    ):
        raise SystemExit("Browser fixtures require the disposable testing stack.")
    async with get_sessionmaker()() as db:
        password_hash = hash_password(os.environ["STACKNOVA_BROWSER_PASSWORD"])
        for name, code in (
            ("reviewer", "approver"),
            ("editor", "editor"),
            ("administrator", "admin"),
        ):
            role = (await db.scalars(select(Role).where(Role.code == code))).one()
            db.add(
                User(
                    email=f"{name}-{run}@example.invalid",
                    full_name=f"Browser Test {name.title()}",
                    account_kind="staff",
                    password_hash=password_hash,
                    must_change_password=False,
                    roles=[role],
                )
            )
        slug = f"browser-crafts-{run}"
        category = Category(
            slug=slug,
            translations=[
                CategoryTranslation(locale="en", name=f"Test crafts {run}"),
                CategoryTranslation(locale="sq", name=f"Zanate prove {run}"),
            ],
        )
        db.add(category)
        await db.flush()
        now = datetime.now(UTC)
        place = Place(
            slug=f"browser-landmark-{run}",
            category_id=category.id,
            latitude=Decimal("42.415"),
            longitude=Decimal("20.46"),
            opening_hours_mode=OpeningHoursMode.ALWAYS_OPEN,
            visit_duration_minutes=20,
            status=ContentStatus.PUBLISHED,
            approved_at=now,
            published_at=now,
            is_demo=True,
            translations=[
                PlaceTranslation(
                    locale="en",
                    name=f"Test Landmark {run}",
                    short_description="Synthetic browser fixture",
                ),
                PlaceTranslation(
                    locale="sq",
                    name=f"Vend prove {run}",
                    short_description="Shembull sintetik",
                ),
            ],
        )
        db.add(place)
        await db.flush()
        db.add(
            QRCode(
                code=run.replace("0", "g").replace("1", "h"),
                place_id=place.id,
                is_demo=True,
            )
        )
        await db.commit()
    await get_engine().dispose()


if __name__ == "__main__":
    asyncio.run(seed())
