"""Walking routes for visitors: along mapped pedestrian ways, or an honest "no route" (never a straight line)."""

import itertools
from typing import Annotated

from fastapi import APIRouter, Path, Query, Request, Response

from app.core.client_ip import client_ip
from app.core.dependencies import AppSettings, DbSession, RequestLocale
from app.core.errors import AppError, RateLimitedError
from app.core.rate_limit import SlidingWindowLimiter
from app.routing.router import RouteUnavailable, walk_graph
from app.routing.service import RoutingService
from app.schemas.common import ERROR_RESPONSES
from app.schemas.routes import NetworkOut, NetworkWay, RouteOut, TourLegOut, TourRouteOut
from app.services.tours import TourService

public_router = APIRouter(prefix="/public/routes", tags=["public"], responses=ERROR_RESPONSES)
Slug = Annotated[str, Path(pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$", max_length=120)]
Point = Annotated[str, Query(pattern=r"^-?\d{1,2}(\.\d{1,8})?,-?\d{1,3}(\.\d{1,8})?$", description="lat,lng")]


class RouteUnavailableError(AppError):
    status_code = 422
    code = "route_unavailable"


def _point(value: str) -> tuple[float, float]:
    lat, lng = (float(part) for part in value.split(","))
    if not (-90 <= lat <= 90 and -180 <= lng <= 180):
        raise RouteUnavailableError("Coordinates out of range.", details={"reason": "outside_coverage"})
    return lat, lng


def _limit(request: Request, settings: AppSettings) -> None:
    limiter: SlidingWindowLimiter = request.app.state.route_limiter
    ip = client_ip(request, settings.trusted_proxy_ips)
    wait = limiter.retry_after(ip)
    if wait is not None:
        raise RateLimitedError(
            "Too many requests. Please wait a moment.", code="rate_limited", headers={"Retry-After": str(wait)}
        )
    limiter.hit(ip)


def _unavailable(reason: str) -> RouteUnavailableError:
    message = {
        "outside_coverage": (
            "Walking routes are available in central Gjakova only; this point is outside the mapped area."
        ),
        "not_connected": "No mapped walking connection between these points.",
    }.get(reason, "No mapped walking route.")
    return RouteUnavailableError(message, details={"reason": reason})


@public_router.get(
    "/network", response_model=NetworkOut, summary="The mapped pedestrian network (virtual walking stays on it)"
)
async def walking_network(response: Response) -> NetworkOut:
    graph = walk_graph()
    response.headers["Cache-Control"] = "public, max-age=86400"
    edges: list[tuple[int, int, int]] = []
    for a, neighbours in enumerate(graph.adjacency):
        edges.extend((a, b, way) for b, _length, way in neighbours if a < b)
    return NetworkOut(
        attribution=graph.attribution,
        bbox=graph.bbox,
        nodes=graph.nodes,
        edges=edges,
        ways=[NetworkWay(name=w.name, highway=w.highway, steps=w.steps) for w in graph.ways],
    )


@public_router.get("/walking", response_model=RouteOut, summary="Walking route between two points")
async def walking_route(
    request: Request,
    response: Response,
    settings: AppSettings,
    start: Annotated[Point, Query(alias="from")],
    end: Annotated[Point, Query(alias="to")],
    accessible: bool = False,
) -> RouteOut:
    _limit(request, settings)
    if not settings.walking_routes_enabled:
        raise _unavailable("disabled")
    try:
        route = await RoutingService(settings).walking(_point(start), _point(end), accessible=accessible)
    except RouteUnavailable as exc:
        raise _unavailable(exc.reason) from exc
    response.headers["Cache-Control"] = "public, max-age=3600"
    return RouteOut.of(route)


@public_router.get("/tours/{slug}", response_model=TourRouteOut, summary="Walking legs between a tour's stops")
async def tour_route(
    slug: Slug,
    request: Request,
    response: Response,
    db: DbSession,
    settings: AppSettings,
    locale: RequestLocale,
    accessible: bool = False,
) -> TourRouteOut:
    _limit(request, settings)
    tour = await TourService(db, settings).public_detail(slug, locale)
    service = RoutingService(settings)
    legs: list[TourLegOut] = []
    located = [s for s in tour.stop_list if s.place is not None]
    complete = len(located) == len(tour.stop_list) and settings.walking_routes_enabled
    for here, there in itertools.pairwise(located):
        if here.place is None or there.place is None or not settings.walking_routes_enabled:
            legs.append(TourLegOut(from_position=here.position, to_position=there.position, route=None))
            continue
        try:
            route = await service.walking(
                (here.place.latitude, here.place.longitude),
                (there.place.latitude, there.place.longitude),
                accessible=accessible,
            )
            legs.append(TourLegOut(from_position=here.position, to_position=there.position, route=RouteOut.of(route)))
        except RouteUnavailable as exc:
            complete = False
            legs.append(
                TourLegOut(
                    from_position=here.position,
                    to_position=there.position,
                    route=None,
                    unavailable=exc.reason,
                )
            )
    routed = [leg.route for leg in legs if leg.route is not None]
    response.headers["Cache-Control"] = "no-store"  # follows the published tour, which can change
    return TourRouteOut(
        slug=slug,
        legs=legs,
        distance_m=round(sum(r.distance_m for r in routed), 1),
        duration_min=round(sum(r.duration_min for r in routed), 1),
        complete=complete,
    )
