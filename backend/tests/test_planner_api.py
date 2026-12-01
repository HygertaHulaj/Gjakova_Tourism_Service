"""Trip planner API on real data: hours on the actual date, exclusions, verified vs estimated legs, inputs."""

from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import OpeningHoursException, PlaceTravelTime
from app.models.enums import OpeningHoursMode, TravelMode, WheelchairAccess
from app.scripts import import_travel_times as importer
from tests.api_helpers import api_client, category, place

PLAN = "/api/v1/public/plan"
TZ = ZoneInfo("Europe/Belgrade")


def next_monday() -> date:
    today = datetime.now(TZ).date()
    return today + timedelta(days=(7 - today.weekday()) % 7 or 7)


def at(day: date, hour: int, minute: int = 0) -> str:
    return datetime.combine(day, time(hour, minute), tzinfo=TZ).isoformat()


def located(lat: str, lng: str, **attrs: Any):  # type: ignore[no-untyped-def]
    def configure(p: Any) -> None:
        p.latitude, p.longitude = Decimal(lat), Decimal(lng)
        for key, value in attrs.items():
            setattr(p, key, value)

    return configure


@pytest.fixture
async def town(db: AsyncSession) -> dict[str, Any]:
    heritage = await category(db, "heritage", "Trashëgimi", "Heritage")
    museums = await category(db, "museums", "Muze", "Museums")
    monday_9_17 = [(0, time(9), time(17))]
    always = OpeningHoursMode.ALWAYS_OPEN
    places = {
        "bridge": await place(
            db,
            heritage,
            "bridge",
            sq="Ura",
            en="Bridge",
            configure=located(
                "42.380300", "20.431800", opening_hours_mode=always, wheelchair_access=WheelchairAccess.YES
            ),
        ),
        "museum": await place(
            db,
            museums,
            "museum",
            sq="Muzeu",
            en="Museum",
            hours=monday_9_17,
            configure=located("42.381300", "20.430800", visit_duration_minutes=60),
        ),
        "tower": await place(
            db,
            heritage,
            "tower",
            sq="Kulla",
            en="Tower",
            hours=[(0, time(9), time(11))],
            configure=located("42.383000", "20.430800"),
        ),
        "mosque": await place(
            db, heritage, "mosque", sq="Xhamia", en="Mosque", configure=located("42.3804", "20.4309")
        ),
        "workshop": await place(
            db,
            heritage,
            "workshop",
            sq="Punëtoria",
            en="Workshop",
            configure=located("42.3805", "20.4310", opening_hours_mode=OpeningHoursMode.BY_APPOINTMENT),
        ),
        "tuesday": await place(
            db,
            heritage,
            "tuesday",
            sq="E marta",
            en="Tuesday only",
            hours=[(1, time(9), time(17))],
            configure=located("42.3806", "20.4311"),
        ),
        "far": await place(
            db,
            heritage,
            "far",
            sq="Larg",
            en="Far away",
            configure=located("42.500000", "20.430800", opening_hours_mode=always),
        ),
    }
    return places


async def plan(db: AsyncSession, body: dict[str, Any], **settings: Any) -> Any:
    async with api_client(db, **settings) as client:
        return await client.post(PLAN, json=body, params={"lang": body.pop("lang", "en")})


def slugs(result: dict[str, Any]) -> list[str]:
    return [s["place"]["slug"] for s in result["stops"]]


def reasons(result: dict[str, Any]) -> dict[str, str]:
    return {e["slug"]: e["reason"] for e in result["excluded"]}


async def test_full_plan_on_a_monday(db: AsyncSession, town: dict[str, Any]) -> None:
    response = await plan(db, {"minutes": 240, "start_at": at(next_monday(), 10)})
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    result = response.json()

    assert sorted(slugs(result)) == ["bridge", "museum", "tower"]
    assert reasons(result) == {
        "mosque": "hours_unknown",
        "workshop": "by_appointment",
        "tuesday": "closed",
        "far": "not_enough_time",  # open, but the walk alone takes most of the afternoon
    }
    assert set(result["warnings"]) == {"estimated_travel", "start_point_approximate"}
    assert result["used_minutes"] + result["unused_minutes"] == 240

    # Timeline is consistent and inside opening hours; times are local (+01:00 in winter, +02:00 in summer).
    previous_depart = datetime.fromisoformat(result["start_at"])
    for stop in result["stops"]:
        arrive, start = datetime.fromisoformat(stop["arrive_at"]), datetime.fromisoformat(stop["visit_start_at"])
        depart, closes = datetime.fromisoformat(stop["depart_at"]), datetime.fromisoformat(stop["closes_at"])
        assert arrive == previous_depart + timedelta(minutes=stop["travel"]["minutes"])
        assert start == arrive + timedelta(minutes=stop["wait_minutes"])
        assert depart == start + timedelta(minutes=stop["visit_minutes"]) <= closes
        assert stop["travel"]["estimated"] is True
        assert arrive.utcoffset() == datetime.combine(next_monday(), time(10), tzinfo=TZ).utcoffset()
        previous_depart = depart
    tower = next(s for s in result["stops"] if s["place"]["slug"] == "tower")
    assert datetime.fromisoformat(tower["depart_at"]).time() <= time(11)  # the tower closes at 11


