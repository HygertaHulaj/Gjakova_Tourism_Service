# StackNova Tourism — Phase 0: Repository Analysis & Architecture Review

Status: **Awaiting approval** · Date: 2026-11-14 · Scope: analysis only (no project created, nothing installed, no existing repo modified)

Inputs: the Municipality of Gjakova challenge brief (*Digital Service for Local Tourism*), the StackNova master prompt, and the repositories below.

---

## 1. Workspace inventory

| Path | State | Relevance |
|---|---|---|
| `Desktop/Gjakova_Tourism_Service` | Empty folder (not a git repo) | Target location for StackNova |
| `Desktop/GrantFlow-AI` | Git repo, 1 commit, large mature codebase | **Primary reference**. Same stack, same municipality, same AI/privacy concerns |
| `Desktop/ArtizanE` | Git repo, phased history (phases 0–9) | **Secondary reference**. Cookie auth, media uploads, catalog/category patterns |
| HRMS, Appointment projects | Mentioned in comments in both repos | **Not accessible** in this session. Share a path if you want them reviewed |

---

## 2. Repository analysis

### 2.1 GrantFlow-AI (municipal grants platform)

**Technologies:** FastAPI, Pydantic v2 + pydantic-settings, async SQLAlchemy 2 + asyncpg, Alembic (17 migrations), PyJWT, bcrypt, pyotp (staff 2FA), OpenAI SDK, MinIO, arq/Redis, ClamAV. Frontend: Vue 3.5, TypeScript, Vite 6, Tailwind 4 (`@tailwindcss/vite`), Pinia, Axios, Playwright + axe-core. Postgres 16, nginx with TLS.

**Architecture:** a modular monolith. `api/` (thin routers) → `services/` (business logic and queries) → `models/`, with `schemas/` for I/O. No separate repository layer. `core/` holds cross-cutting concerns.

**Strong patterns worth reusing (as patterns, rewritten for StackNova):**

| Pattern | Where | Why it's good |
|---|---|---|
| Fail-fast settings | `backend/app/core/config.py` | Secrets have no defaults; `jwt_secret` min length; `*` CORS rejected; mode/secret consistency checked in `model_validator`; `SecretStr`; `hide_input_in_errors` |
| Error envelope + exception hierarchy | `core/errors.py` | `{"error":{"code","message","details"}}`; `AppError` → `NotFoundError`, `ConflictError`, `ForbiddenError`…; validation errors never echo input; unhandled errors log the type only |
| DB base with naming convention | `db/base.py` | Deterministic constraint names keep Alembic diffs stable; `UUIDPrimaryKeyMixin`, `TimestampMixin` |
| Per-request async session | `db/session.py` | Explicit commits in services, rollback on exception |
| Permission registry (single source of truth) | `core/permissions.py` | Permission codes + system roles as constants; migration and seed both read them |
| Route guards as dependencies | `core/dependencies.py` | `dependencies=permission(X)`, `CurrentUser`, `OptionalUser`, token audience check |
| Audit helper | `services/audit_service.py`, `models/audit.py` | Append-only, JSONB metadata, written in the caller's transaction, explicit "no PII" rule |
| Rate-limit and security-header middleware | `core/rate_limit.py`, `core/security_headers.py` | Per-IP buckets; X-Forwarded-For trusted only from configured proxies |
| AI provider Protocol + Disabled provider + test override seam | `services/ai/provider.py` | App runs with AI off; the SDK is imported in one module only; tests never use a real key; admin can switch AI tasks off |
| Outbound privacy guard | `services/ai/guard.py` | Last check before anything leaves the system. Lighter version useful for chat input |
| Test DB lifecycle | `tests/conftest.py` | Dedicated `<db>_test` database, created fresh, migrated with Alembic, then seeded. AI forced off in tests |
| Compose layering | `docker-compose.yml` + `docker-compose.full.yml` | Dev (hot reload, DB on `127.0.0.1` only) vs production-like (only nginx published, `ports: !reset []`) |
| Non-root backend image, healthchecks, `depends_on: service_healthy` | `backend/Dockerfile`, compose | |
| nginx | `deploy/nginx/grantflow.conf` | TLS, HSTS, CSP, `X-Forwarded-For` replaced (not appended), SPA fallback, immutable asset caching |
| Backup/restore + restore test scripts | `deploy/backup/*.sh` | Directly maps to Phase 14 |
| Frontend HTTP client | `frontend/src/services/http.ts` | One Axios instance, `Accept-Language`, central 401 handler, `apiErrorMessage()` reading the envelope |
| Route meta for guards + lazy routes | `frontend/src/router/index.ts` | `meta.permission`, `meta.title`, separate layouts per portal |
| UI kit | `components/ui/*` | `EmptyState`, `ErrorState`, `LoadingState`, `Modal`, `PageHeader`, `StatusBadge`, `ToastNotice`, `LanguageSwitch`. Small and generic, good to rebuild with tourism styling |
| Gjakova branding | `frontend/public/branding/gjakova/` + `SOURCE.md` | Emblem with documented source. Re-confirm usage rights for a tourism site |
| Bilingual admin guides | `docs/guides/admin-guide.{en,sq}.md` | Template for StackNova staff documentation |

