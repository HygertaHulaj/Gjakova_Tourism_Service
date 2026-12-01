"""Builds plans from published data: visibility, opening hours on the actual date, travel times (ADR-39)."""

import math
import uuid
from datetime import UTC, date, datetime, time, timedelta
from functools import cache
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import BusinessRuleError, NotFoundError
from app.models import OpeningHours, OpeningHoursException, PlaceTravelTime
from app.models.enums import OpeningHoursMode, TravelMode, WheelchairAccess
from app.repositories import public_content as repo
from app.routing.router import RouteUnavailable
from app.routing.service import RoutingService
from app.schemas.planner import (
    EventExclusionReason,
    EventPlanOut,
    EventStop,
    Excluded,
    ExcludedEvent,
    ExclusionReason,
    PlanAssumptions,
    PlanLeg,
    PlanOut,
    PlanPlace,
    PlanRequest,
    PlanStop,
    PlanSummary,
    ScheduledStop,
    StartLocation,
    StartPlace,
    TypedPlaceStop,
    Warning,
)
from app.services.planner.engine import (
    MAX_EXACT,
    Candidate,
    Leg,
    Timeline,
    Window,
    fits_alone,
    plan_route,
    schedule_candidate,
)
from app.services.planner.event_schedule import Occurrence, VisitDay, planning_occurrences
from app.services.public_content import category_name, distance_meters, image_out

PACE_FACTORS = {"relaxed": 1.3, "normal": 1.0, "quick": 0.75}
WALKING_METERS_PER_MINUTE = 75  # 4.5 km/h, a calm sightseeing pace
DETOUR_FACTOR = 1.3  # streets are longer than straight lines
MAX_DAYS_AHEAD = 60


def to_minutes(value: time) -> int:
    return value.hour * 60 + value.minute


def windows_on(
    mode: OpeningHoursMode, weekly: list[OpeningHours], exceptions: list[OpeningHoursException], day: date
) -> tuple[Window, ...]:
    """Opening windows on one calendar day. Unknown / by-appointment places have none (handled by the caller)."""
    exception = next((e for e in exceptions if e.date == day), None)
    if exception is not None:
        if exception.is_closed or exception.opens_at is None or exception.closes_at is None:
            return ()
        return (Window(to_minutes(exception.opens_at), to_minutes(exception.closes_at)),)
    if mode in (OpeningHoursMode.ALWAYS_OPEN, OpeningHoursMode.OPEN_ACCESS):
        # Open access: no staffed hours, so any time the visitor chooses is schedulable; it is not shown to
        # visitors as a 24-hour opening claim.
        return (Window(0, 24 * 60),)
    if mode != OpeningHoursMode.REGULAR:
        return ()
    return tuple(
        Window(to_minutes(h.opens_at), to_minutes(h.closes_at))
        for h in sorted(weekly, key=lambda h: h.opens_at)
        if h.weekday == day.weekday()
        and (h.valid_from is None or h.valid_from <= day)
        and (h.valid_to is None or h.valid_to >= day)
    )


def estimate_leg(lat1: float, lng1: float, lat2: float, lng2: float) -> Leg:
    meters = round(distance_meters(lat1, lng1, lat2, lng2) * DETOUR_FACTOR)
    return Leg(minutes=math.ceil(meters / WALKING_METERS_PER_MINUTE), meters=meters, estimated=True)


def routed_leg(settings: Settings, lat1: float, lng1: float, lat2: float, lng2: float) -> Leg | None:
    """Walking time along mapped ways (central Gjakova); None outside the mapped area, so the caller estimates."""
    try:
        route = RoutingService(settings).graph_route((lat1, lng1), (lat2, lng2))
    except RouteUnavailable:
        return None
    return Leg(minutes=math.ceil(route.duration_min), meters=round(route.distance_m), estimated=False, routed=True)


