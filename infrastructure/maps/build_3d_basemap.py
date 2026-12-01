"""Builds the regional 3D map data (frontend/public/maps/gjakova-3d.geojson) for the city view.

    python -I infrastructure/maps/build_3d_basemap.py frontend/public/maps/central-gjakova.geojson \
        tmp/osm-region-download/region.json tmp/osm-region-download/buildings.json \
        frontend/public/maps/gjakova-3d.geojson

The detailed old-town extract is kept exactly as it is. Around it, the whole region (the rest of the city and the
areas of Shkugza, Kusar and Fshaj) is added in the same schema, from Overpass downloads of OpenStreetMap
(© OpenStreetMap contributors, ODbL 1.0):
  building   {kind, levels?, height?}   building outlines; levels/height only where mapped
  street     {kind, road}               classified roads; tracks become road='path' (drawn as paths)
  river      {kind}                     rivers and canals;  stream {kind}: streams
  water      {kind}                     lakes and ponds (closed ways)
  park       {kind}                     parks, gardens, grass, meadows, cemeteries, recreation grounds
  forest     {kind}                     forest, wood, scrub (closed outer ways)
Nothing is invented: unmapped heights stay unmapped (the map uses its documented illustrative default). IDs and
contributor metadata are not kept. Standard library only.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

CENTRAL = (20.424, 42.375, 20.437, 42.384)  # bbox of the detailed extract (min lon, min lat, max lon, max lat)
ROADS = {
    "motorway", "trunk", "primary", "secondary", "tertiary", "unclassified", "residential", "living_street",
    "pedestrian", "motorway_link", "trunk_link", "primary_link", "secondary_link", "tertiary_link",
}  # fmt: skip
PARK = {"park", "garden", "grass", "meadow", "cemetery", "recreation_ground", "grassland"}
FOREST = {"forest", "wood", "scrub"}


def inside_central(lon: float, lat: float) -> bool:
    return CENTRAL[0] <= lon <= CENTRAL[2] and CENTRAL[1] <= lat <= CENTRAL[3]


def coords(geometry: list[dict[str, float]]) -> list[list[float]]:
    return [[round(g["lon"], 6), round(g["lat"], 6)] for g in geometry]


def closed(ring: list[list[float]]) -> bool:
    return len(ring) >= 4 and ring[0] == ring[-1]


def number(value: str | None) -> float | None:
    try:
        return float(str(value).replace("m", "").strip()) if value is not None else None
    except ValueError:
        return None


def area_kind(tags: dict[str, str]) -> str | None:
    for key in ("landuse", "natural", "leisure"):
        value = tags.get(key)
        if value in FOREST:
            return "forest"
        if value in PARK:
            return "park"
    if tags.get("natural") == "water":
        return "water"
    return None


def regional(elements: list[dict[str, object]]) -> list[dict[str, object]]:
    out: list[dict[str, object]] = []
    for e in elements:
        tags: dict[str, str] = e.get("tags", {})  # type: ignore[assignment]
        if e["type"] == "relation":
            kind = area_kind(tags)
            if kind is None:
                continue
            for member in e.get("members", []):  # type: ignore[union-attr]
                ring = coords(member.get("geometry", []))
                if member.get("role") == "outer" and closed(ring):
                    out.append({"type": "Feature", "properties": {"kind": kind}, "geometry": {"type": "Polygon", "coordinates": [ring]}})
            continue
        if e["type"] != "way" or not e.get("geometry"):
            continue
        ring = coords(e["geometry"])  # type: ignore[arg-type]
        lon = sum(p[0] for p in ring) / len(ring)
        lat = sum(p[1] for p in ring) / len(ring)
        if "building" in tags:
            if inside_central(lon, lat) or not closed(ring):
                continue  # the old town keeps its curated extract
            props: dict[str, object] = {"kind": "building"}
            levels = number(tags.get("building:levels"))
            height = number(tags.get("height"))
            if levels and 0 < levels <= 40:
                props["levels"] = int(levels)
            if height and 0 < height <= 150:
                props["height"] = height
            out.append({"type": "Feature", "properties": props, "geometry": {"type": "Polygon", "coordinates": [ring]}})
            continue
        if all(inside_central(p[0], p[1]) for p in ring):
            continue
        highway = tags.get("highway")
        waterway = tags.get("waterway")
        if highway in ROADS:
            props = {"kind": "street", "road": highway}
        elif highway == "track":
            props = {"kind": "street", "road": "path"}
        elif waterway in ("river", "canal"):
            props = {"kind": "river"}
        elif waterway == "stream":
            props = {"kind": "stream"}
        else:
            kind = area_kind(tags)
            if kind is None or not closed(ring):
                continue
            out.append({"type": "Feature", "properties": {"kind": kind}, "geometry": {"type": "Polygon", "coordinates": [ring]}})
            continue
        out.append({"type": "Feature", "properties": props, "geometry": {"type": "LineString", "coordinates": ring}})
    return out


def main() -> None:
    central_path, region_path, buildings_path, target = (Path(a) for a in sys.argv[1:5])
    central = json.loads(central_path.read_text(encoding="utf-8"))
    elements: list[dict[str, object]] = []
    stamps = []
    for path in (region_path, buildings_path):
        data = json.loads(path.read_text(encoding="utf-8"))
        elements.extend(data.get("elements", []))
        stamps.append(data.get("osm3s", {}).get("timestamp_osm_base", "unknown"))
    added = regional(elements)
    order = {"forest": 0, "park": 1, "water": 2, "stream": 3, "river": 4, "street": 5, "building": 6}
    added.sort(key=lambda f: order.get(f["properties"]["kind"], 9))  # type: ignore[index]
    features = central["features"] + added
    collection = {
        "type": "FeatureCollection",
        "attribution": "© OpenStreetMap contributors, ODbL 1.0",
        "source": "central extract (see SOURCE.txt) + Overpass API, OSM base " + ", ".join(stamps),
        "features": features,
    }
    text = json.dumps(collection, ensure_ascii=False, separators=(",", ":"))
    target.write_text(text, encoding="utf-8")
    kinds: dict[str, int] = {}
    for f in added:
        k = f["properties"]["kind"]  # type: ignore[index]
        kinds[k] = kinds.get(k, 0) + 1
    print(f"{len(text) / 1024 / 1024:.1f} MB -> {target}; old town {len(central['features'])} features; added {kinds}")


if __name__ == "__main__":
    main()
