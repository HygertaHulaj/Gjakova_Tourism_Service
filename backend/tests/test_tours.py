"""Official guided tours: import, four-eyes publication, frozen public version and visitor view."""

from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import StaffPrincipal
from app.core.config import Settings
from app.core.permissions import permissions_for
from app.models import ContentReviewItem, Tour
from app.models.enums import ContentStatus, OpeningHoursMode
from app.municipal.importer import MunicipalImporter
from tests.api_helpers import api_client, category, login, place, staff_user

ADMIN = "/api/v1/admin/tours"
PUBLIC = "/api/v1/public/tours"
CITY = "zbulo-zemren-e-gjakoves"


async def setup(db: AsyncSession) -> tuple[StaffPrincipal, StaffPrincipal]:
    heritage = await category(db, "heritage", "Trashëgimi", "Heritage")
    await category(db, "nature", "Natyrë", "Nature")
    religious = await category(db, "religious-sites", "Objekte fetare", "Religious sites")
    museums = await category(db, "museums", "Muze", "Museums")
    always = {"opening_hours_mode": OpeningHoursMode.ALWAYS_OPEN}
    await place(db, heritage, "kulla-e-sahatit", sq="Sahat Kulla", en="Clock Tower", **always)
    await place(db, religious, "xhamia-e-hadumit", sq="Xhamia e Hadumit", en="Hadum Mosque", **always)
    await place(db, museums, "muzeu-etnografik-gjakove", sq="Muzeu", en="Museum", status=ContentStatus.DRAFT)
    users = []
    for email, role in (("tour-editor@example.org", "editor"), ("tour-approver@example.org", "approver")):
        user = await staff_user(db, email, [role])
        users.append(StaffPrincipal(user=user, session=None, permissions=permissions_for({role})))  # type: ignore[arg-type]
    await staff_user(db, "tour-both@example.org", ["editor", "approver"])
    await db.commit()
    return users[0], users[1]


async def run_import(db: AsyncSession, tmp_path: Path, editor: StaffPrincipal) -> Any:
    settings = Settings(environment="test", log_format="text", media_dir=str(tmp_path))
    return await MunicipalImporter(db, settings, editor, None, None).run()


async def test_import_keeps_the_official_schedule_and_every_stop(db: AsyncSession, tmp_path: Path) -> None:
    editor, _ = await setup(db)
    report = await run_import(db, tmp_path, editor)
    assert sorted(report.tours_created) == ["turi-kulturor", CITY]
    city = await db.scalar(select(Tour).where(Tour.slug == CITY))
    assert city is not None and city.status == "draft" and city.published_snapshot is None
    await db.refresh(city, ["stops", "translations"])
    timing = [(s.start_minute, s.planned_minutes) for s in city.stops]
    assert timing == [(0, 15), (15, 10), (25, 15), (40, 10), (55, 15), (70, 10), (80, None)]
    linked = [s.place_id is not None for s in city.stops]
    assert linked == [True, False, True, False, False, False, True]  # unknown stops kept, flagged, not dropped
    assert all(s.missing_info for s in city.stops if s.place_id is None)
    cultural = await db.scalar(select(Tour).where(Tour.slug == "turi-kulturor"))
    assert cultural is not None
    await db.refresh(cultural, ["stops"])
    assert len(cultural.stops) == 14 and sum(s.outside_city for s in cultural.stops) == 4
    missing = await db.scalars(select(ContentReviewItem.key).where(ContentReviewItem.field == "tour_stop"))
    assert len(list(missing)) >= 4 + 7  # City Tour unknown stops, Cultural Tour unknown stops (+ artisan note)
    again = await run_import(db, tmp_path, editor)
    assert not again.tours_created and sorted(again.tours_existing) == ["turi-kulturor", CITY]