**Problems not to repeat:**

1. 🔴 **A real-looking OpenAI API key is committed** in `backend/.env.example` (`OPENAI_API_KEY=sk-…`, tracked in git). **Recommend revoking/rotating it now**, even if it was a hackathon proxy key. StackNova `.env.example` files will contain blanks only, plus a secret-scanning pre-commit hook (e.g. gitleaks).
2. 🟠 **JWT stored in `localStorage`** (`services/http.ts`, `stores/auth.ts`). Any XSS can steal it. ArtizanE's httpOnly-cookie + CSRF approach is safer for the admin dashboard.
3. 🟠 **Repo bloat:** `output/`, `tmp/`, `pitch/`, `.pptx` decks, a `.webm` video and audit scripts are tracked in git. StackNova keeps generated output out of git and puts large media in releases or storage.
4. 🟡 Stray empty `backend/main.ts`. `.claude/launch.json` contains machine-specific absolute paths.
5. 🟡 Unpinned `>=` dependency ranges with no lock file, so builds are not reproducible. Pin with a lock (`uv`/`pip-tools`). The frontend already has `package-lock.json`.
6. 🟡 No linters/formatters (no ruff, eslint, prettier), no CI pipeline, no frontend unit tests (Playwright only).
7. 🟡 Custom gettext-style i18n (English text as key, page reload on switch). It works, but the brief asks for Vue I18n, and English-text keys make wording changes break translations.
8. 🟡 Scope creep for the MVP: MinIO, Redis/arq, ClamAV and staff directory sync are right for GrantFlow's sensitive documents. StackNova uploads come only from trusted staff and are public images, so none of these are needed yet.
9. 🟡 Stale strings: the FastAPI description says "no AI provider is configured in this phase".

**Relevance:** Very high. Roughly 60–70% of the StackNova backend skeleton follows these patterns.

### 2.2 ArtizanE (marketplace)

**Technologies:** FastAPI (pinned versions), async SQLAlchemy + Alembic, PyJWT, passlib, slowapi, Pillow; Vue 3, **vue-i18n**, Pinia 3, Vite 7, Tailwind 4 (PostCSS).

**Worth reusing:**

| Pattern | Where | Why |
|---|---|---|
| **httpOnly cookie sessions + CSRF double-submit**, applied globally | `Config/cookies.py`, `Config/csrf.py`, `app.py` | Tokens are unreadable by JS. A new router can't forget CSRF |
| **`StorageService` protocol + LocalStorage** | `Config/storage.py`, ARCHITECTURE §9 | Magic-byte sniffing, size enforced while streaming, uuid filenames, `media/{entity}/{yyyy}/{mm}/`. Directly fits `place_media` and GLB uploads |
| Image rules (one main image, `sort_order`, reorder endpoint) | ARCHITECTURE §9 | Same needs as place galleries |
| Slugs helper | `Config/slugs.py` | Stable place URLs |
| Seeding is a script, never a startup hook. Roles by name, not ID | README conventions | |
| Architecture spec doc with explicit "out of scope" section | `docs/ARCHITECTURE.md` | Good model for `ARCHITECTURE_DECISIONS.md` |

**Problems not to repeat:** no automated tests found. The README phase table is stale ("not started" for phases that git history says are done). Postgres is published on all interfaces (`5433:5432`) with default `postgres/postgres` credentials. PascalCase Python package folders (`Config/`, `Services/`) are non-idiomatic. The `APIResponse{success,message,data,meta}` wrapper on every response weakens OpenAPI typing compared to GrantFlow's approach.

