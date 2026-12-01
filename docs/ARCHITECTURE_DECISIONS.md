# Architecture Decision Record

Format: each decision has a status (Proposed / Accepted / Superseded), the context, the decision and its consequences. ADR-1 to ADR-15 come from the Phase 0 review ([PHASE_0_ARCHITECTURE_REVIEW.md](PHASE_0_ARCHITECTURE_REVIEW.md) §3), which was approved on 2026-11-14. Decisions that depend on facts we don't have yet are marked *to confirm in phase N*.

| ADR | Decision | Status |
|---|---|---|
| 1 | Modular monolith: one FastAPI app + one Vue SPA + PostgreSQL behind nginx | Accepted |
| 2 | Async SQLAlchemy 2 + asyncpg + Alembic; UUID PKs, constraint naming convention, timestamp mixins | Accepted (implemented in Phase 2) |
| 3 | Errors use `{"error":{code,message,details}}`; success returns typed resources; lists use `Page[T]` | Accepted (Phase 3) |
| 4 | Staff-only auth: access + refresh tokens in httpOnly/Secure/SameSite=Lax cookies + CSRF double-submit; permission registry; roles admin/editor/approver; visitors never authenticate | Accepted (Phase 4) |
| 5 | Content workflow draft → in_review → published (+ archived); an approver can't approve their own change; sq + en required to publish; one published-content query path | Accepted (Phases 2, 6) |
| 6 | UI strings via vue-i18n with semantic keys; content via `place_translations`; locale-prefixed URLs; Albanian default | Accepted (vue-i18n in Phase 1, URL prefixes in Phase 5) |
| 7 | `StorageService` protocol with local volume storage; magic-byte validation; uuid filenames; WebP variants | Accepted (Phase 6) |
| 8 | QR codes encode stable `/q/<code>` short URLs; server-side SVG/PNG (segno); inactive codes show a friendly page | Accepted. **Production domain must be fixed before printing** |
| 9 | 3D via `<model-viewer>` with compressed GLB, poster fallback | Accepted. Confirmed in Phase 9, see ADR-38 |
| 10 | Leaflet; OSM public tiles in development only; production uses self-hosted PMTiles or a commercial tile provider | Accepted. See ADR-35 (production tile source: **awaiting municipal decision**) |
| 11 | Precomputed walking-time matrix stored in PostgreSQL; no runtime routing server | Accepted (*to confirm in Phase 10*) |
| 12 | Deterministic, stateless itinerary planner; no `itineraries` table in the MVP | Accepted |
| 13 | `LLMProvider` protocol; Disabled by default; OpenAI-compatible adapter (also covers Ollama); every AI feature degrades gracefully | Accepted (*provider/cost to confirm in Phase 11*) |
| 14 | Retrieval starts without vectors (full verified corpus + PostgreSQL full-text search); pgvector only if evaluation shows a need; pgvector image from day one | Accepted (*to confirm in Phase 12*) |
| 15 | Tooling: ruff + mypy + pytest; ESLint + Prettier + vue-tsc + Vitest; Playwright + axe; exact pins and lock files; gitleaks pre-commit | Accepted (implemented in Phase 1) |

---

## ADR-16 — Repository root is the project folder (Phase 1)

- **Context:** the Phase 0 plan showed a `stacknova-tourism/` folder. The workspace folder `Gjakova_Tourism_Service` was empty and exists only for this project.
- **Decision:** the git repository root is `Gjakova_Tourism_Service/`. It contains `backend/`, `frontend/`, `infrastructure/`, `scripts/` and `docs/` directly.
- **Consequences:** no extra nesting level. The repository can be renamed `stacknova-tourism` when it is pushed to a remote.

## ADR-17 — Python dependencies: exact pins in requirements files (Phase 1)

- **Context:** GrantFlow used unpinned `>=` ranges, so builds were not reproducible. `uv` is not installed on the team machine.
- **Decision:** `backend/requirements.txt` (runtime) and `requirements-dev.txt` (tools) pin exact versions of direct dependencies. Tool configuration lives in `backend/pyproject.toml`. The frontend uses `package-lock.json` (`npm ci`).
- **Consequences:** reproducible top-level versions. Transitive Python dependencies were locked in Phase 14 (`backend/requirements.lock.txt`, ADR-43).

## ADR-18 — API mounted at `/api/v1` in the backend itself (Phase 1)