async def test_interests_filter_categories(db: AsyncSession, town: dict[str, Any]) -> None:
    result = (await plan(db, {"minutes": 240, "categories": ["museums"], "start_at": at(next_monday(), 10)})).json()
    assert slugs(result) == ["museum"]
    assert result["excluded"] == []


async def test_wheelchair_requirement(db: AsyncSession, town: dict[str, Any]) -> None:
    result = (await plan(db, {"minutes": 240, "wheelchair": True, "start_at": at(next_monday(), 10)})).json()
    assert slugs(result) == ["bridge"]
    assert reasons(result)["museum"] == "accessibility"


async def test_short_budget_reports_not_enough_time(db: AsyncSession, town: dict[str, Any]) -> None:
    result = (await plan(db, {"minutes": 45, "start_at": at(next_monday(), 10)})).json()
    assert len(result["stops"]) == 1
    assert reasons(result)["museum"] == "not_enough_time"  # a 60-minute visit cannot fit in 45 minutes
    assert "does_not_fit" in reasons(result).values()  # fits alone, but not next to the chosen stop


async def test_places_shut_for_the_rest_of_the_trip_are_closed(db: AsyncSession, town: dict[str, Any]) -> None:
    result = (await plan(db, {"minutes": 120, "start_at": at(next_monday(), 18)})).json()
    assert slugs(result) == ["bridge"]
    assert reasons(result)["museum"] == "closed"  # 9-17
    assert reasons(result)["tower"] == "closed"  # 9-11


async def test_special_closure_on_the_date(db: AsyncSession, town: dict[str, Any]) -> None:
    db.add(OpeningHoursException(place_id=town["museum"].id, date=next_monday(), is_closed=True, note="Holiday"))
    await db.flush()
    result = (await plan(db, {"minutes": 240, "start_at": at(next_monday(), 10)})).json()
    assert reasons(result)["museum"] == "closed"


async def test_verified_walking_times_are_used_and_labelled(db: AsyncSession, town: dict[str, Any]) -> None:
    now = datetime.now(UTC)
    for a, b in (("bridge", "museum"), ("museum", "bridge")):
        db.add(
            PlaceTravelTime(
                from_place_id=town[a].id,
                to_place_id=town[b].id,
                mode=TravelMode.WALKING,
                duration_seconds=7 * 60,
                distance_meters=480,
                source="survey",
                computed_at=now,
            )
        )
    await db.flush()
    result = (
        await plan(db, {"minutes": 240, "categories": ["heritage", "museums"], "start_at": at(next_monday(), 10)})
    ).json()
    order = slugs(result)
    legs = {s["place"]["slug"]: s["travel"] for s in result["stops"]}
    pair = {"bridge", "museum"}
    consecutive = [(order[i], order[i + 1]) for i in range(len(order) - 1) if {order[i], order[i + 1]} == pair]
    if consecutive:
        assert legs[consecutive[0][1]] == {"minutes": 7, "meters": 480, "estimated": False, "routed": False}
    assert result["stops"][0]["travel"]["estimated"] is True  # the start leg is always an estimate


async def test_start_at_a_place_and_at_a_location(db: AsyncSession, town: dict[str, Any]) -> None:
    from_museum = (
        await plan(
            db, {"minutes": 240, "start": {"type": "place", "slug": "museum"}, "start_at": at(next_monday(), 10)}
        )
    ).json()
    museum_stop = next(s for s in from_museum["stops"] if s["place"]["slug"] == "museum")
    if museum_stop["order"] == 1:
        assert museum_stop["travel"] == {"minutes": 0, "meters": 0, "estimated": True, "routed": False}
    assert "start_point_approximate" not in from_museum["warnings"]

    here = {"type": "location", "latitude": 42.3830, "longitude": 20.4308}
    from_tower = (await plan(db, {"minutes": 240, "start": here, "start_at": at(next_monday(), 10)})).json()
    assert from_tower["assumptions"]["start_label"] == "location"
    assert from_tower["stops"][0]["place"]["slug"] == "tower"  # closest, and it closes first


