"""Pedestrian routing: mapped ways only, honest "no route" outside coverage, tour legs, planner integration."""

from decimal import Decimal
from pathlib import Path
from typing import Any

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.models import Place, Tour
from app.models.enums import OpeningHoursMode
from app.routing.router import SNAP_LIMIT_M, RouteUnavailable, metres, walk_graph
from app.routing.service import RoutingService, decode_polyline6, parse_valhalla
from app.services.planner.service import routed_leg
from tests.api_helpers import api_client, category, login, place
from tests.test_planner_api import PLAN, at, located, next_monday
from tests.test_tours import CITY, run_import, setup

CLOCK = (42.380511, 20.428147)
HADUM = (42.379204, 20.427291)
MUSEUM = (42.379464, 20.430605)
KUSAR = (42.3505, 20.4605)  # Shpellat e Kusarit: outside the central extract
WALK = "/api/v1/public/routes/walking"


def pt(point: tuple[float, float]) -> str:
    return f"{point[0]},{point[1]}"


def test_route_follows_mapped_ways_not_a_straight_line() -> None:
    route = walk_graph().route(CLOCK, HADUM)
    straight = metres(CLOCK, HADUM)
    assert route.distance_m > straight  # streets, not a beeline
    assert len(route.geometry) > 3
    assert route.geometry[0] == CLOCK and route.geometry[-1] == HADUM
    inner = route.geometry[1:-1]
    assert all(point in set(walk_graph().nodes) for point in inner)  # every inner point is a mapped OSM node
    assert route.duration_min == pytest.approx(route.distance_m / 75, rel=0.5)
    assert route.instructions[0].type == "depart" and route.instructions[-1].type == "arrive"
    assert sum(s.distance_m for s in route.segments) == pytest.approx(route.distance_m, abs=1)
    assert all(s.connector is (s.highway is None) for s in route.segments)
    assert "OpenStreetMap" in route.attribution


def test_outside_coverage_is_refused_never_drawn() -> None:
    with pytest.raises(RouteUnavailable) as raised:
        walk_graph().route(CLOCK, KUSAR)
    assert raised.value.reason == "outside_coverage"
    assert walk_graph().snap(KUSAR)[1] > SNAP_LIMIT_M


def test_accessible_route_never_uses_steps() -> None:
    graph = walk_graph()
    has_steps = any(way.steps for way in graph.ways)
    route = graph.route(CLOCK, MUSEUM, accessible=True)
    assert route.steps_avoided and not any(s.steps for s in route.segments)
    assert has_steps or route.distance_m > 0


def test_polyline6_and_valhalla_maneuvers() -> None:
    assert decode_polyline6("_izlhA~rlgdF_{geC~ywl@_kwzCn`{nI") == [(38.5, -120.2), (40.7, -120.95), (43.252, -126.453)]
    payload = {
        "trip": {
            "summary": {"length": 0.3, "time": 240},
            "legs": [
                {
                    "shape": "_izlhA~rlgdF_{geC~ywl@",
                    "maneuvers": [
                        {"type": 2, "street_names": ["Rruga A"], "length": 0.2, "begin_shape_index": 0},
                        {"type": 10, "street_names": ["Rruga B"], "length": 0.1, "begin_shape_index": 1},
                        {"type": 4, "length": 0, "begin_shape_index": 1},
                    ],
                }
            ],
        }
    }
    route = parse_valhalla(payload, accessible=True)
    assert route.provider == "valhalla" and route.distance_m == 300 and route.duration_min == 4
    assert [(i.type, i.modifier) for i in route.instructions] == [("depart", None), ("turn", "right"), ("arrive", None)]