async def test_four_eyes_publication_and_frozen_public_version(db: AsyncSession, tmp_path: Path) -> None:
    editor, _ = await setup(db)
    await run_import(db, tmp_path, editor)
    tour_id = str(await db.scalar(select(Tour.id).where(Tour.slug == CITY)))
    async with api_client(db) as client:
        assert (await client.get(f"{PUBLIC}/{CITY}")).status_code == 404  # drafts are never public
        assert (await client.get(ADMIN)).status_code == 401

        csrf = await login(client, "tour-editor@example.org")
        head = {"X-CSRF-Token": csrf}
        detail = (await client.get(f"{ADMIN}/{tour_id}")).json()
        assert "submit" in detail["allowed_actions"] and "approve" not in detail["allowed_actions"]
        submitted = await client.post(f"{ADMIN}/{tour_id}/submit", json={"revision": detail["revision"]}, headers=head)
        assert submitted.status_code == 200 and submitted.json()["status"] == "in_review"
        revision = submitted.json()["revision"]
        own = await client.post(f"{ADMIN}/{tour_id}/approve", json={"revision": revision}, headers=head)
        assert own.status_code in (403, 422)

        csrf = await login(client, "tour-approver@example.org")
        head = {"X-CSRF-Token": csrf}
        approved = await client.post(f"{ADMIN}/{tour_id}/approve", json={"revision": revision}, headers=head)
        assert approved.status_code == 200 and approved.json()["status"] == "published"

        public = (await client.get(f"{PUBLIC}/{CITY}", params={"lang": "en"})).json()
        assert public["title"] == "City Tour: Discover the Heart of Gjakova" and public["stops"] == 7
        stops = public["stop_list"]
        assert [s["gap_before_minutes"] for s in stops] == [0, 0, 0, 0, 5, 0, 0]  # the official five-minute gap
        assert stops[0]["place"]["slug"] == "kulla-e-sahatit" and not stops[0]["pending_information"]
        assert stops[1]["place"] is None and stops[1]["pending_information"]  # Loma e Drithit, no record yet
        assert stops[6]["place"] is None  # the museum exists but is not published: not linked publicly
        assert public["available_stops"] == 2
        listing = (await client.get(PUBLIC, params={"lang": "sq"})).json()
        assert [t["slug"] for t in listing] == [CITY] and listing[0]["title"].startswith("Turi i qytetit")

        # Editing a published tour keeps the approved version public until it is approved again.
        csrf = await login(client, "tour-editor@example.org")
        head = {"X-CSRF-Token": csrf}
        current = (await client.get(f"{ADMIN}/{tour_id}")).json()
        body = {
            "revision": current["revision"],
            "min_minutes": 90,
            "max_minutes": 120,
            "translations": {
                **current["translations"],
                "en": {**current["translations"]["en"], "title": "City Tour (revised)"},
            },
            "stops": [
                {k: v for k, v in s.items() if k not in ("id", "position", "place_slug", "place_status")}
                for s in current["stops"]
            ],
        }
        saved = await client.put(f"{ADMIN}/{tour_id}", json=body, headers=head)
        assert saved.status_code == 200 and saved.json()["status"] == "draft"
        assert saved.json()["has_unpublished_changes"]
        stale = await client.put(f"{ADMIN}/{tour_id}", json=body, headers=head)
        assert stale.status_code == 409
        still = (await client.get(f"{PUBLIC}/{CITY}", params={"lang": "en"})).json()
        assert still["title"] == "City Tour: Discover the Heart of Gjakova"

        csrf = await login(client, "tour-approver@example.org")
        head = {"X-CSRF-Token": csrf}
        archived = await client.post(
            f"{ADMIN}/{tour_id}/archive", json={"revision": saved.json()["revision"]}, headers=head
        )
        assert archived.status_code == 200
        assert (await client.get(f"{PUBLIC}/{CITY}")).status_code == 404


async def test_submission_requires_both_languages_and_two_stops(db: AsyncSession, tmp_path: Path) -> None:
    editor, _ = await setup(db)
    await run_import(db, tmp_path, editor)
    tour_id = str(await db.scalar(select(Tour.id).where(Tour.slug == "turi-kulturor")))
    async with api_client(db) as client:
        head = {"X-CSRF-Token": await login(client, "tour-editor@example.org")}
        current = (await client.get(f"{ADMIN}/{tour_id}")).json()
        body = {
            "revision": current["revision"],
            "translations": {"sq": current["translations"]["sq"]},
            "stops": [
                {
                    k: v
                    for k, v in current["stops"][0].items()
                    if k not in ("id", "position", "place_slug", "place_status")
                }
            ],
        }
        saved = (await client.put(f"{ADMIN}/{tour_id}", json=body, headers=head)).json()
        assert {i["code"] for i in saved["issues"] if i["severity"] == "blocking"} == {
            "missing_translation_en",
            "too_few_stops",
        }
        refused = await client.post(f"{ADMIN}/{tour_id}/submit", json={"revision": saved["revision"]}, headers=head)
        assert refused.status_code == 422 and refused.json()["error"]["code"] == "tour_requirements"
