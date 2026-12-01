"""3D models: GLB validation, upload, rights gating, public exposure, placeholder seed."""

import json
import struct
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import BusinessRuleError
from app.models import Place, PlaceMedia
from app.models.enums import MediaKind
from app.seed.demo import PLACEHOLDER_MODEL_PLACE, reset_demo, seed_demo
from app.seed.placeholder_model import build_glb
from app.services import place_admin_service
from app.services.glb import validate_glb
from tests.test_admin_places import PLACES, published_place, ready_place, team

PLACEHOLDER = build_glb()


def make_glb(doc: dict[str, Any], binary: bytes = b"", *, version: int = 2, magic: bytes = b"glTF") -> bytes:
    raw = json.dumps(doc).encode()
    raw += b" " * ((4 - len(raw) % 4) % 4)
    binary += b"\x00" * ((4 - len(binary) % 4) % 4)
    body = struct.pack("<II", len(raw), 0x4E4F534A) + raw
    if binary:
        body += struct.pack("<II", len(binary), 0x004E4942) + binary
    return magic + struct.pack("<II", version, 12 + len(body)) + body


MINIMAL = {"asset": {"version": "2.0"}, "meshes": [{"primitives": [{"attributes": {"POSITION": 0}}]}]}


# --- validation (unit) -----------------------------------------------------------------------------------------


def test_placeholder_is_a_valid_self_contained_model() -> None:
    info = validate_glb(PLACEHOLDER, max_bytes=10_000_000)
    assert info.size_bytes == len(PLACEHOLDER) < 200_000
    assert info.triangles_estimate > 500
    assert "not a real landmark" in (info.generator or "")


@pytest.mark.parametrize(
    ("data", "code"),
    [
        (b"not a model", "unsupported_model_type"),
        (make_glb(MINIMAL, magic=b"GLTF"), "unsupported_model_type"),
        (make_glb(MINIMAL, version=1), "unsupported_model_type"),
        (make_glb(MINIMAL)[:-4], "invalid_model"),  # truncated: declared length no longer matches
        (make_glb({**MINIMAL, "asset": {"version": "1.0"}}), "unsupported_model_type"),
        (make_glb({"asset": {"version": "2.0"}, "meshes": []}), "invalid_model"),
        (make_glb({**MINIMAL, "buffers": [{"uri": "https://tracker.example/b.bin", "byteLength": 4}]}),
         "model_external_reference"),
        (make_glb({**MINIMAL, "images": [{"uri": "texture.png"}]}), "model_external_reference"),
        (make_glb({**MINIMAL, "extensionsRequired": ["KHR_draco_mesh_compression"]}), "model_compression_unsupported"),
        (make_glb({**MINIMAL, "extensionsRequired": ["KHR_texture_basisu"]}), "model_compression_unsupported"),
        (make_glb({**MINIMAL, "extensionsRequired": ["EXT_meshopt_compression"]}), "model_compression_unsupported"),
        (make_glb({**MINIMAL, "extensionsRequired": ["VENDOR_magic"]}), "model_unsupported"),
    ],
    ids=["text", "magic", "glb-v1", "truncated", "gltf-1.0", "no-geometry", "remote-buffer", "external-texture",
         "draco", "basis", "meshopt", "unknown-extension"],
)  # fmt: skip
def test_invalid_models_rejected(data: bytes, code: str) -> None:
    with pytest.raises(BusinessRuleError) as excinfo:
        validate_glb(data, max_bytes=10_000_000)
    assert excinfo.value.code == code


def test_invalid_json_chunk() -> None:
    raw = b"{not json}  "
    data = b"glTF" + struct.pack("<II", 2, 12 + 8 + len(raw)) + struct.pack("<II", len(raw), 0x4E4F534A) + raw
    with pytest.raises(BusinessRuleError) as excinfo:
        validate_glb(data, max_bytes=10_000_000)
    assert excinfo.value.code == "invalid_model"


@pytest.mark.parametrize(
    "fields",
    [
        {"asset": None},
        {"meshes": [None]},
        {"meshes": [{"primitives": [{"attributes": None}]}]},
        {"buffers": None},
        {"images": [3]},
        {"accessors": [None]},
        {"extensionsRequired": [{}]},
    ],
)
def test_malformed_glb_fields_return_validation_errors(fields: dict[str, Any]) -> None:
    with pytest.raises(BusinessRuleError):
        validate_glb(make_glb({**MINIMAL, **fields}), max_bytes=10_000_000)


def test_native_extensions_and_embedded_data_are_fine() -> None:
    doc = {
        **MINIMAL,
        "extensionsRequired": ["KHR_mesh_quantization", "EXT_texture_webp"],
        "buffers": [{"uri": "data:application/octet-stream;base64,AAAA", "byteLength": 3}],
    }
    assert validate_glb(make_glb(doc), max_bytes=10_000_000).meshes == 1


def test_size_limit() -> None:
    with pytest.raises(BusinessRuleError) as excinfo:
        validate_glb(PLACEHOLDER, max_bytes=1000)
    assert excinfo.value.code == "file_too_large"


# --- API -------------------------------------------------------------------------------------------------------


async def upload_model(staff: Any, place_id: str, data: bytes = PLACEHOLDER, **form: Any) -> Any:
    fields = {k: str(v).lower() if isinstance(v, bool) else v for k, v in form.items()}
    return await staff.client.post(
        f"{PLACES}/{place_id}/model",
        files={"file": ("landmark.glb", data, "model/gltf-binary")},
        data=fields,
        headers={"X-CSRF-Token": staff.csrf},
    )


