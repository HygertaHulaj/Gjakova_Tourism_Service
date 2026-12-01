"""Validation of uploaded 3D models (binary glTF 2.0, ".glb"), ADR-38.

Checked without third-party libraries, from the file's own structure:
  * GLB header: magic "glTF", container version 2, declared length equals the real length;
  * chunk layout: first chunk JSON, optional second chunk BIN, nothing truncated;
  * JSON: valid UTF-8 JSON, `asset.version` "2.0", at least one mesh;
  * self-contained: buffers and images must not reference external files or URLs (no remote textures that
    could track visitors or break later);
  * no *required* extension that needs a decoder downloaded from a CDN (Draco, Basis/KTX2, meshopt): the CSP stays
    'self' and visitors' browsers never contact third parties. Quantized meshes and WebP textures are fine.
"""

import json
import struct
from dataclasses import dataclass
from typing import Any

from app.core.errors import BusinessRuleError

GLB_MAGIC = b"glTF"
CHUNK_JSON = 0x4E4F534A
CHUNK_BIN = 0x004E4942

# Extensions browsers/three.js handle natively, without fetching a decoder.
SUPPORTED_REQUIRED_EXTENSIONS = frozenset(
    {
        "KHR_mesh_quantization",
        "KHR_texture_transform",
        "KHR_materials_unlit",
        "KHR_materials_emissive_strength",
        "KHR_materials_ior",
        "KHR_materials_specular",
        "KHR_materials_transmission",
        "KHR_materials_clearcoat",
        "KHR_materials_sheen",
        "KHR_materials_volume",
        "EXT_texture_webp",
    }
)
# These need a decoder that model-viewer would download from a CDN: rejected (ADR-38).
DECODER_EXTENSIONS = frozenset({"KHR_draco_mesh_compression", "KHR_texture_basisu", "EXT_meshopt_compression"})


@dataclass(frozen=True)
class GlbInfo:
    size_bytes: int
    meshes: int
    triangles_estimate: int
    generator: str | None


def _fail(message: str, code: str = "invalid_model") -> BusinessRuleError:
    return BusinessRuleError(message, code=code)


def _objects(doc: dict[str, Any], field: str) -> list[dict[str, Any]]:
    items = doc.get(field, [])
    if not isinstance(items, list) or any(not isinstance(item, dict) for item in items):
        raise _fail(f"The model's {field} field must be an array of objects.")
    return items


def _triangles(doc: dict[str, Any]) -> int:
    accessors = _objects(doc, "accessors")
    total = 0
    for mesh in _objects(doc, "meshes"):
        for primitive in _objects(mesh, "primitives"):
            attributes = primitive.get("attributes")
            if not isinstance(attributes, dict):
                raise _fail("A model primitive has invalid attributes.")
            index = primitive.get("indices")
            count = None
            if isinstance(index, int) and 0 <= index < len(accessors):
                count = accessors[index].get("count")
            elif isinstance(attributes.get("POSITION"), int):
                pos = attributes["POSITION"]
                count = accessors[pos].get("count") if 0 <= pos < len(accessors) else None
            if isinstance(count, int) and primitive.get("mode", 4) == 4:
                total += count // 3
    return total


def validate_glb(data: bytes, *, max_bytes: int) -> GlbInfo:
    if len(data) > max_bytes:
        raise _fail(f"The model is larger than {max_bytes // (1024 * 1024)} MB.", "file_too_large")
    if len(data) < 20 or data[:4] != GLB_MAGIC:
        raise _fail("Upload a binary glTF file (.glb).", "unsupported_model_type")
    version, length = struct.unpack_from("<II", data, 4)
    if version != 2:
        raise _fail("Only glTF 2.0 models are supported.", "unsupported_model_type")
    if length != len(data):
        raise _fail("The model file is incomplete or damaged.")

    offset, chunks = 12, []
    while offset < length:
        if offset + 8 > length:
            raise _fail("The model file is incomplete or damaged.")
        chunk_length, chunk_type = struct.unpack_from("<II", data, offset)
        start, end = offset + 8, offset + 8 + chunk_length
        if end > length:
            raise _fail("The model file is incomplete or damaged.")
        chunks.append((chunk_type, data[start:end]))
        offset = end
    if not chunks or chunks[0][0] != CHUNK_JSON or any(c[0] not in (CHUNK_JSON, CHUNK_BIN) for c in chunks[1:]):
        raise _fail("The model file is incomplete or damaged.")

    try:
        doc = json.loads(chunks[0][1].decode("utf-8").rstrip(" \x00"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise _fail("The model description inside the file is not valid.") from None
    asset = doc.get("asset") if isinstance(doc, dict) else None
    if not isinstance(asset, dict) or asset.get("version") != "2.0":
        raise _fail("Only glTF 2.0 models are supported.", "unsupported_model_type")
    meshes = _objects(doc, "meshes")
    if not meshes:
        raise _fail("The file contains no 3D geometry.")

    for kind in ("buffers", "images"):
        for item in _objects(doc, kind):
            uri = item.get("uri")
            if uri is not None and not str(uri).startswith("data:"):
                raise _fail(
                    "The model refers to external files. Export it as a single self-contained .glb.",
                    "model_external_reference",
                )

    extensions = doc.get("extensionsRequired", [])
    if not isinstance(extensions, list) or any(not isinstance(extension, str) for extension in extensions):
        raise _fail("The model has an invalid list of required extensions.")
    required = set(extensions)
    needs_decoder = required & DECODER_EXTENSIONS
    if needs_decoder:
        raise _fail(
            "The model uses compression that would need code from another website ("
            + ", ".join(sorted(needs_decoder))
            + "). Re-export it with quantization and WebP textures instead.",
            "model_compression_unsupported",
        )
    unknown = required - SUPPORTED_REQUIRED_EXTENSIONS
    if unknown:
        raise _fail("The model requires unsupported features: " + ", ".join(sorted(unknown)) + ".", "model_unsupported")

    generator = asset.get("generator")
    return GlbInfo(
        size_bytes=len(data),
        meshes=len(meshes),
        triangles_estimate=_triangles(doc),
        generator=str(generator)[:100] if generator else None,
    )