**Relevance:** Medium. Take its auth transport, storage and i18n library choices, not its folder layout.

---

## 3. Recommended StackNova architecture

**Shape:** one modular monolith (FastAPI) + one SPA (Vue) + Postgres, behind nginx. No microservices, no Supabase/Firebase, no R2, no Redis/MinIO in the MVP.

```
 Visitor phone (browser) ──┐                       ┌── Municipal staff (admin dashboard)
                           ▼                       ▼
                    nginx (TLS, static SPA, /media, /api proxy, rate limits)
                           │
                    FastAPI app ── public API (no auth, published content only, cacheable)
                           │    └─ admin API (cookie session + CSRF + RBAC + audit)
                           │    └─ planner (deterministic)   └─ ai/ (optional, behind a provider interface)
                           ▼
                    PostgreSQL 16 (pgvector image; extension enabled only if Phase 12 needs it)
                    media volume (images, GLB models)
```

### Key decisions (proposed, become ADRs in Phase 1)

| # | Decision | Rationale / trade-off |
|---|---|---|
| ADR-1 | **Modular monolith**, packages per domain (`places`, `media`, `qr`, `planner`, `ai`, `auth`, `audit`) | Small team, one deployment unit on municipal hardware |
| ADR-2 | **Async SQLAlchemy + asyncpg + Alembic**, GrantFlow `db/base.py` conventions (UUID PKs, naming convention, timestamps) | Proven in both repos |
| ADR-3 | **Error envelope from GrantFlow**; success responses return typed resources; lists use `Page[T]` (`items, total, page, size`) | Keeps OpenAPI/TS types precise |
| ADR-4 | **Admin auth: short-lived access + refresh in httpOnly, Secure, SameSite=Lax cookies + CSRF double-submit** (ArtizanE). Permission registry + `permission()` guards (GrantFlow). Roles: `admin`, `editor`, `approver`. Visitors never authenticate | Removes XSS token theft. Cost: CSRF handling and same-origin deployment (nginx gives us that). TOTP 2FA via pyotp as a later hardening step, not MVP |
| ADR-5 | **Content workflow:** `draft → in_review → published` (+ `archived`). Editor drafts, approver publishes; nobody approves their own change. Each place needs approved `sq` + `en` translations before publishing. Public endpoints read through one `published_places` query function | Enforces "only verified content public" in one place |
| ADR-6 | **i18n in two layers:** UI strings via **vue-i18n** with semantic keys (`place.openingHours`); content via `place_translations(locale)` rows. Locale in URL (`/sq/...`, `/en/...`). Albanian default, `Accept-Language` fallback. Schema allows more locales (e.g. Serbian later) without migration | Shareable, SEO-friendly, testable |
| ADR-7 | **Media:** `StorageService` protocol with LocalStorage on a Docker volume served by nginx at `/media` (public content only). Magic-byte validation, uuid names, size limits, server-side resizing to WebP variants (Pillow) | No object storage needed for 5 sites. The interface keeps MinIO possible later |
| ADR-8 | **QR codes:** each QR encodes a stable short URL `https://<domain>/q/<code>`. `qr_codes` maps code → place and can be deactivated/re-pointed. Generated server-side as SVG + PNG (`segno`, pure Python) for print. Unpublished/inactive → friendly bilingual page, never a 404 | Content stays editable. Printed codes never change. **The production domain must be fixed before any QR is printed** |
| ADR-9 | **3D: `<model-viewer>`** (Google web component, Three.js underneath) over hand-written Three.js. GLB with Draco/Meshopt compression, poster image, lazy load, size budget around 5–8 MB | Built-in touch rotate/zoom, poster fallback, a11y labels, optional AR, far less code. A raw Three.js scene is only needed for custom interactions |
| ADR-10 | **Maps: Leaflet.** Dev uses OSM standard tiles with attribution. **Production must not depend on tile.openstreetmap.org** (its usage policy forbids heavy or production app traffic). Proposal: self-host a Gjakova-area vector extract as a single **PMTiles** file served by our nginx, or a commercial free tier (MapTiler/Stadia) if self-hosting is rejected. Final choice in Phase 7 | Removes a third-party runtime dependency. Cost: one-off tile build and refresh process |
| ADR-11 | **Travel times: precomputed walking matrix** (`place_travel_times`, between every pair of published places and the defined start points). Computed offline once (OSRM/OpenRouteService run by us or a one-off API call), reviewed, and stored. Haversine × detour factor is a fallback that is labelled as an estimate. No routing server at runtime | With 5–20 places in a compact centre, a matrix is exact enough, deterministic and testable. Routing is kept separate from tiles |
| ADR-12 | **Deterministic planner** (Phase 10). Filter → opening hours check → time-budgeted ordering (greedy + 2-opt or exhaustive for n ≤ 8) → JSON itinerary. Itineraries are **stateless**: no table, shareable via URL parameters | Meets "works without LLM". Removes the need for an `itineraries` table in the MVP |
| ADR-13 | **AI behind a `LLMProvider` Protocol** (GrantFlow pattern): `Disabled` (default), an OpenAI-compatible adapter (covers hosted APIs **and Ollama**, which exposes an OpenAI-compatible endpoint), others added only if needed. Timeouts, retries, token caps, Pydantic-validated structured output, and every AI feature degrades to non-AI behaviour | Provider independence with one adapter. Cost discussion in Phase 11 |
| ADR-14 | **Knowledge retrieval: start without vectors.** For 5 sites, the whole verified corpus fits in a single prompt. Use Postgres full-text search plus structured place records, and cite place URLs. Add pgvector only if the Phase 12 evaluation set shows recall problems as content grows. Use the `pgvector/pgvector:pg16` image from day one so this needs no data migration | Avoids embedding infrastructure the MVP doesn't need |
| ADR-15 | **Tooling:** ruff (lint+format) + mypy (lenient), pytest + httpx; eslint + prettier + vue-tsc + **vitest**; Playwright + axe for E2E; pinned and locked deps; gitleaks pre-commit; CI workflow if you use GitHub | Fixes gaps in both reference repos |