async def test_model_upload_hidden_until_rights_confirmed(db: AsyncSession, tmp_path: Path) -> None:
    async with team(db, tmp_path) as t:
        place_id = await ready_place(t)
        uploaded = await upload_model(
            t["editor"], place_id, alt_sq="Ura", alt_en="The bridge", caption_en="Built 1700s?"
        )
        assert uploaded.status_code == 201, uploaded.text
        body = uploaded.json()
        model = next(m for m in body["media"] if m["kind"] == "model_3d")
        assert model["urls"] == {"model": f"/media/places/{place_id}/{model['id']}/model.glb"}
        assert model["is_primary"] is False
        assert "model_rights_unconfirmed" in {i["code"] for i in body["issues"]}
        assert sorted(p.name for p in tmp_path.rglob("*.glb")) == ["model.glb"]

        await t["editor"].post(f"{PLACES}/{place_id}/submit")
        await t["approver"].post(f"{PLACES}/{place_id}/approve")
        slug = body["slug"]
        hidden = (await t["public"].get(f"/api/v1/public/places/{slug}")).json()
        assert hidden["model_3d"] is None
        assert hidden["has_model_3d"] is False

        await t["approver"].client.patch(
            f"/api/v1/admin/media/{model['id']}",
            json={"rights_confirmed": True},
            headers={"X-CSRF-Token": t["approver"].csrf},
        )
        shown = (await t["public"].get(f"/api/v1/public/places/{slug}", params={"lang": "en"})).json()
        listing = (await t["public"].get("/api/v1/public/places", params={"lang": "en"})).json()
        served = await t["public"].get(shown["model_3d"]["url"])

    assert shown["model_3d"] == {
        "url": model["urls"]["model"],
        "size_bytes": len(PLACEHOLDER),
        "alt": "The bridge",
        "caption": "Built 1700s?",
        "credit": None,
        "is_placeholder": False,
    }
    assert shown["has_model_3d"] is True
    assert listing["items"][0]["has_model_3d"] is True
    assert served.status_code == 200
    assert served.headers["content-type"] == "model/gltf-binary"
    assert served.content == PLACEHOLDER  # stored unchanged


async def test_one_model_per_place(db: AsyncSession, tmp_path: Path) -> None:
    async with team(db, tmp_path) as t:
        place_id = await ready_place(t)
        assert (await upload_model(t["editor"], place_id)).status_code == 201
        second = await upload_model(t["editor"], place_id)
        detail = (await t["editor"].get(f"{PLACES}/{place_id}")).json()
        model_id = next(m["id"] for m in detail["media"] if m["kind"] == "model_3d")
        removed = await t["editor"].client.delete(
            f"/api/v1/admin/media/{model_id}", headers={"X-CSRF-Token": t["editor"].csrf}
        )
        again = await upload_model(t["editor"], place_id)
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "model_exists"
    assert removed.status_code == 200
    assert again.status_code == 201
    assert len(list(tmp_path.rglob("*.glb"))) == 1  # the removed model's file is gone


async def test_invalid_model_writes_nothing(db: AsyncSession, tmp_path: Path) -> None:
    async with team(db, tmp_path) as t:
        place_id = await ready_place(t)
        response = await upload_model(t["editor"], place_id, make_glb({**MINIMAL, "images": [{"uri": "x.png"}]}))
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "model_external_reference"
    assert not list(tmp_path.rglob("*.glb"))


@pytest.mark.parametrize(("who", "state"), [("approver", "draft"), ("editor", "published")])
async def test_model_permissions_follow_the_editing_rules(
    db: AsyncSession, tmp_path: Path, who: str, state: str
) -> None:
    async with team(db, tmp_path) as t:
        place_id = await (published_place(t) if state == "published" else ready_place(t))
        assert (await upload_model(t[who], place_id)).status_code == 403


async def test_checklist_warns_about_heavy_models_and_missing_descriptions(
    db: AsyncSession, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(place_admin_service, "MODEL_SIZE_WARNING_BYTES", 1000)
    async with team(db, tmp_path) as t:
        place_id = await ready_place(t)
        body = (await upload_model(t["editor"], place_id, alt_sq="Ura", rights_confirmed=True)).json()
    warnings = {(i["code"], i["locale"]) for i in body["issues"] if i["severity"] == "warning"}
    assert ("model_large", None) in warnings
    assert ("model_missing_alt_text", "en") in warnings
    assert ("model_missing_alt_text", "sq") not in warnings


# --- placeholder in the demo seed --------------------------------------------------------------------------------


async def test_seed_attaches_a_labelled_placeholder_model(db: AsyncSession) -> None:
    await seed_demo(db)
    await seed_demo(db)  # idempotent: still one model
    place = await db.scalar(select(Place).where(Place.slug == PLACEHOLDER_MODEL_PLACE))
    models = (
        await db.scalars(
            select(PlaceMedia).where(PlaceMedia.place_id == place.id, PlaceMedia.kind == MediaKind.MODEL_3D)
        )  # type: ignore[union-attr]
    ).all()
    assert len(models) == 1
    model = models[0]
    assert model.is_demo is True
    assert "Not a model of a real landmark" in model.alt_text["en"]
    stored = Path(get_settings().media_dir) / model.storage_key / "model.glb"
    assert stored.read_bytes() == PLACEHOLDER

    await reset_demo(db)
    assert not stored.exists()  # demo media files are removed with the demo places
