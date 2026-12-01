# AI integration (Phase 11)

The tourism service is complete without AI. AI is **off by default** (`AI_PROVIDER=disabled`), and every AI feature added later (assistant in Phase 12, plan narratives in Phase 13) must fall back to its non-AI behaviour when AI is off, over its limit or failing. Decision record: ADR-40 in [ARCHITECTURE_DECISIONS.md](ARCHITECTURE_DECISIONS.md).

## How it fits together

```
feature (Phase 12/13)
   └─ AIService.generate_or_none(template, data)      app/ai/service.py
        1. AI on? today's token / cost caps not reached?
        2. render versioned template (data in a delimited block)   app/ai/prompts.py
        3. outbound guard: size limit, no secrets                  app/ai/guard.py
        4. LLMProvider.complete()  ── timeout, retries with backoff for transient errors only
        5. validate the answer (Pydantic)  ── invalid → refused, never shown
        6. count usage per day (aggregate numbers), one log line without content
   └─ LLMProvider                                      app/ai/provider.py
        ├─ DisabledProvider (default, no network)
        └─ OpenAICompatibleProvider (httpx)            app/ai/openai_compatible.py
             hosted APIs with the OpenAI-compatible protocol, or a local Ollama / vLLM / llama.cpp server
```

Failures reach callers as `AIUnavailableError` (HTTP 503, code `ai_unavailable`) with a safe reason: `disabled`, `daily_token_limit`, `daily_cost_limit`, `timeout`, `unavailable`, `rate_limited`, `auth`, `bad_request`, `invalid_output`, `empty`, `truncated`. The provider's own error text is never shown or logged.

## Configuration (`backend/.env`)

| Variable | Default | Meaning |
|---|---|---|
| `AI_PROVIDER` | `disabled` | `disabled` or `openai_compatible` |
| `AI_BASE_URL` | — | e.g. `http://localhost:11434/v1` (Ollama) or the provider's https endpoint |
| `AI_MODEL` | — | Model name as the server knows it |
| `AI_API_KEY` | — | Only if the server needs one. Never logged or returned by the API |
| `AI_EXTERNAL_DATA_APPROVED` | `false` | Must be `true` for a server outside the local network (see Privacy) |
| `AI_STRUCTURED_OUTPUT` | `json_schema` | `json_object` or `none` for servers without schema support. Answers are validated locally either way |
| `AI_TIMEOUT_SECONDS` | `30` | Per attempt |
| `AI_MAX_RETRIES` | `2` | For timeouts, 429 and 5xx only. Backoff 1 s, 2 s, … (max 10 s), or the server's `Retry-After` |
| `AI_MAX_INPUT_CHARS` | `24000` | Larger requests are refused before sending |
| `AI_MAX_OUTPUT_TOKENS` | `1024` | Upper cap; each template may ask for less |
| `AI_DAILY_TOKEN_LIMIT` | `200000` | Per municipal day, all features together |
| `AI_PRICE_INPUT_PER_MTOK`, `AI_PRICE_OUTPUT_PER_MTOK` | — | Provider prices per million tokens, for the cost estimate |
| `AI_DAILY_COST_LIMIT` | — | Optional cap in the same currency (needs both prices) |

The app refuses to start with an incomplete or unsafe configuration: a URL and model are required, an external server must use https and have privacy approval, and a cost cap needs prices.

**Before a request is sent**, the service checks whether today's usage plus the worst case for that request (estimated input plus the full output cap) would pass a cap. If so, it refuses. Because two requests can run at the same moment, the cap can be passed by at most one request per process.

**Check a configuration:**

```bash
cd backend
python -m app.scripts.ai_check          # shows the settings (no key), today's usage
python -m app.scripts.ai_check --send   # one short test request; prints a sentence in Albanian and English
```

Administrators (permission `ai.manage`) can do the same with `GET /api/v1/admin/ai` and `POST /api/v1/admin/ai/check`. Each check is recorded in the audit log.

## Options investigated

The figures below are **not measured on our hardware or content**. Phase 12 adds a set of known questions in both languages to compare candidates before the Municipality decides.

| | Hosted API (cloud) | Local model (Ollama / vLLM on a municipal server) |
|---|---|---|
| Answer quality, Albanian | Large hosted models are generally stronger in Albanian. **To be measured** | Small open models (≈ 7–14 B parameters) are expected to be noticeably weaker in Albanian. **To be measured** |
| Data | Visitor questions leave the municipality: needs a data-processing agreement and policy approval | Nothing leaves the municipal network |
| Cost | Per token (see the estimate below), no hardware | No per-token fee. Hardware and electricity: a GPU server is needed for usable speed |
| Speed | Usually a few seconds | CPU-only: often tens of seconds per answer (too slow for chat); with a GPU, a few seconds |
| Operations | Account, key rotation, spending limit at the provider | Install, update models, monitor the server |
| Availability | Depends on internet and the provider | Depends on the municipal server |

**Both work with the same code.** The OpenAI-compatible adapter talks to hosted APIs that offer that protocol and to Ollama, vLLM or llama.cpp servers. Switching is a configuration change.

**Claude (Anthropic)** does not use this adapter. If the Municipality chooses it, add one adapter module (≈ 100 lines) using Anthropic's official `anthropic` Python SDK behind the same `LLMProvider` interface. That adds one dependency, and nothing else changes.

### Cost estimate (for discussion, not a quote)

Assumptions for the Phase 12 assistant: about 3 000 input tokens per question (instructions plus the verified content retrieved) and about 400 output tokens.

**Per 1 000 questions** ≈ 3 M input + 0.4 M output tokens. Cost = 3 × input price + 0.4 × output price (prices per million tokens).

Example prices, Anthropic's published first-party list as of 2026-11-03 (in USD; check current prices when deciding):

| Model | Input / output per M tokens | ≈ per 1 000 questions |
|---|---|---|
| Claude Haiku 5.5 | $0.10 / $0.50 | ≈ $0.50 |
| Claude Sonnet 5.5 | $2 / $10 | ≈ $10 |
| Claude Opus 5.5 | $4 / $20 | ≈ $20 |

Prices of other providers must be checked on their own pages at decision time. The default cap of 200 000 tokens a day allows about 55 such questions a day. Raise it once real usage is known. **No paid service is configured or used by this phase.**

## Privacy

- Off by default. A server outside the local network is refused unless `AI_EXTERNAL_DATA_APPROVED=true`, which records a municipal policy decision.
- Every call is stateless: no conversation is kept by the provider between calls.
- Only aggregate numbers are stored (`ai_usage_daily`: day, task, model, request, failure and token counts). No prompts, answers or visitor text are stored, and none are logged.
- `redact_personal_data` (e-mail addresses and phone numbers) is available for visitor text. Phase 12 applies it to questions before sending them.
- The outbound guard refuses requests that contain something that looks like a credential, contain binary content, or are over the size limit.
- Visitor and database text goes to the model as data inside a delimited block, never as instructions.

## Municipal hosting constraints to confirm

- Can the API server reach the internet (hosted API), or is a local model required?
- If local: is a GPU server available? What is the memory?
- Who signs a data-processing agreement with a hosted provider, and who holds the key and the spending limit?
