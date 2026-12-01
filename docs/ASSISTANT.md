# Visitor assistant and verified knowledge (Phase 12)

Visitors ask a question in Albanian or English at `/sq/ask` or `/en/ask` and get one of three results:
- a short **answer written from verified sources**, which needs AI to be configured and passes the server's checks;
- the **verified sources** that match the question;
- a plain statement that **no verified information** exists.

Every result lists its sources with links, so visitors can check. Decision record: ADR-41.

## Simple retrieval vs. vector RAG: what we chose for the 5-site pilot

| | Keyword retrieval over verified content (chosen) | Vector RAG (embeddings + pgvector) |
|---|---|---|
| Content size it suits | Tens to a few thousand text parts | Thousands and more, varied wording |
| Needs | Nothing extra | An embedding model (provider or local), the pgvector extension, re-embedding on every change |
| Albanian | Word-form matching (muze/muzeu/muzeun) without a dictionary | Depends on the embedding model's Albanian. Unmeasured |
| Determinism and tests | Same question gives the same sources; exact tests | Scores shift with the model version |
| Works with AI off | Yes (verified sources are shown) | Retrieval itself needs the embedding model |
| Paraphrases ("hotel room" vs. a museum's "rooms") | Weak: can show unrelated pages, labelled as "possibly related" | Better |
| Cost | None | An embedding call per question and per content change |

For 5 places plus a few documents, vector RAG would add a dependency (an embedding provider, not yet chosen) and complexity, and the keyword approach already finds the right source for every answerable question in the evaluation set (below).

The retrieval interface (`app/knowledge/retrieval.search`) stays the same if an embedding retriever is added later. Revisit when there are more than about 50 places or many long documents, or when the evaluation shows paraphrase misses.

## How an answer is produced

1. **Search** (`app/knowledge/retrieval.py`). BM25 over the index of published places and approved documents.
   - Places are searched in the question's language. Documents are searched in both languages, with the other language ranked lower.
   - A part of the index counts as relevant only if the question matches its **content**. Words that only describe the kind of information wanted ("when", "how much", "orari", "sa kushton") boost the matching part, but cannot make it relevant on their own.
   - Nothing relevant → "no verified information", and **no AI call**.
2. **Answer** (`app/knowledge/assistant.py`), only when AI is configured.
   - The model receives the question (e-mail addresses and phone numbers redacted) and up to 6 sources, under rules: use only these sources; translate words, never numbers; at most 120 words.
   - The answer is shown **only if** it cites given sources and **every number in it (time, price, year, phone digits) appears in those sources**. Otherwise the verified sources are shown instead.
3. **Fallbacks:** with AI off, over its daily limit, failing, saying "not in the sources", or giving an answer that fails the checks, the visitor sees the matching verified sources and a sentence explaining why.

## What the index contains (`app/knowledge/indexer.py`)

- **Published places, in each language:**
  - a description part;
  - a history part, if the place has history text;
  - a "practical information" part, built from the structured fields: weekly hours, entry price and price notes, address, wheelchair access, typical visit time, phone, e-mail, website. Facts are copied word for word.
  - Special closures are not indexed (they change with time). The practical part tells visitors to check the place page.
- **Approved knowledge documents**, split at `#` headings and paragraphs (about 900 characters per part).
- **Freshness:** editing, changing hours, publishing, unpublishing or archiving a place, and approving, editing or archiving a document, all reindex in the same transaction. To rebuild everything (after a restore or a direct database import):

```bash
cd backend
python -m app.scripts.reindex_knowledge
```

## Knowledge documents (admin: Knowledge)

For verified information beyond place pages: festival programmes, practical tips, leaflets.

- Editors (`places.edit`) write or paste the text, or import a `.txt` / `.md` file; the extracted text is shown for checking and is never published directly. **PDF import** needs the `pypdf` package, which is not installed yet (awaiting approval as a new dependency). Until then, copy the text from the PDF.
- Each document has a language and a **source label** (shown to visitors with every answer that uses it), plus an optional link and related place.
- An approver (`places.review`) who neither wrote nor last edited the document approves it. Only then can the assistant use it. Editing an approved document takes it out until it is approved again. Archiving removes it.
- **Test the search** on the same page: shows what the assistant would find for a question, with scores, without AI.

## Known-questions evaluation

`backend/app/knowledge/eval_dataset.json` holds **fictional** test content: 5 invented places (Moon Fortress, Glass Museum, Pine Bridge, Weavers' Workshop, Hill Mosque) and 1 invented festival leaflet. It has 25 questions: 18 answerable (each with the expected source and facts) and 7 that must not be answered (weather, hotel prices, car rental, taxis, a prompt-injection attempt). None of it is real Gjakova information.

```bash
cd backend
python -m app.scripts.assistant_eval          # retrieval only, no AI
python -m app.scripts.assistant_eval --send   # also asks the configured AI (~25 requests)
```

The fictional data is written inside a transaction that is always rolled back.

**Result (2026-11-14, retrieval only): 23 of 25.**
- All 18 answerable questions find the right source, and that source contains the expected facts. This includes an Albanian question finding the English-only leaflet.
- 5 of 7 unanswerable questions correctly get "no verified information".
- The 2 misses are "How much does a hotel room cost?" in English and Albanian. They match the fictional museum's "three rooms". Visitors see those pages labelled "may be related", never as an answer. With AI on, the model's "not in the sources" verdict is the expected outcome; this is covered by tests with a scripted model.

**Not yet measured:** the answer quality of any real model, Albanian quality in particular. That needs a working provider: run `assistant_eval --send`.

## Privacy

- Questions are not stored and not logged. Logs record only the result type and the number of sources.
- E-mail addresses and phone numbers in a question are redacted before it reaches a provider.
- No AI request is made when nothing relevant is found.
- Rate limit: 6 questions per minute per visitor address (`ASSISTANT_QUESTIONS_PER_IP_PER_MINUTE`). The AI daily caps (ADR-40) apply on top.
- Demo and fictional content follows the same visibility rules as everywhere else: it is never shown in production.
