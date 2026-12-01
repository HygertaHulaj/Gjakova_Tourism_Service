"""Event-aware itineraries on real PostgreSQL data."""

from datetime import UTC, date, datetime, time, timedelta
from typing import Any

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Event, EventRevision, EventTranslation, PlaceTravelTime, User
from app.models.enums import ContentStatus, OpeningHoursMode, TravelMode
from app.services.planner import service
from app.services.planner.engine import Window
from app.services.planner.event_schedule import UNITS_PER_MINUTE, VisitDay
from tests.api_helpers import api_client, category, place, staff_user
from tests.fakes import FakeProvider
from tests.test_planner_api import PLAN, TZ, located

LAT, LNG = 42.38, 20.43


@pytest.fixture
async def editor(db: AsyncSession) -> User:
    return await staff_user(db, "plan-event-editor@example.org", ["editor"])


def tomorrow(hour: int, minute: int = 0) -> datetime:
    return datetime.combine(datetime.now(TZ).date() + timedelta(days=1), time(hour, minute), tzinfo=TZ)


async def event(
    db: AsyncSession,
    editor: User,
    slug: str,
    start: datetime,
    end: datetime,
    *,
    status: str = "approved",
    languages: tuple[str, ...] = ("sq", "en"),
    **fields: Any,
) -> EventRevision:
    record = Event(slug=slug, status=status, created_by_id=editor.id)
    db.add(record)
    await db.flush()
    values = {
        "category": "workshop",
        "venue": "Public hall",
        "latitude": LAT,
        "longitude": LNG,
        "organizer": "Organizer",
        "accessibility": "yes",
        "free": True,
        "verification_source": "Private",
        "attendance": "fixed",
        "contributors": [str(editor.id)],
    }
    revision = EventRevision(
        event_id=record.id, number=1, start_at=start, end_at=end, timezone=TZ.key, **(values | fields)
    )
    db.add(revision)
    await db.flush()
    if status == "approved":
        revision.approved_at = datetime.now(UTC)
        revision.approved_by_id = editor.id
        record.published_version = 1
    db.add_all(
        EventTranslation(
            revision_id=revision.id, locale=locale, title=f"{locale} {slug}", summary="Summary", description="Detail"
        )
        for locale in languages
    )
    await db.flush()
    return revision


async def itinerary(
    db: AsyncSession, start_at: datetime, *, lang: str = "en", show_demo: bool = False, **options: Any
) -> dict[str, Any]:
    body = {
        "include_events": True,
        "minutes": 120,
        "start_at": start_at.isoformat(),
        "start": {"type": "location", "latitude": LAT, "longitude": LNG},
        **options,
    }
    async with api_client(db, show_demo_content=show_demo) as client:
        response = await client.post(PLAN, json=body, params={"lang": lang})
    assert response.status_code == 200, response.text
    return response.json()


def excluded(result: dict[str, Any]) -> dict[str, str]:
    return {row["slug"]: row["reason"] for row in result["excluded"]}


async def test_fixed_event_exact_wait_and_legacy_response(db: AsyncSession, editor: User) -> None:
    start = tomorrow(10, 10).replace(second=30)
    await event(db, editor, "festival", start, start + timedelta(minutes=25), category="festival")
    result = await itinerary(db, tomorrow(10), lang="sq", event_categories=["festival"])
    (stop,) = result["stops"]
    assert stop["id"] == "event:festival" and stop["type"] == "event"
    assert stop["event"]["title"] == "sq festival"
    assert stop["event"]["detail_url"] == "/sq/events/festival"
    assert "Private" not in str(result)
    assert datetime.fromisoformat(stop["visit_start_at"]) == start
    assert stop["wait_minutes"] == 10.5
    assert stop["visit_minutes"] == 25 and result["used_minutes"] == 35.5
    assert result["unused_minutes"] == 84.5
    assert excluded(await itinerary(db, tomorrow(10, 11))) == {"festival": "late_arrival"}
    assert excluded(await itinerary(db, tomorrow(10), minutes=30)) == {"festival": "not_enough_time"}
    assert (await itinerary(db, tomorrow(10), event_categories=["market"]))["stops"] == []
    legacy = await itinerary(db, tomorrow(10), include_events=False)
    assert "include_events" not in legacy and legacy["stops"] == []


