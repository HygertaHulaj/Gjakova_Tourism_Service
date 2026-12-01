"""Public API: only published content, language selection, filters, search, pagination, caching."""

from datetime import date, time, timedelta

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import OpeningHours, OpeningHoursException, Place
from app.models.enums import ContentStatus, OpeningHoursMode
from tests.api_helpers import api_client, category, place


@pytest.fixture
async def content(db: AsyncSession) -> dict[str, object]:
    heritage = await category(db, "heritage", "Trashëgimi", "Heritage")
    museums = await category(db, "museums", "Muze", "Museums")
    await category(db, "hidden-cat", "Fshehur", "Hidden", active=False)
    await place(db, heritage, "old-bridge", sq="Ura e Vjetër", en="Old Bridge")
    await place(db, heritage, "stone-tower", sq="Kulla e Gurtë", en="Stone Tower")
    await place(db, museums, "town-museum", sq="Muzeu i Qytetit", en="Town Museum", hours=[(0, time(9), time(17))])
    await place(db, museums, "draft-museum", sq="Draft", en="Draft", status=ContentStatus.DRAFT)
    await place(db, museums, "review-museum", sq="Review", en="Review", status=ContentStatus.IN_REVIEW)
    await place(db, museums, "archived-museum", sq="Arkiv", en="Archived", status=ContentStatus.ARCHIVED)
    await place(db, heritage, "demo-site", sq="[DEMO] Vend", en="[DEMO] Site", is_demo=True)
    await place(db, heritage, "sq-only", sq="Vetëm shqip")  # no English translation
    return {}


def slugs(body: dict[str, object]) -> list[str]:
    return [item["slug"] for item in body["items"]]  # type: ignore[attr-defined, index]


# --- visibility ----------------------------------------------------------------------------------------------


async def test_lists_only_published_places(db: AsyncSession, content: object) -> None:
    async with api_client(db) as client:
        body = (await client.get("/api/v1/public/places", params={"lang": "en"})).json()
    assert set(slugs(body)) == {"old-bridge", "stone-tower", "town-museum", "demo-site"}
    assert body["total"] == 4


@pytest.mark.parametrize("slug", ["draft-museum", "review-museum", "archived-museum", "does-not-exist"])
async def test_unpublished_and_missing_places_look_the_same(db: AsyncSession, content: object, slug: str) -> None:
    async with api_client(db) as client:
        response = await client.get(f"/api/v1/public/places/{slug}")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "place_not_found"


async def test_demo_content_hidden_when_disabled(db: AsyncSession, content: object) -> None:
    async with api_client(db, show_demo_content=False) as client:
        listing = (await client.get("/api/v1/public/places", params={"lang": "en"})).json()
        detail = await client.get("/api/v1/public/places/demo-site")
    assert "demo-site" not in slugs(listing)
    assert detail.status_code == 404


async def test_demo_content_flagged_when_visible(db: AsyncSession, content: object) -> None:
    async with api_client(db) as client:
        body = (await client.get("/api/v1/public/places/demo-site", params={"lang": "en"})).json()
    assert body["is_demo"] is True


async def test_places_in_inactive_categories_are_hidden(db: AsyncSession, content: object) -> None:
    hidden = await category(db, "closed-cat", "Mbyllur", "Closed", active=False)
    await place(db, hidden, "in-hidden-cat", sq="X", en="X")
    async with api_client(db) as client:
        assert (await client.get("/api/v1/public/places/in-hidden-cat")).status_code == 404


async def test_workflow_fields_are_not_exposed(db: AsyncSession, content: object) -> None:
    async with api_client(db) as client:
        body = (await client.get("/api/v1/public/places/old-bridge")).json()
    for internal in ("status", "approved_by_id", "submitted_at", "created_by_id", "verification_source", "id"):
        assert internal not in body


# --- language ------------------------------------------------------------------------------------------------