### Dependency justification (to be added in Phase 1 only)

Backend: `fastapi`, `uvicorn`, `pydantic-settings`, `sqlalchemy[asyncio]`, `asyncpg`, `alembic`, `pyjwt`, `bcrypt` (all proven in GrantFlow); `python-multipart` (uploads); `pillow` (image variants, Phase 6); `segno` (QR, Phase 8, no transitive deps); `httpx` (LLM client, Phase 11; avoids vendor SDK lock-in). Dev: `pytest`, `pytest-asyncio`, `ruff`, `mypy`.
Frontend: `vue`, `vue-router`, `pinia`, `axios`, `vue-i18n`, `tailwindcss` + `@tailwindcss/vite`, `leaflet` (Phase 7), `@google/model-viewer` (Phase 9), `lucide-vue-next` (icons, used in both repos). Dev: `vitest`, `@vue/test-utils`, `eslint`, `prettier`, `@playwright/test`, `@axe-core/playwright`.

---

## 4. Initial repository structure (to be created in Phase 1)

```
stacknova-tourism/
├── backend/
│   ├── app/
│   │   ├── main.py                 # app factory, middleware, routers
│   │   ├── core/                   # config, errors, security, permissions, deps, logging, rate_limit, headers, csrf
│   │   ├── db/                     # base (mixins, naming convention), session
│   │   ├── models/                 # SQLAlchemy models
│   │   ├── schemas/                # Pydantic I/O
│   │   ├── repositories/           # only where shared (e.g. published-place queries)
│   │   ├── services/               # places, media, qr, planner, audit, auth
│   │   ├── api/v1/public/          # no auth, published only
│   │   ├── api/v1/admin/           # cookie session + RBAC
│   │   ├── ai/                     # provider protocol, adapters, prompts, retrieval (Phase 11+)
│   │   └── seed/                   # demo data, clearly flagged is_demo
│   ├── alembic/ · tests/ · pyproject.toml · Dockerfile · .env.example
├── frontend/
│   ├── src/{components/{ui,place,map,admin},views/{public,admin},layouts,router,stores,services,composables,types,i18n/{sq,en}.json}
│   ├── public/ · e2e/ · Dockerfile · Dockerfile.prod · .env.example
├── infrastructure/
│   ├── nginx/ (dev + prod confs) · backup/ (backup, restore, restore-test)
├── scripts/                        # dev helpers, travel-matrix builder, QR export
├── docs/
│   ├── IMPLEMENTATION_PROGRESS.md · ARCHITECTURE_DECISIONS.md · erd.md · guides/{admin.sq,admin.en}.md
├── docker-compose.yml              # dev: db (127.0.0.1 only) + backend + frontend
├── docker-compose.prod.yml         # nginx only published; no db/api ports
├── .env.example · .gitignore · .pre-commit-config.yaml · README.md
```

