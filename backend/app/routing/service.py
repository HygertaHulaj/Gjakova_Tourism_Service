"""Routing providers behind one interface, with caching.

* `osm-graph` (default, always available): app.routing.router over the local OSM extract.
* `valhalla` (optional): a self-hosted Valhalla server (`VALHALLA_URL`), pedestrian costing; the accessible option
  uses Valhalla's wheelchair pedestrian type. If it is not configured or does not answer, the OSM graph is used.
No provider ever returns a straight line as a walking route: outside coverage the request fails honestly.
"""

from __future__ import annotations

import logging
from collections import OrderedDict
from threading import Lock

import httpx

from app.core.config import Settings
from app.routing.router import (
    WALKING_METERS_PER_MINUTE,
    Instruction,
    Route,
    RouteUnavailable,
    Segment,
    walk_graph,
)

log = logging.getLogger("stacknova.routing")
CACHE_SIZE = 512
_cache: OrderedDict[tuple[object, ...], Route] = OrderedDict()
_lock = Lock()


def _key(start: tuple[float, float], end: tuple[float, float], accessible: bool, provider: str) -> tuple[object, ...]:
    # ~1 m precision: repeated requests for the same stops (tours, planner) hit the cache.
    return (round(start[0], 5), round(start[1], 5), round(end[0], 5), round(end[1], 5), accessible, provider)


def _cached(key: tuple[object, ...]) -> Route | None:
    with _lock:
        route = _cache.get(key)
        if route is not None:
            _cache.move_to_end(key)
        return route


def _store(key: tuple[object, ...], route: Route) -> None:
    with _lock:
        _cache[key] = route
        _cache.move_to_end(key)
        while len(_cache) > CACHE_SIZE:
            _cache.popitem(last=False)


def decode_polyline6(encoded: str) -> list[tuple[float, float]]:
    """Valhalla shapes use the Google polyline algorithm with 6 decimal places."""
    coords: list[tuple[float, float]] = []
    index = lat = lng = 0
    while index < len(encoded):
        for axis in (0, 1):
            shift = result = 0
            while True:
                byte = ord(encoded[index]) - 63
                index += 1
                result |= (byte & 0x1F) << shift
                shift += 5
                if byte < 0x20:
                    break
            delta = ~(result >> 1) if result & 1 else result >> 1
            if axis == 0:
                lat += delta
            else:
                lng += delta
        coords.append((lat / 1e6, lng / 1e6))
    return coords


_VALHALLA_MODIFIERS = {
    8: "straight", 9: "slight_right", 10: "right", 11: "sharp_right", 12: "sharp_right", 13: "sharp_left",
    14: "sharp_left", 15: "left", 16: "slight_left", 17: "straight", 18: "slight_right", 19: "slight_left",
}  # fmt: skip


def parse_valhalla(payload: dict, accessible: bool) -> Route:
    legs = payload["trip"]["legs"]
    geometry: list[tuple[float, float]] = []
    instructions: list[Instruction] = []
    segments: list[Segment] = []
    for leg in legs:
        offset = len(geometry)
        geometry.extend(decode_polyline6(leg["shape"]))
        for m in leg.get("maneuvers", []):
            kind = m.get("type", 0)
            names = m.get("street_names") or []
            distance = float(m.get("length", 0)) * 1000
            start = offset + int(m.get("begin_shape_index", 0))
            end = offset + int(m.get("end_shape_index", m.get("begin_shape_index", 0)))
            if kind in (1, 2, 3):
                instructions.append(Instruction("depart", None, names[0] if names else None, distance, start))
            elif kind in (4, 5, 6):
                instructions.append(Instruction("arrive", None, None, 0.0, start))
            else:
                modifier = _VALHALLA_MODIFIERS.get(kind, "straight")
                kind_name = "continue" if modifier == "straight" else "turn"
                instructions.append(Instruction(kind_name, modifier, names[0] if names else None, distance, start))
            if distance > 0:
                segments.append(Segment(names[0] if names else None, None, distance, False, False, start, end))
    summary = payload["trip"]["summary"]
    return Route(
        geometry=geometry,
        distance_m=round(float(summary["length"]) * 1000, 1),
        duration_min=round(float(summary["time"]) / 60, 1),
        segments=segments,
        instructions=instructions,
        steps_avoided=accessible,
        provider="valhalla",
        attribution="© OpenStreetMap contributors, ODbL 1.0 · routing: Valhalla",
    )


class RoutingService:
    def __init__(self, settings: Settings, client: httpx.AsyncClient | None = None) -> None:
        self.settings = settings
        self.client = client

    def graph_route(self, start: tuple[float, float], end: tuple[float, float], *, accessible: bool = False) -> Route:
        key = _key(start, end, accessible, "osm-graph")
        route = _cached(key)
        if route is None:
            route = walk_graph().route(start, end, accessible=accessible)
            _store(key, route)
        return route

    async def walking(self, start: tuple[float, float], end: tuple[float, float], *, accessible: bool = False) -> Route:
        if self.settings.valhalla_url:
            key = _key(start, end, accessible, "valhalla")
            cached = _cached(key)
            if cached is not None:
                return cached
            try:
                route = await self._valhalla(start, end, accessible)
                _store(key, route)
                return route
            except RouteUnavailable:
                raise
            except Exception as exc:  # unreachable or malformed: the local graph still answers honestly
                log.warning("valhalla_unavailable", extra={"error": type(exc).__name__})
        return self.graph_route(start, end, accessible=accessible)

    async def _valhalla(self, start: tuple[float, float], end: tuple[float, float], accessible: bool) -> Route:
        body = {
            "locations": [{"lat": start[0], "lon": start[1]}, {"lat": end[0], "lon": end[1]}],
            "costing": "pedestrian",
            "costing_options": {"pedestrian": {"type": "wheelchair" if accessible else "foot"}},
            "directions_options": {"units": "kilometers"},
        }
        client = self.client or httpx.AsyncClient(timeout=8)
        try:
            response = await client.post(f"{self.settings.valhalla_url.rstrip('/')}/route", json=body)  # type: ignore[union-attr]
        finally:
            if self.client is None:
                await client.aclose()
        if response.status_code == 400:
            raise RouteUnavailable("not_connected")
        response.raise_for_status()
        return parse_valhalla(response.json(), accessible)


def leg_minutes(route: Route) -> int:
    return max(1, round(route.duration_min)) if route.distance_m > 0 else 0


__all__ = ["WALKING_METERS_PER_MINUTE", "RouteUnavailable", "RoutingService", "leg_minutes"]