async def test_verified_walking_time_controls_event_feasibility(db: AsyncSession, editor: User) -> None:
    heritage = await category(db, "heritage", "Trashëgimi", "Heritage")
    origin = await place(db, heritage, "origin", en="Origin", configure=located(str(LAT), str(LNG)))
    venue = await place(db, heritage, "venue", en="Venue", configure=located(str(LAT + 0.001), str(LNG)))
    await event(
        db,
        editor,
        "linked-event",
        tomorrow(10, 10),
        tomorrow(10, 40),
        place_id=venue.id,
        latitude=float(venue.latitude),
        longitude=float(venue.longitude),
    )
    db.add(
        PlaceTravelTime(
            from_place_id=origin.id,
            to_place_id=venue.id,
            mode=TravelMode.WALKING,
            duration_seconds=11 * 60,
            distance_meters=700,
            source="Synthetic fixture",
            computed_at=datetime.now(UTC),
        )
    )
    await db.flush()
    start = {"type": "place", "slug": origin.slug}
    too_late = await itinerary(db, tomorrow(10), start=start)
    assert excluded(too_late)["linked-event"] == "late_arrival"
    feasible = await itinerary(db, tomorrow(9, 55), start=start)
    (stop,) = feasible["stops"]
    assert stop["travel"] == {"minutes": 11, "meters": 700, "estimated": False, "routed": False}
    assert stop["wait_minutes"] == 4
    venue.longitude += 1
    await db.flush()
    moved = await itinerary(db, tomorrow(9, 55), start=start)
    assert moved["stops"][0]["travel"]["estimated"] is True
    assert moved["stops"][0]["event"]["longitude"] == LNG


async def test_flexible_multiday_sessions_and_midnight_limit(db: AsyncSession, editor: User) -> None:
    start = tomorrow(9)
    next_day = start + timedelta(days=1)
    await event(
        db,
        editor,
        "multiday",
        start,
        next_day.replace(hour=17),
        attendance="flexible",
        visit_minutes=30,
        windows=[
            {"start_at": start.isoformat(), "end_at": start.replace(hour=11).isoformat()},
            {"start_at": next_day.replace(hour=13).isoformat(), "end_at": next_day.replace(hour=17).isoformat()},
        ],
    )
    await event(db, editor, "night", start.replace(hour=23, minute=30), next_day.replace(hour=0, minute=30))
    await event(
        db,
        editor,
        "no-hours",
        start,
        next_day,
        attendance="flexible",
        visit_minutes=30,
    )
    closed = await itinerary(db, start.replace(hour=12), minutes=60)
    assert excluded(closed)["multiday"] == "outside_visit"
    assert excluded(closed)["no-hours"] == "no_attendance_window"
    scheduled = await itinerary(db, next_day.replace(hour=12))
    (stop,) = scheduled["stops"]
    assert stop["id"] == "event:multiday" and stop["wait_minutes"] == 60
    assert stop["visit_minutes"] == 30
    boundary = await itinerary(db, start.replace(hour=23), minutes=180)
    assert not boundary["stops"] and excluded(boundary)["night"] == "not_enough_time"


async def test_consecutive_travel_prevents_conflicting_event_stops(db: AsyncSession, editor: User) -> None:
    await event(db, editor, "first", tomorrow(10, 20), tomorrow(10, 50), latitude=42.375)
    await event(db, editor, "second", tomorrow(11), tomorrow(11, 20), latitude=42.395)
    result = await itinerary(db, tomorrow(10))
    (stop,) = result["stops"]
    assert stop["id"] == "event:first"
    assert stop["travel"]["estimated"] is True
    assert excluded(result)["second"] == "does_not_fit"


def freeze_planner(monkeypatch: pytest.MonkeyPatch, instant: datetime) -> None:
    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return instant.astimezone(tz)

    monkeypatch.setattr(service, "datetime", Clock)