async def test_valhalla_falls_back_to_the_local_graph_when_unreachable() -> None:
    def refuse(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down", request=request)

    settings = Settings(environment="test", log_format="text", valhalla_url="http://valhalla.invalid:8002")
    async with httpx.AsyncClient(transport=httpx.MockTransport(refuse)) as client:
        route = await RoutingService(settings, client).walking(CLOCK, MUSEUM)
    assert route.provider == "osm-graph"


async def test_walking_route_api(db: AsyncSession) -> None:
    async with api_client(db, walking_routes_enabled=True) as client:
        ok = await client.get(WALK, params={"from": pt(CLOCK), "to": pt(HADUM)})
        assert ok.status_code == 200, ok.text
        body = ok.json()
        assert body["provider"] == "osm-graph" and body["distance_m"] > 150
        assert body["geometry"][0] == list(CLOCK) and body["instructions"][-1]["type"] == "arrive"
        assert "max-age" in ok.headers["cache-control"]

        far = await client.get(WALK, params={"from": pt(CLOCK), "to": pt(KUSAR)})
        assert far.status_code == 422
        assert far.json()["error"]["code"] == "route_unavailable"
        assert far.json()["error"]["details"]["reason"] == "outside_coverage"

        bad = await client.get(WALK, params={"from": "abc", "to": pt(HADUM)})
        assert bad.status_code == 422

    async with api_client(db, walking_routes_enabled=False) as client:
        off = await client.get(WALK, params={"from": pt(CLOCK), "to": pt(HADUM)})
        assert off.status_code == 422 and off.json()["error"]["code"] == "route_unavailable"


async def test_walking_route_rate_limit(db: AsyncSession) -> None:
    async with api_client(db, walking_routes_enabled=True) as client:
        statuses = [
            (await client.get(WALK, params={"from": pt(CLOCK), "to": pt(MUSEUM)})).status_code for _ in range(121)
        ]
    assert statuses[:120] == [200] * 120 and statuses[120] == 429


async def test_tour_route_legs_between_published_stops(db: AsyncSession, tmp_path: Path) -> None:
    editor, _ = await setup(db)
    for slug, (lat, lng) in (("kulla-e-sahatit", CLOCK), ("xhamia-e-hadumit", HADUM)):
        item = await db.scalar(select(Place).where(Place.slug == slug))
        assert item is not None
        item.latitude, item.longitude = Decimal(str(lat)), Decimal(str(lng))
    await db.commit()
    await run_import(db, tmp_path, editor)
    tour_id = str(await db.scalar(select(Tour.id).where(Tour.slug == CITY)))
    async with api_client(db, walking_routes_enabled=True) as client:
        assert (await client.get(f"/api/v1/public/routes/tours/{CITY}")).status_code == 404  # not published
        for email, action in (("tour-editor@example.org", "submit"), ("tour-approver@example.org", "approve")):
            csrf = await login(client, email)
            revision = (await client.get(f"/api/v1/admin/tours/{tour_id}")).json()["revision"]
            done = await client.post(
                f"/api/v1/admin/tours/{tour_id}/{action}", json={"revision": revision}, headers={"X-CSRF-Token": csrf}
            )
            assert done.status_code == 200, done.text
        result = (await client.get(f"/api/v1/public/routes/tours/{CITY}")).json()
    # Only two stops have published places (Clock Tower 1, Hadum Mosque 3): one routed leg, tour marked incomplete.
    assert [(leg["from_position"], leg["to_position"]) for leg in result["legs"]] == [(1, 3)]
    assert result["legs"][0]["route"]["distance_m"] > 150 and result["complete"] is False


def test_planner_uses_routed_legs_in_the_centre_and_estimates_outside() -> None:
    settings = Settings(environment="test", log_format="text", walking_routes_enabled=True)
    leg = routed_leg(settings, *CLOCK, *HADUM)
    assert leg is not None and leg.routed and not leg.estimated and leg.meters > 150
    assert routed_leg(settings, *CLOCK, *KUSAR) is None  # the planner then falls back to its labelled estimate


async def test_planner_api_marks_routed_legs(db: AsyncSession) -> None:
    heritage = await category(db, "heritage", "Trashëgimi", "Heritage")
    for slug, (lat, lng) in (("clock", CLOCK), ("hadum", HADUM)):
        always = {"opening_hours_mode": OpeningHoursMode.ALWAYS_OPEN}
        await place(db, heritage, slug, sq=slug, en=slug, configure=located(str(lat), str(lng), **always))
    await db.commit()
    body: dict[str, Any] = {"minutes": 120, "start_at": at(next_monday(), 10)}
    async with api_client(db, walking_routes_enabled=True) as client:
        result = (await client.post(PLAN, json=body, params={"lang": "en"})).json()
    assert len(result["stops"]) == 2, result
    assert all(s["travel"]["routed"] and not s["travel"]["estimated"] for s in result["stops"])
    assert "estimated_travel" not in result["warnings"]


async def test_network_api_serves_only_mapped_walkable_ways(db: AsyncSession) -> None:
    async with api_client(db) as client:
        response = await client.get("/api/v1/public/routes/network")
    assert response.status_code == 200 and "max-age" in response.headers["cache-control"]
    body = response.json()
    graph = walk_graph()
    assert len(body["nodes"]) == len(graph.nodes) and len(body["ways"]) == len(graph.ways)
    assert all(a < b for a, b, _ in body["edges"])
    assert {w["highway"] for w in body["ways"]} <= {
        "footway", "pedestrian", "path", "steps", "living_street", "residential", "service", "unclassified",
        "tertiary", "tertiary_link", "secondary", "secondary_link", "primary", "primary_link", "track", "corridor",
        "cycleway",
    }  # fmt: skip
    assert "OpenStreetMap" in body["attribution"]
