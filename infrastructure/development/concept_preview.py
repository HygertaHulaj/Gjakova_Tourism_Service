"""Validate and prepare draft records for the loopback-only concept preview."""

import asyncio
import os
from pathlib import Path

from sqlalchemy import select

from app.core.security import hash_password
from app.db.session import get_engine, get_sessionmaker
from app.heritage.importer import import_heritage
from app.models import Role, User
from app.seed.demo import seed_categories
from app.services.glb import validate_glb

EDITOR = "concept-editor@stacknova.test"
ASSETS = (
    "bazaar_shop_CONCEPT_NOT_AUTHENTIC.glb",
    "clock_tower_CONCEPT_NOT_AUTHENTIC.glb",
    "ethnographic_museum_CONCEPT_NOT_AUTHENTIC.glb",
    "hadum_mosque_CONCEPT_NOT_AUTHENTIC.glb",
)


async def prepare() -> None:
    if (
        os.environ.get("STACKNOVA_DISPOSABLE_DATABASE") != "1"
        or os.environ.get("PUBLIC_BASE_URL") != "http://localhost:5184"
    ):
        raise SystemExit("Concept assets require the isolated 5184 preview.")
    for name in ASSETS:
        stats = validate_glb((Path("/concept-assets") / name).read_bytes(), max_bytes=25 * 1024 * 1024)
        print(f"{name}: {stats.size_bytes} bytes, {stats.meshes} meshes, {stats.triangles_estimate} triangles")
    password = os.environ["STACKNOVA_CONCEPT_PASSWORD"]
    if len(password) < 12:
        raise SystemExit("Set a preview password of at least 12 characters.")
    async with get_sessionmaker()() as db:
        editor = await db.scalar(select(User).where(User.email == EDITOR))
        if editor is None:
            role = (await db.scalars(select(Role).where(Role.code == "editor"))).one()
            editor = User(
                email=EDITOR,
                full_name="Concept Preview Editor",
                account_kind="staff",
                password_hash=hash_password(password),
                must_change_password=False,
                roles=[role],
            )
            db.add(editor)
        await seed_categories(db)
        report = await import_heritage(db, editor.id, scopes=("places",))
        print(f"Pilot drafts created: {len(report.places_created)}. Existing places: {len(report.places_existing)}.")
    await get_engine().dispose()


if __name__ == "__main__":
    asyncio.run(prepare())
