"""Deterministic itinerary planning (ADR-12, ADR-39). Pure functions: no database, no clock, no randomness.

Given candidate places (each with its opening windows *on the visit date* and a visit duration), a start point,
a start time and a time budget, find the route that visits the MOST places, then finishes EARLIEST, then (to be
reproducible) has the alphabetically smallest list of slugs. Every visit:
  * starts inside an opening window and ends before that window closes (waiting for opening is allowed);
  * ends before the time budget runs out and before midnight.

The search is exact (depth-first over orderings with pruning) for up to MAX_EXACT candidates, which covers the
pilot's sites. With more candidates, the MAX_EXACT nearest to the start are searched (deterministic) and the rest
are reported as not considered.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

MAX_EXACT = 8
DAY_END = 24 * 60  # plans never cross midnight (opening hours are per calendar day)


@dataclass(frozen=True)
class Window:
    opens: int  # timeline units from the caller's anchor
    closes: int


@dataclass(frozen=True)
class Candidate:
    key: str
    latitude: float
    longitude: float
    visit_minutes: int
    windows: tuple[Window, ...]
    fixed: bool = False


@dataclass(frozen=True)
class Leg:
    minutes: int
    meters: int
    estimated: bool  # True: straight-line estimate; False: verified matrix, or routed along mapped walkable ways
    routed: bool = False  # True: measured along mapped OSM walkable ways (app.routing)


@dataclass(frozen=True)
class Stop:
    key: str
    travel: Leg
    arrive: int
    wait: int
    start: int
    depart: int


@dataclass
class Plan:
    stops: list[Stop] = field(default_factory=list)

    @property
    def finish(self) -> int | None:
        return self.stops[-1].depart if self.stops else None


# (from_key or None for the start point, to Candidate) -> Leg
LegFn = Callable[[str | None, Candidate], Leg]


@dataclass(frozen=True)
class Timeline:
    day_end: int = DAY_END
    units_per_minute: int = 1

    def limit(self, start: int, budget_minutes: int) -> int:
        return min(start + budget_minutes * self.units_per_minute, self.day_end)


def schedule_visit(arrive: int, visit_minutes: int, windows: Sequence[Window], limit: int) -> tuple[int, int] | None:
    """(start, depart) of the earliest feasible visit, or None. The whole visit must fit in one window."""
    for window in sorted(windows, key=lambda w: w.opens):
        start = max(arrive, window.opens)
        depart = start + visit_minutes
        if depart <= window.closes and depart <= limit:
            return start, depart
    return None


def schedule_candidate(arrive: int, candidate: Candidate, limit: int, timeline: Timeline) -> tuple[int, int] | None:
    if candidate.fixed:
        return next(
            ((w.opens, w.closes) for w in candidate.windows if arrive <= w.opens and w.closes <= limit),
            None,
        )
    return schedule_visit(arrive, candidate.visit_minutes * timeline.units_per_minute, candidate.windows, limit)


def plan_route(
    candidates: Sequence[Candidate],
    *,
    start_time: int,
    budget_minutes: int,
    leg: LegFn,
    timeline: Timeline = Timeline(),
    preferred: frozenset[str] = frozenset(),
    saved: frozenset[str] = frozenset(),
) -> Plan:
    """`saved`: stops the visitor added to their itinerary; the plan includes as many of them as fit first.
    Without saved stops the ranking is unchanged (the saved count is always zero)."""
    limit = timeline.limit(start_time, budget_minutes)
    pool = sorted(candidates, key=lambda c: c.key)
    best: tuple[int, bool, int, int, int, tuple[str, ...]] | None = None
    best_stops: list[Stop] = []

    def search(time: int, position: str | None, remaining: list[Candidate], route: list[Stop]) -> None:
        nonlocal best, best_stops
        keys = tuple(s.key for s in route)
        saved_count = sum(key in saved for key in keys)
        has_preferred = any(key in preferred for key in keys)
        finish = route[-1].depart if route else start_time
        travel_minutes = sum(s.travel.minutes for s in route) if preferred else 0
        score = (-saved_count, not has_preferred, -len(route), finish, travel_minutes, keys)
        if route and (best is None or score < best):
            best, best_stops = score, list(route)
        can_prefer = has_preferred or any(c.key in preferred for c in remaining)
        reachable_saved = saved_count + sum(c.key in saved for c in remaining)
        if best is not None and (-reachable_saved, not can_prefer, -len(route) - len(remaining)) > best[:3]:
            return
        for index, candidate in enumerate(remaining):
            travel = leg(position, candidate)
            arrive = time + travel.minutes * timeline.units_per_minute
            visit = schedule_candidate(arrive, candidate, limit, timeline)
            if visit is None:
                continue
            start, depart = visit
            route.append(Stop(candidate.key, travel, arrive, start - arrive, start, depart))
            search(depart, candidate.key, remaining[:index] + remaining[index + 1 :], route)
            route.pop()

    search(start_time, None, pool, [])
    return Plan(best_stops)


def fits_alone(
    candidate: Candidate, *, start_time: int, budget_minutes: int, leg: LegFn, timeline: Timeline = Timeline()
) -> bool:
    """Could this place be visited at all on this trip (ignoring every other place)?"""
    limit = timeline.limit(start_time, budget_minutes)
    arrive = start_time + leg(None, candidate).minutes * timeline.units_per_minute
    return schedule_candidate(arrive, candidate, limit, timeline) is not None
