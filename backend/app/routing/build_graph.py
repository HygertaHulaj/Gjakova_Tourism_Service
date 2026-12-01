"""Builds the pedestrian graph used by the built-in router from an OpenStreetMap XML extract.

    python -m app.routing.build_graph tmp/stacknova-city-osm.xml app/routing/data/central-gjakova-walk.json

The output is derived OSM data (© OpenStreetMap contributors, ODbL 1.0) and keeps that attribution. Only ways a
pedestrian may use are kept; private ways and ways tagged foot=no are dropped. Every OSM node on a kept way becomes
a graph vertex, so routes follow the mapped geometry exactly. Steps are marked so the accessible option can avoid
them. Nothing is invented: a street without a name stays unnamed.
"""

from __future__ import annotations

import itertools
import json
import math
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

WALKABLE = {
    "footway", "pedestrian", "path", "steps", "living_street", "residential", "service", "unclassified",
    "tertiary", "tertiary_link", "secondary", "secondary_link", "primary", "primary_link", "track", "corridor",
    "cycleway",
}  # fmt: skip


def metres(a: tuple[float, float], b: tuple[float, float]) -> float:
    lat = math.radians((a[0] + b[0]) / 2)
    dy = (b[0] - a[0]) * 111_320
    dx = (b[1] - a[1]) * 111_320 * math.cos(lat)
    return math.hypot(dx, dy)


def build(source: Path) -> dict[str, object]:
    root = ET.parse(source).getroot()  # noqa: S314 - see the import note above
    coords = {n.get("id"): (float(n.get("lat", 0)), float(n.get("lon", 0))) for n in root.findall("node")}
    ways: list[dict[str, object]] = []
    edges: list[list[object]] = []
    used: dict[str, int] = {}
    nodes: list[list[float]] = []

    def vertex(ref: str) -> int:
        if ref not in used:
            used[ref] = len(nodes)
            lat, lng = coords[ref]
            nodes.append([round(lat, 7), round(lng, 7)])
        return used[ref]

    for way in root.findall("way"):
        tags = {t.get("k"): t.get("v") for t in way.findall("tag")}
        highway = tags.get("highway")
        if highway not in WALKABLE:
            continue
        if tags.get("foot") == "no" or (tags.get("access") in ("private", "no") and tags.get("foot") != "yes"):
            continue
        if highway == "cycleway" and tags.get("foot") not in ("yes", "designated"):
            continue
        refs = [ref for nd in way.findall("nd") if (ref := nd.get("ref")) is not None and ref in coords]
        if len(refs) < 2:
            continue
        index = len(ways)
        ways.append(
            {
                "osm": int(way.get("id", 0)),
                "name": tags.get("name"),
                "highway": highway,
                "steps": highway == "steps",
                "surface": tags.get("surface"),
            }
        )
        for a, b in itertools.pairwise(refs):
            if a == b:
                continue
            length = metres(coords[a], coords[b])
            edges.append([vertex(a), vertex(b), round(length, 2), index])
    bounds = root.find("bounds")
    return {
        "source": "OpenStreetMap extract (api.openstreetmap.org/api/0.6/map), see frontend/public/maps/SOURCE.txt",
        "attribution": "© OpenStreetMap contributors, ODbL 1.0",
        "bbox": [float(bounds.get(k, 0)) for k in ("minlon", "minlat", "maxlon", "maxlat")]
        if bounds is not None
        else None,
        "nodes": nodes,
        "edges": edges,
        "ways": ways,
    }


def main() -> None:
    source, target = Path(sys.argv[1]), Path(sys.argv[2])
    graph = build(source)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(graph, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{len(graph['nodes'])} vertices, {len(graph['edges'])} edges, {len(graph['ways'])} ways -> {target}")  # type: ignore[arg-type]


if __name__ == "__main__":
    main()
