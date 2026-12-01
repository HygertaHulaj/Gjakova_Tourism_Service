"""A generated PLACEHOLDER 3D model: a generic stone arch bridge over water.

It is NOT a model of any real landmark. It exists so the 3D viewer can be developed and demonstrated until the
Municipality provides a model it has the rights to (brief §4). Wherever it is shown, it is labelled as a placeholder
(`is_demo` on the media row -> `is_placeholder` in the public API).

Written as binary glTF 2.0 by hand (a few dozen boxes, two materials), so no 3D tooling is needed.

    python -m app.seed.placeholder_model out.glb      # write the file, e.g. to inspect it in a glTF viewer
"""

import json
import math
import struct
import sys
from pathlib import Path

Vec3 = tuple[float, float, float]

STONE = [0.56, 0.51, 0.44, 1.0]  # weathered limestone (darker for contrast against light backgrounds)
WATER = [0.12, 0.35, 0.40, 1.0]  # Erenik teal

# The six faces of a unit box: outward normal and four corners (counter-clockwise seen from outside).
_FACES: list[tuple[Vec3, list[Vec3]]] = [
    ((1, 0, 0), [(1, -1, -1), (1, 1, -1), (1, 1, 1), (1, -1, 1)]),
    ((-1, 0, 0), [(-1, -1, 1), (-1, 1, 1), (-1, 1, -1), (-1, -1, -1)]),
    ((0, 1, 0), [(-1, 1, -1), (-1, 1, 1), (1, 1, 1), (1, 1, -1)]),
    ((0, -1, 0), [(-1, -1, 1), (-1, -1, -1), (1, -1, -1), (1, -1, 1)]),
    ((0, 0, 1), [(-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)]),
    ((0, 0, -1), [(1, -1, -1), (-1, -1, -1), (-1, 1, -1), (1, 1, -1)]),
]


class Mesh:
    def __init__(self) -> None:
        self.positions: list[Vec3] = []
        self.normals: list[Vec3] = []
        self.indices: list[int] = []

    def box(self, center: Vec3, half: Vec3, angle: float = 0.0) -> None:
        """An axis-aligned box rotated by `angle` radians around the z axis."""
        cos, sin = math.cos(angle), math.sin(angle)

        def rotate(x: float, y: float) -> tuple[float, float]:
            return x * cos - y * sin, x * sin + y * cos

        for normal, corners in _FACES:
            base = len(self.positions)
            nx, ny = rotate(normal[0], normal[1])
            for cx, cy, cz in corners:
                x, y = rotate(cx * half[0], cy * half[1])
                self.positions.append((center[0] + x, center[1] + y, center[2] + cz * half[2]))
                self.normals.append((nx, ny, float(normal[2])))
            self.indices += [base, base + 1, base + 2, base, base + 2, base + 3]


def bridge() -> tuple[Mesh, Mesh]:
    stone, water = Mesh(), Mesh()
    radius, depth = 3.0, 1.1
    # Arch voussoirs along a semicircle.
    segments = 15
    for i in range(segments):
        theta = math.pi * (i + 0.5) / segments
        x, y = radius * math.cos(theta), radius * math.sin(theta)
        length = math.pi * radius / segments * 1.04
        stone.box((x, y, 0.0), (0.35, length / 2, depth), angle=theta)
    # Hump-backed deck following a flatter arc above the voussoirs.
    deck = 18
    for i in range(deck):
        t = (i + 0.5) / deck
        x = -radius - 1.6 + t * (2 * radius + 3.2)
        y = radius + 0.55 - 0.18 * (x / (radius + 1.6)) ** 2 * (radius + 0.6)
        stone.box((x, y, 0.0), ((2 * radius + 3.2) / deck / 2 * 1.05, 0.22, depth))
        for side in (-1, 1):  # low parapets
            stone.box((x, y + 0.42, side * (depth - 0.12)), ((2 * radius + 3.2) / deck / 2 * 1.05, 0.2, 0.12))
    # Abutments and a stone bank on each side.
    for side in (-1, 1):
        stone.box((side * (radius + 1.0), radius / 2 - 0.4, 0.0), (1.0, radius / 2 + 0.6, depth))
        stone.box((side * (radius + 3.0), -0.6, 0.0), (1.4, 0.6, depth + 1.6))
    # River surface under the arch.
    water.box((0.0, -0.75, 0.0), (radius + 1.6, 0.05, depth + 1.6))
    return stone, water


