"""Visitor assistant: answers only from verified content, or says it cannot (ADR-41).

1. Retrieve matching chunks (keyword search, no AI). Nothing relevant → "no verified information", and no AI
   call at all, so off-topic questions cost nothing and cannot produce invented answers.
2. With AI available: the model writes a short answer from those sources only. The answer is accepted only if
   * it cites at least one of the given sources and no others, and
   * every number in it (times, prices, years, phone digits) appears in the sources it cites.
   Otherwise, or with AI off/over its limit/failing: the matching verified sources are shown instead.
3. Every response lists its sources with links to the place pages, so visitors can check.

The question is never stored or logged. Personal data in it is redacted before it reaches a provider.
"""

from __future__ import annotations

import logging
import re
import uuid
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Literal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.guard import redact_personal_data
from app.ai.prompts import ASSISTANT_ANSWER, AssistantReply
from app.ai.service import AIService
from app.knowledge.retrieval import Hit, search
from app.models import KnowledgeDocument, Place, PlaceTranslation

logger = logging.getLogger("stacknova.assistant")

Mode = Literal["ai", "search", "none"]
Notice = Literal["ai_off", "ai_unavailable", "not_in_sources", "unverified_answer"]
SNIPPET_CHARS = 320
_NUMBER = re.compile(r"(?<![A-Za-z])\d+(?:[.,:]\d+)*")
_SOURCE_MARK = re.compile(r"\s*\[S\d+\]")


@dataclass(frozen=True)
class Source:
    id: str  # "S1", "S2", ... as given to the model
    type: Literal["place", "document"]
    title: str
    place_slug: str | None
    place_name: str | None
    source_label: str | None  # documents: where the information comes from
    source_url: str | None
    snippet: str
    locale: str
    is_demo: bool
    content: str  # full chunk text (sent to the model; not returned to visitors)


@dataclass(frozen=True)
class AssistantAnswer:
    mode: Mode
    answer: str | None
    sources: list[Source]
    notice: Notice | None


# --- number check -------------------------------------------------------------------------------------------


def number_forms(token: str) -> set[str]:
    """Equivalent spellings: "09:00" = "9:00" = "09.00"; "2.00" = "2,00" = "2"; "2.50" = "2.5"."""
    forms = {token}
    if ":" in token or (token.count(".") == 1 and len(token.split(".")[1]) == 2):
        hours, _, minutes = token.replace(".", ":").partition(":")
        if hours.isdigit() and minutes.isdigit() and int(hours) <= 24:
            forms.add(f"{int(hours)}:{minutes}")
    decimal_text = token.replace(",", ".")
    if decimal_text.count(".") <= 1:
        try:
            value = Decimal(decimal_text)
        except InvalidOperation:
            pass
        else:
            forms.add(format(value.normalize(), "f"))
    return forms


def numbers_in(text: str) -> list[str]:
    return _NUMBER.findall(text)


def unsupported_numbers(answer: str, sources: list[Source]) -> list[str]:
    allowed: set[str] = set()
    for source in sources:
        for token in numbers_in(f"{source.title} {source.content}"):
            allowed |= number_forms(token)
    return [token for token in numbers_in(answer) if not number_forms(token) & allowed]


# --- service ------------------------------------------------------------------------------------------------