Suggested ports (no clash with GrantFlow 5177/8000/5434 or ArtizanE 5176/8090/5433): **frontend 5180, backend 8010, Postgres 127.0.0.1:5435**.

---

## 5. Development sequence

The 16 phases in the master prompt are sound. Small adjustments:

- **Phase 1** also adds a dev `docker-compose.yml` with just Postgres, so Phases 2–3 have a real DB (GrantFlow pattern). Full Docker work stays in Phase 14.
- **Phase 2** drops `itineraries` (stateless, ADR-12) and adds `place_travel_times` and `start_points`. `knowledge_documents/chunks` tables are created in Phase 12, not Phase 2 (YAGNI).
- **Phase 4** before any admin write endpoint. Phase 3 stays read-only public.
- **Phases 7 and 10**: decide tile hosting and build the travel matrix once the five pilot sites are confirmed.
- **Critical path for the pilot (mandatory MVP):** 1 → 2 → 3 → 4 → 5 → 6 → 7 → 8 → 9 → 10 → 14 → 15. AI (11 → 12 → 13) runs after Phase 10 and **can be dropped from the demo without breaking anything**.

---

## 6. Risks and limitations

| Risk | Impact | Mitigation |
|---|---|---|
| Verified content (5 sites, hours, prices, accessibility, photos, rights) depends on the Municipality | Blocks pilot, not development | Demo data flagged `is_demo` and visibly labelled. Content checklist per site. Named municipal approver |
| **Production domain unknown** | QR codes printed with a wrong domain are permanent | Decide the domain before Phase 8 printing. Short-code indirection lets the target change, but not the host |
| 3D model availability/rights | Required feature | Placeholder GLB clearly labelled. Request existing photogrammetry or plan a capture (phone photogrammetry → GLB) early |
| Municipal hosting specs unknown (OS, Docker allowed?, CPU/RAM, TLS certs, backups, outbound internet) | Affects AI (local Ollama needs real RAM/GPU), tiles, certificates | Ask now. Design runs on a single small VM with Docker |
| OSM tile policy | Production map could be blocked | ADR-10 |
| LLM quality in Albanian, cost, data residency | AI answers may be weak or inaccurate | Grounded-only answers, evaluation set in sq+en, Disabled-by-default, cost caps |
| Leaked key in GrantFlow repo | Financial/security exposure | Rotate now. Gitleaks in StackNova |
| Local businesses inclusion criteria (brief §4) | Scope creep | Model as a `category` with the same verification flow. Criteria agreed with Municipality before adding any |
| Team knowledge concentrated in reference repos | Blind copying | Reimplement patterns with tests, no copy-paste of secrets/config |

---

## 7. Information / access needed before Phase 1

1. **Approval** of the architecture and ADR-1 to ADR-15 (especially cookie auth, model-viewer, precomputed travel matrix, no-vector-first retrieval).
2. **Git hosting:** GitHub? Should Phase 1 add a CI workflow?
3. **Where to create the repo:** inside `Desktop/Gjakova_Tourism_Service` directly, or `Gjakova_Tourism_Service/stacknova-tourism/`?
4. **Production domain** (or who decides it) and the municipal hosting environment details.
5. **The five pilot sites** (candidate list is fine) and the municipal contact for content approval.
6. **3D model:** does one exist? Which landmark?
7. **AI provider preference and budget** (hosted API vs. local Ollama), and whether municipal policy allows sending visitor questions to an external provider.
8. Should **Serbian** be planned (GrantFlow supports `sr`)? The brief says sq + en "initially".
9. Access to the **HRMS / Appointment** repos if you want them reviewed too.
10. Confirmation that the GrantFlow OpenAI key has been **rotated**.

---

*Phase 0 complete pending approval. No StackNova code has been written and no dependencies installed.*
