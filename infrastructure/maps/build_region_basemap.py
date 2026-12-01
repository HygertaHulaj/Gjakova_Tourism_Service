"""Builds the regional offline basemap for the 2D map from an Overpass JSON download (OpenStreetMap, ODbL).

    python -I infrastructure/maps/build_region_basemap.py tmp/osm-region-download/region.json \
        frontend/public/maps/gjakova-region.geojson

Keeps only what the map draws: roads by class, tracks, rivers, streams, lakes and the names of towns, villages,
hamlets and suburbs. Lines are simplified to about 2 m and coordinates rounded to about 1 m. Nothing is invented: a
road without a class is not included, and names are copied as mapped. No IDs or contributor metadata are kept.
Standard library only.
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

MAJOR = {"motorway", "trunk", "primary", "secondary", "motorway_link", "trunk_link", "primary_link", "secondary_link"}
MINOR = {"tertiary", "tertiary_link", "unclassified", "residential", "living_street", "pedestrian"}
TOLERANCE_M = 2.0


def _metres(a: tuple[float, float], b: tuple[float, float]) -> tuple[float, float]:
    lat = math.radians((a[1] + b[1]) / 2)
    return (b[0] - a[0]) * 111_320 * math.cos(lat), (b[1] - a[1]) * 111_320


def _distance_to_segment(p: tuple[float, float], a: tuple[float, float], b: tuple[float, float]) -> float:
    bx, by = _metres(a, b)
    px, py = _metres(a, p)
    length2 = bx * bx + by * by
    t = 0.0 if length2 == 0 else max(0.0, min(1.0, (px * bx + py * by) / length2))
    return math.hypot(px - t * bx, py - t * by)


def simplify(points: list[tuple[float, float]], tolerance: float = TOLERANCE_M) -> list[tuple[float, float]]:
    """Douglas-Peucker on (lon, lat) points, tolerance in metres; keeps the end points."""
    if len(points) < 3:
        return points
    keep = [False] * len(points)
    keep[0] = keep[-1] = True
    stack = [(0, len(points) - 1)]
    while stack:
        first, last = stack.pop()
        best, index = 0.0, -1
        for i in range(first + 1, last):
            d = _distance_to_segment(points[i], points[first], points[last])
            if d > best:
                best, index = d, i
        if best > tolerance and index > 0:
            keep[index] = True
            stack.extend([(first, index), (index, last)])
    return [p for p, k in zip(points, keep, strict=True) if k]


def kind_of(tags: dict[str, str]) -> str | None:
    highway = tags.get("highway")
    if highway in MAJOR:
        return "road-major"
    if highway in MINOR:
        return "road-minor"
    if highway == "track":
        return "track"
    waterway = tags.get("waterway")
    if waterway in ("river", "canal"):
        return "river"
    if waterway == "stream":
        return "stream"
    if tags.get("natural") == "water":
        return "water"
    return None


def build(source: Path) -> dict[str, object]:
    data = json.loads(source.read_text(encoding="utf-8"))
    features: list[dict[str, object]] = []
    for element in data.get("elements", []):
        tags = element.get("tags", {})
        if element["type"] == "node" and tags.get("place") and tags.get("name"):
            features.append(
                {
                    "type": "Feature",
                    "properties": {"kind": "place", "place": tags["place"], "name": tags["name"]},
                    "geometry": {"type": "Point", "coordinates": [round(element["lon"], 5), round(element["lat"], 5)]},
                }
            )
            continue
        kind = kind_of(tags)
        geometry = element.get("geometry")
        if element["type"] != "way" or kind is None or not geometry:
            continue
        points = simplify([(g["lon"], g["lat"]) for g in geometry])
        coords = [[round(lon, 5), round(lat, 5)] for lon, lat in points]
        closed = len(coords) >= 4 and coords[0] == coords[-1]
        shape = (
            {"type": "Polygon", "coordinates": [coords]}
            if kind == "water" and closed
            else {"type": "LineString", "coordinates": coords}
        )
        features.append({"type": "Feature", "properties": {"kind": kind}, "geometry": shape})
    # Draw order: water and tracks under roads, major roads on top; labels last.
    order = {"water": 0, "stream": 1, "river": 2, "track": 3, "road-minor": 4, "road-major": 5, "place": 6}
    features.sort(key=lambda f: order[f["properties"]["kind"]])  # type: ignore[index]
    return {
        "type": "FeatureCollection",
        "attribution": "© OpenStreetMap contributors, ODbL 1.0",
        "source": "Overpass API, OSM base " + data.get("osm3s", {}).get("timestamp_osm_base", "unknown"),
        "features": features,
    }


def main() -> None:
    source, target = Path(sys.argv[1]), Path(sys.argv[2])
    collection = build(source)
    text = json.dumps(collection, ensure_ascii=False, separators=(",", ":"))
    target.write_text(text, encoding="utf-8")
    kinds: dict[str, int] = {}
    for feature in collection["features"]:  # type: ignore[union-attr]
        kind = feature["properties"]["kind"]  # type: ignore[index]
        kinds[kind] = kinds.get(kind, 0) + 1
    print(f"{len(text) / 1024:.0f} kB -> {target}: {kinds}")


if __name__ == "__main__":
    main()