async def test_default_language_is_albanian(db: AsyncSession, content: object) -> None:
    async with api_client(db) as client:
        body = (await client.get("/api/v1/public/places/old-bridge")).json()
    assert body["locale"] == "sq"
    assert body["name"] == "Ura e Vjetër"
    assert body["category"]["name"] == "Trashëgimi"


async def test_lang_parameter_selects_english(db: AsyncSession, content: object) -> None:
    async with api_client(db) as client:
        body = (await client.get("/api/v1/public/places/old-bridge", params={"lang": "en"})).json()
    assert (body["locale"], body["name"], body["category"]["name"]) == ("en", "Old Bridge", "Heritage")


@pytest.mark.parametrize(
    ("header", "expected"),
    [("en-GB,en;q=0.9", "en"), ("de-DE,en;q=0.5,sq;q=0.9", "sq"), ("de,fr", "sq"), ("en;q=0", "sq")],
)
async def test_accept_language(db: AsyncSession, content: object, header: str, expected: str) -> None:
    async with api_client(db) as client:
        body = (await client.get("/api/v1/public/places/old-bridge", headers={"Accept-Language": header})).json()
    assert body["locale"] == expected


async def test_lang_parameter_beats_accept_language(db: AsyncSession, content: object) -> None:
    async with api_client(db) as client:
        response = await client.get(
            "/api/v1/public/places/old-bridge", params={"lang": "sq"}, headers={"Accept-Language": "en"}
        )
    assert response.json()["locale"] == "sq"


async def test_place_missing_requested_translation_is_not_listed(db: AsyncSession, content: object) -> None:
    async with api_client(db) as client:
        english = (await client.get("/api/v1/public/places", params={"lang": "en"})).json()
        albanian = (await client.get("/api/v1/public/places", params={"lang": "sq"})).json()
    assert "sq-only" not in slugs(english)
    assert "sq-only" in slugs(albanian)


async def test_unsupported_lang_is_a_validation_error(db: AsyncSession, content: object) -> None:
    async with api_client(db) as client:
        response = await client.get("/api/v1/public/places", params={"lang": "de"})
    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "validation_error"
    assert error["details"][0]["field"] == "query.lang"
    assert "de" not in str(error["details"])  # submitted values are never echoed


# --- filters, search, pagination -----------------------------------------------------------------------------


async def test_filter_by_category(db: AsyncSession, content: object) -> None:
    async with api_client(db) as client:
        body = (await client.get("/api/v1/public/places", params={"category": "museums", "lang": "en"})).json()
    assert slugs(body) == ["town-museum"]


@pytest.mark.parametrize(
    ("query", "lang", "expected"),
    [
        ("bridge", "en", ["old-bridge"]),
        ("BRIDGE", "en", ["old-bridge"]),
        ("vjeter", "sq", ["old-bridge"]),  # "ë" typed as "e"
        ("vjetër", "sq", ["old-bridge"]),
        ("(en)", "en", ["demo-site", "old-bridge", "stone-tower", "town-museum"]),  # short description
        ("%", "en", []),  # LIKE wildcards are literal
        ("_", "en", []),
    ],
)
async def test_search(db: AsyncSession, content: object, query: str, lang: str, expected: list[str]) -> None:
    async with api_client(db) as client:
        body = (await client.get("/api/v1/public/places", params={"q": query, "lang": lang})).json()
    assert sorted(slugs(body)) == expected


async def test_results_sorted_by_name_in_requested_language(db: AsyncSession, content: object) -> None:
    async with api_client(db, show_demo_content=False) as client:
        en = (await client.get("/api/v1/public/places", params={"lang": "en"})).json()
        sq = (await client.get("/api/v1/public/places", params={"lang": "sq"})).json()
    assert slugs(en) == ["old-bridge", "stone-tower", "town-museum"]  # Old, Stone, Town
    assert slugs(sq) == ["stone-tower", "town-museum", "old-bridge", "sq-only"]  # Kulla, Muzeu, Ura, Vetëm