- **Context:** GrantFlow mounted routes at `/` and relied on proxies stripping `/api`, so paths differed between direct and proxied access.
- **Decision:** FastAPI mounts all routes under `/api/v1`. Docs are at `/api/docs` and `/api/openapi.json`, disabled in production. The Vite proxy and (later) nginx forward `/api` unchanged.
- **Consequences:** identical URLs in development, tests and production. `/media` and `/q` stay free for nginx and the SPA.

## ADR-19 — Pre-commit hooks that work under Windows Application Control (Phase 1)

- **Context:** the team machine blocks executables that pre-commit downloads into its cache (the Go toolchain for gitleaks, and the git-lfs call used by `check-added-large-files`).
- **Decision:** use `gitleaks-docker` (needs Docker running), the official `ruff-pre-commit` hooks, and leave out `check-added-large-files`. `.gitignore` excludes large media and export types instead.
- **Consequences:** commits need Docker Desktop running for the secret scan. Machines with Go can switch to `id: gitleaks`.

## ADR-20 — Frontend toolchain versions (Phase 1)

- **Decision:** current major versions at project start: Vue 3.5, Vite 8, TypeScript 6, vue-router 5, Pinia 4, vue-i18n 11, Tailwind 4 (`@tailwindcss/vite`), ESLint 10 (flat config, `withVueTs`), Vitest 5.
- **Consequences:** these are newer than the versions in the reference repos (Vite 6/7, Pinia 2/3, vue-router 4), so GrantFlow/ArtizanE snippets may need API adjustments. Dev images use Node 22 LTS; local development used Node 26.

## ADR-21 — Translations in per-entity tables; locales open-ended (Phase 2)

- **Decision:** `place_translations` and `category_translations` with `UNIQUE(entity_id, locale)`. Locale is a VARCHAR with a format CHECK, not a fixed list. Supported and required locales live in code. Short media labels use per-locale JSONB.
- **Alternatives:** `name_sq`/`name_en` columns (simple but needs a migration per language and doubles every text column); one generic translations table (no FK integrity, awkward queries).
- **Consequences:** joins on every public read (negligible at this scale). Adding Serbian is a code change plus content, with no migration.

## ADR-22 — Enums as VARCHAR + CHECK, not native PostgreSQL enums (Phase 2)

- **Decision:** SQLAlchemy `Enum(native_enum=False, create_constraint=True)` storing the values, with named CHECK constraints.
- **Consequences:** the database still rejects invalid values (tested). Adding a value is a constraint swap instead of `ALTER TYPE`, which Alembic handles poorly.

## ADR-23 — Publication invariant split between database and services (Phase 2)

- **Decision:** the database guarantees `published ⇒ approved_at AND published_at`. Rules that depend on the acting user or on related rows (approver ≠ submitter, sq + en present, media rights confirmed) are enforced in the service layer and covered by tests in Phases 4 and 6.
- **Consequences:** a direct SQL edit could publish a place without translations. Admin access to the database is restricted to operators (Phase 14).

## ADR-24 — QR codes survive place deletion (Phase 2)

- **Decision:** `qr_codes.place_id` is nullable with `ON DELETE SET NULL`. Codes use an unambiguous alphabet.
- **Consequences:** printed signs never become dead links. The public QR resolver (Phase 8) must handle "no place / inactive / unpublished" with a friendly bilingual page.

## ADR-25 — Unexpected errors handled in the request middleware (Phase 3)

- **Context:** Starlette runs an app-level `Exception` handler in its outermost middleware, after inner middleware has exited. The request id would be lost, and the 500 response would have no `X-Request-ID`.
- **Decision:** `RequestContextMiddleware` (pure ASGI) catches unexpected exceptions, logs them with the traceback and request id, and sends the 500 envelope itself. Known errors (`AppError`, HTTP errors, validation) keep using FastAPI's exception handlers.
- **Consequences:** every response, including crashes, can be traced from a user report to a log line.

## ADR-26 — Unpublished content answers 404, never 403 (Phase 3)

- **Decision:** a place that exists but isn't published (or is demo content in production) gives the same `404 place_not_found` as a non-existent slug.
- **Consequences:** drafts and their slugs are never disclosed. The QR resolver (Phase 8) will use its own friendly response, because a printed code must never look broken.

## ADR-27 — Language negotiation (Phase 3)

- **Decision:** `?lang` wins, then `Accept-Language` (q-values honoured), then Albanian. Responses state the `locale` used and send `Vary: Accept-Language`. The frontend will always send `?lang` explicitly (locale-prefixed URLs, ADR-6), so cached responses stay unambiguous.
- **Consequences:** a place is shown only in languages it has a translation for. No mixed-language responses.

