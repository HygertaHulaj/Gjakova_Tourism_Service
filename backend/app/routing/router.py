"""Pedestrian routing over mapped OpenStreetMap ways (built-in, no external service).

* Routes follow the mapped footways, pedestrian lanes and streets of the local OSM extract exactly (A* over the graph
  built by app.routing.build_graph). Outside the extract, or farther than SNAP_LIMIT_M from any mapped way, there is
  no route: the API says so instead of drawing a straight line.
* The short connectors between the requested points and the network are marked as such in the segments.
* Accessible routing avoids steps. Other accessibility facts (kerbs, slopes, surfaces) are not mapped reliably here,
  so the result says only that steps were avoided.
* Walking time uses the planner's pace (75 m/min); steps count double.
"""

from __future__ import annotations

import heapq
import itertools
import json
import math
import unicodedata
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

GRAPH_FILE = Path(__file__).parent / "data" / "central-gjakova-walk.json"
WALKING_METERS_PER_MINUTE = 75
STEPS_FACTOR = 2.0
SNAP_LIMIT_M = 80.0


def metres(a: tuple[float, float], b: tuple[float, float]) -> float:
    lat = math.radians((a[0] + b[0]) / 2)
    dy = (b[0] - a[0]) * 111_320
    dx = (b[1] - a[1]) * 111_320 * math.cos(lat)
    return math.hypot(dx, dy)


def same_street(a: str | None, b: str | None) -> bool:
    """OSM spells some names with and without diacritics (Vëllezërit / Vellezerit): compare them folded."""

    def fold(name: str | None) -> str | None:
        if name is None:
            return None
        return "".join(c for c in unicodedata.normalize("NFKD", name) if not unicodedata.combining(c)).casefold()

    return fold(a) == fold(b)


def bearing(a: tuple[float, float], b: tuple[float, float]) -> float:
    lat1, lat2 = math.radians(a[0]), math.radians(b[0])
    dlng = math.radians(b[1] - a[1])
    x = math.sin(dlng) * math.cos(lat2)
    y = math.cos(lat1) * math.sin(lat2) - math.sin(lat1) * math.cos(lat2) * math.cos(dlng)
    return (math.degrees(math.atan2(x, y)) + 360) % 360


@dataclass(frozen=True)
class Way:
    name: str | None
    highway: str
    steps: bool


@dataclass
class Segment:
    name: str | None
    highway: str | None  # None for a connector to/from the network
    distance_m: float
    steps: bool
    connector: bool
    start: int  # index into the route geometry
    end: int


@dataclass
class Instruction:
    type: str  # depart | turn | continue | arrive
    modifier: str | None  # left, right, slight_left, slight_right, sharp_left, sharp_right, straight
    street: str | None
    distance_m: float  # distance from this instruction to the next one
    index: int  # geometry index where it applies


@dataclass
class Route:
    geometry: list[tuple[float, float]]  # (lat, lng)
    distance_m: float
    duration_min: float
    segments: list[Segment] = field(default_factory=list)
    instructions: list[Instruction] = field(default_factory=list)
    steps_avoided: bool = False
    provider: str = "osm-graph"
    attribution: str = "© OpenStreetMap contributors, ODbL 1.0"


