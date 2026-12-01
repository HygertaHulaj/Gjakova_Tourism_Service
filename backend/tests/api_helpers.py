"""Helpers for API tests: an in-process client bound to the test transaction, and content builders."""

import uuid
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from datetime import UTC, datetime, time
from decimal import Decimal
from typing import Any

from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.security import hash_password
from app.db.session import get_db
from app.main import create_app
from app.models import Category, CategoryTranslation, OpeningHours, Place, PlaceTranslation, Role, User
from app.models.enums import ContentStatus, OpeningHoursMode


@asynccontextmanager
async def api_client(db: AsyncSession, *, llm: Any = None, **settings: Any) -> AsyncIterator[AsyncClient]:
    """App whose endpoints use the test's (rolled-back) session. `llm` replaces the configured AI provider."""
    # Fast bcrypt and non-Secure cookies (the test transport is plain http://test).
    defaults: dict[str, Any] = {"environment": "test", "log_format": "text", "bcrypt_rounds": 4, "cookie_secure": False}
    app = create_app(Settings(**{**defaults, **settings}))

    async def _db() -> AsyncIterator[AsyncSession]:
        # Same contract as app.db.session.get_db: anything uncommitted is rolled back when a request fails.
        try:
            yield db
        except Exception:
            await db.rollback()
            raise

    app.dependency_overrides[get_db] = _db
    if llm is not None:
        app.state.ai_provider = llm
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield client


async def category(db: AsyncSession, slug: str, sq: str, en: str, *, active: bool = True) -> Category:
    item = Category(slug=slug, is_active=active)
    item.translations = [CategoryTranslation(locale="sq", name=sq), CategoryTranslation(locale="en", name=en)]
    db.add(item)
    await db.flush()
    return item


async def place(
    db: AsyncSession,
    cat: Category,
    slug: str,
    *,
    sq: str | None = None,
    en: str | None = None,
    status: ContentStatus = ContentStatus.PUBLISHED,
    is_demo: bool = False,
    hours: list[tuple[int, time, time]] | None = None,
    configure: Callable[[Place], None] | None = None,
    **fields: Any,
) -> Place:
    now = datetime.now(UTC)
    published = status == ContentStatus.PUBLISHED
    item = Place(
        slug=slug,
        category_id=cat.id,
        latitude=Decimal("42.380300"),
        longitude=Decimal("20.430800"),
        visit_duration_minutes=30,
        status=status,
        is_demo=is_demo,
        approved_at=now if published else None,
        published_at=now if published else None,
        **fields,
    )
    texts = []
    if sq:
        texts.append(PlaceTranslation(locale="sq", name=sq, short_description=f"{sq} (sq)"))
    if en:
        texts.append(PlaceTranslation(locale="en", name=en, short_description=f"{en} (en)"))
    item.translations = texts
    if hours:
        item.opening_hours_mode = OpeningHoursMode.REGULAR
        item.opening_hours = [OpeningHours(weekday=d, opens_at=o, closes_at=c) for d, o, c in hours]
    if configure:
        configure(item)
    db.add(item)
    await db.flush()
    return item


def unique_slug(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:6]}"


STRONG_PASSWORD = "Tourism-Gjakova-2026!"


async def staff_user(
    db: AsyncSession,
    email: str,
    roles: list[str],
    *,
    password: str = STRONG_PASSWORD,
    must_change: bool = False,
    active: bool = True,
) -> User:
    role_rows = list((await db.scalars(select(Role).where(Role.code.in_(roles)))).all())
    user = User(
        email=email.lower(),
        full_name=email.split("@")[0].title(),
        password_hash=hash_password(password, rounds=4),
        must_change_password=must_change,
        is_active=active,
        roles=role_rows,
    )
    db.add(user)
    await db.flush()
    return user


async def login(client: AsyncClient, email: str, password: str = STRONG_PASSWORD) -> str:
    """Signs in (the client keeps the cookies) and returns the CSRF token."""
    response = await client.post("/api/v1/admin/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    return str(response.json()["csrf_token"])
