"""Validation Lab demo data on the DISPOSABLE stack only (localhost:5182). Never run against development/production.

1. Creates staff accounts for the run (editor, reviewer, administrator).
2. Runs the REAL import as the editor: pilot places (drafts with OSM coordinates and cited text), museum sections
   and the festival overview (drafts).
3. Because the Municipality has not yet supplied opening hours, and two places have no reviewed description, the
   pilot records are marked as DEMO DATA (`is_demo`, shown with the "Demo data" badge and the sample-information
   banner) and receive clearly labelled demo-only values so the approval workflow can be shown:
   * opening hours mode "always open" with a visible note that real hours are not yet provided;
   * a description that says it is a placeholder awaiting municipal text (only where none exists).
   Approval itself is NOT done here: the browser journey submits and approves through the real staff workflow.
"""

import asyncio
import os
import re

from sqlalchemy import select

from app.core.security import hash_password
from app.db.session import get_engine, get_sessionmaker
from app.heritage.importer import import_heritage
from app.heritage.pilot import PILOT_PLACES
from app.models import Place, Role, User
from app.models.enums import OpeningHoursMode
from app.seed.demo import seed_demo

NOTE = {
    "sq": "DEMO: orari i vërtetë nuk është dhënë ende nga Komuna.",
    "en": "DEMO: the Municipality has not yet provided the real opening hours.",
}
PENDING = {
    "sq": "DEMO: përshkrimi do të shkruhet dhe miratohet nga Komuna.",
    "en": "DEMO: the description will be written and approved by the Municipality.",
}


async def seed() -> None:
    run = os.environ["STACKNOVA_BROWSER_RUN"]
    if (
        os.environ.get("STACKNOVA_DISPOSABLE_DATABASE") != "1"
        or os.environ.get("PUBLIC_BASE_URL") not in {"http://localhost:5182", "http://localhost:5183"}
        or not re.fullmatch(r"[a-f0-9]{12}", run)
    ):
        raise SystemExit("Demo lab data requires the disposable testing stack.")
    async with get_sessionmaker()() as db:
        occupied = await db.scalar(select(Place.slug).where(Place.slug.in_([p.slug for p in PILOT_PLACES])).limit(1))
        if occupied is not None:
            raise SystemExit(
                "Pilot places already exist in the disposable database. "
                "Reset the checks database as documented in docs/MVP_VALIDATION_LAB_DEMO.md before a new run."
            )
        # Reuse the standard labelled bridge and its locally generated GLB for the live demo.
        await seed_demo(db)
        password_hash = hash_password(os.environ["STACKNOVA_BROWSER_PASSWORD"])
        users = {}
        for name, code in (("lab-editor", "editor"), ("lab-reviewer", "approver"), ("lab-admin", "admin")):
            role = (await db.scalars(select(Role).where(Role.code == code))).one()
            user = User(
                email=f"{name}-{run}@example.invalid",
                full_name=f"Lab {name.split('-')[1].title()}",
                account_kind="staff",
                password_hash=password_hash,
                must_change_password=False,
                roles=[role],
            )
            db.add(user)
            users[name] = user
        await db.flush()
        report = await import_heritage(db, users["lab-editor"].id, scopes=("places", "museum", "festival"))
        for spec in PILOT_PLACES:
            place = await db.scalar(select(Place).where(Place.slug == spec.slug))
            if place is None or place.slug not in report.places_created:
                continue  # existing records are never modified
            place.is_demo = True
            place.opening_hours_mode = OpeningHoursMode.ALWAYS_OPEN
            for text in place.translations:
                text.opening_notes = NOTE[text.locale]
                text.description = text.description or PENDING[text.locale]
        await db.commit()
    await get_engine().dispose()


if __name__ == "__main__":
    asyncio.run(seed())
