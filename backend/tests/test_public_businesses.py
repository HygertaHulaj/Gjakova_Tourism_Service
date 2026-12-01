"""Public discovery and withdrawal of approved business projections."""

from pathlib import Path

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.knowledge.indexer import rebuild_all
from app.knowledge.retrieval import load_chunks
from app.models import (
    Business,
    BusinessSubmission,
    Category,
    KnowledgeChunk,
    KnowledgeDocument,
    Place,
    PlaceMedia,
    QRCode,
)
from app.models.knowledge import ChunkKind, DocumentStatus
from app.services.auth_service import utcnow
from tests.api_helpers import api_client, login, place, staff_user
from tests.test_business_review import LISTINGS, PUBLIC, QUEUE, action, seed, settings


async def test_public_business_discovery_and_withdrawal(db: AsyncSession, tmp_path: Path) -> None:
    bid, rid, asset, private_email, _ = await seed(db, settings(tmp_path), "discovery")
    _, pending_id, pending_asset, _, _ = await seed(db, settings(tmp_path), "pending-discovery")
    await staff_user(db, "visitor-reviewer@example.org", ["approver"])
    cat = await db.scalar(select(Category).where(Category.slug == "crafts-discovery"))
    assert cat
    await place(db, cat, "heritage-workshop", sq="Ura historike", en="Heritage workshop")
    await db.commit()

    async with api_client(db, private_media_dir=str(tmp_path), public_cache_seconds=300) as client:
        csrf = await login(client, "visitor-reviewer@example.org")
        url = f"{QUEUE}/{rid}"
        assert (await action(client, url, "begin-review", 2, csrf)).status_code == 200
        approved = await action(
            client, url, "approve", 3, csrf, verification_reference="Private evidence", visit_duration_minutes=20
        )
        assert approved.status_code == 200, approved.text
        slug = approved.json()["listing"]["slug"]

        async def get(path: str, **params):
            response = await client.get(PUBLIC + path, params=params)
            assert response.status_code == 200, response.text
            return response.json()

        assert (await get("/places", lang="en"))["total"] == 2
        assert (await get("/places", lang="en", kind="business", category="crafts-discovery"))["items"][0][
            "slug"
        ] == slug
        assert (await get("/places", kind="attraction", category="crafts-discovery"))["items"][0][
            "slug"
        ] == "heritage-workshop"
        assert (await get("/places", lang="en", q="workshop"))["total"] == 2
        assert (await get("/places", lang="sq", kind="business", q="punetori"))["total"] == 1
        assert (await get("/places", lang="en", q="pending-discovery"))["total"] == 0
        assert (await client.get(PUBLIC + f"/business-assets/{pending_asset}")).status_code == 404
        assert (await client.get(PUBLIC + "/places", params={"kind": "wrong"})).status_code == 422

        for kind, count in ((None, 2), ("business", 1), ("attraction", 1)):
            params = {"lang": "en"}
            if kind:
                params["kind"] = kind
            categories = await get("/categories", **params)
            assert next(c["place_count"] for c in categories if c["slug"] == "crafts-discovery") == count
        assert {m["kind"] for m in await get("/map", lang="en")} == {"business", "attraction"}
        assert [m["slug"] for m in await get("/map", kind="business", category="crafts-discovery")] == [slug]
        assert [m["slug"] for m in await get("/map", kind="attraction")] == ["heritage-workshop"]

        en = await get(f"/places/{slug}", lang="en")
        sq = await get(f"/places/{slug}", lang="sq")
        assert (en["category"]["name"], sq["category"]["name"]) == ("Crafts", "Zanate")
        assert (en["services"], sq["services"]) == ("Handmade crafts", "Punime artizanale")
        assert (en["description"], sq["description"]) == ("Workshop", "Punëtori")
        assert en["verified_at"] and en["kind"] == "business"
        assert (
            not {"owner_id", "registration_identifier", "owner_contact", "verification_source", "decisions"} & en.keys()
        )
        assert private_email not in str(en) and "Private evidence" not in str(en)
        assert en["images"][0]["credit"] == "Test photographer"
        image = en["images"][0]["urls"]["md"]
        assert (await client.get(image)).headers["cache-control"] == "no-store"
        assert (await client.get(f"/media/owner-assets/{bid}/{asset}/md.webp")).status_code == 404

        legacy = await get("/places/heritage-workshop", lang="en")
        assert legacy["kind"] == "attraction" and legacy["services"] is None
        assert [row["slug"] for row in legacy["nearby"]] == [slug]
        place_id = await db.scalar(select(Business.place_id).where(Business.id == bid))
        assert place_id
        await db.execute(update(PlaceMedia).where(PlaceMedia.place_id == place_id).values(rights_confirmed=False))
        await db.commit()
        assert (await client.get(image)).status_code == 404
        assert (await get(f"/places/{slug}"))["images"] == []
        await db.execute(update(PlaceMedia).where(PlaceMedia.place_id == place_id).values(rights_confirmed=True))
        await db.execute(update(Place).where(Place.id == place_id).values(verified_at=None))
        await db.commit()
        assert (await client.get(PUBLIC + f"/places/{slug}")).status_code == 404
        await db.execute(update(Place).where(Place.id == place_id).values(verified_at=utcnow()))

        db.add(QRCode(code="pub234", place_id=place_id))
        doc = KnowledgeDocument(
            place_id=place_id,
            title="Linked business",
            locale="en",
            body="Old business facts",
            source_label="Test",
            status=DocumentStatus.APPROVED,
        )
        db.add(doc)
        await db.flush()
        db.add_all(
            [
                KnowledgeChunk(
                    place_id=place_id,
                    locale="en",
                    kind=ChunkKind.OVERVIEW,
                    title="Business cache",
                    content="Old data",
                    is_demo=False,
                ),
                KnowledgeChunk(
                    document_id=doc.id,
                    locale="en",
                    kind=ChunkKind.DOCUMENT,
                    title="Linked business",
                    content="Old data",
                    is_demo=False,
                ),
            ]
        )
        await db.commit()
        chunks = await load_chunks(db, locale="en", include_demo=False)
        assert not [chunk for chunk in chunks if chunk.place_id == place_id or chunk.document_id == doc.id]
        assert (await rebuild_all(db))["places"] == 1
        await db.commit()

        listing = f"{LISTINGS}/{bid}"
        for route in ("/places", "/map", "/categories", "/places/heritage-workshop"):
            assert (await client.get(PUBLIC + route)).headers["cache-control"] == "no-store"
        assert (await get("/qr/pub234"))["status"] == "active"
        assert (await action(client, listing, "suspend", 2, csrf, note="Closed")).status_code == 200
        assert (await get("/places", kind="business"))["total"] == 0
        assert not await get("/map", kind="business")
        assert not (await get("/places/heritage-workshop"))["nearby"]
        assert (
            next(c for c in await get("/categories", kind="business") if c["slug"] == "crafts-discovery")["place_count"]
            == 0
        )
        assert (await get("/qr/pub234"))["status"] == "unavailable"
        assert (await client.get(image)).status_code == 404
        plan = await client.post(PUBLIC + "/plan", json={"minutes": 60, "start": {"type": "place", "slug": slug}})
        assert plan.status_code == 404
        event_plan = await client.post(PUBLIC + "/plan", json={"minutes": 60, "include_events": True})
        assert event_plan.status_code == 200
        assert all(stop.get("place", {}).get("slug") != slug for stop in event_plan.json()["stops"])
        before = (await client.get(listing)).json()["approved"]
        assert (await action(client, listing, "restore", 3, csrf, note="Open")).status_code == 200
        assert (await get(f"/places/{slug}"))["kind"] == "business"
        assert (await client.get(image)).status_code == 200
        assert (await client.get(listing)).json()["approved"] == before
        assert (await action(client, listing, "unpublish", 4, csrf, note="Withdraw request")).status_code == 200
        assert (await client.get(image)).status_code == 404
        assert (await get("/places", kind="business"))["total"] == 0
        assert (
            await db.scalar(select(BusinessSubmission.status).where(BusinessSubmission.id == pending_id)) == "submitted"
        )
