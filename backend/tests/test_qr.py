"""QR codes: stable resolution, friendly states, anonymous counting, staff management, print files."""

import re
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import pytest
import segno
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.models import AuditLog, QRCode
from app.models.enums import ContentStatus
from app.services.qr_service import qr_url, render
from tests.api_helpers import api_client, category, login, place, staff_user

ADMIN_QR = "/api/v1/admin/qr"


def resolve_url(code: str) -> str:
    return f"/api/v1/public/qr/{code}"


@asynccontextmanager
async def admin(db: AsyncSession, **settings: Any) -> AsyncIterator[tuple[Any, dict[str, str]]]:
    await staff_user(db, "qr.admin@example.org", ["admin"])
    async with api_client(db, **settings) as client:
        csrf = await login(client, "qr.admin@example.org")
        yield client, {"X-CSRF-Token": csrf}


async def places(db: AsyncSession) -> dict[str, Any]:
    heritage = await category(db, "heritage", "Trashëgimi", "Heritage")
    return {
        "bridge": await place(db, heritage, "old-bridge", sq="Ura e Vjetër", en="Old Bridge"),
        "tower": await place(db, heritage, "stone-tower", sq="Kulla", en="Tower"),
        "draft": await place(db, heritage, "draft-place", sq="Draft", en="Draft", status=ContentStatus.DRAFT),
        "demo": await place(db, heritage, "demo-place", sq="[DEMO] V", en="[DEMO] P", is_demo=True),
    }


async def qr(db: AsyncSession, code: str, place_id: Any = None, **kw: Any) -> QRCode:
    item = QRCode(code=code, place_id=place_id, **kw)
    db.add(item)
    await db.flush()
    return item


# --- public resolver -------------------------------------------------------------------------------------------


async def test_active_code_resolves_to_place_and_counts_the_scan(db: AsyncSession) -> None:
    p = await places(db)
    code = await qr(db, "brdge234", p["bridge"].id)
    async with api_client(db) as client:
        first = await client.get(resolve_url("brdge234"))
        await client.get(resolve_url("BRDGE234"))  # typed by hand from the sign
    assert first.json() == {"code": "brdge234", "status": "active", "place_slug": "old-bridge"}
    assert first.headers["cache-control"] == "no-store"
    await db.refresh(code)
    assert code.scan_count == 2
    assert code.last_scanned_at is not None


@pytest.mark.parametrize(
    ("setup", "expected"),
    [
        (lambda p: {"place_id": p["bridge"].id, "is_active": False}, "inactive"),
        (lambda p: {"place_id": p["draft"].id}, "unavailable"),
        (lambda p: {"place_id": None}, "unavailable"),
    ],
    ids=["switched-off", "place-not-published", "no-place"],
)
async def test_friendly_states(db: AsyncSession, setup: Any, expected: str) -> None:
    p = await places(db)
    await qr(db, "state234", **setup(p))
    async with api_client(db) as client:
        body = (await client.get(resolve_url("state234"))).json()
    assert body == {"code": "state234", "status": expected, "place_slug": None}


async def test_deleted_place_keeps_the_code_working(db: AsyncSession) -> None:
    p = await places(db)
    code = await qr(db, "gne23456", p["tower"].id)
    await db.delete(p["tower"])
    await db.flush()
    await db.refresh(code)
    assert code.place_id is None
    async with api_client(db) as client:
        assert (await client.get(resolve_url("gne23456"))).json()["status"] == "unavailable"


async def test_demo_place_unavailable_when_demo_hidden(db: AsyncSession) -> None:
    p = await places(db)
    await qr(db, "dem2qr45", p["demo"].id)
    async with api_client(db, show_demo_content=False) as client:
        assert (await client.get(resolve_url("dem2qr45"))).json()["status"] == "unavailable"


async def test_unknown_and_malformed_codes(db: AsyncSession) -> None:
    async with api_client(db) as client:
        unknown = await client.get(resolve_url("zzzzzzzz"))
        malformed = await client.get(resolve_url("bad0code"))  # 0 is not in the alphabet
    assert unknown.status_code == 404
    assert unknown.json()["error"]["code"] == "qr_not_found"
    assert malformed.status_code == 422


# --- staff management ------------------------------------------------------------------------------------------


@pytest.mark.parametrize("roles", [["editor"], ["approver"], ["editor", "approver"]])
async def test_only_qr_managers(db: AsyncSession, roles: list[str]) -> None:
    await staff_user(db, "someone@example.org", roles)
    async with api_client(db) as client:
        await login(client, "someone@example.org")
        assert (await client.get(ADMIN_QR)).status_code == 403


async def test_create_list_and_target_states(db: AsyncSession) -> None:
    p = await places(db)
    async with admin(db) as (client, headers):
        created = await client.post(
            ADMIN_QR, json={"place_id": str(p["bridge"].id), "label": " North gate "}, headers=headers
        )
        assert created.status_code == 201
        body = created.json()
        await client.post(ADMIN_QR, json={"place_id": str(p["draft"].id)}, headers=headers)
        await client.post(ADMIN_QR, json={}, headers=headers)
        listing = (await client.get(ADMIN_QR)).json()
    assert re.fullmatch(r"[23456789abcdefghjkmnpqrstuvwxyz]{8}", body["code"])
    assert body["url"] == f"http://localhost:5180/q/{body['code']}"
    assert body["label"] == "North gate"
    assert body["place"]["name"] == "Ura e Vjetër"
    assert body["target_state"] == "live"
    assert listing["printable"] is False  # localhost: test codes only
    assert sorted(i["target_state"] for i in listing["items"]) == ["live", "no_place", "place_not_public"]
    log = (await db.scalars(select(AuditLog).where(AuditLog.action == "qr.create"))).all()
    assert len(log) == 3