class RouteUnavailable(Exception):
    """No mapped walking route between these points (outside coverage, or not connected)."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


class WalkGraph:
    def __init__(self, data: dict) -> None:
        self.nodes: list[tuple[float, float]] = [(lat, lng) for lat, lng in data["nodes"]]
        self.ways = [Way(w.get("name"), w["highway"], bool(w.get("steps"))) for w in data["ways"]]
        self.attribution: str = data.get("attribution", "© OpenStreetMap contributors")
        self.bbox: list[float] | None = data.get("bbox")
        self.adjacency: list[list[tuple[int, float, int]]] = [[] for _ in self.nodes]
        self._snapped: dict[tuple[float, float], tuple[int, float]] = {}
        for a, b, length, way in data["edges"]:
            self.adjacency[a].append((b, float(length), int(way)))
            self.adjacency[b].append((a, float(length), int(way)))

    def snap(self, point: tuple[float, float]) -> tuple[int, float]:
        key = (round(point[0], 6), round(point[1], 6))
        hit = self._snapped.get(key)
        if hit is not None:
            return hit
        best, best_d = -1, math.inf
        for i, node in enumerate(self.nodes):
            d = metres(point, node)
            if d < best_d:
                best, best_d = i, d
        if len(self._snapped) < 4096:
            self._snapped[key] = (best, best_d)
        return best, best_d

    def covers(self, point: tuple[float, float]) -> bool:
        return self.snap(point)[1] <= SNAP_LIMIT_M

    def route(self, start: tuple[float, float], end: tuple[float, float], *, accessible: bool = False) -> Route:
        a, da = self.snap(start)
        b, db = self.snap(end)
        if da > SNAP_LIMIT_M or db > SNAP_LIMIT_M:
            raise RouteUnavailable("outside_coverage")
        path = self._astar(a, b, accessible)
        if path is None:
            raise RouteUnavailable("not_connected")
        return self._describe(start, end, a, b, path, accessible)

    def _astar(self, a: int, b: int, accessible: bool) -> list[tuple[int, int]] | None:
        """Shortest walking path as (vertex, way-index-used-to-reach-it) pairs; the first way index is -1."""
        goal = self.nodes[b]
        best = {a: 0.0}
        came: dict[int, tuple[int, int]] = {}
        queue: list[tuple[float, float, int]] = [(metres(self.nodes[a], goal), 0.0, a)]
        while queue:
            _, cost, v = heapq.heappop(queue)
            if v == b:
                path = [(b, came[b][1] if b in came else -1)]
                while path[-1][0] != a:
                    previous, _way = came[path[-1][0]]
                    path.append((previous, came[previous][1] if previous in came else -1))
                path.reverse()
                return path
            if cost > best.get(v, math.inf):
                continue
            for w, length, way in self.adjacency[v]:
                steps = self.ways[way].steps
                if steps and accessible:
                    continue
                step_cost = cost + length * (STEPS_FACTOR if steps else 1.0)
                if step_cost < best.get(w, math.inf):
                    best[w] = step_cost
                    came[w] = (v, way)
                    heapq.heappush(queue, (step_cost + metres(self.nodes[w], goal), step_cost, w))
        return None

    def _describe(
        self,
        start: tuple[float, float],
        end: tuple[float, float],
        a: int,
        b: int,
        path: list[tuple[int, int]],
        accessible: bool,
    ) -> Route:
        geometry: list[tuple[float, float]] = [start]
        segments: list[Segment] = []
        connector_in = metres(start, self.nodes[a])
        if connector_in > 1:
            segments.append(Segment(None, None, connector_in, False, True, 0, 1))
        geometry.append(self.nodes[a])
        walk_minutes = connector_in / WALKING_METERS_PER_MINUTE
        for vertex, way_index in path[1:]:
            previous = geometry[-1]
            here = self.nodes[vertex]
            length = metres(previous, here)
            way = self.ways[way_index]
            geometry.append(here)
            walk_minutes += length * (STEPS_FACTOR if way.steps else 1.0) / WALKING_METERS_PER_MINUTE
            last = segments[-1] if segments else None
            if last and not last.connector and same_street(last.name, way.name) and last.highway == way.highway:
                last.distance_m += length
                last.end = len(geometry) - 1
            else:
                segments.append(
                    Segment(way.name, way.highway, length, way.steps, False, len(geometry) - 2, len(geometry) - 1)
                )
        connector_out = metres(self.nodes[b], end)
        if connector_out > 1:
            geometry.append(end)
            segments.append(Segment(None, None, connector_out, False, True, len(geometry) - 2, len(geometry) - 1))
            walk_minutes += connector_out / WALKING_METERS_PER_MINUTE
        distance = sum(s.distance_m for s in segments)
        route = Route(
            geometry=geometry,
            distance_m=round(distance, 1),
            duration_min=round(walk_minutes, 1),
            segments=[
                Segment(s.name, s.highway, round(s.distance_m, 1), s.steps, s.connector, s.start, s.end)
                for s in segments
            ],
            steps_avoided=accessible,
            attribution=self.attribution,
        )
        route.instructions = instructions(route)
        return route


def _turn(change: float) -> str:
    """Signed bearing change (-180..180, positive = right) to a manoeuvre modifier."""
    size = abs(change)
    if size < 25:
        return "straight"
    side = "right" if change > 0 else "left"
    if size < 60:
        return f"slight_{side}"
    if size < 140:
        return side
    return f"sharp_{side}"


def instructions(route: Route) -> list[Instruction]:
    """Depart, a manoeuvre at every change of street (or a clear turn), arrive. Text is localised by the client."""
    steps: list[Instruction] = []
    segments = [s for s in route.segments if s.distance_m > 0]
    if not segments:
        return [Instruction("arrive", None, None, 0.0, len(route.geometry) - 1)]
    first = segments[0]
    steps.append(Instruction("depart", None, first.name, first.distance_m, first.start))
    for previous, segment in itertools.pairwise(segments):
        g = route.geometry
        before = bearing(g[max(previous.end - 1, previous.start)], g[previous.end])
        after = bearing(g[segment.start], g[min(segment.start + 1, segment.end)])
        change = (after - before + 540) % 360 - 180
        modifier = _turn(change)
        kind = "continue" if modifier == "straight" else "turn"
        if kind == "continue" and same_street(steps[-1].street, segment.name):
            steps[-1].distance_m += segment.distance_m  # same street, no manoeuvre worth announcing
            continue
        steps.append(Instruction(kind, modifier, segment.name, segment.distance_m, segment.start))
    steps.append(Instruction("arrive", None, None, 0.0, len(route.geometry) - 1))
    for step in steps:
        step.distance_m = round(step.distance_m, 1)
    return steps


@lru_cache(maxsize=1)
def walk_graph() -> WalkGraph:
    return WalkGraph(json.loads(GRAPH_FILE.read_text(encoding="utf-8")))
