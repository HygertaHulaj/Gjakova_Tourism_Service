"""The pure planning engine: feasibility, optimality (against brute force), determinism."""

import itertools
import random

import pytest

from app.services.planner.engine import (
    DAY_END,
    Candidate,
    Leg,
    Window,
    fits_alone,
    plan_route,
    schedule_visit,
)

OPEN_ALL_DAY = (Window(0, DAY_END),)


def grid_leg(minutes_per_unit: int = 5):
    """Places on a line: travel time = distance in "units" (longitude) x minutes_per_unit. Start is at 0."""

    positions: dict[str | None, float] = {None: 0.0}

    def leg(from_key: str | None, to: Candidate) -> Leg:
        positions[to.key] = to.longitude
        minutes = round(abs(positions.get(from_key, 0.0) - to.longitude) * minutes_per_unit)
        return Leg(minutes=minutes, meters=minutes * 75, estimated=True)

    return leg


def place(key: str, x: float, visit: int = 30, windows: tuple[Window, ...] = OPEN_ALL_DAY) -> Candidate:
    return Candidate(key=key, latitude=0.0, longitude=x, visit_minutes=visit, windows=windows)


# --- scheduling one visit --------------------------------------------------------------------------------------


def test_waits_for_opening() -> None:
    assert schedule_visit(8 * 60, 30, (Window(9 * 60, 17 * 60),), DAY_END) == (9 * 60, 9 * 60 + 30)


def test_visit_must_end_before_closing() -> None:
    assert schedule_visit(16 * 60 + 45, 30, (Window(9 * 60, 17 * 60),), DAY_END) is None


def test_split_hours_use_the_later_window() -> None:
    windows = (Window(9 * 60, 12 * 60), Window(14 * 60, 18 * 60))
    assert schedule_visit(11 * 60 + 45, 30, windows, DAY_END) == (14 * 60, 14 * 60 + 30)


def test_budget_limit() -> None:
    assert schedule_visit(10 * 60, 30, OPEN_ALL_DAY, limit=10 * 60 + 29) is None


# --- routes ----------------------------------------------------------------------------------------------------


def test_visits_everything_in_order_of_distance_when_time_allows() -> None:
    plan = plan_route([place("c", 3), place("a", 1), place("b", 2)], start_time=600, budget_minutes=240, leg=grid_leg())
    assert [s.key for s in plan.stops] == ["a", "b", "c"]
    first = plan.stops[0]
    assert (first.arrive, first.start, first.depart) == (605, 605, 635)


def test_short_budget_maximises_the_number_of_stops() -> None:
    # 70 minutes: two near places (5+30+5+30 = 70) beat one far, long visit.
    candidates = [place("far", 6, visit=20), place("near1", 1), place("near2", 2)]
    plan = plan_route(candidates, start_time=600, budget_minutes=70, leg=grid_leg())
    assert [s.key for s in plan.stops] == ["near1", "near2"]
    assert plan.finish == 670


def test_opening_windows_change_the_order() -> None:
    # "museum" is further away but closes at 10:00. Bridge first (depart 9:35, arrive museum 9:45, leave 10:15)
    # would miss it, so the museum must come first even though that finishes later than bridge-first would.
    candidates = [place("bridge", 1), place("museum", 3, windows=(Window(9 * 60, 10 * 60),))]
    plan = plan_route(candidates, start_time=9 * 60, budget_minutes=180, leg=grid_leg())
    assert [s.key for s in plan.stops] == ["museum", "bridge"]


def test_closed_places_are_skipped_and_waiting_is_reported() -> None:
    candidates = [place("late", 1, windows=(Window(11 * 60, 12 * 60),)), place("never", 2, windows=())]
    plan = plan_route(candidates, start_time=10 * 60, budget_minutes=180, leg=grid_leg())
    assert [s.key for s in plan.stops] == ["late"]
    assert plan.stops[0].wait == 55


def test_plans_never_cross_midnight() -> None:
    plan = plan_route([place("a", 1, visit=60)], start_time=23 * 60, budget_minutes=180, leg=grid_leg())
    assert plan.stops == []


def test_empty_when_nothing_fits() -> None:
    assert plan_route([place("a", 10, visit=60)], start_time=600, budget_minutes=60, leg=grid_leg()).stops == []


def test_fits_alone() -> None:
    assert fits_alone(place("a", 1), start_time=600, budget_minutes=60, leg=grid_leg())
    assert not fits_alone(place("a", 20), start_time=600, budget_minutes=60, leg=grid_leg())


def test_ties_are_broken_by_slug_for_reproducible_plans() -> None:
    twins = [place("zeta", 1), place("alpha", 1)]
    first = plan_route(twins, start_time=600, budget_minutes=35, leg=grid_leg())
    second = plan_route(list(reversed(twins)), start_time=600, budget_minutes=35, leg=grid_leg())
    assert [s.key for s in first.stops] == [s.key for s in second.stops] == ["alpha"]


# --- property checks against brute force ------------------------------------------------------------------------


def brute_force(candidates: list[Candidate], start: int, budget: int, leg) -> tuple[int, int]:  # type: ignore[no-untyped-def]
    """(stops, finish) of the best route by trying every ordering of every subset."""
    limit = min(start + budget, DAY_END)
    best = (0, start)
    for size in range(1, len(candidates) + 1):
        for order in itertools.permutations(candidates, size):
            time, position, ok = start, None, True
            for c in order:
                visit = schedule_visit(time + leg(position, c).minutes, c.visit_minutes, c.windows, limit)
                if visit is None:
                    ok = False
                    break
                time, position = visit[1], c.key
            if ok and (size > best[0] or (size == best[0] and time < best[1])):
                best = (size, time)
    return best


@pytest.mark.parametrize("seed", range(300))
def test_optimal_and_feasible_on_random_instances(seed: int) -> None:
    rng = random.Random(seed)
    candidates = []
    for i in range(rng.randint(1, 6)):
        windows = tuple(
            sorted(
                (
                    Window(o, o + rng.randint(30, 240))
                    for o in rng.sample(range(8 * 60, 18 * 60, 15), rng.randint(0, 2))
                ),
                key=lambda w: w.opens,
            )
        ) or (OPEN_ALL_DAY if rng.random() < 0.5 else ())
        candidates.append(place(f"p{i}", rng.uniform(-4, 4), visit=rng.choice([15, 30, 45, 60]), windows=windows))
    start, budget = rng.choice([8 * 60, 10 * 60, 14 * 60]), rng.choice([60, 120, 180, 240])
    leg = grid_leg(rng.choice([3, 5, 8]))

    plan = plan_route(candidates, start_time=start, budget_minutes=budget, leg=leg)

    # Optimal: same number of stops and the same earliest finish as exhaustive search.
    expected = brute_force(candidates, start, budget, leg)
    assert (len(plan.stops), plan.finish if plan.stops else start) == expected

    # Feasible: every visit is inside an opening window, within budget, and the timeline is consistent.
    limit = min(start + budget, DAY_END)
    by_key = {c.key: c for c in candidates}
    time, previous = start, None
    assert len({s.key for s in plan.stops}) == len(plan.stops)
    for stop in plan.stops:
        candidate = by_key[stop.key]
        assert stop.arrive == time + leg(previous, candidate).minutes
        assert stop.start == stop.arrive + stop.wait and stop.wait >= 0
        assert stop.depart == stop.start + candidate.visit_minutes <= limit
        assert any(w.opens <= stop.start and stop.depart <= w.closes for w in candidate.windows)
        time, previous = stop.depart, stop.key