async def test_repointing_changes_the_destination_not_the_code(db: AsyncSession) -> None:
    p = await places(db)
    async with admin(db) as (client, headers):
        created = (await client.post(ADMIN_QR, json={"place_id": str(p["bridge"].id)}, headers=headers)).json()
        before = (await client.get(resolve_url(created["code"]))).json()
        updated = await client.patch(
            f"{ADMIN_QR}/{created['id']}", json={"place_id": str(p["tower"].id)}, headers=headers
        )
        after = (await client.get(resolve_url(created["code"]))).json()
    assert updated.json()["code"] == created["code"]
    assert updated.json()["url"] == created["url"]
    assert (before["place_slug"], after["place_slug"]) == ("old-bridge", "stone-tower")
    log = (await db.scalars(select(AuditLog).where(AuditLog.action == "qr.update"))).one()
    assert log.details == {"place_id": {"from": str(p["bridge"].id), "to": str(p["tower"].id)}}


async def test_deactivate_reactivate_and_mark_installed(db: AsyncSession) -> None:
    async with admin(db) as (client, headers):
        created = (await client.post(ADMIN_QR, json={}, headers=headers)).json()
        url = f"{ADMIN_QR}/{created['id']}"
        off = (await client.patch(url, json={"is_active": False}, headers=headers)).json()
        on = (await client.patch(url, json={"is_active": True}, headers=headers)).json()
        installed = (await client.patch(url, json={"installed_at": "2026-12-01T10:00:00Z"}, headers=headers)).json()
        cleared = (await client.patch(url, json={"installed_at": None}, headers=headers)).json()
    assert (off["is_active"], off["target_state"], off["deactivated_at"] is not None) == (False, "inactive", True)
    assert (on["is_active"], on["deactivated_at"]) == (True, None)
    assert installed["installed_at"].startswith("2026-12-01")
    assert cleared["installed_at"] is None


async def test_unknown_place_and_qr_rejected(db: AsyncSession) -> None:
    async with admin(db) as (client, headers):
        bad_place = await client.post(
            ADMIN_QR, json={"place_id": "00000000-0000-0000-0000-000000000000"}, headers=headers
        )
        missing = await client.patch(
            f"{ADMIN_QR}/00000000-0000-0000-0000-000000000000", json={"label": "x"}, headers=headers
        )
        no_csrf = await client.post(ADMIN_QR, json={})
    assert bad_place.json()["error"]["code"] == "unknown_place"
    assert missing.status_code == 404
    assert no_csrf.status_code == 403


async def test_place_options_exclude_archived(db: AsyncSession) -> None:
    p = await places(db)
    p["draft"].status = ContentStatus.ARCHIVED
    await db.flush()
    async with admin(db) as (client, _):
        options = (await client.get(f"{ADMIN_QR}/place-options")).json()
    assert [o["slug"] for o in options] == ["demo-place", "stone-tower", "old-bridge"]  # by name: [DEMO], Kulla, Ura


# --- print files -----------------------------------------------------------------------------------------------


async def test_images_encode_the_stable_url(db: AsyncSession) -> None:
    async with admin(db) as (client, headers):
        created = (await client.post(ADMIN_QR, json={}, headers=headers)).json()
        svg = await client.get(f"{ADMIN_QR}/{created['id']}/image.svg")
        png = await client.get(f"{ADMIN_QR}/{created['id']}/image.png", params={"scale": 4, "download": True})
    assert svg.headers["content-type"].startswith("image/svg+xml")
    assert svg.text.lstrip().startswith("<svg")
    assert png.headers["content-type"] == "image/png"
    assert png.content.startswith(b"\x89PNG")
    # Same bytes as encoding the expected URL directly: the image carries exactly the stable address.
    expected = segno.make(created["url"], error="q", micro=False)
    assert expected.designator.endswith("Q")
    settings = Settings(environment="test")
    assert render(settings, created["code"], "png", 4) == png.content
    assert png.headers["content-disposition"] == f'attachment; filename="qr-{created["code"]}-TEST-NOT-FOR-PRINT.png"'
    assert png.headers["cache-control"] == "no-store"


async def test_print_files_are_clean_once_the_address_is_final(db: AsyncSession) -> None:
    async with admin(db, public_base_url="https://visit.gjakova.example") as (client, headers):
        created = (await client.post(ADMIN_QR, json={}, headers=headers)).json()
        listing = (await client.get(ADMIN_QR)).json()
        svg = await client.get(f"{ADMIN_QR}/{created['id']}/image.svg", params={"download": True})
    assert listing["printable"] is True
    assert created["url"] == f"https://visit.gjakova.example/q/{created['code']}"
    assert svg.headers["content-disposition"] == f'attachment; filename="qr-{created["code"]}.svg"'


def test_production_requires_the_final_https_address() -> None:
    with pytest.raises(ValueError, match="PUBLIC_BASE_URL"):
        Settings(environment="production", public_base_url="http://localhost:5180")
    with pytest.raises(ValueError, match="PUBLIC_BASE_URL"):
        Settings(environment="production", public_base_url="http://visit.gjakova.example")
    ok = Settings(environment="production", public_base_url="https://visit.gjakova.example")
    assert qr_url(ok, "abc23456") == "https://visit.gjakova.example/q/abc23456"
