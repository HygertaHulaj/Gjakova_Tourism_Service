"""Heritage drafts import, four-eyes approval, visitor storytelling, festivals and saved itinerary stops."""

from datetime import timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.heritage.content import FESTIVAL_SERIES, MUSEUM_SECTIONS
from app.heritage.importer import import_heritage
from app.models import AuditLog, KnowledgeDocument, User
from app.models.enums import OpeningHoursMode
from app.services.auth_service import utcnow
from tests.api_helpers import api_client, category, place
from tests.test_admin_places import team
from tests.test_planner_api import at, next_monday

DOCS = "/api/v1/admin/knowledge/documents"
IMPORT = "/api/v1/admin/knowledge/heritage-import"
MUSEUM = "muzeu-etnografik-gjakove"
SECTIONS = len(MUSEUM_SECTIONS) * 2  # sq + en


def located(lat: str, lng: str):  # type: ignore[no-untyped-def]
    def configure(p: Any) -> None:
        p.latitude, p.longitude = Decimal(lat), Decimal(lng)

    return configure


async def museum(db: AsyncSession, slug: str = MUSEUM, **fields: Any) -> None:
    cat = await category(db, f"museums-{slug[:8]}", "Muze", "Museums")
    await place(
        db,
        cat,
        slug,
        sq="Muzeu Etnografik",
        en="Ethnographic Museum",
        configure=located("42.381000", "20.430000"),
        opening_hours_mode=OpeningHoursMode.ALWAYS_OPEN,
        **fields,
    )
    await db.commit()  # survive the rollback of a later failed request (releases the test savepoint only)


