"""Test setup.

* A dedicated `<dbname>_test` database is dropped, recreated and migrated with Alembic once per test session.
  The development database is never touched.
* Every test gets a session inside an outer transaction that is rolled back afterwards, so tests are
  isolated even when the code under test calls `commit()` (it only releases a savepoint).
* Environment variables are set before any `app` module reads the (cached) settings.
"""

import asyncio
import os
import tempfile
import uuid
from collections.abc import AsyncIterator
from decimal import Decimal
from pathlib import Path
from urllib.parse import urlparse, urlunparse

import pytest
from dotenv import dotenv_values

BACKEND_DIR = Path(__file__).resolve().parents[1]
_base_url = os.environ.get("DATABASE_URL") or dotenv_values(BACKEND_DIR / ".env").get("DATABASE_URL")
if not _base_url:
    raise RuntimeError("DATABASE_URL must be set (environment or backend/.env) to run the tests.")

_parsed = urlparse(_base_url)
TEST_DB_NAME = f"{_parsed.path.lstrip('/')}_test"
TEST_DATABASE_URL = urlunparse(_parsed._replace(path=f"/{TEST_DB_NAME}"))

os.environ["DATABASE_URL"] = TEST_DATABASE_URL
os.environ["DATABASE_NULL_POOL"] = "true"
os.environ["ENVIRONMENT"] = "test"
# Tests must not depend on a developer's backend/.env (environment variables win over the .env file).
# Settings that local HTTP development changes are pinned to their secure defaults here.
os.environ["COOKIE_SECURE"] = "true"
os.environ.pop("SHOW_DEMO_CONTENT", None)
# Never call a real AI provider from tests, whatever backend/.env configures (tests opt in with fakes).
os.environ["AI_PROVIDER"] = "disabled"
for _name in ("AI_BASE_URL", "AI_MODEL", "AI_API_KEY", "AI_DAILY_COST_LIMIT"):
    os.environ[_name] = ""  # blank means unset (overrides the .env file)
os.environ["AI_EXTERNAL_DATA_APPROVED"] = "false"
os.environ["WALKING_ROUTES_ENABLED"] = "false"  # planner tests stay on straight-line estimates; routing tests opt in
os.environ["VALHALLA_URL"] = ""
# Files written by code under test (e.g. the demo seed's placeholder model) go to a throwaway directory.
os.environ["MEDIA_DIR"] = tempfile.mkdtemp(prefix="stacknova-test-media-")

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402  (imports must follow the environment setup)
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine  # noqa: E402
from sqlalchemy.pool import NullPool  # noqa: E402


def alembic_config() -> Config:
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    config.set_main_option("sqlalchemy.url", TEST_DATABASE_URL.replace("%", "%%"))
    config.attributes["configure_logger"] = False  # keep pytest's log capture intact
    return config


async def _recreate_database() -> None:
    import asyncpg

    admin_dsn = urlunparse(_parsed._replace(scheme="postgresql", path="/postgres"))
    conn = await asyncpg.connect(admin_dsn)
    try:
        await conn.execute(f'DROP DATABASE IF EXISTS "{TEST_DB_NAME}" WITH (FORCE)')
        await conn.execute(f'CREATE DATABASE "{TEST_DB_NAME}"')
    finally:
        await conn.close()


@pytest.fixture(scope="session", autouse=True)
def database() -> None:
    asyncio.run(_recreate_database())
    command.upgrade(alembic_config(), "head")


@pytest.fixture
async def db() -> AsyncIterator[AsyncSession]:
    engine = create_async_engine(TEST_DATABASE_URL, poolclass=NullPool)
    async with engine.connect() as connection:
        outer = await connection.begin()
        session = AsyncSession(bind=connection, join_transaction_mode="create_savepoint", expire_on_commit=False)
        try:
            yield session
        finally:
            await session.close()
            await outer.rollback()
    await engine.dispose()


# --- small factories ---------------------------------------------------------------------------------------


async def make_category(db: AsyncSession, slug: str | None = None):  # type: ignore[no-untyped-def]
    from app.models import Category

    category = Category(slug=slug or f"cat-{uuid.uuid4().hex[:8]}")
    db.add(category)
    await db.flush()
    return category


async def make_place(db: AsyncSession, category=None, **overrides):  # type: ignore[no-untyped-def]
    from app.models import Place

    category = category or await make_category(db)
    values = {
        "slug": f"place-{uuid.uuid4().hex[:8]}",
        "category_id": category.id,
        "latitude": Decimal("42.38"),
        "longitude": Decimal("20.43"),
        "visit_duration_minutes": 30,
    }
    values.update(overrides)
    place = Place(**values)
    db.add(place)
    await db.flush()
    return place
