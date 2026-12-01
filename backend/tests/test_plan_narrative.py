"""AI words around the deterministic plan (Phase 13): the plan never changes, unchecked text is never shown."""

import json
from typing import Any

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.prompts import NarrativeStop, PlanNarrative
from app.ai.provider import AIProviderError
from app.services.planner.narrative import NarrativeCache, check_narrative
from tests.api_helpers import api_client
from tests.fakes import FakeProvider, ok
from tests.test_planner_api import at, next_monday, town  # noqa: F401  (town is a fixture)

LOCAL_AI = {"ai_provider": "openai_compatible", "ai_base_url": "http://localhost:11434/v1", "ai_model": "test-model"}
NARRATIVE = "/api/v1/public/plan/narrative"


def body() -> dict[str, Any]:
    return {"minutes": 240, "start_at": at(next_monday(), 10)}


def story(slugs: list[str], intro: str = "A calm morning walk through the centre.", **texts: str) -> Any:
    reply = {
        "intro": intro,
        "stops": [{"slug": s, "text": texts.get(s.replace("-", "_"), f"A short stop at {s}.")} for s in slugs],
        "closing": "Enjoy the rest of your day.",
    }
    return ok(json.dumps(reply))


async def plan_slugs(db: AsyncSession) -> list[str]:
    async with api_client(db) as client:
        result = (await client.post("/api/v1/public/plan", params={"lang": "en"}, json=body())).json()
    return [s["place"]["slug"] for s in result["stops"]]


# --- pure checks ------------------------------------------------------------------------------------------------


def narrative(slugs: list[str], text: str = "Nice.") -> PlanNarrative:
    return PlanNarrative(intro="Hello.", stops=[NarrativeStop(slug=s, text=text) for s in slugs], closing="Bye.")


DATA = json.dumps({"stops": [{"slug": "a", "visit_from": "10:05", "walk_minutes": 7}, {"slug": "b"}]})


@pytest.mark.parametrize(
    ("reply", "problem"),
    [
        (narrative(["a", "b"]), None),
        (narrative(["a", "b"], "Arrive at 10:05 after a 7 minute walk."), None),
        (narrative(["b", "a"]), "stops_mismatch"),  # reordered
        (narrative(["a"]), "stops_mismatch"),  # dropped
        (narrative(["a", "b", "c"]), "stops_mismatch"),  # added destination
        (narrative(["a", "b"], "Open until 19:00."), "unsupported_number"),
        (narrative(["a", "b"], "Entry is 4 EUR."), "unsupported_number"),
        (narrative(["a", "b"], "Then try the Old Mill nearby."), "other_place"),
        (narrative(["a", "b"], "See https://example.org"), "link"),
        (narrative(["a", "b"], "   "), "empty_text"),
    ],
)
def test_checks(reply: PlanNarrative, problem: str | None) -> None:
    assert check_narrative(reply, slugs=["a", "b"], data_text=DATA, other_names=["Old Mill", "Ura"]) == problem


def test_cache_expires_and_evicts() -> None:
    cache = NarrativeCache(size=2, seconds=60)
    from app.services.planner.narrative import Narrative

    item = Narrative("i", [("a", "t")], "c")
    cache.put("x", item)
    cache.put("y", item)
    cache.put("z", item)
    assert cache.get("x") is None and cache.get("z") is item
    expired = NarrativeCache(size=2, seconds=-1)
    expired.put("x", item)
    assert expired.get("x") is None


# --- endpoint ----------------------------------------------------------------------------------------------------


