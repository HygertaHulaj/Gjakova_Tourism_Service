"""Photos: validation, metadata stripping, variants, rights gating, cover photo, permissions, removal."""

from io import BytesIO
from pathlib import Path
from typing import Any

import pytest
from PIL import Image
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import BusinessRuleError
from app.services.images import process_image
from tests.test_admin_places import PLACES, published_place, ready_place, team


def jpeg_with_gps(width: int = 1200, height: int = 900) -> bytes:
    image = Image.new("RGB", (width, height), (30, 90, 102))
    exif = Image.Exif()
    exif[0x010F] = "SecretCameraMaker"  # Make
    exif[0x8825] = {1: "N", 2: (42.0, 22.0, 49.0), 3: "E", 4: (20.0, 25.0, 51.0)}  # GPS IFD
    out = BytesIO()
    image.save(out, "JPEG", exif=exif.tobytes())
    return out.getvalue()


def png(width: int, height: int) -> bytes:
    out = BytesIO()
    Image.new("RGBA", (width, height), (200, 0, 0, 128)).save(out, "PNG")
    return out.getvalue()


async def upload(staff: Any, place_id: str, data: bytes, **form: Any) -> Any:
    files = {"file": ("holiday photo.jpg", data, "image/jpeg")}
    fields = {k: str(v).lower() if isinstance(v, bool) else v for k, v in form.items()}
    return await staff.client.post(
        f"{PLACES}/{place_id}/media", files=files, data=fields, headers={"X-CSRF-Token": staff.csrf}
    )


# --- processing (unit) -----------------------------------------------------------------------------------------


def test_processing_strips_metadata_and_makes_variants() -> None:
    source = jpeg_with_gps(3000, 2000)
    assert b"SecretCameraMaker" in source
    result = process_image(source, max_bytes=20 * 1024 * 1024)
    assert set(result.variants) == {"sm", "md", "lg"}
    assert (result.width, result.height) == (1600, 1067)
    for name, data in result.variants.items():
        assert b"SecretCameraMaker" not in data, name
        with Image.open(BytesIO(data)) as image:
            assert image.format == "WEBP"
            assert not image.getexif(), name
            assert max(image.size) <= {"sm": 480, "md": 960, "lg": 1600}[name]


def test_small_images_are_not_upscaled() -> None:
    result = process_image(png(500, 400), max_bytes=10_000_000)
    assert (result.width, result.height) == (500, 400)


@pytest.mark.parametrize(
    ("data", "code"),
    [
        (b"not an image at all", "invalid_image"),
        (b"<svg xmlns='http://www.w3.org/2000/svg'/>", "invalid_image"),
        (b"GIF89a" + b"\x00" * 100, "invalid_image"),
        (png(100, 100), "image_too_small"),
    ],
    ids=["text", "svg", "broken-gif", "tiny"],
)
def test_processing_rejects(data: bytes, code: str) -> None:
    with pytest.raises(BusinessRuleError) as excinfo:
        process_image(data, max_bytes=10_000_000)
    assert excinfo.value.code == code


def test_gif_is_not_an_accepted_format() -> None:
    out = BytesIO()
    Image.new("RGB", (400, 400)).save(out, "GIF")
    with pytest.raises(BusinessRuleError) as excinfo:
        process_image(out.getvalue(), max_bytes=10_000_000)
    assert excinfo.value.code == "unsupported_image_type"


def test_size_limit() -> None:
    with pytest.raises(BusinessRuleError) as excinfo:
        process_image(b"x" * 2_000_001, max_bytes=2_000_000)
    assert excinfo.value.code == "file_too_large"


# --- API -------------------------------------------------------------------------------------------------------


