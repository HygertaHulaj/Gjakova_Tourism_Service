"""Walking routes for visitors (mapped pedestrian ways only; never a straight line presented as a route)."""

from typing import Literal

from pydantic import BaseModel, Field

from app.routing.router import Route


class RouteSegmentOut(BaseModel):
    name: str | None
    highway: str | None
    distance_m: float
    steps: bool
    connector: bool = Field(description="Short link between the requested point and the mapped network")
    start: int
    end: int


class RouteInstructionOut(BaseModel):
    type: Literal["depart", "turn", "continue", "arrive"]
    modifier: str | None
    street: str | None
    distance_m: float
    index: int


class RouteOut(BaseModel):
    provider: str
    attribution: str
    distance_m: float
    duration_min: float = Field(description="At 75 m/min; steps count double. An estimate, not a measured time")
    geometry: list[tuple[float, float]] = Field(description="(latitude, longitude) along mapped walkable ways")
    segments: list[RouteSegmentOut]
    instructions: list[RouteInstructionOut]
    steps_avoided: bool = Field(description="Accessible option: steps avoided; other barriers are not mapped")

    @classmethod
    def of(cls, route: Route) -> "RouteOut":
        return cls(
            provider=route.provider,
            attribution=route.attribution,
            distance_m=route.distance_m,
            duration_min=route.duration_min,
            geometry=route.geometry,
            segments=[RouteSegmentOut(**s.__dict__) for s in route.segments],
            instructions=[RouteInstructionOut(**i.__dict__) for i in route.instructions],
            steps_avoided=route.steps_avoided,
        )


class TourLegOut(BaseModel):
    from_position: int
    to_position: int
    route: RouteOut | None
    unavailable: Literal["outside_coverage", "not_connected"] | None = None


class TourRouteOut(BaseModel):
    slug: str
    legs: list[TourLegOut] = Field(description="Between consecutive stops that have a published place")
    distance_m: float
    duration_min: float
    complete: bool = Field(description="False when a leg has no mapped route or a stop has no place yet")


class NetworkWay(BaseModel):
    name: str | None
    highway: str
    steps: bool


class NetworkOut(BaseModel):
    """Mapped walkable ways (OpenStreetMap). Virtual walking moves only along these, never through buildings."""

    attribution: str
    bbox: list[float] | None = Field(description="min lon, min lat, max lon, max lat of the extract")
    nodes: list[tuple[float, float]] = Field(description="(latitude, longitude)")
    edges: list[tuple[int, int, int]] = Field(description="(node a, node b, way index)")
    ways: list[NetworkWay]
