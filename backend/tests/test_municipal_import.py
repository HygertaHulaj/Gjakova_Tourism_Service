"""Municipal material of 25 November 2026: idempotent import, visit conditions, photographs, review items."""

import io
import random
from datetime import time
from decimal import Decimal
from pathlib import Path

from PIL import Image, ImageDraw
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import StaffPrincipal
from app.core.config import Settings
from app.core.permissions import permissions_for
from app.models import ContentReviewItem, ContentSource, Place, PlaceMedia, PlaceTranslation
from app.models.enums import ContentStatus, OpeningHoursMode
from app.municipal import sources_2026_11_25 as src
from app.municipal.importer import MunicipalImporter, dhash, hamming
from app.services.planner.service import windows_on
from tests.api_helpers import api_client, category, login, place, staff_user


def picture(seed: int, *, variant: bool = False) -> bytes:
    """A distinct synthetic photo per seed; `variant` makes a near-identical copy (small local edit, re-encoded)."""
    rng = random.Random(seed)
    image = Image.new("RGB", (800, 600), (rng.randrange(256), rng.randrange(256), rng.randrange(256)))
    draw = ImageDraw.Draw(image)
    for _ in range(12):
        x, y = rng.randrange(700), rng.randrange(500)
        draw.rectangle([x, y, x + rng.randrange(40, 300), y + rng.randrange(40, 300)],
                       fill=(rng.randrange(256), rng.randrange(256), rng.randrange(256)))  # fmt: skip
    if variant:
        draw.rectangle([700, 520, 720, 560], fill=(250, 250, 250))  # a small removed/added detail
    out = io.BytesIO()
    image.save(out, "JPEG", quality=80 if variant else 90)
    return out.getvalue()


def source_folder(tmp_path: Path) -> Path:
    root = tmp_path / "sources"
    (root / "documents").mkdir(parents=True)
    (root / "photos").mkdir()
    for filename, _ in src.DOCUMENTS:
        (root / "documents" / filename).write_bytes(filename.encode())
    kusar = [p.filename for p in src.DESTINATIONS[0].photos]
    for i, name in enumerate(kusar):
        (root / "photos" / name).write_bytes(picture(i))
    (root / "photos" / kusar[2]).write_bytes(picture(1, variant=True))  # near-duplicate of photo 2
    hadum = next(d for d in src.DESTINATIONS if d.slug == "xhamia-e-hadumit")
    for i, p in enumerate(hadum.photos):
        (root / "photos" / p.filename).write_bytes(picture(10 + i))
    return root


async def principal(db: AsyncSession, email: str, roles: list[str]) -> StaffPrincipal:
    user = await staff_user(db, email, roles)
    return StaffPrincipal(user=user, session=None, permissions=permissions_for(set(roles)))  # type: ignore[arg-type]


async def setup(db: AsyncSession, *, sahat_reviewed: bool = True) -> None:
    heritage = await category(db, "heritage", "Trashëgimi", "Heritage")
    await category(db, "nature", "Natyrë", "Nature")
    religious = await category(db, "religious-sites", "Objekte fetare", "Religious sites")

    def demo_hours(p: Place) -> None:
        p.opening_hours_mode = OpeningHoursMode.ALWAYS_OPEN
        p.latitude, p.longitude = Decimal("42.379204"), Decimal("20.427291")

    mosque = await place(
        db, religious, "xhamia-e-hadumit", sq="Xhamia e Hadumit", en="Hadum Mosque", configure=demo_hours
    )
    for text in mosque.translations:
        text.opening_notes = "DEMO: hours not provided"
    if sahat_reviewed:
        await place(
            db, heritage, "kulla-e-sahatit", sq="Kulla e Sahatit", en="Clock Tower",
            hours=[(d, time(9), time(17)) for d in range(5)],
        )  # fmt: skip
    await place(db, heritage, "muzeu-etnografik-gjakove", sq="Muzeu", en="Museum")
    await db.commit()


def settings(tmp_path: Path) -> Settings:
    return Settings(environment="test", log_format="text", media_dir=str(tmp_path / "media"))