async def test_pagination(db: AsyncSession, content: object) -> None:
    async with api_client(db) as client:
        first = (await client.get("/api/v1/public/places", params={"lang": "en", "size": 3})).json()
        second = (await client.get("/api/v1/public/places", params={"lang": "en", "size": 3, "page": 2})).json()
    assert (first["total"], first["pages"], len(first["items"])) == (4, 2, 3)
    assert len(second["items"]) == 1
    assert not set(slugs(first)) & set(slugs(second))


@pytest.mark.parametrize("params", [{"size": 0}, {"size": 101}, {"page": 0}, {"category": "Bad Slug"}])
async def test_invalid_list_parameters(db: AsyncSession, content: object, params: dict[str, object]) -> None:
    async with api_client(db) as client:
        assert (await client.get("/api/v1/public/places", params=params)).status_code == 422


# --- detail --------------------------------------------------------------------------------------------------


async def test_place_detail_fields(db: AsyncSession, content: object) -> None:
    async with api_client(db) as client:
        body = (await client.get("/api/v1/public/places/town-museum", params={"lang": "en"})).json()
    assert body["latitude"] == pytest.approx(42.3803)
    assert body["opening_hours"]["mode"] == "regular"
    assert body["opening_hours"]["timezone"] == "Europe/Belgrade"
    assert body["opening_hours"]["weekly"] == [{"weekday": 0, "opens_at": "09:00:00", "closes_at": "17:00:00"}]
    assert body["wheelchair_access"] == "unknown"


async def test_seasonal_hours_outside_today_are_omitted(db: AsyncSession, content: object) -> None:
    today = date.today()

    def seasonal(p: Place) -> None:
        p.opening_hours_mode = OpeningHoursMode.REGULAR
        p.opening_hours = [
            OpeningHours(weekday=1, opens_at=time(9), closes_at=time(12)),
            OpeningHours(
                weekday=2,
                opens_at=time(9),
                closes_at=time(12),
                valid_from=today + timedelta(days=100),
                valid_to=today + timedelta(days=200),
            ),
        ]
        p.opening_exceptions = [
            OpeningHoursException(date=today + timedelta(days=3), is_closed=True, note="Holiday"),
            OpeningHoursException(date=today + timedelta(days=60), is_closed=True),  # beyond the 30-day window
            OpeningHoursException(date=today - timedelta(days=3), is_closed=True),  # past
        ]

    await place(db, (await category(db, "seasonal", "S", "S")), "seasonal-place", sq="S", en="S", configure=seasonal)
    async with api_client(db) as client:
        hours = (await client.get("/api/v1/public/places/seasonal-place")).json()["opening_hours"]
    assert [h["weekday"] for h in hours["weekly"]] == [1]
    assert [e["note"] for e in hours["exceptions"]] == ["Holiday"]


async def test_invalid_slug_rejected_before_database(db: AsyncSession, content: object) -> None:
    async with api_client(db) as client:
        assert (await client.get("/api/v1/public/places/Not_A_Slug")).status_code == 422


# --- categories ----------------------------------------------------------------------------------------------


async def test_categories_with_counts_of_visible_places(db: AsyncSession, content: object) -> None:
    async with api_client(db, show_demo_content=False) as client:
        body = (await client.get("/api/v1/public/categories", params={"lang": "en"})).json()
    by_slug = {c["slug"]: c for c in body}
    assert "hidden-cat" not in by_slug
    assert by_slug["heritage"]["name"] == "Heritage"
    assert by_slug["heritage"]["place_count"] == 3  # old-bridge, stone-tower, sq-only (demo hidden)
    assert by_slug["museums"]["place_count"] == 1  # drafts / in review / archived are not counted


# --- caching -------------------------------------------------------------------------------------------------


async def test_public_responses_are_cacheable_per_language(db: AsyncSession, content: object) -> None:
    async with api_client(db, public_cache_seconds=120) as client:
        response = await client.get("/api/v1/public/places")
        missing = await client.get("/api/v1/public/places/nope")
    assert response.headers["cache-control"] == "public, max-age=120"
    assert "Accept-Language" in response.headers["vary"]
    assert "public" not in missing.headers.get("cache-control", "")  # errors are not cached