async def test_accepted_narrative_belongs_to_the_unchanged_plan(db: AsyncSession, town: dict[str, Any]) -> None:  # noqa: F811
    slugs = await plan_slugs(db)
    assert len(slugs) == 3
    provider = FakeProvider(story(slugs, intro="A morning walk from 10:00 with three stops."))
    async with api_client(db, llm=provider, **LOCAL_AI) as client:
        response = await client.post(NARRATIVE, params={"lang": "en"}, json=body())
    result = response.json()
    assert response.status_code == 200 and response.headers["cache-control"] == "no-store"
    assert [s["place"]["slug"] for s in result["plan"]["stops"]] == slugs  # same deterministic plan
    assert result["notice"] is None
    assert result["narrative"]["intro"] == "A morning walk from 10:00 with three stops."
    assert [s["slug"] for s in result["narrative"]["stops"]] == slugs

    sent = json.loads(provider.calls[0].messages[1].content.removeprefix("<data>\n").removesuffix("\n</data>"))
    assert [s["slug"] for s in sent["stops"]] == slugs
    assert sent["language"] == "en" and sent["interests"] == ["everything"] and sent["starts_at"] == "10:00"
    assert all({"visit_from", "visit_until", "walk_minutes", "description"} <= set(s) for s in sent["stops"])
    assert "excluded" not in sent  # places outside the plan are never offered to the model


@pytest.mark.parametrize(
    ("mutate", "notice"),
    [
        (lambda slugs: story(list(reversed(slugs))), "unverified"),  # tries to reorder
        (lambda slugs: story([*slugs, "far"]), "unverified"),  # tries to add a destination
        (lambda slugs: story(slugs, intro="Start at 08:30 sharp."), "unverified"),  # invented time
        (lambda slugs: story(slugs, intro="Do not miss the Tuesday only market."), "unverified"),  # names another place
        (lambda slugs: AIProviderError("timeout"), "ai_unavailable"),
    ],
)
async def test_unchecked_text_is_never_shown(db: AsyncSession, town: dict[str, Any], mutate: Any, notice: str) -> None:  # noqa: F811
    slugs = await plan_slugs(db)
    step = mutate(slugs)
    script = [step] * 3 if isinstance(step, AIProviderError) else [step]  # timeouts are retried
    async with api_client(db, llm=FakeProvider(*script), **LOCAL_AI) as client:
        result = (await client.post(NARRATIVE, params={"lang": "en"}, json=body())).json()
    assert result["narrative"] is None and result["notice"] == notice
    assert [s["place"]["slug"] for s in result["plan"]["stops"]] == slugs  # the plan is still returned


async def test_same_plan_is_described_once(db: AsyncSession, town: dict[str, Any]) -> None:  # noqa: F811
    slugs = await plan_slugs(db)
    provider = FakeProvider(story(slugs), AIProviderError("bad_request"))
    async with api_client(db, llm=provider, **LOCAL_AI) as client:
        first = (await client.post(NARRATIVE, params={"lang": "en"}, json=body())).json()
        second = (await client.post(NARRATIVE, params={"lang": "en"}, json=body())).json()
        assert first["narrative"] == second["narrative"] and len(provider.calls) == 1  # cached
        albanian = (await client.post(NARRATIVE, params={"lang": "sq"}, json=body())).json()
    assert albanian["notice"] == "ai_unavailable" and len(provider.calls) == 2  # another language: a new request


async def test_ai_off_and_empty_plans(db: AsyncSession, town: dict[str, Any]) -> None:  # noqa: F811
    async with api_client(db) as client:
        off = (await client.post(NARRATIVE, params={"lang": "en"}, json=body())).json()
        features = await client.get("/api/v1/public/features")
    assert off["notice"] == "ai_off" and off["narrative"] is None and len(off["plan"]["stops"]) == 3
    assert features.json() == {"ai": False}

    provider = FakeProvider()
    late = {"minutes": 30, "categories": ["museums"], "start_at": at(next_monday(), 23)}
    async with api_client(db, llm=provider, **LOCAL_AI) as client:
        empty = (await client.post(NARRATIVE, params={"lang": "en"}, json=late)).json()
        assert (await client.get("/api/v1/public/features")).json() == {"ai": True}
    assert empty["notice"] == "no_stops" and provider.calls == []


async def test_shares_the_ai_rate_limit(db: AsyncSession, town: dict[str, Any]) -> None:  # noqa: F811
    async with api_client(db, assistant_questions_per_ip_per_minute=2) as client:
        await client.post(NARRATIVE, params={"lang": "en"}, json=body())
        await client.post("/api/v1/public/assistant", json={"question": "Where is the bridge?"})
        limited = await client.post(NARRATIVE, params={"lang": "en"}, json=body())
    assert limited.status_code == 429 and "retry-after" in limited.headers