async def test_import_creates_drafts_applies_official_conditions_and_is_idempotent(
    db: AsyncSession, tmp_path: Path
) -> None:
    await setup(db)
    editor = await principal(db, "muni-editor@example.org", ["editor"])
    approver = await principal(db, "muni-approver@example.org", ["approver"])
    await db.commit()
    folder = source_folder(tmp_path)

    dry = await MunicipalImporter(db, settings(tmp_path), editor, approver, folder, dry_run=True).run()
    assert sorted(dry.places_created) == [
        "drini-i-bardhe-ura-e-fshajte",
        "parku-i-mbrojtur-shkugza",
        "shpellat-e-kusarit",
    ]
    assert await db.scalar(select(func.count()).select_from(ContentSource)) == 0

    report = await MunicipalImporter(db, settings(tmp_path), editor, approver, folder).run()
    assert len(report.places_created) == 3
    assert sorted(report.places_existing) == ["kulla-e-sahatit", "xhamia-e-hadumit"]
    assert report.hours_applied == ["xhamia-e-hadumit"]  # placeholder replaced; the reviewed tower hours are not
    assert len(report.photos_imported) == 6  # 4 Kusar + 2 Hadum supplied in this folder
    assert any({a, b} == {src.DESTINATIONS[0].photos[1].filename, src.DESTINATIONS[0].photos[2].filename}
               for a, b, _ in report.near_duplicates)  # fmt: skip

    caves = await db.scalar(select(Place).where(Place.slug == "shpellat-e-kusarit"))
    assert caves is not None and caves.status == ContentStatus.DRAFT and not caves.is_demo
    assert caves.opening_hours_mode == OpeningHoursMode.OPEN_ACCESS  # "E hapur", not a 24-hour claim
    assert (caves.latitude, caves.longitude) == (Decimal("42.319471"), Decimal("20.446833"))
    texts = {
        t.locale: t for t in await db.scalars(select(PlaceTranslation).where(PlaceTranslation.place_id == caves.id))
    }
    assert texts["sq"].description.startswith("Shpellat e Kusarit gjenden rreth 9 km")
    assert "verified" in (texts["en"].accessibility_notes or "")

    mosque = await db.scalar(select(Place).where(Place.slug == "xhamia-e-hadumit"))
    assert mosque is not None and mosque.opening_hours_mode == OpeningHoursMode.REGULAR
    await db.refresh(mosque, ["opening_hours", "translations"])
    assert {(h.weekday, h.opens_at, h.closes_at) for h in mosque.opening_hours} == {
        (d, time(8), time(15)) for d in range(7)
    }
    assert any("lutjeve" in (t.opening_notes or "") for t in mosque.translations)
    tower = await db.scalar(select(Place).where(Place.slug == "kulla-e-sahatit"))
    assert tower is not None and tower.opening_hours_mode == OpeningHoursMode.REGULAR  # reviewed value kept

    media = list(await db.scalars(select(PlaceMedia).where(PlaceMedia.place_id.in_([caves.id, mosque.id]))))
    assert len(media) == 6 and not any(m.rights_confirmed for m in media)
    assert all(m.content_sha256 and m.perceptual_hash and m.source_id for m in media)

    items = {i.key: i for i in await db.scalars(select(ContentReviewItem))}
    assert items["municipal-2026-11-25:kulla-e-sahatit:hours"].proposed_value == "by_appointment"
    assert items["municipal-2026-11-25:xhamia-e-hadumit:coordinates"].kind == "proposal"
    assert items["municipal-2026-11-25:xhamia-e-hadumit:hours-applied"].status == "resolved"
    assert items["municipal-2026-11-25:kulla-e-sahatit:discrepancy:history"].status == "open"
    assert items["municipal-2026-11-25:shpellat-e-kusarit:translation"].kind == "translation"
    assert "municipal-2026-11-25:muzeu-etnografik-gjakove:discrepancy:history" in items

    again = await MunicipalImporter(db, settings(tmp_path), editor, approver, folder).run()
    assert not again.places_created and not again.photos_imported and not again.review_items_created
    assert not again.sources_created and len(again.photos_present) == 6
    assert await db.scalar(select(func.count()).select_from(PlaceMedia)) == 6

    # Nothing new is visible to visitors: drafts stay private and photos await rights confirmation.
    async with api_client(db, media_dir=str(tmp_path / "media")) as client:
        slugs = {m["slug"] for m in (await client.get("/api/v1/public/map")).json()}
        assert "shpellat-e-kusarit" not in slugs
        detail = (await client.get("/api/v1/public/places/xhamia-e-hadumit", params={"lang": "en"})).json()
        assert detail["images"] == [] and detail["opening_hours"]["mode"] == "regular"


async def test_review_items_are_staff_only_and_resolved_by_approvers(db: AsyncSession, tmp_path: Path) -> None:
    await setup(db, sahat_reviewed=False)
    editor = await principal(db, "muni-editor@example.org", ["editor"])
    approver = await principal(db, "muni-approver@example.org", ["approver"])
    await db.commit()
    await MunicipalImporter(db, settings(tmp_path), editor, approver, None).run()  # no source files: text only
    item = await db.scalar(select(ContentReviewItem).where(ContentReviewItem.kind == "discrepancy").limit(1))
    assert item is not None
    item_id = item.id  # a plain value: a refused request rolls back the session and expires ORM objects
    url = "/api/v1/admin/content-review"
    async with api_client(db) as client:
        assert (await client.get(url)).status_code == 401
        csrf = await login(client, "muni-editor@example.org")
        overview = (await client.get(url, params={"status": "open"})).json()
        assert overview["items"] and {s["kind"] for s in overview["sources"]} == {"document"}
        forbidden = await client.post(f"{url}/{item_id}", json={"action": "resolve"}, headers={"X-CSRF-Token": csrf})
        assert forbidden.status_code == 403
        csrf = await login(client, "muni-approver@example.org")
        done = await client.post(
            f"{url}/{item_id}", json={"action": "resolve", "note": "Confirmed 1594/95"}, headers={"X-CSRF-Token": csrf}
        )
        assert done.status_code == 200 and done.json()["status"] == "resolved"
        assert done.json()["resolution_note"] == "Confirmed 1594/95"


def test_open_access_is_schedulable_and_hashes_detect_near_duplicates() -> None:
    window = windows_on(OpeningHoursMode.OPEN_ACCESS, [], [], __import__("datetime").date(2026, 12, 1))
    assert window and window[0].opens == 0
    a, b, c = dhash(picture(1)), dhash(picture(1, variant=True)), dhash(picture(4))
    assert hamming(a, b) <= 10 < hamming(a, c)
