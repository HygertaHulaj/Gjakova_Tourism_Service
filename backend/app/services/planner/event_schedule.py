"""Public event candidates and an elapsed-time clock for one municipal calendar day."""

from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.models import Event, EventRevision, EventTranslation
from app.schemas.events import AttendanceWindow
from app.schemas.planner import PlanEvent, PlanRequest
from app.services.events import public_query
from app.services.planner.engine import Timeline, Window

UNITS_PER_MINUTE = 60_000_000  # microseconds, retaining reviewed times with seconds or fractions


class VisitDay:
    def __init__(self, day: date, timezone: ZoneInfo) -> None:
        self.timezone = timezone
        self.midnight = datetime.combine(day, time.min, tzinfo=timezone).astimezone(UTC)
        self.end = datetime.combine(day + timedelta(days=1), time.min, tzinfo=timezone).astimezone(UTC)
        self.timeline = Timeline(self.units(self.end), UNITS_PER_MINUTE)
        # Municipal opening hours are stored at minute resolution. Split the local day where the
        # UTC offset changes, then map those wall times onto the elapsed clock.
        self.segments: list[tuple[int, int, int]] = []
        segment_start = delta = 0
        day_minutes = self.timeline.day_end // UNITS_PER_MINUTE
        for minute in range(day_minutes):
            local = self.at(minute * UNITS_PER_MINUTE)
            offset = local.hour * 60 + local.minute - minute
            if offset != delta:
                self.segments.append((segment_start, minute, delta))
                segment_start, delta = minute, offset
        self.segments.append((segment_start, day_minutes, delta))

    def units(self, instant: datetime) -> int:
        return (instant.astimezone(UTC) - self.midnight) // timedelta(microseconds=1)

    def at(self, units: int) -> datetime:
        return (self.midnight + timedelta(microseconds=units)).astimezone(self.timezone)

    def opening_hours(self, windows: tuple[Window, ...]) -> tuple[Window, ...]:
        elapsed: list[Window] = []
        for window in windows:
            fragments: list[Window] = []
            for start, end, shift in self.segments:
                opens = max(start, window.opens - shift) * UNITS_PER_MINUTE
                closes = min(end, window.closes - shift) * UNITS_PER_MINUTE
                if opens < closes:
                    if fragments and fragments[-1].closes == opens:
                        opens = fragments.pop().opens
                    fragments.append(Window(opens, closes))
            elapsed.extend(fragments)
        return tuple(sorted(elapsed, key=lambda window: window.opens))


@dataclass(frozen=True)
class Occurrence:
    event: PlanEvent
    revision: EventRevision

    def windows(self, day: VisitDay, now: datetime) -> tuple[Window, ...]:
        if self.event.attendance == "fixed":
            return (Window(day.units(self.event.start_at), day.units(self.event.end_at)),)
        return tuple(
            Window(day.units(max(window.start_at, now)), day.units(window.end_at))
            for data in self.revision.windows
            for window in (AttendanceWindow.model_validate(data),)
            if window.end_at > now
        )


async def planning_occurrences(
    db: AsyncSession, settings: Settings, request: PlanRequest, locale: str, day: VisitDay, now: datetime
) -> list[Occurrence]:
    query = (
        public_query(settings)
        .join(EventTranslation, EventTranslation.revision_id == EventRevision.id)
        .where(
            EventTranslation.locale == locale,
            EventRevision.verification_source != "",
            EventRevision.start_at < day.end,
            EventRevision.end_at > max(day.midnight, now),
        )
        .add_columns(EventTranslation.title)
        .order_by(Event.slug)
    )
    if request.event_categories:
        # Saved events stay candidates even outside the chosen categories.
        query = query.where(or_(EventRevision.category.in_(request.event_categories), Event.slug.in_(request.events)))
    return [
        Occurrence(
            PlanEvent(
                slug=event.slug,
                title=title,
                category=version.category,
                venue=version.venue,
                latitude=version.latitude,
                longitude=version.longitude,
                start_at=version.start_at,
                end_at=version.end_at,
                timezone=version.timezone,
                attendance=version.attendance,
                detail_url=f"/{locale}/events/{event.slug}",
                is_demo=version.is_demo,
            ),
            version,
        )
        for event, version, title in await db.execute(query)
    ]