## ADR-28 — Server-side staff sessions instead of JWT (Phase 4; revises ADR-4)

- **Context:** ADR-4 proposed JWT access + refresh tokens in cookies. For a small group of staff on one server, the real requirements are instant revocation (deactivation, password change), simple operation and resistance to XSS token theft.
- **Decision:** an opaque random session token in an `HttpOnly; Secure; SameSite=Strict; Path=/api` cookie, with only its SHA-256 hash in `staff_sessions`. Idle and absolute limits. Permissions are computed per request from current roles. ADR-4's cookie transport, permission registry and roles are kept.
- **Alternatives:** JWT + refresh rotation (more moving parts and delayed revocation); bearer tokens in localStorage (exposed to XSS, the GrantFlow problem).
- **Consequences:** one DB lookup per admin request (negligible). There is no signing key to manage. Horizontal scaling would only need the existing shared database. Details: [SECURITY.md](SECURITY.md).

## ADR-29 — CSRF synchronizer token bound to the session (Phase 4)

- **Decision:** each session gets a random CSRF token (hash stored on the session). It is returned at login and by `/auth/me` and kept in a readable cookie. State-changing requests must send it in `X-CSRF-Token`, and it must match the session's own hash.
- **Alternatives:** plain double-submit cookie (ArtizanE). It is weaker because any cookie/header pair that matches is accepted, including one an attacker managed to plant.
- **Consequences:** the frontend's Axios client attaches the header automatically (Phase 5).

## ADR-30 — In-process login rate limiting (Phase 4)

- **Decision:** sliding windows in the API process: 20 attempts/min per IP, and 5 failures / 15 min per email, counted for unknown emails too (no account enumeration). `X-Forwarded-For` is trusted only from configured proxies.
- **Alternatives:** Redis (an extra service for one feature); DB lockout columns (state kept forever, and they reveal which accounts exist).
- **Consequences:** limits are per process and reset on restart. Acceptable for the single-process MVP; nginx `limit_req` is added in Phase 14. Revisit if the API is ever scaled out.

## ADR-31 — Language in the URL for public pages, preference for admin (Phase 5)

- **Decision:** public routes are `/:locale(sq|en)/...`. Paths without a prefix redirect to the saved choice, then the browser language, then Albanian. The admin area has no prefix and uses the saved preference. The frontend always sends `?lang` to the public API.
- **Consequences:** pages can be shared in a specific language, and caches stay unambiguous (ADR-27). QR codes (Phase 8) encode a language-neutral `/q/<code>` that redirects to the preferred language.

## ADR-32 — Self-hosted fonts and icons (Phase 5)