def _pad(data: bytes, filler: bytes) -> bytes:
    return data + filler * ((4 - len(data) % 4) % 4)


def build_glb() -> bytes:
    meshes = bridge()
    binary = b""
    buffer_views: list[dict[str, int]] = []
    accessors: list[dict[str, object]] = []
    primitives = []

    def add_view(blob: bytes, target: int) -> int:
        nonlocal binary
        binary = _pad(binary, b"\x00")
        buffer_views.append({"buffer": 0, "byteOffset": len(binary), "byteLength": len(blob), "target": target})
        binary += blob
        return len(buffer_views) - 1

    for material, mesh in enumerate(meshes):
        pos = struct.pack(f"<{len(mesh.positions) * 3}f", *[c for p in mesh.positions for c in p])
        nor = struct.pack(f"<{len(mesh.normals) * 3}f", *[c for n in mesh.normals for c in n])
        idx = struct.pack(f"<{len(mesh.indices)}H", *mesh.indices)
        xs, ys, zs = zip(*mesh.positions, strict=True)
        bounds = {"min": [min(xs), min(ys), min(zs)], "max": [max(xs), max(ys), max(zs)]}
        pos_view, nor_view, idx_view = add_view(pos, 34962), add_view(nor, 34962), add_view(idx, 34963)
        accessors.append(
            {"bufferView": pos_view, "componentType": 5126, "count": len(mesh.positions), "type": "VEC3", **bounds}
        )
        accessors.append({"bufferView": nor_view, "componentType": 5126, "count": len(mesh.normals), "type": "VEC3"})
        accessors.append({"bufferView": idx_view, "componentType": 5123, "count": len(mesh.indices), "type": "SCALAR"})
        base = len(accessors) - 3
        primitives.append(
            {"attributes": {"POSITION": base, "NORMAL": base + 1}, "indices": base + 2, "material": material}
        )

    binary = _pad(binary, b"\x00")
    doc = {
        "asset": {"version": "2.0", "generator": "StackNova placeholder generator (not a real landmark)"},
        "scene": 0,
        "scenes": [{"name": "Placeholder", "nodes": [0]}],
        "nodes": [{"name": "Placeholder stone bridge (not a real landmark)", "mesh": 0}],
        "meshes": [{"name": "placeholder-bridge", "primitives": primitives}],
        "materials": [
            {
                "name": "stone",
                "pbrMetallicRoughness": {"baseColorFactor": STONE, "metallicFactor": 0.0, "roughnessFactor": 0.9},
            },
            {
                "name": "water",
                "pbrMetallicRoughness": {"baseColorFactor": WATER, "metallicFactor": 0.0, "roughnessFactor": 0.3},
            },
        ],
        "buffers": [{"byteLength": len(binary)}],
        "bufferViews": buffer_views,
        "accessors": accessors,
    }
    json_chunk = _pad(json.dumps(doc, separators=(",", ":")).encode("utf-8"), b" ")
    total = 12 + 8 + len(json_chunk) + 8 + len(binary)
    return (
        b"glTF"
        + struct.pack("<II", 2, total)
        + struct.pack("<II", len(json_chunk), 0x4E4F534A)
        + json_chunk
        + struct.pack("<II", len(binary), 0x004E4942)
        + binary
    )


if __name__ == "__main__":
    target = Path(sys.argv[1] if len(sys.argv) > 1 else "placeholder-bridge.glb")
    target.write_bytes(build_glb())
    print(f"Wrote {target} ({target.stat().st_size} bytes). PLACEHOLDER - not a real landmark.")
