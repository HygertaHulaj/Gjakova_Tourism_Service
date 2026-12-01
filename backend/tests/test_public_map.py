"""Public map markers: visibility, language, filters, photos, caching."""

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import PlaceMedia
from app.models.enums import ContentStatus, MediaKind
from tests.api_helpers import api_client, category, place

MAP = "/api/v1/public/map"


async def setup(db: AsyncSession) -> None:
    heritage = await category(db, "heritage", "Trashëgimi", "Heritage")
    heritage.icon = "landmark"
    museums = await category(db, "museums", "Muze", "Museums")
    tower = await place(db, heritage, "stone-tower", sq="Kulla e Gurtë", en="Stone Tower")
    await place(db, heritage, "old-bridge", sq="Ura e Vjetër", en="Old Bridge")
    await place(db, museums, "town-museum", sq="Muzeu i Qytetit", en="Town Museum")
    await place(db, museums, "draft-museum", sq="Draft", en="Draft", status=ContentStatus.DRAFT)
    await place(db, heritage, "demo-site", sq="[DEMO] Vend", en="[DEMO] Site", is_demo=True)
    db.add_all(
        [
            PlaceMedia(
                place_id=tower.id, kind=MediaKind.IMAGE, storage_key=f"places/{tower.id}/a", mime_type="image/webp",
                size_bytes=10, is_primary=True, rights_confirmed=True, alt_text={"en": "Tower", "sq": "Kulla"},
            ),
            PlaceMedia(
                place_id=tower.id, kind=MediaKind.IMAGE, storage_key=f"places/{tower.id}/b", mime_type="image/webp",
                size_bytes=10, rights_confirmed=False, sort_order=1,
            ),
        ]
    )  # fmt: skip
    await db.flush()


def by_slug(markers: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {m["slug"]: m for m in markers}


async def test_map_returns_every_visible_place_without_paging(db: AsyncSession) -> None:
    await setup(db)
    async with api_client(db) as client:
        markers = (await client.get(MAP, params={"lang": "en"})).json()
    assert [m["name"] for m in markers] == ["[DEMO] Site", "Old Bridge", "Stone Tower", "Town Museum"]
    tower = by_slug(markers)["stone-tower"]
    assert tower["latitude"] == 42.3803
    assert tower["category"] == {"slug": "heritage", "name": "Heritage"}
    assert tower["category_icon"] == "landmark"
    assert tower["thumbnail"].endswith("/a/sm.webp")  # rights-confirmed cover only
    assert tower["thumbnail_alt"] == "Tower"
    assert by_slug(markers)["old-bridge"]["thumbnail"] is None


async def test_map_hides_unpublished_and_respects_demo_setting(db: AsyncSession) -> None:
    await setup(db)
    async with api_client(db, show_demo_content=False) as client:
        slugs = {m["slug"] for m in (await client.get(MAP)).json()}
    assert slugs == {"stone-tower", "old-bridge", "town-museum"}


async def test_map_language_and_category_filter(db: AsyncSession) -> None:
    await setup(db)
    async with api_client(db) as client:
        albanian = (await client.get(MAP, params={"category": "museums"})).json()
        invalid = await client.get(MAP, params={"category": "Not Valid"})
    assert [(m["name"], m["category"]["name"]) for m in albanian] == [("Muzeu i Qytetit", "Muze")]
    assert invalid.status_code == 422


async def test_map_is_cacheable(db: AsyncSession) -> None:
    await setup(db)
    async with api_client(db, public_cache_seconds=300) as client:
        response = await client.get(MAP)
    assert response.headers["cache-control"] == "public, max-age=300"
    assert "Accept-Language" in response.headers["vary"]