async def test_pace_changes_visit_time(db: AsyncSession, town: dict[str, Any]) -> None:
    quick = (
        await plan(db, {"minutes": 240, "categories": ["museums"], "pace": "quick", "start_at": at(next_monday(), 10)})
    ).json()
    relaxed = (
        await plan(
            db, {"minutes": 240, "categories": ["museums"], "pace": "relaxed", "start_at": at(next_monday(), 10)}
        )
    ).json()
    assert quick["stops"][0]["visit_minutes"] == 45
    assert relaxed["stops"][0]["visit_minutes"] == 78


async def test_language_and_demo_warning(db: AsyncSession, town: dict[str, Any]) -> None:
    town["bridge"].is_demo = True
    await db.flush()
    result = (await plan(db, {"minutes": 240, "lang": "sq", "start_at": at(next_monday(), 10)})).json()
    assert {s["place"]["name"] for s in result["stops"]} == {"Ura", "Muzeu", "Kulla"}
    assert result["stops"][0]["place"]["category"] in {"Trashëgimi", "Muze"}
    assert "demo_content" in result["warnings"]


async def test_nothing_fits(db: AsyncSession, town: dict[str, Any]) -> None:
    result = (await plan(db, {"minutes": 30, "categories": ["museums"], "start_at": at(next_monday(), 16, 50)})).json()
    assert result["stops"] == []
    assert result["warnings"] == ["no_stops", "start_point_approximate"]
    assert result["used_minutes"] == 0


@pytest.mark.parametrize(
    ("body", "status", "code"),
    [
        ({"minutes": 20}, 422, "validation_error"),
        ({"minutes": 120, "start_at": "2020-01-01T10:00:00+01:00"}, 422, "start_time_in_past"),
        ({"minutes": 120, "start_at": at(date.today() + timedelta(days=90), 10)}, 422, "start_time_too_far"),
        ({"minutes": 120, "start_at": "2099-01-01T10:00:00"}, 422, "start_time_needs_timezone"),
        ({"minutes": 120, "start": {"type": "place", "slug": "nowhere"}}, 404, "place_not_found"),
        ({"minutes": 120, "pace": "sprint"}, 422, "validation_error"),
        ({"minutes": 120, "mode": "driving"}, 422, "validation_error"),
    ],
)
async def test_input_validation(
    db: AsyncSession, town: dict[str, Any], body: dict[str, Any], status: int, code: str
) -> None:
    response = await plan(db, body)
    assert response.status_code == status
    assert response.json()["error"]["code"] == code


async def test_default_start_time_is_now_rounded_up(db: AsyncSession, town: dict[str, Any]) -> None:
    result = (await plan(db, {"minutes": 60})).json()
    start = datetime.fromisoformat(result["start_at"])
    assert start.minute % 5 == 0
    assert timedelta(0) <= start - datetime.now(TZ).replace(second=0, microsecond=0) < timedelta(minutes=5)


# --- travel time import -----------------------------------------------------------------------------------------


def test_import_rejects_bad_rows(tmp_path: Path) -> None:
    for content, message in [
        ("from,to\na,b\n", "Missing CSV columns"),
        ("from_slug,to_slug,minutes,meters\na,b,x,1\n", "must be numbers"),
        ("from_slug,to_slug,minutes,meters\na,b,0,100\n", "implausible"),
        ("from_slug,to_slug,minutes,meters\na,a,5,100\n", "own destination"),
    ]:
        path = tmp_path / "t.csv"
        path.write_text(content, encoding="utf-8")
        with pytest.raises(SystemExit, match=message):
            importer.read_rows(path)


async def test_import_symmetric_and_unknown_slugs(
    db: AsyncSession, town: dict[str, Any], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from contextlib import asynccontextmanager

    from sqlalchemy import select

    @asynccontextmanager
    async def session():  # type: ignore[no-untyped-def]
        yield db

    monkeypatch.setattr(importer, "get_sessionmaker", lambda: session)
    path = tmp_path / "walk.csv"
    path.write_text("from_slug,to_slug,minutes,meters\nbridge,museum,6.5,470\n", encoding="utf-8")
    assert (
        await importer.import_rows(importer.read_rows(path), source="survey-2026", symmetric=True, dry_run=False) == 2
    )
    rows = (await db.scalars(select(PlaceTravelTime))).all()
    assert sorted((r.duration_seconds, r.distance_meters, r.source) for r in rows) == [(390, 470, "survey-2026")] * 2

    path.write_text("from_slug,to_slug,minutes,meters\nbridge,ghost,5,100\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="Unknown place slugs: ghost"):
        await importer.import_rows(importer.read_rows(path), source="x", symmetric=False, dry_run=True)
