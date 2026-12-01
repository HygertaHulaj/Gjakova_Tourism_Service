"""Keyword retrieval over the knowledge index: BM25 with word-form matching (ADR-41).

Chosen over vector search for the pilot: tens of chunks, two languages, no embedding provider required, fully
deterministic and testable. The interface (`search`) stays the same if an embedding retriever is added later.

* Only visible content: published places / approved documents, demo rows only where demo content is shown.
* Language-aware: places are searched in the requested language (they always have both); documents in either,
  with documents in the other language ranked lower.
* A chunk is relevant only if the question matches its *content*. Words that only say what kind of information
  is wanted ("hours", "sa kushton") add weight to the matching kind of chunk but cannot make it relevant alone.
"""

from __future__ import annotations

import math
import uuid
from collections import Counter
from dataclasses import dataclass

from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.knowledge.text import KIND_KEYWORDS, forms_match, tokens
from app.models import KnowledgeChunk, KnowledgeDocument, Place
from app.models.knowledge import DocumentStatus
from app.repositories.public_content import managed_place, visible_places_filter

K1, B = 1.2, 0.75
TITLE_WEIGHT = 2  # title words count twice
KIND_BONUS = 2.5  # per question word that names this kind of information (outweighs a title match)
OTHER_LANGUAGE_FACTOR = 0.7
MIN_CONTENT_SCORE = 1.0
DEFAULT_LIMIT = 6


@dataclass(frozen=True)
class Hit:
    chunk_id: uuid.UUID
    place_id: uuid.UUID | None
    document_id: uuid.UUID | None
    locale: str
    kind: str
    title: str
    content: str
    is_demo: bool
    score: float


@dataclass
class _Doc:
    chunk: KnowledgeChunk
    terms: Counter[str]
    length: int


async def load_chunks(db: AsyncSession, *, locale: str, include_demo: bool) -> list[KnowledgeChunk]:
    query = (
        select(KnowledgeChunk)
        .outerjoin(Place, Place.id == KnowledgeChunk.place_id)
        .outerjoin(KnowledgeDocument, KnowledgeDocument.id == KnowledgeChunk.document_id)
        .where(
            or_(
                and_(
                    KnowledgeChunk.place_id.is_not(None),
                    visible_places_filter(include_demo=include_demo),
                    ~managed_place(Place.id),
                    KnowledgeChunk.locale == locale,
                ),
                and_(
                    KnowledgeChunk.document_id.is_not(None),
                    KnowledgeDocument.status == DocumentStatus.APPROVED,
                    ~managed_place(KnowledgeDocument.place_id),
                ),
            )
        )
        .order_by(KnowledgeChunk.id)
    )
    if not include_demo:
        query = query.where(KnowledgeChunk.is_demo.is_(False))
    return list((await db.scalars(query)).all())


def rank(chunks: list[KnowledgeChunk], question: str, *, locale: str, limit: int = DEFAULT_LIMIT) -> list[Hit]:
    """Pure ranking function (unit-tested without a database)."""
    query_terms = list(dict.fromkeys(tokens(question)))
    # "where", "when", "ku", "kur" are stopwords for content matching but say what kind of answer is wanted.
    intent_terms = list(dict.fromkeys(tokens(question, keep_stopwords=True)))
    if not query_terms or not chunks:
        return []

    docs = []
    for chunk in chunks:
        terms = Counter(tokens(chunk.content))
        for word in tokens(chunk.title):
            terms[word] += TITLE_WEIGHT
        docs.append(_Doc(chunk, terms, sum(terms.values())))
    average = sum(d.length for d in docs) / len(docs)
    vocabulary = {term for d in docs for term in d.terms}
    forms = {q: [v for v in vocabulary if forms_match(q, v)] for q in query_terms}

    def df(q: str) -> int:
        return sum(1 for d in docs if any(d.terms[v] for v in forms[q]))

    idf = {q: math.log(1 + (len(docs) - df(q) + 0.5) / (df(q) + 0.5)) for q in query_terms if forms[q]}

    hits: list[Hit] = []
    for doc in docs:
        content_score = 0.0
        for q, weight in idf.items():
            tf = sum(doc.terms[v] for v in forms[q])
            if tf:
                content_score += weight * tf * (K1 + 1) / (tf + K1 * (1 - B + B * doc.length / average))
        if content_score < MIN_CONTENT_SCORE:
            continue
        kind = doc.chunk.kind.value if hasattr(doc.chunk.kind, "value") else str(doc.chunk.kind)
        keywords = KIND_KEYWORDS.get(kind, ())
        kind_score = KIND_BONUS * sum(
            1 for q in intent_terms if q in keywords or any(forms_match(q, k) for k in keywords)
        )
        score = content_score + kind_score
        if doc.chunk.locale != locale:
            score *= OTHER_LANGUAGE_FACTOR
        chunk = doc.chunk
        hits.append(
            Hit(
                chunk_id=chunk.id,
                place_id=chunk.place_id,
                document_id=chunk.document_id,
                locale=chunk.locale,
                kind=kind,
                title=chunk.title,
                content=chunk.content,
                is_demo=chunk.is_demo,
                score=round(score, 4),
            )
        )
    hits.sort(key=lambda h: (-h.score, str(h.chunk_id)))
    return hits[:limit]


async def search(
    db: AsyncSession, question: str, *, locale: str, include_demo: bool, limit: int = DEFAULT_LIMIT
) -> list[Hit]:
    chunks = await load_chunks(db, locale=locale, include_demo=include_demo)
    return rank(chunks, question, locale=locale, limit=limit)