class AssistantService:
    def __init__(self, db: AsyncSession, ai: AIService, *, include_demo: bool) -> None:
        self.db = db
        self.ai = ai
        self.include_demo = include_demo

    async def ask(self, question: str, locale: str) -> AssistantAnswer:
        question = " ".join(question.split())
        hits = await search(self.db, question, locale=locale, include_demo=self.include_demo)
        if not hits:
            self._log("none", 0)
            return AssistantAnswer(mode="none", answer=None, sources=[], notice=None)
        sources = await self._sources(hits, locale)

        if not self.ai.enabled:
            self._log("search", len(sources), reason="ai_off")
            return AssistantAnswer(mode="search", answer=None, sources=sources, notice="ai_off")

        data = {
            "language": locale,
            "question": redact_personal_data(question),
            "sources": [{"id": s.id, "title": s.title, "text": s.content} for s in sources],
        }
        generation = await self.ai.generate_or_none(ASSISTANT_ANSWER, data)
        if generation is None:
            self._log("search", len(sources), reason="ai_unavailable")
            return AssistantAnswer(mode="search", answer=None, sources=sources, notice="ai_unavailable")

        reply: AssistantReply = generation.output
        if reply.unanswerable:
            self._log("search", len(sources), reason="not_in_sources")
            return AssistantAnswer(mode="search", answer=None, sources=sources, notice="not_in_sources")

        by_id = {s.id: s for s in sources}
        cited_ids = list(dict.fromkeys(reply.sources))
        answer = _SOURCE_MARK.sub("", reply.answer).strip()
        problem = None
        if not cited_ids or any(i not in by_id for i in cited_ids):
            problem = "bad_citation"
        elif unsupported_numbers(answer, [by_id[i] for i in cited_ids]):
            problem = "unsupported_number"
        if problem:
            self._log("search", len(sources), reason=problem)
            return AssistantAnswer(mode="search", answer=None, sources=sources, notice="unverified_answer")

        cited = [by_id[i] for i in cited_ids]
        self._log("ai", len(cited))
        return AssistantAnswer(mode="ai", answer=answer, sources=cited, notice=None)

    async def _sources(self, hits: list[Hit], locale: str) -> list[Source]:
        place_ids = {h.place_id for h in hits if h.place_id}
        doc_ids = {h.document_id for h in hits if h.document_id}
        places: dict[uuid.UUID, tuple[str, str]] = {}
        if place_ids:
            rows = await self.db.execute(
                select(Place.id, Place.slug, PlaceTranslation.name)
                .join(PlaceTranslation, PlaceTranslation.place_id == Place.id)
                .where(Place.id.in_(place_ids), PlaceTranslation.locale == locale)
            )
            places = {pid: (slug, name) for pid, slug, name in rows}
        documents: dict[uuid.UUID, KnowledgeDocument] = {}
        if doc_ids:
            documents = {
                d.id: d
                for d in await self.db.scalars(select(KnowledgeDocument).where(KnowledgeDocument.id.in_(doc_ids)))
            }
            linked = {d.place_id for d in documents.values() if d.place_id} - set(places)
            if linked:
                rows = await self.db.execute(
                    select(Place.id, Place.slug, PlaceTranslation.name)
                    .join(PlaceTranslation, PlaceTranslation.place_id == Place.id)
                    .where(Place.id.in_(linked), PlaceTranslation.locale == locale)
                    .where(Place.status == "published")
                )
                places |= {pid: (slug, name) for pid, slug, name in rows}

        sources: list[Source] = []
        for index, hit in enumerate(hits, start=1):
            document = documents.get(hit.document_id) if hit.document_id else None
            place_id = hit.place_id or (document.place_id if document else None)
            slug, name = places.get(place_id, (None, None)) if place_id else (None, None)
            snippet = (
                hit.content
                if len(hit.content) <= SNIPPET_CHARS
                else hit.content[:SNIPPET_CHARS].rsplit(" ", 1)[0] + "…"
            )
            sources.append(
                Source(
                    id=f"S{index}",
                    type="document" if document else "place",
                    title=hit.title,
                    place_slug=slug,
                    place_name=name,
                    source_label=document.source_label if document else None,
                    source_url=document.source_url if document else None,
                    snippet=snippet,
                    locale=hit.locale,
                    is_demo=hit.is_demo,
                    content=hit.content,
                )
            )
        return sources

    @staticmethod
    def _log(mode: str, sources: int, *, reason: str | None = None) -> None:
        # Never the question or the answer.
        logger.info("assistant_answer", extra={"mode": mode, "sources": sources, "reason": reason})