async def test_ongoing_event_requires_reviewed_remaining_attendance(
    db: AsyncSession,
    editor: User,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    start, end = tomorrow(9, 30), tomorrow(10, 20)
    freeze_planner(monkeypatch, tomorrow(10))
    await event(db, editor, "ongoing-fixed", start, end)
    window = [{"start_at": start.isoformat(), "end_at": end.isoformat()}]
    await event(db, editor, "remaining", start, end, attendance="flexible", visit_minutes=15, windows=window)
    await event(db, editor, "too-short", start, end, attendance="flexible", visit_minutes=25, windows=window)
    result = await itinerary(db, tomorrow(9, 55))
    (stop,) = result["stops"]
    assert stop["id"] == "event:remaining"
    assert datetime.fromisoformat(stop["visit_start_at"]) == tomorrow(10)
    assert stop["visit_minutes"] == 15
    assert excluded(result) == {"ongoing-fixed": "late_arrival", "too-short": "not_enough_time"}


async def test_visibility_accessibility_and_eight_candidate_limit(db: AsyncSession, editor: User) -> None:
    heritage = await category(db, "heritage", "Trashëgimi", "Heritage")
    for number in range(8):
        await place(
            db,
            heritage,
            f"place-{number}",
            en=f"Place {number}",
            configure=located(
                str(LAT),
                str(LNG),
                visit_duration_minutes=5,
                opening_hours_mode=OpeningHoursMode.ALWAYS_OPEN,
            ),
        )
    await place(db, heritage, "hidden-place", en="Hidden", status=ContentStatus.DRAFT)
    for slug, fields in (
        ("draft", {"status": "draft"}),
        ("rejected", {"status": "rejected"}),
        ("cancelled", {"status": "cancelled"}),
        ("unpublished", {"status": "unpublished"}),
        ("unverified", {"verification_source": ""}),
        ("demo", {"is_demo": True}),
        ("albanian-only", {"languages": ("sq",)}),
        ("limited", {"accessibility": "limited", "category": "market"}),
    ):
        await event(db, editor, slug, tomorrow(10, 20), tomorrow(10, 40), **fields)
    await event(db, editor, "too-far", tomorrow(10, 20), tomorrow(10, 40), latitude=43.0)
    await event(db, editor, "expired", tomorrow(9) - timedelta(days=2), tomorrow(10) - timedelta(days=2))
    result = await itinerary(db, tomorrow(10), event_categories=["workshop"])
    assert len(result["stops"]) == 8
    assert {row["type"] for row in result["stops"]} == {"place"}
    assert excluded(result) == {"too-far": "late_arrival"}
    with_demo = await itinerary(db, tomorrow(10), event_categories=["workshop"], show_demo=True)
    assert "event:demo" in {row["id"] for row in with_demo["stops"]}
    accessible = await itinerary(db, tomorrow(10), event_categories=["market"], wheelchair=True)
    assert excluded(accessible)["limited"] == "accessibility"
    for name, minute in (("place-0", 10), ("second", 30), ("third", 50)):
        await event(db, editor, name, tomorrow(10, minute), tomorrow(10, minute + 5), category="exhibition")
    mixed = await itinerary(db, tomorrow(10), event_categories=["exhibition"])
    assert len(mixed["stops"]) == 8
    assert [row["id"] for row in mixed["stops"] if row["type"] == "event"] == ["event:place-0", "event:second"]
    assert "place:place-0" in {row["id"] for row in mixed["stops"]}
    assert excluded(mixed)["third"] == "candidate_limit"
    assert mixed == await itinerary(db, tomorrow(10), event_categories=["exhibition"])


@pytest.mark.parametrize(
    ("day", "start", "event_start", "event_end", "wait"),
    [
        (date(2027, 3, 28), "01:45:00+01:00", "03:15:00+02:00", "03:45:00+02:00", 30),
        (date(2027, 10, 31), "02:45:00+02:00", "02:15:00+01:00", "02:45:00+01:00", 30),
    ],
)
async def test_dst_uses_elapsed_time(
    db: AsyncSession,
    editor: User,
    monkeypatch: pytest.MonkeyPatch,
    day: date,
    start: str,
    event_start: str,
    event_end: str,
    wait: int,
) -> None:
    freeze_planner(monkeypatch, datetime.combine(day - timedelta(days=1), time(12), tzinfo=UTC))
    start_at, starts, ends = (datetime.fromisoformat(f"{day}T{value}") for value in (start, event_start, event_end))
    await event(db, editor, "dst", starts, ends)
    result = await itinerary(db, start_at)
    (stop,) = result["stops"]
    assert stop["wait_minutes"] == wait and result["used_minutes"] == 60
    assert datetime.fromisoformat(stop["visit_start_at"]) == starts
    assert datetime.fromisoformat(stop["depart_at"]) == ends


def test_place_opening_hours_skip_and_repeat_in_elapsed_timeline() -> None:
    interval = (Window(135, 150),)  # 02:15 to 02:30 is skipped in spring and occurs twice in autumn
    spring = VisitDay(date(2027, 3, 28), TZ)
    assert spring.timeline.day_end == 23 * 60 * UNITS_PER_MINUTE
    assert spring.opening_hours(interval) == ()
    fall = VisitDay(date(2027, 10, 31), TZ)
    windows = fall.opening_hours(interval)
    assert fall.timeline.day_end == 25 * 60 * UNITS_PER_MINUTE
    assert len(windows) == 2 and windows[1].opens - windows[0].opens == 60 * UNITS_PER_MINUTE


async def test_event_options_validation_and_narrative_never_calls_ai(db: AsyncSession) -> None:
    provider = FakeProvider()
    async with api_client(
        db,
        llm=provider,
        ai_provider="openai_compatible",
        ai_base_url="http://localhost:11434/v1",
        ai_model="test",
    ) as client:
        bad = await client.post(PLAN, json={"minutes": 60, "include_events": True, "event_categories": ["invalid"]})
        assert bad.status_code == 422
        response = await client.post(PLAN + "/narrative", json={"minutes": 60, "include_events": True})
    assert response.status_code == 200, response.text
    assert response.json()["notice"] == "events_enabled"
    assert response.json()["narrative"] is None
    assert not provider.calls