- **Decision:** fonts come from `@fontsource` packages (OFL), latin + latin-ext only, bundled by Vite. Icons come from `lucide-vue-next` (tree-shaken).
- **Alternatives:** Google Fonts CDN (breaks `font-src 'self'` and sends visitors' IPs to a third party); system fonts only (no visual identity).
- **Consequences:** no third-party requests from the visitor's browser. About 100 kB of font files, cached immutably.

## ADR-33 — Editing rules for published content (Phase 6)

- **Context:** the brief wants staff to "update the opening hours on the page opened by the code", while the master prompt requires that public pages only show approved information. Full revision drafts (a pending copy of a published page) would satisfy both but add a versioning model to the MVP.
- **Decision:** drafts are edited by editors; `in_review` and `archived` are locked; **published places can be changed only by approvers** (`places.review`), live, with a per-field audit entry (`place.update_published`, `place.hours_published`). A published place can never be saved into a state that fails the publish checklist. Four eyes: nobody approves their own submission. The slug is fixed once a place has been published.
- **Alternatives:** editors edit published content directly (no approval); unpublish-edit-republish (the page and QR target disappear meanwhile); revision drafts (best, but bigger).
- **Consequences:** urgent factual fixes are possible in one step by an approver and are fully traceable. Larger rewrites go through unpublish → draft → review. Revision drafts remain a candidate after the pilot.

## ADR-34 — Photo pipeline and serving (Phase 6)

- **Decision:** every upload is decoded by Pillow (JPEG/PNG/WebP only, detected from content, pixel-bomb limit), orientation is applied, **all metadata is dropped**, and three WebP variants (480/960/1600 px) are stored under `places/<place>/<media>/` with server-generated names. Originals are not kept. Visitors only see photos with `rights_confirmed`. Files are served as static files at `/media` (nginx in production) with random, unguessable paths.
- **Alternatives:** keep originals (privacy risk from GPS EXIF, storage); serve every image through the API with permission checks (unnecessary for public photos; slower).
- **Consequences:** a photo uploaded but not yet rights-confirmed is reachable only by someone who knows its random URL (staff). Photos of unpublished places are not linked anywhere public. The Pillow dependency is pinned and its security updates must be followed.

## ADR-35 — Configurable basemap; self-hosted PMTiles recommended for production (Phase 7)

- **Status:** basemap adapter accepted and implemented. The production tile source is **proposed (option B) and awaiting the Municipality's decision.**
- **Context:** OpenStreetMap's public tile servers forbid heavy use with no SLA; a production website is generally considered heavy use. Commercial free tiers vary and some are non-commercial only. Details and sources: [MAPS.md](MAPS.md).
- **Decision:** the frontend reads the tile URL, attribution and maximum zoom from build-time configuration (default: OSM tiles, development only). Production should use a self-hosted PMTiles extract served by our nginx (no keys, quotas, fees or third-party requests), or, as an interim, a commercial provider with a domain-restricted key.
- **Consequences:** switching raster providers needs no code change. PMTiles needs one additional frontend dependency (`protomaps-leaflet`) or a move to MapLibre GL when adopted. Routing stays separate (precomputed matrix, ADR-11). Leaflet is code-split, so only the map page loads it.

## ADR-43 — Production on Docker Compose: one public entry point, rows-only database role, file secrets (Phase 14)

- **Decision:**
  - A separate `docker-compose.prod.yml` (development keeps `docker-compose.yml`, database only) with four services:
    - `db`: on an internal network, no published port, no internet;
    - `migrate`: one-shot, runs as the schema owner;
    - `backend`: one process, uid 10001, read-only code, rows-only database role;
    - `web`: unprivileged nginx, builds and serves the app, proxies `/api`, serves `/media` from the shared volume, terminates TLS.
  - Startup order is enforced by health checks.
  - Secrets are Docker secret files, read through `pydantic-settings` `secrets_dir`; they never appear as environment variables.
  - nginx adds:
    - security headers, including a strict content security policy (scripts only from our own origin, `blob:` for 3D textures, the tile server in `img-src`);
    - size, time, rate and connection limits;
    - a JSON access log with paths only;
    - a replaced `X-Forwarded-For`, trusted by the API from nginx's fixed address only.
  - Backups: `pg_dump` plus a media archive with checksums, a restore drill into a throwaway database, and a guarded full restore that re-applies the role's rights.
  - Monitoring: a cron health and error check. Python packages are installed from a full lock file.
- **Alternatives:**
  - Kubernetes or a managed platform: too much for one municipal server.
  - Running the API as the database owner: one SQL injection or bug away from dropping tables.
  - Secrets as environment variables: visible in `docker inspect` and process listings.
  - An external error-tracking service: it sends data off-site, so it needs a decision first.
  - A root nginx image: unnecessary when ports are mapped.
- **Consequences:**
  - The API role's default privileges live inside the database, so `restore.sh` re-applies `app-grants.sql` before restoring. Databases created before this phase need the role created once by hand (documented).
  - Docker-published ports bypass host firewalls, so only `web` publishes any.
  - Single API process: the in-memory rate limiters and the narrative cache remain valid. Scaling out would need shared stores.
  - Building the production image found a real bug: `bcrypt` was used but missing from `requirements.txt` (development worked only because it had been installed by hand). Fixed, and the lock file now prevents this kind of drift.

## ADR-42 — AI describes the plan; the deterministic planner decides it (Phase 13)

- **Decision:**
  - The planner keeps sole control of destinations, order, times, feasibility and availability.
  - On request, `POST /public/plan/narrative` **recomputes** the plan on the server (a plan sent by the browser is never trusted) and asks the AI for words only: an intro, one text per stop and a closing line. The visitor's interests and pace are given, so the words can be personal.
  - The model receives the planned stops only (facts and verified descriptions), never the excluded places.
  - The text is shown only if:
    - its stops are exactly the plan's stops, in order (no added, dropped or reordered destination);
    - every number in it appears in the plan data;
    - it names no other published place;
    - it contains no links.
  - Otherwise no text is shown, and the plan stands on its own.
  - Accepted texts are cached per identical plan data (in memory, up to 6 hours), so a repeated plan costs no tokens. The request shares the per-IP AI rate limit with the assistant.
  - `GET /public/features` tells the frontend whether AI is available, so the "Describe my walk" button appears only then.
- **Alternatives:**
  - Letting the model choose or reorder stops: it cannot check opening hours or walking times, and that breaks "never override verified constraints".
  - Describing every plan automatically: tokens spent on plans nobody reads.
  - AI-proposed "alternatives": postponed. Alternatives should first be computed by the planner (for example, swapping a stop for a "does not fit" place), so the model would only explain options that are already feasible.
- **Consequences:**
  - Model-invented places that are not in our database (an imaginary café, say) cannot be detected by name. The prompt forbids them, but this is a residual risk that is reduced, not eliminated. It is documented and should be checked during the pilot with real models.
  - The number check rejects texts that reformat numbers unexpectedly. The plan is unaffected.
  - The cache is per API process and is lost on restart; losing it only costs a new AI call.

## ADR-41 — Assistant: keyword retrieval over verified content, answers checked against their sources (Phase 12)

- **Decision:**
  - For the pilot, retrieval is **BM25 keyword search** over a derived index (`knowledge_chunks`) of published places and approved knowledge documents. Albanian and English word forms are matched by shared beginnings, so no dictionary is needed. **No embeddings and no pgvector yet.**
  - Place facts come word for word from the structured fields. The index is rebuilt in the same transaction as every content change, and can be rebuilt fully with `app.scripts.reindex_knowledge`.
  - With nothing relevant, the assistant says so and makes no AI call.
  - With AI, the model answers only from the given sources. The answer is shown only if it cites the given sources and every number in it appears in those sources. Otherwise, and whenever AI is off or failing, the matching verified sources are shown with an honest explanation.
  - Knowledge documents need a second person to approve them; editing an approved document takes it out of the index until it is approved again. Uploaded files are turned into text for the editor to check, never published directly.
  - Questions are not stored or logged; personal data is redacted before sending. Visitors are rate-limited per IP.
- **Alternatives:**
  - Vector RAG with pgvector: needs an embedding provider that has not been chosen, and is more machinery than 5 places need (comparison in [ASSISTANT.md](ASSISTANT.md)).
  - PostgreSQL full-text search: there is no Albanian dictionary, and ranking is weaker than BM25 at this size.
  - Letting the model answer without checks: it can invent prices and dates.
- **Consequences:**
  - Paraphrases can mislead keyword search ("hotel room" matches a museum's "rooms"). Such results are labelled "may be related", never presented as answers.
  - The ranking loads all chunks of one language per question. That is fine up to a few thousand chunks; beyond that, move ranking into SQL or add an embedding retriever behind the same `search` interface.
  - The number check is strict: an answer that rounds or reformats a number in an unexpected way falls back to showing the sources.

## ADR-40 — AI layer: off by default, one provider-neutral interface, hard daily caps (Phase 11)

- **Decision:**
  - Features call `AIService` only. It renders versioned prompt templates, applies the outbound guard and daily token/cost caps, retries transient failures (timeout, 429, 5xx) with backoff and `Retry-After`, validates structured answers with Pydantic, and counts usage.
  - Providers sit behind an `LLMProvider` protocol: `DisabledProvider` (default) and an OpenAI-compatible adapter on plain httpx. The adapter covers hosted APIs with that protocol and local Ollama/vLLM/llama.cpp servers (ADR-13).
  - Failures become `ai_unavailable` with a safe reason, and features fall back to non-AI behaviour (`generate_or_none`).
  - An external server needs https and `AI_EXTERNAL_DATA_APPROVED=true` (a municipal privacy decision). Local servers do not.
  - Only aggregate usage is stored (`ai_usage_daily`). No prompts, answers or visitor text are stored or logged.
  - Administrators get status and a connection check (`ai.manage`). The same check is available as `app.scripts.ai_check`.
- **Alternatives:**
  - Vendor SDKs per provider: more dependencies, and lock-in before a provider is chosen.
  - LangChain-style frameworks: a large dependency for single, stateless calls.
  - Per-process in-memory caps: lost on restart and not shared between workers.
- **Consequences:**
  - Claude needs its own adapter using the official `anthropic` SDK. It is not reachable through the OpenAI-compatible shim.
  - Caps are checked before each call against the worst case. Concurrent requests can pass a cap by at most one request each.
  - The usage row is committed by `AIService`, so callers must call AI before staging their own changes.
  - Quality in Albanian is not yet measured (Phase 12 evaluation set).

## ADR-39 — Deterministic trip planner: exact search, verified data only, no AI (Phase 10)

- **Decision:**
  - `POST /public/plan` builds a walking route from published places only, using their opening hours **on that date** (weekly hours plus exceptions), visit durations and walking times. No LLM is involved.
  - Exact depth-first search over the 8 nearest places that could be visited on their own (`MAX_EXACT`). Objective: most stops, then earliest finish, then slug order, so the same request always gives the same plan.
  - Walking times come from the verified matrix (`place_travel_times`, imported from CSV with an audit entry). Otherwise they are a straight-line estimate × 1.3 at 75 m/min, shown to the visitor as "estimated".
  - Places with unknown hours or visits by appointment are never scheduled, and are listed with the reason. Every left-out place gets one reason: `accessibility`, `hours_unknown`, `by_appointment`, `closed`, `not_enough_time` (cannot fit even alone) or `does_not_fit` (fits alone, but not with the chosen stops).
  - Plans end by midnight. The start time must have a time zone, cannot be in the past, and can be at most 60 days ahead. Responses are `no-store`.
  - Form settings live in the page URL so plans can be shared. **The visitor's location is never written to the URL**; it is sent once in the request body and not stored or logged.
- **Alternatives:** greedy nearest-neighbour (fast but can miss feasible plans and ignores closing times); an OR-tools solver (a heavy dependency for at most 8 stops); asking an LLM (can invent hours or places and is not reproducible; it may later *explain* a plan, Phase 13).
- **Consequences:**
  - The search is exponential, so it is capped at 8 candidates (at most ≈ 110 000 partial routes, before pruning; not benchmarked yet, Phase 15). More places would need a heuristic or the Phase 13 enhancement.
  - Estimated legs ignore the river, bridges and steps until verified times are imported.
  - The 300-seed property test compares against brute force on every run.

## ADR-38 — 3D models: model-viewer on demand, self-contained GLB, no CDN decoders (Phase 9)

- **Decision:**
  - `<model-viewer>` 4.4 (three.js 0.183) is loaded on demand when the visitor presses "View in 3D", with the size shown first.
  - Uploads must be a self-contained `.glb` (glTF 2.0) that does not **require** Draco, Basis/KTX2 or meshopt. Validated server-side from the file structure.
  - Size is reduced with quantization and WebP textures instead. Decoder locations point at our origin; meshopt is left unset (setting it triggers an eager fetch).
  - One model per place (partial unique index). Rights gating as for photos.
  - A generated placeholder (generic bridge, `is_demo`) is labelled for visitors and screen readers.
- **Alternatives:** Three.js scene by hand (accessibility and controls to rebuild); allowing Draco with self-hosted decoders (more moving parts and binary assets to maintain, small gain for one model); a 360° panorama (explicitly not a substitute, brief §4).
- **Consequences:**
  - Models must be prepared with the documented `gltf-transform` command ([3D.md](3D.md)).
  - Visitors' browsers contact only our server.
  - The production CSP may need `blob:` for embedded textures (Phase 14).

## ADR-37 — QR codes: permanent address, guarded printing, anonymous counting (Phase 8)

- **Decision:**
  - A code encodes `<PUBLIC_BASE_URL>/q/<code>` (8 random characters from an unambiguous alphabet, ~8.5×10¹¹ possibilities, so codes can't be enumerated). The code and address never change; staff re-point or switch off the code instead. Images use error correction Q for weathered outdoor signs.
  - Production refuses to start without an https, non-localhost `PUBLIC_BASE_URL`. Until then staff see a "test codes only" warning and files are named `-TEST-NOT-FOR-PRINT`.
  - Each scan increments an aggregate counter (count + last time). No IP, device or visitor data is stored.
  - Physical installation is only recorded (`installed_at`), with a reminder that it needs municipal approval.
- **Alternatives:** encoding the place slug directly (slug changes break signs); a third-party QR/short-link service (dependency, tracking); no counting (the pilot couldn't show whether signs are used).
- **Consequences:**
  - **The production domain must be decided before any code is printed.**
  - Admin "Try it" clicks also count as scans (small and known).
  - nginx must route `/q/*` to the SPA (standard `try_files`).

## ADR-36 — Map state in the URL; list view as the accessible alternative (Phase 7)

- **Decision:** category, selected place and view (map/list) are query parameters. Every marker is a keyboard-focusable button named after its place. A list view shows the same places with "Show on the map". The visitor's location is used only in the browser.
- **Consequences:** place pages link directly to their marker, and the browser back button works. The map never becomes the only way to reach information.