async def test_upload_stores_variants_and_hides_until_rights_confirmed(db: AsyncSession, tmp_path: Path) -> None:
    async with team(db, tmp_path) as t:
        place_id = await published_place(t)
        slug = (await t["approver"].get(f"{PLACES}/{place_id}")).json()["slug"]

        response = await upload(t["approver"], place_id, jpeg_with_gps(), alt_sq="Kulla", alt_en="The tower")
        assert response.status_code == 201, response.text
        photo = response.json()["media"][0]
        assert photo["is_primary"] is True
        assert photo["rights_confirmed"] is False
        assert photo["original_filename"] == "holiday photo.jpg"
        assert "photo_rights_unconfirmed" in {i["code"] for i in response.json()["issues"]}

        # Files exist under a server-generated path, named only by size.
        stored = sorted(p.name for p in tmp_path.rglob("*.webp"))
        assert stored == ["lg.webp", "md.webp", "sm.webp"]
        assert "holiday" not in str(next(tmp_path.rglob("lg.webp")))

        hidden = (await t["public"].get(f"/api/v1/public/places/{slug}")).json()
        assert hidden["images"] == []
        assert hidden["image"] is None

        await t["approver"].client.patch(
            f"/api/v1/admin/media/{photo['id']}", json={"rights_confirmed": True, "credit": "Municipality"},
            headers={"X-CSRF-Token": t["approver"].csrf},
        )  # fmt: skip
        shown = (await t["public"].get(f"/api/v1/public/places/{slug}", params={"lang": "en"})).json()
        listing = (await t["public"].get("/api/v1/public/places", params={"lang": "en"})).json()
        served = await t["public"].get(shown["images"][0]["urls"]["md"])

    assert shown["images"][0]["alt"] == "The tower"
    assert shown["images"][0]["credit"] == "Municipality"
    assert shown["image"]["urls"]["sm"].endswith("/sm.webp")
    assert listing["items"][0]["image"]["urls"] == shown["images"][0]["urls"]
    assert served.status_code == 200
    assert served.headers["content-type"] == "image/webp"
    assert b"SecretCameraMaker" not in served.content


async def test_cover_photo_switch_and_delete_promotes_next(db: AsyncSession, tmp_path: Path) -> None:
    async with team(db, tmp_path) as t:
        place_id = await ready_place(t)
        first = (await upload(t["editor"], place_id, jpeg_with_gps())).json()["media"][0]
        media = (await upload(t["editor"], place_id, png(800, 600))).json()["media"]
        second = next(m for m in media if m["id"] != first["id"])
        assert second["is_primary"] is False

        patched = await t["editor"].client.patch(
            f"/api/v1/admin/media/{second['id']}", json={"is_primary": True}, headers={"X-CSRF-Token": t["editor"].csrf}
        )
        assert [m["is_primary"] for m in patched.json()["media"]] == [True, False]
        assert patched.json()["media"][0]["id"] == second["id"]

        deleted = await t["editor"].client.delete(
            f"/api/v1/admin/media/{second['id']}", headers={"X-CSRF-Token": t["editor"].csrf}
        )
    remaining = deleted.json()["media"]
    assert [(m["id"], m["is_primary"]) for m in remaining] == [(first["id"], True)]
    assert len(list(tmp_path.rglob("*.webp"))) == 3  # the deleted photo's files are gone


@pytest.mark.parametrize(
    ("who", "state", "expected_code"),
    [
        ("approver", "draft", "insufficient_permission"),  # approvers don't manage drafts' photos
        ("editor", "published", "published_requires_approver"),
        ("editor", "in_review", "locked_in_review"),
    ],
)
async def test_photo_permissions(db: AsyncSession, tmp_path: Path, who: str, state: str, expected_code: str) -> None:
    async with team(db, tmp_path) as t:
        place_id = await (published_place(t) if state == "published" else ready_place(t))
        if state == "in_review":
            await t["editor"].post(f"{PLACES}/{place_id}/submit")
        response = await upload(t[who], place_id, jpeg_with_gps())
    assert response.status_code == 403
    assert response.json()["error"]["code"] == expected_code
    assert not list(tmp_path.rglob("*.webp"))  # nothing written


async def test_invalid_upload_writes_nothing(db: AsyncSession, tmp_path: Path) -> None:
    async with team(db, tmp_path) as t:
        place_id = await ready_place(t)
        response = await upload(t["editor"], place_id, b"%PDF-1.7 not a photo")
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_image"
    assert not list(tmp_path.rglob("*.webp"))


async def test_upload_requires_csrf(db: AsyncSession, tmp_path: Path) -> None:
    async with team(db, tmp_path) as t:
        place_id = await ready_place(t)
        response = await t["editor"].client.post(
            f"{PLACES}/{place_id}/media", files={"file": ("a.jpg", jpeg_with_gps(), "image/jpeg")}
        )
    assert response.status_code == 403