class PlannerService:
    def __init__(self, db: AsyncSession, settings: Settings) -> None:
        self.db = db
        self.settings = settings
        self.tz = ZoneInfo(settings.timezone)

    def _start_time(self, requested: datetime | None, *, event_aware: bool = False) -> datetime:
        now = datetime.now(self.tz)
        if requested is None:
            if event_aware:
                instant = now.astimezone(UTC)
                rounded = instant.replace(second=0, microsecond=0)
                if instant > rounded:
                    rounded += timedelta(minutes=1)
                return (rounded + timedelta(minutes=(-rounded.minute) % 5)).astimezone(self.tz)
            # Round up to the next 5 minutes: nobody starts a walk at 10:03:27.
            rounded = now.replace(second=0, microsecond=0)
            return rounded + timedelta(minutes=(5 - rounded.minute % 5) % 5)
        if requested.tzinfo is None:
            raise BusinessRuleError("Give the start time with a time zone.", code="start_time_needs_timezone")
        local = requested.astimezone(self.tz)
        if local.date() < now.date():
            raise BusinessRuleError("The start time is in the past.", code="start_time_in_past")
        if local.date() > now.date() + timedelta(days=MAX_DAYS_AHEAD):
            raise BusinessRuleError(
                f"Plan at most {MAX_DAYS_AHEAD} days ahead (opening hours may change).", code="start_time_too_far"
            )
        return local if event_aware else local.replace(second=0, microsecond=0)

    async def plan(self, request: PlanRequest, locale: str) -> EventPlanOut | PlanOut:
        start_at = self._start_time(request.start_at, event_aware=request.include_events)
        day = start_at.date()
        visit_day = VisitDay(day, self.tz) if request.include_events else None
        timeline = visit_day.timeline if visit_day else Timeline()
        start_time = visit_day.units(start_at) if visit_day else start_at.hour * 60 + start_at.minute
        trip_end = timeline.limit(start_time, request.minutes)
        now = datetime.now(UTC)

        def place_key(slug: str) -> str:
            return f"place:{slug}" if visit_day else slug

        rows = await repo.all_visible_places(self.db, locale=locale, include_demo=self.settings.demo_content_visible)
        by_key = {place_key(r.place.slug): r for r in rows}

        start_label = request.start.type
        origin_id = None
        if isinstance(request.start, StartLocation):
            start_lat, start_lng = request.start.latitude, request.start.longitude
        elif isinstance(request.start, StartPlace):
            if place_key(request.start.slug) not in by_key:
                raise NotFoundError("The starting place is not available.", code="place_not_found")
            origin = by_key[place_key(request.start.slug)].place
            origin_id = origin.id
            start_lat, start_lng = float(origin.latitude), float(origin.longitude)
        else:
            start_lat, start_lng = self.settings.planner_start_latitude, self.settings.planner_start_longitude

        wanted = set(request.categories)
        saved_places = set(request.places)
        interesting = sorted(
            (r for r in rows if not wanted or r.place.category.slug in wanted or r.place.slug in saved_places),
            key=lambda r: r.place.slug,
        )
        saved = frozenset({place_key(slug) for slug in saved_places} | {f"event:{slug}" for slug in request.events})
        ids = [r.place.id for r in interesting]
        weekly = await self._weekly(ids)
        exceptions = await self._exceptions(ids, day)

        factor = PACE_FACTORS[request.pace]
        excluded: dict[str, ExclusionReason] = {}
        candidates: list[Candidate] = []
        coordinates: dict[str, tuple[float, float]] = {}
        for row in interesting:
            place = row.place
            key = place_key(place.slug)
            if request.wheelchair and place.wheelchair_access != WheelchairAccess.YES:
                excluded[key] = "accessibility"
                continue
            if place.opening_hours_mode == OpeningHoursMode.UNKNOWN:
                excluded[key] = "hours_unknown"  # never assume a place is open
                continue
            if place.opening_hours_mode == OpeningHoursMode.BY_APPOINTMENT:
                excluded[key] = "by_appointment"
                continue
            windows = windows_on(place.opening_hours_mode, weekly.get(place.id, []), exceptions.get(place.id, []), day)
            if visit_day:
                windows = visit_day.opening_hours(windows)
            if not windows:
                excluded[key] = "closed"
                continue
            coordinates[key] = (float(place.latitude), float(place.longitude))
            candidates.append(
                Candidate(
                    key=key,
                    latitude=float(place.latitude),
                    longitude=float(place.longitude),
                    visit_minutes=max(5, round(place.visit_duration_minutes * factor)),
                    windows=windows,
                )
            )

        ids_by_key = {place_key(r.place.slug): r.place.id for r in interesting}
        events: dict[str, Occurrence] = {}
        event_candidates: list[Candidate] = []
        if visit_day:
            visible_venues = {r.place.id: (float(r.place.latitude), float(r.place.longitude)) for r in rows}
            for occurrence in await planning_occurrences(self.db, self.settings, request, locale, visit_day, now):
                event, version = occurrence.event, occurrence.revision
                key = f"event:{event.slug}"
                events[key] = occurrence
                coordinates[key] = (event.latitude, event.longitude)
                if version.place_id and visible_venues.get(version.place_id) == coordinates[key]:
                    ids_by_key[key] = version.place_id
                event_candidates.append(
                    Candidate(
                        key,
                        event.latitude,
                        event.longitude,
                        version.visit_minutes or 0,
                        occurrence.windows(visit_day, now),
                        fixed=event.attendance == "fixed",
                    )
                )
        matrix_ids = set(ids_by_key.values())
        if visit_day and origin_id is not None:
            matrix_ids.add(origin_id)
        matrix = await self._matrix(list(matrix_ids))

        @cache
        def leg(from_key: str | None, to: Candidate) -> Leg:
            source = ids_by_key.get(from_key) if from_key is not None else (origin_id if visit_day else None)
            target = ids_by_key.get(to.key)
            if source is not None and target is not None:
                verified = matrix.get((source, target))
                if verified is not None:
                    return verified
            lat, lng = coordinates[from_key] if from_key is not None else (start_lat, start_lng)
            if self.settings.walking_routes_enabled:
                routed = routed_leg(self.settings, lat, lng, to.latitude, to.longitude)
                if routed is not None:
                    return routed
            return estimate_leg(lat, lng, to.latitude, to.longitude)

        # Exact search over the nearest MAX_EXACT feasible candidates (deterministic tie-break by slug).
        feasible = [
            c
            for c in candidates
            if fits_alone(c, start_time=start_time, budget_minutes=request.minutes, leg=leg, timeline=timeline)
        ]
        for c in candidates:
            if c not in feasible:
                # Can't be visited even on its own: either it is not open during the trip at all,
                # or it is open but the walk plus the visit needs more time than the visitor has.
                open_during_trip = any(w.opens < trip_end and w.closes > start_time for w in c.windows)
                excluded[c.key] = "not_enough_time" if open_during_trip else "closed"
        feasible.sort(key=lambda c: (c.key not in saved, leg(None, c).meters, c.key))
        excluded_events: dict[str, ExcludedEvent] = {}
        ranked_events: list[tuple[bool, int, str, Candidate]] = []
        for candidate in event_candidates:
            occurrence = events[candidate.key]
            event = occurrence.event
            arrive = start_time + leg(None, candidate).minutes * timeline.units_per_minute
            reason: EventExclusionReason
            if request.wheelchair and occurrence.revision.accessibility != WheelchairAccess.YES:
                reason = "accessibility"
            elif not occurrence.revision.windows and not candidate.fixed:
                reason = "no_attendance_window"
            elif not any(w.opens < trip_end and w.closes > start_time for w in candidate.windows):
                reason = "outside_visit"
            elif candidate.fixed and (candidate.windows[0].opens < arrive or event.start_at < now):
                reason = "late_arrival"
            elif schedule_candidate(arrive, candidate, trip_end, timeline) is None:
                reason = "not_enough_time"
            else:
                duration = candidate.visit_minutes * timeline.units_per_minute
                deadline = (
                    candidate.windows[0].opens
                    if candidate.fixed
                    else max(
                        min(w.closes, trip_end) - duration
                        for w in candidate.windows
                        if max(w.opens, arrive) + duration <= min(w.closes, trip_end)
                    )
                )
                ranked_events.append((candidate.key not in saved, deadline, candidate.key, candidate))
                reason = "does_not_fit"
            excluded_events[candidate.key] = ExcludedEvent(
                id=candidate.key, slug=event.slug, name=event.title, reason=reason
            )
        ranked_events.sort()
        reserved = [candidate for *_, candidate in ranked_events[:2]]
        for _, _, key, _ in ranked_events[2:]:
            excluded_events[key].reason = "candidate_limit"
        place_slots = MAX_EXACT - len(reserved)
        considered, overflow = reserved + feasible[:place_slots], feasible[place_slots:]
        for c in overflow:
            excluded[c.key] = "does_not_fit"

        route = plan_route(
            considered,
            start_time=start_time,
            budget_minutes=request.minutes,
            leg=leg,
            timeline=timeline,
            preferred=frozenset(candidate.key for candidate in reserved),
            saved=saved,
        )
        chosen = {s.key for s in route.stops}
        for c in considered:
            if c.key not in chosen and c.key in by_key:
                excluded[c.key] = "does_not_fit"  # fits alone, but not together with the chosen stops

        images = await repo.public_images(self.db, [by_key[s.key].place.id for s in route.stops if s.key in by_key])
        midnight = datetime.combine(day, time(0), tzinfo=self.tz)

        def at(value: int) -> datetime:
            return visit_day.at(value) if visit_day else midnight + timedelta(minutes=value)

        stops: list[PlanStop] = []
        typed_stops: list[TypedPlaceStop | EventStop] = []
        for order, stop in enumerate(route.stops, start=1):
            candidate = next(c for c in considered if c.key == stop.key)
            window = next(w for w in candidate.windows if w.opens <= stop.start and stop.depart <= w.closes)
            timing = ScheduledStop(
                order=order,
                travel=PlanLeg(
                    minutes=stop.travel.minutes,
                    meters=stop.travel.meters,
                    estimated=stop.travel.estimated,
                    routed=stop.travel.routed,
                ),
                arrive_at=at(stop.arrive),
                visit_start_at=at(stop.start),
                depart_at=at(stop.depart),
                closes_at=at(window.closes),
            )
            if stop.key in events:
                typed_stops.append(
                    EventStop(
                        **timing.model_dump(),
                        id=stop.key,
                        event=events[stop.key].event,
                        wait_minutes=stop.wait / timeline.units_per_minute,
                        visit_minutes=(stop.depart - stop.start) / timeline.units_per_minute,
                    )
                )
                continue
            row = by_key[stop.key]
            cover = images.get(row.place.id)
            place_out = PlanPlace(
                slug=row.place.slug,
                name=row.translation.name,
                category=category_name(row.place.category, locale),
                latitude=float(row.place.latitude),
                longitude=float(row.place.longitude),
                thumbnail=image_out(cover[0], locale, self.settings).urls["sm"] if cover else None,
                is_demo=row.place.is_demo,
            )
            if visit_day:
                typed_stops.append(
                    TypedPlaceStop(
                        **timing.model_dump(),
                        id=stop.key,
                        place=place_out,
                        wait_minutes=stop.wait / timeline.units_per_minute,
                        visit_minutes=candidate.visit_minutes,
                    )
                )
            else:
                stops.append(
                    PlanStop(
                        **timing.model_dump(),
                        place=place_out,
                        wait_minutes=stop.wait,
                        visit_minutes=candidate.visit_minutes,
                    )
                )

        end_time = route.finish if route.finish is not None else start_time
        warnings: list[Warning] = []
        if any(s.travel.estimated for s in route.stops):
            warnings.append("estimated_travel")
        if any(events[s.key].event.is_demo if s.key in events else by_key[s.key].place.is_demo for s in route.stops):
            warnings.append("demo_content")
        if not route.stops:
            warnings.append("no_stops")
        if start_label == "centre":
            warnings.append("start_point_approximate")

        excluded_places = [
            Excluded(slug=by_key[k].place.slug, name=by_key[k].translation.name, reason=reason)
            for k, reason in sorted(excluded.items())
        ]
        summary = PlanSummary(
            locale=locale,
            start_at=start_at,
            end_at=at(end_time),
            budget_minutes=request.minutes,
            warnings=warnings,
            assumptions=PlanAssumptions(
                timezone=self.settings.timezone,
                pace=request.pace,
                visit_time_factor=factor,
                walking_meters_per_minute=WALKING_METERS_PER_MINUTE,
                detour_factor=DETOUR_FACTOR,
                start_label=start_label,
                start_latitude=start_lat,
                start_longitude=start_lng,
            ),
        )
        if visit_day:
            used = (end_time - start_time) / timeline.units_per_minute
            return EventPlanOut(
                **summary.model_dump(),
                include_events=True,
                used_minutes=used,
                unused_minutes=request.minutes - used,
                stops=typed_stops,
                excluded=[*excluded_places, *(excluded_events[k] for k in sorted(excluded_events) if k not in chosen)],
            )
        return PlanOut(
            **summary.model_dump(),
            used_minutes=end_time - start_time,
            unused_minutes=request.minutes - (end_time - start_time),
            stops=stops,
            excluded=excluded_places,
        )

    async def _weekly(self, ids: list[uuid.UUID]) -> dict[uuid.UUID, list[OpeningHours]]:
        out: dict[uuid.UUID, list[OpeningHours]] = {}
        for row in await self.db.scalars(select(OpeningHours).where(OpeningHours.place_id.in_(ids))):
            out.setdefault(row.place_id, []).append(row)
        return out

    async def _exceptions(self, ids: list[uuid.UUID], day: date) -> dict[uuid.UUID, list[OpeningHoursException]]:
        out: dict[uuid.UUID, list[OpeningHoursException]] = {}
        query = select(OpeningHoursException).where(
            OpeningHoursException.place_id.in_(ids), OpeningHoursException.date == day
        )
        for row in await self.db.scalars(query):
            out.setdefault(row.place_id, []).append(row)
        return out

    async def _matrix(self, ids: list[uuid.UUID]) -> dict[tuple[uuid.UUID, uuid.UUID], Leg]:
        query = select(PlaceTravelTime).where(
            PlaceTravelTime.mode == TravelMode.WALKING,
            PlaceTravelTime.from_place_id.in_(ids),
            PlaceTravelTime.to_place_id.in_(ids),
        )
        return {
            (t.from_place_id, t.to_place_id): Leg(math.ceil(t.duration_seconds / 60), t.distance_meters, False)
            for t in await self.db.scalars(query)
        }