async def documents(t: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {d["import_key"]: d for d in (await t["editor"].get(DOCS)).json() if d["import_key"]}


async def test_import_creates_drafts_once_and_never_publishes(db: AsyncSession, tmp_path: Any) -> None:
    async with team(db, tmp_path) as t:
        await museum(db)
        assert (await t["public"].post(IMPORT, json={})).status_code == 401
        assert (await t["approver"].post(IMPORT, json={})).status_code == 403  # approvers do not author

        dry = (await t["editor"].post(IMPORT, json={"dry_run": True})).json()
        assert dry["dry_run"] and len(dry["created"]) == SECTIONS + 2
        assert not await documents(t)

        first = await t["editor"].post(IMPORT, json={})
        assert first.status_code == 200, first.text
        report = first.json()
        assert report["place_slug"] == MUSEUM and len(report["created"]) == SECTIONS + 2
        docs = await documents(t)
        assert {d["status"] for d in docs.values()} == {"draft"}
        history = docs["ethnographic-museum-gjakova:history:en"]
        assert history["place_slug"] == MUSEUM and history["section"] == "history"
        assert history["source_pages"] == "pp. 16–17" and "Golaj" in history["source_label"]
        assert "permission" in history["rights_note"] and history["highlights"][0]["title"] == "9 October 1951"
        festival = docs[f"{FESTIVAL_SERIES}:festival:sq"]
        assert festival["series_slug"] == FESTIVAL_SERIES and festival["source_url"].startswith("https://")
        assert festival["place_id"] is None

        second = (await t["editor"].post(IMPORT, json={})).json()
        assert not second["created"] and len(second["unchanged"]) == SECTIONS + 2
        count = await db.scalar(select(func.count()).select_from(KnowledgeDocument))
        assert count == SECTIONS + 2
        assert await db.scalar(select(func.count()).where(AuditLog.action == "knowledge.heritage_import")) == 2

        # Nothing is visible to visitors before a second person approves it.
        public = await t["public"].get(f"/api/v1/public/places/{MUSEUM}/heritage", params={"lang": "en"})
        assert public.status_code == 200 and public.json()["sections"] == []
        assert (await t["public"].get(f"/api/v1/public/festivals/{FESTIVAL_SERIES}")).status_code == 404
        assert (await t["public"].get("/api/v1/public/festivals")).json() == []


async def test_approval_publishes_sections_and_edits_withdraw_them(db: AsyncSession, tmp_path: Any) -> None:
    async with team(db, tmp_path) as t:
        await museum(db)
        await t["editor"].post(IMPORT, json={"scopes": ["museum"]})
        docs = await documents(t)
        en = docs["ethnographic-museum-gjakova:artifacts:en"]
        sq = docs["ethnographic-museum-gjakova:artifacts:sq"]
        assert "approve" not in en["allowed_actions"]  # editors cannot review
        own = await t["both"].post(f"{DOCS}/{en['id']}/workflow", json={"action": "approve"})
        assert own.status_code == 200  # 'both' did not author it, so it may approve
        approved = await t["approver"].post(f"{DOCS}/{sq['id']}/workflow", json={"action": "approve"})
        assert approved.json()["status"] == "approved"

        url = f"/api/v1/public/places/{MUSEUM}/heritage"
        sections = (await t["public"].get(url, params={"lang": "en"})).json()["sections"]
        assert [s["section"] for s in sections] == ["artifacts"]
        assert sections[0]["locale"] == "en" and sections[0]["highlights"][0]["pages"] == "p. 115"
        assert (await t["public"].get(url, params={"lang": "sq"})).json()["sections"][0]["title"] == "Objekte historike"
        markers = (await t["public"].get("/api/v1/public/map", params={"lang": "en"})).json()
        assert next(m for m in markers if m["slug"] == MUSEUM)["has_heritage"] is True
        detail = (await t["public"].get(f"/api/v1/public/places/{MUSEUM}", params={"lang": "en"})).json()
        assert detail["has_heritage"] is True

        # An edit takes the section out of public view until approved again, and the import keeps the edit.
        body = {**{k: en[k] for k in ("title", "locale", "source_label", "source_url", "place_id", "section")}}
        body |= {"body": en["body"] + " Edited by staff.", "highlights": en["highlights"], "source_pages": "p. 115"}
        edited = await t["editor"].put(f"{DOCS}/{en['id']}", json=body)
        assert edited.status_code == 200 and edited.json()["status"] == "draft"
        sections = (await t["public"].get(url, params={"lang": "en"})).json()["sections"]
        assert sections[0]["locale"] == "sq"  # falls back to the approved Albanian text, labelled as such
        again = (await t["editor"].post(IMPORT, json={"scopes": ["museum"]})).json()
        assert "ethnographic-museum-gjakova:artifacts:en" in again["kept_changed"]
        doc = await db.scalar(select(KnowledgeDocument).where(KnowledgeDocument.id == en["id"]))
        assert doc is not None and doc.body.endswith("Edited by staff.")


async def test_unlinked_import_is_linked_later_without_duplicates(db: AsyncSession, tmp_path: Any) -> None:
    async with team(db, tmp_path) as t:
        report = (await t["editor"].post(IMPORT, json={"scopes": ["museum"]})).json()
        assert report["place_slug"] is None and len(report["created"]) == SECTIONS
        missing = await t["editor"].post(IMPORT, json={"scopes": ["museum"], "place_slug": "no-such-place"})
        assert missing.status_code == 404
        await museum(db, "ethnographic-museum-gjakova")
        later = (await t["editor"].post(IMPORT, json={"scopes": ["museum"]})).json()
        assert later["place_slug"] == "ethnographic-museum-gjakova" and len(later["linked"]) == SECTIONS
        assert not later["created"]
        linked = await db.scalar(
            select(func.count()).where(KnowledgeDocument.place_id.is_not(None), KnowledgeDocument.section.is_not(None))
        )
        assert linked == SECTIONS


async def test_import_service_reuses_place_by_name(db: AsyncSession) -> None:
    await museum(db, "some-municipal-slug")
    editor = User(email="importer@example.org", full_name="Importer", password_hash="x")
    db.add(editor)
    await db.flush()
    report = await import_heritage(db, editor.id, scopes=("museum",))
    assert report.place_slug == "some-municipal-slug"  # matched by its name, slug preserved


def event(title: str, start_days: float, hours: float, **extra: Any) -> dict[str, Any]:
    start = utcnow() + timedelta(days=start_days)
    return {
        "category": "concert",
        "start_at": start.isoformat(),
        "end_at": (start + timedelta(hours=hours)).isoformat(),
        "venue": "Synthetic venue",
        "latitude": 42.381,
        "longitude": 20.43,
        "organizer": "Synthetic organiser",
        "verification_source": "Synthetic fixture",
        "free": True,
        "series": FESTIVAL_SERIES,
        "translations": {
            "sq": {"title": f"{title} sq", "summary": "Përmbledhje", "description": "Përshkrim"},
            "en": {"title": title, "summary": "Summary", "description": "Description"},
        },
        **extra,
    }


async def publish(t: dict[str, Any], data: dict[str, Any]) -> dict[str, Any]:
    admin = "/api/v1/admin/events"
    created = await t["editor"].post(admin, json=data)
    assert created.status_code == 201, created.text
    item = created.json()
    url = f"{admin}/{item['id']}/actions/"
    revision = (await t["editor"].post(url + "submit", json={"revision": item["revision"]})).json()["revision"]
    revision = (await t["approver"].post(url + "begin-review", json={"revision": revision})).json()["revision"]
    approved = await t["approver"].post(url + "approve", json={"revision": revision})
    assert approved.status_code == 200, approved.text
    return item


async def test_festival_page_separates_upcoming_ongoing_and_past(db: AsyncSession, tmp_path: Any) -> None:
    async with team(db, tmp_path) as t:
        await t["editor"].post(IMPORT, json={"scopes": ["festival"]})
        docs = await documents(t)
        for key in (f"{FESTIVAL_SERIES}:festival:sq", f"{FESTIVAL_SERIES}:festival:en"):
            await t["approver"].post(f"{DOCS}/{docs[key]['id']}/workflow", json={"action": "approve"})
        past = await publish(t, event("Past concert", -400, 2))
        ongoing = await publish(t, event("Ongoing exhibition", -0.1, 5, category="exhibition"))
        upcoming = await publish(t, event("Upcoming concert", 3, 2))
        await t["editor"].post("/api/v1/admin/events", json=event("Draft only", 5, 2))  # never published
        other = await publish(t, {**event("Unrelated", 4, 1), "series": None})

        festival = await t["public"].get(f"/api/v1/public/festivals/{FESTIVAL_SERIES}", params={"lang": "en"})
        assert festival.status_code == 200, festival.text
        body = festival.json()
        assert body["overview"]["title"].startswith("Ditët e Nëntorit") and body["overview"]["locale"] == "en"
        timing = {e["slug"]: e["timing"] for e in body["events"]}
        assert timing == {past["slug"]: "past", ongoing["slug"]: "ongoing", upcoming["slug"]: "upcoming"}
        assert other["slug"] not in timing and all(e["series"] == FESTIVAL_SERIES for e in body["events"])
        summary = (await t["public"].get("/api/v1/public/festivals", params={"lang": "sq"})).json()
        assert summary == [
            {
                "series": FESTIVAL_SERIES,
                "title": "Ditët e Nëntorit",
                "summary": summary[0]["summary"],
                "upcoming_events": 2,
            }
        ]
        # The regular event listing still hides past events.
        listed = {e["slug"] for e in (await t["public"].get("/api/v1/public/events")).json()}
        assert past["slug"] not in listed and upcoming["slug"] in listed


async def test_saved_place_is_planned_even_outside_interests(db: AsyncSession) -> None:
    always = {"opening_hours_mode": OpeningHoursMode.ALWAYS_OPEN}
    near = await category(db, "parks-x", "Parqe", "Parks")
    far = await category(db, "museums-x", "Muze", "Museums")
    for i in range(3):
        await place(db, near, f"park-{i}", sq=f"Park {i}", en=f"Park {i}", **always)
    await place(db, far, "saved-museum", sq="Muze", en="Museum", configure=located("42.383", "20.433"), **always)
    request = {"minutes": 60, "categories": ["parks-x"], "places": ["saved-museum"], "start_at": at(next_monday(), 10)}
    async with api_client(db) as client:
        plan = await client.post("/api/v1/public/plan", json=request, params={"lang": "en"})
        assert plan.status_code == 200, plan.text
        assert "saved-museum" in [s["place"]["slug"] for s in plan.json()["stops"]], plan.json()
        plain = await client.post("/api/v1/public/plan", json={**request, "places": []}, params={"lang": "en"})
        assert "saved-museum" not in [s["place"]["slug"] for s in plain.json()["stops"]]
        invalid = await client.post("/api/v1/public/plan", json={**request, "events": ["some-event"]})
        assert invalid.status_code == 422


async def test_pilot_places_are_drafts_blocked_until_municipal_data(db: AsyncSession, tmp_path: Any) -> None:
    from app.models import Place

    async with team(db, tmp_path) as t:
        for slug in ("religious-sites", "museums"):
            await category(db, slug, slug, slug)
        existing_cat = await category(db, "heritage-x", "Trashëgimi", "Heritage")
        # An existing record with a tour slug is never touched (its QR codes and history stay as they are).
        await place(db, existing_cat, "carshia-e-madhe", sq="Çarshia (ekzistuese)", en="Bazaar (existing)")
        await db.commit()

        first = (await t["editor"].post(IMPORT, json={"scopes": ["places", "museum"]})).json()
        assert sorted(first["places_created"]) == ["kulla-e-sahatit", "muzeu-etnografik-gjakove", "xhamia-e-hadumit"]
        assert first["places_existing"] == ["carshia-e-madhe"]
        assert first["places_skipped"] == []
        assert first["place_slug"] == "muzeu-etnografik-gjakove"  # museum sections link to the new draft place

        museum = await db.scalar(select(Place).where(Place.slug == "muzeu-etnografik-gjakove"))
        assert museum is not None and museum.status.value == "draft" and not museum.is_demo
        assert museum.opening_hours_mode.value == "unknown" and museum.verified_at is None
        assert "way 275466162" in (museum.verification_source or "")
        kept = await db.scalar(select(Place).where(Place.slug == "carshia-e-madhe"))
        assert kept is not None and kept.status.value == "published"

        # Nothing new is public, and the publish checklist blocks submission until hours are provided.
        public = {m["slug"] for m in (await t["public"].get("/api/v1/public/map")).json()}
        assert "muzeu-etnografik-gjakove" not in public and "xhamia-e-hadumit" not in public
        mosque = await db.scalar(select(Place).where(Place.slug == "xhamia-e-hadumit"))
        assert mosque is not None
        submit = await t["editor"].post(f"/api/v1/admin/places/{mosque.id}/submit")
        assert submit.status_code == 422 and submit.json()["error"]["code"] == "publish_requirements"

        again = (await t["editor"].post(IMPORT, json={"scopes": ["places"]})).json()
        assert not again["places_created"] and len(again["places_existing"]) == 4


async def test_pilot_import_rolls_back_when_museum_link_fails(db: AsyncSession, tmp_path: Any) -> None:
    from app.models import Place

    async with team(db, tmp_path) as t:
        await category(db, "religious-sites", "Objekte fetare", "Religious sites")
        await db.commit()

        preview = await t["editor"].post(IMPORT, json={"scopes": ["places"], "dry_run": True})
        assert preview.status_code == 200
        assert set(preview.json()["places_created"]) == {"xhamia-e-hadumit", "carshia-e-madhe", "kulla-e-sahatit"}
        assert preview.json()["places_skipped"] == [MUSEUM]
        assert await db.scalar(select(func.count()).select_from(Place)) == 0

        failed = await t["editor"].post(IMPORT, json={"scopes": ["places", "museum"], "place_slug": "missing"})
        assert failed.status_code == 404
        assert await db.scalar(select(func.count()).select_from(Place)) == 0
        assert not await documents(t)
