# Implementation Progress

| Phase | Name | Status |
|---|---|---|
| 0 | Repository research and architecture review | Completed (approved 2026-11-14) |
| 1 | Project foundation and repository setup | Completed (not committed: no git author configured) |
| 2 | PostgreSQL and database architecture | Completed (approved 2026-11-14) |
| 3 | FastAPI backend foundation | Completed (approved 2026-11-14) |
| 4 | Authentication and authorization | Completed (approved 2026-11-14) |
| 5 | Frontend foundation | Completed (approved 2026-11-14) |
| 6 | Tourism location management | Completed (approved 2026-11-14) |
| 7 | Interactive maps | Completed (approved 2026-11-14; production tile source: municipal decision pending) |
| 8 | Location-specific QR codes | Completed (approved 2026-11-14; production domain needed before printing) |
| 9 | Interactive 3D landmark | Completed (approved 2026-11-14; placeholder model until an approved one exists) |
| 10 | Deterministic trip planner | Completed (approved 2026-11-14; walking times estimated until a measured matrix is imported) |
| 11 | AI provider integration | Completed (approved 2026-11-14; no working provider yet) |
| 12 | Verified knowledge base and RAG | Completed (approved 2026-11-15; real answers need a working AI key) |
| 13 | AI trip planner enhancement | Completed (approved 2026-11-15; descriptions only) |
| 14 | Docker and deployment architecture | **Completed, awaiting approval** (tested on this computer; no real server yet) |
| 15 | Integration testing and MVP validation | Not Started |
| 16 | MVP demonstration and documentation | Not Started |

---

## Phase 0 — Repository research and architecture review

**Status:** Completed. Report: [PHASE_0_ARCHITECTURE_REVIEW.md](PHASE_0_ARCHITECTURE_REVIEW.md). Reviewed GrantFlow-AI (primary reference) and ArtizanE (secondary). HRMS and Appointment repositories are not accessible. Outstanding: the API key committed in GrantFlow's `backend/.env.example` must be rotated by the team.

---

## Phase 1 — Project foundation and repository setup

**Status:** Completed, awaiting approval · 2026-11-14

### Work completed
- Git repository initialised (`main` branch) at the project folder root (ADR-16). **Nothing committed yet.**
- Root configuration: `.gitignore`, `.gitattributes`, `.editorconfig`, `.env.example`, `.pre-commit-config.yaml` (gitleaks, hygiene hooks, ruff).
- Backend skeleton: package folders `api/v1`, `core`, `models`, `schemas`, `repositories`, `services`, `ai`; minimal typed `Settings` (wildcard CORS rejected); app factory; `GET /api/v1/health`; OpenAPI docs at `/api/docs` (off in production); Dockerfile (non-root user).
- Frontend skeleton: Vue 3 + TypeScript + Vite 8 + Tailwind 4 + Pinia + Vue Router + vue-i18n (sq default, en fallback, semantic keys); bilingual placeholder home page with a language switch; ESLint + Prettier + Vitest; Vite proxy `/api` → backend; Dockerfile (dev server).
- Development `docker-compose.yml` with PostgreSQL 16 (pgvector image), bound to `127.0.0.1:5435`, requires `POSTGRES_PASSWORD`.
- `scripts/check.sh` runs every quality gate. README with setup instructions. `.claude/launch.json` with relative paths for the desktop preview.

### Files added
`.gitignore`, `.gitattributes`, `.editorconfig`, `.env.example`, `.pre-commit-config.yaml`, `docker-compose.yml`, `README.md`, `.claude/launch.json`,
`backend/{pyproject.toml, requirements.txt, requirements-dev.txt, .env.example, .dockerignore, Dockerfile}`, `backend/app/main.py`, `backend/app/core/config.py`, `backend/app/api/v1/{__init__,health}.py`, package `__init__.py` files, `backend/tests/test_health.py`, `backend/alembic/.gitkeep`,
`frontend/{package.json, package-lock.json, vite.config.ts, tsconfig*.json, env.d.ts, eslint.config.ts, .prettierrc.json, index.html, .env.example, .dockerignore, Dockerfile}`, `frontend/public/favicon.svg`, `frontend/src/{main.ts, App.vue, router/index.ts, assets/main.css, i18n/index.ts, i18n/locales/{sq,en}.json, i18n/i18n.spec.ts, views/HomeView.vue, views/HomeView.spec.ts}`, `.gitkeep` placeholders,
`infrastructure/README.md`, `scripts/check.sh`, `docs/{IMPLEMENTATION_PROGRESS.md, ARCHITECTURE_DECISIONS.md}`. Moved: `PHASE_0_ARCHITECTURE_REVIEW.md` → `docs/`.

### Tests performed (all executed on 2026-11-14)
| Check | Result |
|---|---|
| `ruff check` / `ruff format --check` (backend) | Passed |
| `mypy app` | Passed (no issues, 12 files) |
| `pytest` | **5 passed**: health, OpenAPI exposure, docs disabled in production, wildcard CORS rejected, CORS parsing |
| `eslint .` / `prettier --check` (frontend) | Passed |
| `vitest run` | **4 passed**: sq/en key parity, Albanian default, locale guard, HomeView renders sq and switches to en |
| `vue-tsc -b && vite build` | Passed (JS 153 kB / 56 kB gzip) |
| Backend starts independently (`uvicorn` on 8010) | `GET /api/v1/health` → `{"status":"ok","environment":"development"}`; `/api/docs` → 200 |
| Frontend starts independently (Vite on 5180) | Page renders. Language switch sq ↔ en works. No horizontal scroll at 375 px width. No console errors |
| Vite proxy | `GET http://localhost:5180/api/v1/health` → ok |
| `docker compose up -d db` | Healthy. Port bound to `127.0.0.1:5435` only. `vector` 0.8.7 available (not enabled). Without `.env`, compose refuses to start (password required) |
| `docker build` backend + frontend | Both images build. Backend container serves `/api/v1/health` |
| `pre-commit run --all-files` | All hooks passed, including gitleaks (Docker) |

### Outstanding issues / known limitations
- `npm audit`: 11 moderate advisories in **dev-only** tooling (`glob`/`minimatch` via the ESLint/editorconfig chain). Nothing in the shipped bundle. The only offered fix is `--force` with breaking downgrades, so not applied. Re-check in Phase 15.
- Transitive Python dependencies are not locked (ADR-17).
- No CI pipeline yet: the Git hosting decision is pending.
- Windows Application Control on this machine blocks pre-commit's Go toolchain and git-lfs, and blocked running `mypy.exe` directly (`python -m mypy` works) (ADR-19).
- Local `.env` and `backend/.env` were created for testing (gitignored, random local DB password).

### Decisions made
ADR-16 to ADR-20 in [ARCHITECTURE_DECISIONS.md](ARCHITECTURE_DECISIONS.md).

### Next recommended actions
1. Make the first commit once a git author is configured. The team asked to continue without committing for now.

---

## Phase 2 — PostgreSQL and database architecture

**Status:** Completed, awaiting approval · 2026-11-14 · Details and ERD: [DATABASE.md](DATABASE.md)

### Work completed
- Dependencies added (exact pins): `sqlalchemy[asyncio]` 2.1.8, `asyncpg` 0.32.0, `alembic` 1.20.1.
- Settings: `DATABASE_URL` is required (must be `postgresql+asyncpg://`, no default), plus `DATABASE_ECHO` and `DATABASE_NULL_POOL`.
- `app/db/base.py`: constraint naming convention, UUID primary-key and timestamp mixins. `app/db/session.py`: lazily created engine and sessionmaker, `get_db` dependency.
- 13 tables: `users`, `roles`, `user_roles`, `categories`, `category_translations`, `places`, `place_translations`, `place_media`, `opening_hours`, `opening_hours_exceptions`, `place_travel_times`, `qr_codes`, `audit_logs`.
- Initial Alembic migration (autogenerated, reviewed by hand, plus the reference roles admin/editor/approver). Async `env.py` that reads the URL from settings.
- Demo seed (`python -m app.seed.demo [--reset]`): idempotent, refuses to run in production, and every demo row is flagged and labelled `[DEMO]`.
- Test infrastructure: a dedicated `stacknova_test` database recreated and migrated per session; each test is rolled back.

### Files added / modified
Added: `backend/alembic.ini`, `backend/alembic/{env.py, script.py.mako}`, `backend/alembic/versions/20261114_deec839fd022_initial_schema.py`, `backend/app/db/{__init__,base,session}.py`, `backend/app/models/{enums,user,category,place,media,qr,audit}.py`, `backend/app/seed/{__init__,demo}.py`, `backend/tests/{__init__,conftest,test_schema,test_seed}.py`, `docs/DATABASE.md`.
Modified: `backend/app/models/__init__.py`, `backend/app/core/config.py`, `backend/requirements.txt`, `backend/.env.example`, `docs/IMPLEMENTATION_PROGRESS.md`, `docs/ARCHITECTURE_DECISIONS.md`, `README.md`. Removed: `backend/alembic/.gitkeep`.

### Tests performed (all executed on 2026-11-14 against PostgreSQL 16 in Docker)
| Check | Result |
|---|---|
| `alembic upgrade head` → `check` → `downgrade base` → `upgrade head` (dev DB) | Passed. No model/migration drift |
| `pytest` | **51 passed** (5 from Phase 1 + 42 schema + 4 seed) |
| Schema tests cover | migration drift + downgrade/upgrade round trip; reference roles; safe defaults; slug uniqueness/format; coordinate, duration and fee ranges; free-with-fee rejected; **publish without approval rejected**; enum values enforced in SQL; category RESTRICT; one translation per locale; locale format; future locale (`sr-Latn`) accepted; hours order/weekday; split hours; closed exception without hours; one primary image; primary must be an image; rights default false; alt-text JSON shape; QR code format and uniqueness; case-insensitive email uniqueness; multi-role users; place delete cascades but keeps the QR code (place set to NULL); user delete keeps content |
| Seed tests cover | idempotent; every demo row flagged, prefixed `[DEMO]` and unverified; draft/in-review/published all present; reset removes only demo rows and keeps categories |
| Seed run twice on dev DB | 6 categories, 5 places (3 published, 1 in review, 1 draft), 10 translations, 20 opening-hours rows, 5 QR codes. Same counts after the second run |
| ruff, ruff format, mypy (24 files) | Passed |
| Frontend gates (unchanged) | Passed |
| Backend restart | Health OK. Startup fails clearly if `DATABASE_URL` is missing |

### Known limitations
- Opening hours cannot cross midnight (MVP scope).
- The approver ≠ submitter rule, the requirement for sq + en before publishing, and hiding media without rights are **not yet enforced**: they belong in the service layer in Phases 4 and 6. The database only guarantees that published rows have approval timestamps.
- No staff users are seeded; the admin bootstrap comes in Phase 4.
- Demo coordinates are placeholders around an approximate centre point, not verified locations.
- The Category taxonomy is a proposal that needs municipal confirmation.

### Decisions made
ADR-21 to ADR-24 in [ARCHITECTURE_DECISIONS.md](ARCHITECTURE_DECISIONS.md).

### Next recommended actions
1. Review the schema ([DATABASE.md](DATABASE.md)), especially the place fields and the category list, ideally with the Municipality's content owner.
2. Phase 3: backend API foundation (error envelope, logging, DB readiness check, public read-only endpoints for categories and published places).
3. Still needed: git author/hosting, production domain, the five pilot sites, 3D model, AI provider/budget.

---

## Phase 3 — FastAPI backend foundation

**Status:** Completed, awaiting approval · 2026-11-14 · API reference: [API.md](API.md)

### Work completed
- **Error handling:** an `AppError` hierarchy (`NotFound`, `Conflict`, `Unauthorized`, `Forbidden`, `BusinessRule`, `ServiceUnavailable`). Every error uses one envelope that includes `request_id`. Validation errors never echo values. Unexpected exceptions are caught in the request middleware (so the request id survives), logged with the traceback, and returned as a generic 500.
- **Structured logging:** JSON (one object per line) or readable text, chosen by `LOG_FORMAT`. A log-record factory adds the request id to every record. One access-log line per request (method, path without the query string, status, duration). Uvicorn's own access log is disabled, so lines aren't duplicated and query strings aren't logged.
- **Request id middleware** (pure ASGI): keeps a valid incoming `X-Request-ID` or generates one, and returns it in the response header (exposed through CORS).
- **Settings:** `LOG_FORMAT`, `TIMEZONE` (validated, default `Europe/Belgrade`), `SHOW_DEMO_CONTENT` (rejected if enabled in production; off by default in production), `PUBLIC_CACHE_SECONDS`.
- **Dependencies:** `DbSession`, `AppSettings` (the settings of the running app instance), and `RequestLocale` (`?lang` → `Accept-Language` with q-values → `sq`).
- **Layers:** `repositories/public_content.py` is the only way public code reads places: published only, active category, demo visibility, a translation required in the requested language. `services/public_content.py` handles language fallback for categories, opening hours valid today, and the 30-day exceptions window. Schemas: `Page[T]`, `ErrorResponse`, and public category/place schemas with no workflow fields.
- **Endpoints:** `/health`, `/health/ready` (database check, 503 if down), `/public/categories`, `/public/places` (category filter, search with Albanian letter folding, pagination), `/public/places/{slug}`.
- **OpenAPI:** tags, error models on every route, and a documented 404.
- **Dependency added:** `tzdata` 2026.6 (time zones on Windows and slim images).

### Files added / modified
Added: `backend/app/core/{errors,logging,middleware,dependencies}.py`, `backend/app/schemas/{common,public}.py`, `backend/app/repositories/public_content.py`, `backend/app/services/public_content.py`, `backend/app/api/v1/public.py`, `backend/tests/{api_helpers,test_public_api}.py`, `docs/API.md`.
Modified: `backend/app/main.py`, `backend/app/core/config.py`, `backend/app/api/v1/{__init__,health}.py`, `backend/tests/test_health.py`, `backend/requirements.txt`, `backend/.env.example`, docs.

### Tests performed (all executed on 2026-11-14)
| Check | Result |
|---|---|
| `pytest` | **106 passed** (51 from earlier phases + 55 new) |
| New health/infrastructure tests | liveness; readiness OK and **503 on DB outage** (no internals leaked); OpenAPI paths and error models; production disables docs; demo visibility defaults; demo can't be enabled in production; unknown time zone and non-asyncpg URL rejected; 404/405 envelopes; **unexpected error → generic 500 with request id, traceback logged with the same id**; request id generated, kept if valid, replaced if invalid; CORS exposes the request id; access log has no query string; JSON formatter output |
| New public API tests | only published places listed; draft/in-review/archived/missing → same 404; demo hidden when disabled and flagged when shown; inactive categories hidden; no workflow fields exposed; default Albanian; `?lang`, Accept-Language with q-values, and precedence between them; place missing a translation not listed in that language; unsupported `lang` → 422 without echoing it; category filter; search (case, `ë`→`e`, short description, `%`/`_` literal); sorting by name per language; pagination; invalid parameters; detail fields; seasonal hours and exception window; slug validation; category counts exclude unpublished/demo; cache headers on success only |
| ruff, ruff format, mypy (33 files) | Passed |
| Frontend gates | Passed (unchanged) |
| Live smoke test (seeded dev DB, through the Vite proxy) | `/health/ready` ok; categories with counts (3 × 1, 3 × 0); 3 published demo places listed in Albanian; detail in English with 6 weekly hour rows; draft place → 404 `place_not_found`; search "shembull" → 3; `Cache-Control`, `Vary`, `X-Request-ID` present; access log lines carry the request id |

### Known limitations
- Search is substring matching (ILIKE with letter folding), which is enough for tens of places. Full-text ranking can come later if needed.
- A published place missing a translation in the requested language is silently left out. Phase 6 makes sq + en mandatory before publishing.
- No rate limiting yet (Phase 4 for login, Phase 14 at nginx). Security headers will be set at nginx in Phase 14.
- Media, nearby places and admin endpoints come in Phases 4–6.

### Decisions made
ADR-25 to ADR-27 in [ARCHITECTURE_DECISIONS.md](ARCHITECTURE_DECISIONS.md).

### Next recommended actions
Phase 4: staff authentication and authorization (cookie sessions + CSRF, roles admin/editor/approver, login rate limiting, audit logging, admin bootstrap script).

---

## Phase 4 — Authentication and authorization

**Status:** Completed, awaiting approval · 2026-11-14 · Security model: [SECURITY.md](SECURITY.md)

### Work completed
- **Session model (ADR-28, revises ADR-4):** server-side sessions instead of JWT. An opaque token sits in an httpOnly / Secure / SameSite=Strict cookie scoped to `/api`; only hashes are stored. Idle (60 min) and absolute (10 h) limits. Revocation is immediate.
- **CSRF:** a synchronizer token bound to the session, sent as `X-CSRF-Token` and required on every state-changing admin request.
- **Passwords:** bcrypt (cost 12; refused below 12 outside dev/test), password policy, forced change of temporary passwords, the same response for unknown/wrong/inactive, and a dummy-hash timing guard.
- **Login rate limiting:** per IP (20/min) and per email (5 failures / 15 min, including unknown emails), with `429` + `Retry-After`. Client IP comes from `X-Forwarded-For` only behind trusted proxies.
- **RBAC:** a permission registry (`app/core/permissions.py`); roles admin/editor/approver mapped to 7 permissions with separation of duties; `require_permission(...)` guards; permissions recomputed on every request.
- **Staff administration:** list, create (temporary password), update name/roles/active state, password reset. Self-lockout and last-admin protection.
- **Audit log:** a `record_audit` helper (same transaction); login/logout/failures/password/user events; `GET /admin/audit-logs` with filters.
- **Bootstrap:** `python -m app.scripts.create_admin` (password via a no-echo prompt or `STACKNOVA_ADMIN_PASSWORD`); re-running it recovers the account.
- **Migration** `fdcf3f8fcfa4`: `staff_sessions` table and `users.must_change_password` / `password_changed_at`.
- **Dependency added:** `bcrypt` 5.0.0.

### Files added / modified
Added: `backend/app/core/{auth,permissions,security,rate_limit,client_ip}.py`, `backend/app/models/session.py`, `backend/app/schemas/admin.py`, `backend/app/services/{auth_service,user_admin_service,audit}.py`, `backend/app/api/v1/admin.py`, `backend/app/scripts/{__init__,create_admin}.py`, `backend/alembic/versions/20261114_fdcf3f8fcfa4_staff_sessions_and_password_state.py`, `backend/tests/{test_auth,test_admin_users}.py`, `docs/SECURITY.md`.
Modified: `backend/app/{main.py, core/config.py, core/errors.py, models/__init__.py, models/user.py, api/v1/__init__.py}`, `backend/tests/api_helpers.py`, `backend/pyproject.toml`, `backend/requirements.txt`, `backend/.env.example`, docs.

### Tests performed (all executed on 2026-11-14)
| Check | Result |
|---|---|
| `pytest` | **170 passed** (106 earlier + 64 new) |
| Auth tests | cookie attributes (HttpOnly only on the session cookie; Secure, SameSite=Strict, Path=/api on both); only token hashes stored; case-insensitive email; wrong password / unknown email / inactive give identical 401s and are audited with a reason; success audited without secrets; me requires a session; forged cookie rejected; absolute and idle expiry; deactivation ends the session; activity extends the idle deadline; CSRF missing/empty/wrong/other session's token → 403 with no side effect; logout revokes server-side and clears cookies; temporary password blocks everything but password change; password change ends other sessions only; 6 password-policy cases (no echo); per-email lockout with Retry-After; unknown emails lock the same way; success resets failures; per-IP limit; limiter unit test; client IP behind trusted / untrusted proxies |
| RBAC / admin tests | role→permission mapping is complete; separation of duties; route permission matrix; anonymous → 401; public API unaffected; create user (normalized email, temporary flag, audit, no password echo); 5 validation cases; CSRF required; role change applies to an open session; deactivation ends sessions and blocks login; self-lockout ×2; last-admin protection; 404 for unknown users; password reset ends sessions and forces a change; can't reset own password via the admin route; audit listing order, filters, actor email, no secrets; bootstrap script creates and then recovers; weak bootstrap password rejected |
| Migration | upgrade on the dev DB; `alembic check` reports no drift; downgrade/upgrade round trip in the test suite |
| ruff, ruff format, mypy (46 files), frontend gates | Passed |
| Live smoke test (dev DB, through the Vite proxy, curl cookie jar) | bootstrap admin → login sets both cookies with the expected attributes → `/users` blocked with `password_change_required` → password change without CSRF `csrf_failed` → with CSRF `204` → `/users` OK → audit shows bootstrap/login/password_change → logout `204` → `/me` `not_authenticated` → 5 bad logins `401`, 6th `429` |

### Known limitations
- Rate-limit counters are per process and reset on restart (fine for the single-process MVP; nginx limits come in Phase 14).
- No 2FA, no "active sessions" view, no email-based password reset (there is no mail service; an admin resets passwords).
- The dev admin `dev.admin@stacknova.test` was created for the smoke test with a random password that was discarded. Run `python -m app.scripts.create_admin --email dev.admin@stacknova.test --name "Dev Admin"` to set your own.

### Decisions made
ADR-28 to ADR-30 in [ARCHITECTURE_DECISIONS.md](ARCHITECTURE_DECISIONS.md).

### Next recommended actions
Phase 5: frontend foundation (router with locale prefixes, Pinia, Axios client with CSRF handling, layouts, language selector, auth guards).

---

## Phase 5 — Frontend foundation

**Status:** Completed, awaiting approval · 2026-11-14 · Design: [DESIGN.md](DESIGN.md)

### Work completed
- **Design system:** a palette drawn from the town (limestone, walnut, Erenik teal, ochre focus), self-hosted Alegreya + Alegreya Sans, a type scale, and the arch motif. The design plan was reviewed against generic defaults before building (cream + terracotta rejected).
- **Routing:** language-prefixed public routes (`/sq/...`, `/en/...`); `/` and prefix-less paths redirect to the preferred language (saved choice → browser → Albanian). Admin under `/admin` (sign-in and password pages on separate records). Titles are translated per page.
- **Auth guards:** a pure, unit-tested `adminGuard`: anonymous → sign-in with a redirect back; signed-in users are kept off the sign-in page; a temporary password forces the change page first; permission → forbidden page. `safeRedirect` prevents open redirects.
- **Axios client:** same-origin `/api/v1` with credentials. `X-CSRF-Token` on POST/PUT/PATCH/DELETE (from the session response, falling back to the readable cookie after a reload). `Accept-Language`. Every failure normalised to `ApiError {code, status, requestId, details}`. A 401 from an admin call ends the session in the store.
- **Pinia auth store:** session loaded once from `/auth/me`; login, logout (clears even if the request fails), change password, `can()` for display only. Nothing sensitive is stored in localStorage (only the language preference).
- **i18n:** vue-i18n with semantic keys, full sq/en strings, and error-code → message mapping (unknown codes get a generic message, never raw text).
- **Components:** AppButton, TextField (accessible labels, hints and errors), LoadingState, ErrorState (translated message + request reference + retry), DemoBadge, LanguageSwitcher, SkipLink, SiteHeader, BottomNav (phones), SiteFooter, CategoryIcon. Composables `useAsync` (race-safe) and `useLocaleRoute`.
- **Layouts:** PublicLayout, AdminAuthLayout, AdminLayout (sidebar / phone drawer, permission-filtered nav, sign-out, returns to sign-in when the session ends).
- **Views:** Home (live categories with counts and published places from the API, demo badge), ComingSoon (explore / map / plan / place, so navigation works end to end), NotFound, Login, ChangePassword (forced or voluntary; shows the API's policy problems), Dashboard (roles and permissions in plain language, session end time), Forbidden.
- **Dependencies added** (frontend): `lucide-vue-next` (icons, ISC), `@fontsource/alegreya` and `@fontsource/alegreya-sans` (self-hosted fonts, OFL).

### Files added / modified
Added: `frontend/src/{types/api.ts, services/{http,publicApi,adminApi}.ts, stores/auth.ts, router/guards.ts, composables/{useAsync,useLocaleRoute}.ts, i18n/errors.ts}`, `frontend/src/components/{ui/{AppButton,TextField,LoadingState,ErrorState,DemoBadge}.vue, layout/{LanguageSwitcher,SiteHeader,BottomNav,SiteFooter,SkipLink}.vue, layout/publicNav.ts, place/CategoryIcon.vue}`, `frontend/src/layouts/{PublicLayout,AdminAuthLayout,AdminLayout}.vue`, `frontend/src/views/public/{HomeView,ComingSoonView,NotFoundView}.vue`, `frontend/src/views/admin/{LoginView,ChangePasswordView,DashboardView,ForbiddenView}.vue`, tests (`services/http.spec.ts`, `router/guards.spec.ts`, `stores/auth.spec.ts`, `views/views.spec.ts`), `docs/DESIGN.md`.
Modified: `frontend/src/{main.ts, router/index.ts, i18n/index.ts, i18n/locales/{sq,en}.json, i18n/i18n.spec.ts, assets/main.css}`, `frontend/package.json`/lock, `backend/tests/conftest.py`, docs. Removed: the Phase 1 placeholder `views/HomeView.vue` and its spec.

### Tests performed (all executed on 2026-11-14)
| Check | Result |
|---|---|
| Frontend `vitest` | **43 passed**: HTTP client (base URL, language, CSRF only on unsafe methods, cookie fallback, error normalisation incl. header request id and network errors, 401 handler only for admin non-login calls); guards (5 scenarios) + `safeRedirect` (6 cases incl. open-redirect attempts); i18n (key parity, no empty strings, no dotted keys, browser/saved preference, error-code mapping); auth store (401 → anonymous, single load, network error, permissions, forced change, logout clears on failure); rendered app (redirects, home with API data + demo badge + duration, language switch keeps the page and updates `lang`/title, translated error with reference + retry, 404 page, skip link + labelled navs, admin redirect, sign-in → dashboard with plain-language permissions, temporary password → password page, translated sign-in error) |
| ESLint, Prettier, vue-tsc, production build | Passed. Bundle ≈ 83 kB gzip JS (vue-i18n ≈ 43 kB of it) + 5 kB CSS |
| `npm audit --omit=dev` | 0 vulnerabilities in shipped dependencies |
| Backend suite | **170 passed** (after fixing a test-isolation issue, below) |
| Browser, real API + seeded DB | **375 px:** arch hero, bottom tab bar, language switch, categories with counts, 3 demo places with badge, no horizontal scroll, fonts loaded (Alegreya 700, Alegreya Sans 400/500). **768 px:** header nav replaces the bottom bar, two-column categories, Albanian `ë`/`ç` correct. **1280 px:** arch constrained to 768×447 (fixed after review; it had flattened into a dome), no overflow. Fresh load makes exactly 2 API calls, both 200. **Admin at 375 px:** `/admin` → sign-in page with Albanian title; a live failed sign-in shows "Email-i ose fjalëkalimi është i pasaktë." with the server's request reference |

### Issues found and fixed during the phase
- Two `/admin` parent routes made `/admin` itself ambiguous, so it matched the sign-in layout. The sign-in and password pages now have their own paths.
- Permission codes containing dots (`places.edit`) used as i18n keys would never resolve. Keys now use `_`, and a test forbids dotted keys.
- **Backend test isolation:** the tests read the developer's `backend/.env`, so `COOKIE_SECURE=false` (local HTTP) broke two production-settings tests. `conftest.py` now pins secure defaults.
- Hero arch proportions on wide screens (design review).

### Known limitations
- **Albanian copy needs native-speaker review** by the Municipality.
- Explore, map, plan and place pages are placeholders (Phases 6, 7, 10).
- The admin dashboard only has an overview; content, QR, user and audit screens arrive with their phases. User management and the audit log exist in the API (Phase 4) but have no UI yet.
- vue-i18n ships its runtime message compiler (≈ 43 kB gzip). Precompiling messages could save about 15 kB later.
- No Playwright E2E or automated accessibility (axe) run yet (Phase 15). In the browser pane, mouse clicks under viewport emulation were unreliable, so form submission was verified with `requestSubmit()`.

### Decisions made
ADR-31 to ADR-32 in [ARCHITECTURE_DECISIONS.md](ARCHITECTURE_DECISIONS.md).

### Next recommended actions
Phase 6: tourism location management (public listing, search and detail pages; admin create/edit, translations, opening hours, media upload, review and publish workflow).

---

## Phase 6 — Tourism location management

**Status:** Completed, awaiting approval · 2026-11-14 · API: [API.md](API.md) · Decisions: ADR-33, ADR-34

### Work completed
**Backend**
- **Editing rules and workflow (ADR-33):** draft (editors) → in review (locked) → published (approvers only, live and audited per field) → archived (locked). Actions submit / approve / reject (note required) / unpublish / archive / restore, offered via `allowed_actions`. **Four eyes:** an approver can't approve their own submission. Slug fixed after first publication.
- **Publish checklist:** both languages with a description, a verification source, and known opening hours (blocking). Warnings: coordinates outside Gjakova, demo content, no rights-confirmed photo, unconfirmed rights, missing alt text. Checked at submit and approve, and on every edit of a published place.
- **Admin place API:** list (status / category / search filters), create (slug generated with Albanian letters folded), detail, update (translations added, changed or removed), opening hours replace (overlap, order, duplicate-date and mode validation), workflow endpoint, categories for the form.
- **Photos (ADR-34):** `StorageService` protocol + `LocalStorage` (atomic writes, path containment). Pillow pipeline: format detected from content, pixel-bomb limit, minimum size, orientation, **EXIF/GPS stripped**, WebP 480/960/1600. Rights gating, cover photo (one per place, automatic promotion when the cover is deleted), files cleaned up on failure. Upload read capped at the size limit.
- **Public API:** cover image on list items, all rights-confirmed images on details, up to 4 nearby places within 3 km (haversine, straight line). `/media` served by FastAPI in development.
- **Migration** `2599d7eba1d7`: `places.review_note`. Model relationship `Place.media`.
- **Dependencies:** `pillow` 13.0.0, `python-multipart` 0.0.33 (already present transitively, now pinned).

**Frontend**
- **Explore:** search, category chips (empty categories hidden), result count, list with photos or a letter placeholder, "Show more", empty state with "Clear filters". Filters live in the URL.
- **Place page:** demo banner, responsive gallery (`srcset`, lazy, fixed dimensions), description and history, a visit panel (duration, price and notes, accessibility, week table with today highlighted in the Europe/Belgrade time zone, special dates within 30 days), contact (tel/mailto/website with `noopener`), link to the map (Phase 7), "verified on" date, nearby places with distances. A friendly page when a place is unavailable.
- **Admin:** Places in the navigation (for content roles only); places list with status tabs, search and pagination; the editor with details, bilingual texts (tabs), opening-hours editor, photo manager (upload with rights confirmation, alt text in both languages, credit, licence, cover, remove), and a workflow panel (status, history, approver's note, checklist, server-allowed actions, required note for reject/unpublish, confirmation for archive/unpublish). Read-only when the server says so; warning banner when editing a published place.
- Guards gained "any of these permissions" (`anyPermission`). Vite proxies `/media`.

### Tests performed (all executed on 2026-11-14)
| Check | Result |
|---|---|
| Backend `pytest` | **223 passed** (170 before + 53 new: 31 places/workflow, 13 photos, 1 seed, plus parametrised cases) |
| Workflow tests | slug generation, uniqueness and conflicts; only editors create; 6 validation cases; unknown category; outside-Gjakova warning; full create→hours→submit→approve with the public page appearing; checklist blocks submit with exact codes; **own-submission approval refused**; reject needs a note and returns the place to the editor; in-review locked for editor and approver; 4 invalid transitions; unknown action → 422; published editable by approver only and live immediately; published place can't become incomplete (and nothing is persisted); per-field audit of published edits; slug locked after publication; unpublish/archive/restore; 6 opening-hours validation cases; split slots sorted, closed exception; list filters and permissions; categories endpoint |
| Photo tests | **EXIF/GPS and camera make removed from every variant**; variant sizes; no upscaling; text, SVG, broken GIF and tiny images rejected; GIF not accepted; size limit; upload → variants on disk under server-generated names → hidden from the public until rights are confirmed → shown with alt text and credit in detail and list → served as `image/webp`; cover switch and promotion on delete with files removed; permissions (approver on draft, editor on published, anyone in review) with nothing written; invalid upload writes nothing; CSRF required |
| Frontend `vitest` | **69 passed** (43 before + 26 new): formatting (distances, calendar dates without time-zone shift, weekday in Europe/Belgrade across midnight, grouping); form mapping (round trip, blanks → null, empty language omitted on create and removed on update, decimal commas, free clears the fee, hours normalisation); `anyPermission` guard; Explore (photos via srcset, empty categories hidden, URL filters, search, "Show more", clear filters); place page (price, accessibility, hours, special dates, credit, nearby, tel link, `noopener`, title, demo banner, unavailable page); admin (non-content admin → forbidden, checklist texts, submit disabled while blocked, approve flow with read-only → published banner, reject requires a message, create → navigate to the editor, translated server error) |
| ruff / mypy (52 files) / ESLint / Prettier / vue-tsc / build | Passed |
| **Live end-to-end on the dev stack** (script through the Vite proxy, real DB) | admin bootstrap → editor and approver created (temporary passwords changed) → editor completes the demo draft: checklist moves from 2 blocking issues to 0 → photo upload → editor's approve refused → submit → editor locked while in review (403) → approver publishes → public detail has 1 image and 3 nearby places (330/410/630 m) → photo served as `image/webp` without EXIF → audit trail update/hours/upload/submit/approve |
| **Browser** (real API) | Explore at 375 px (chips, count, demo badges, placeholders); place page at 375 px (md variant loaded, alt text, demo banner, nearby, no overflow, no failed requests) and 1280 px (two columns 712/352 px, lg variant); signed in as the dev editor: places list at 375 px (**layout bug found and fixed**: names were squeezed beside the badges); in-review place opens read-only with no actions and the checklist |

### Issues found and fixed during the phase
- `POST /places/{id}/media` would have been shadowed by `/places/{id}/{action}` (route order).
- `Place` had no `media` relationship (found by mypy).
- A refused edit of a published place left the change applied in the request's session (the test override lacked `get_db`'s rollback). The service now rolls back explicitly, and the test override mirrors `get_db`.
- `.webp` was served as `application/octet-stream` on Windows. Registered the MIME type.
- **Pre-existing flaky test (Phase 4):** audit rows used PostgreSQL `now()`, which is constant within a transaction, so events in one request had no reliable order. Timestamps are now set per event in Python.
- Seeded demo places skipped the new checklist. They now carry an explicit "DEMO DATA - not verified" source, and a test keeps seed and checklist aligned.
- Admin list layout on phones.

### Known limitations
- Published content is edited live by approvers (no revision drafts yet; ADR-33).
- Photo reordering exists in the API (`sort_order`) but has no drag-and-drop UI yet; the cover can be chosen.
- Category management UI is not built (categories are seeded; `categories.manage` is reserved).
- Search is substring-based. "Nearby" uses straight-line distance (walking routes arrive with the planner's travel matrix, Phase 10).
- Opening hours past midnight are not supported.
- Dev database: accounts `editor.dev@stacknova.test` and `approver.dev@stacknova.test` were created for the live test (random passwords, not stored); the demo park is now published with a generated demo photo. `python -m app.seed.demo` restores the demo state.
- Not yet run: Playwright E2E and axe accessibility scans (Phase 15).

### Next recommended actions
Phase 7: interactive map (Leaflet, markers from published places, preview cards, filters; decide the production tile source per ADR-10).

---

## Phase 7 — Interactive maps

**Status:** Completed, awaiting approval · 2026-11-14 · Details: [MAPS.md](MAPS.md) · Decisions: ADR-35, ADR-36

### Work completed
- **Tile research:** OSMF tile policy (heavy use forbidden, production websites count as heavy, no SLA); Protomaps PMTiles self-hosting; commercial free tiers (terms vary, some non-commercial only; to be confirmed on the official pricing pages). **Recommendation: self-hosted PMTiles on our nginx**, with a commercial provider as an interim option. OSM public tiles are for development only.
- **Backend:** `GET /api/v1/public/map`: all visible places as compact markers (published, active category, demo rules, language, optional category filter, rights-confirmed thumbnail, cap 500, cacheable).
- **Frontend:**
  - basemap adapter (`VITE_MAP_TILE_URL` / `_ATTRIBUTION` / `_MAX_ZOOM`; default OSM with required attribution); `LeafletMap` wrapper (divIcon pins with no HTML from data, keyboard-focusable buttons with `aria-label`, selected and demo styles, fit to markers, visitor marker, clean-up on unmount)
  - `MapView` (category chips, map/list toggle, count, "Show my location" with an error message and privacy note, preview card as a bottom sheet on phones and a floating card on desktop, nearby places within 3 km, "View details")
  - state in the URL, so place pages' "Show on the map" opens the marker
  - list view sorted by distance once the location is known
  - pure geometry helpers; Leaflet code-split into the map chunk
- **Dependencies:** `leaflet` 1.9.4 (BSD-2), `@types/leaflet` (dev).

### Tests performed (all executed on 2026-11-14)
| Check | Result |
|---|---|
| Backend `pytest` | **227 passed** (+4: every visible place without paging, sorted, thumbnail only if rights confirmed; unpublished and demo hidden as configured; language and category filter, invalid slug → 422; cache headers) |
| Frontend `vitest` | **80 passed** (+11: haversine, nearest within radius excluding origin, bounds; basemap defaults and env override with invalid-zoom fallback; **real Leaflet in jsdom**: accessible markers (role button, tabindex 0, aria-label), one selected pin, OSM attribution, click → select; map page: language, count, empty categories hidden, preview card from deep link with nearby + distances + details link, nearby navigation, close; category filter drops a filtered-out selection; list view sorted by the visitor's distance with "from you"; location denied message) |
| Lint, types, Prettier, build | Passed. Map chunk ≈ 160 kB raw (Leaflet), loaded only on `/map` |
| Browser, real API + OSM tiles | **375 px:** real Gjakova tiles, 4 demo pins (as buttons with names), attribution, no overflow; selecting a pin updates the URL and opens the card with 3 nearby places (330/410/630 m). **Two layout bugs found and fixed:** the card covered the selected marker (map now offsets the view to the visible area), and Leaflet's zoom control overlapped the card (stacking order). Deep link `?place=` opens on the marker above the card; list view; language switch keeps filter, selection and view. **1280 px:** floating card at left, selected marker clear of it, bottom bar hidden |

### Known limitations
- **Production tile source not chosen** (municipal decision, ADR-35). OSM public tiles must not be used in production.
- Geolocation cannot be exercised in the browser pane. It is covered by unit tests with a mocked `navigator.geolocation`. nginx's `Permissions-Policy` must allow `geolocation=(self)` (Phase 14).
- No marker clustering (not needed for tens of places).
- One category per pin colour; demo pins are walnut-coloured.

### Next recommended actions
1. Municipality: choose the production tile source (MAPS.md); approve a one-off PMTiles extract download if option B is chosen.
2. Phase 8: location-specific QR codes (stable `/q/<code>` URLs, generation and download for staff, friendly handling of inactive codes).

---

## Phase 8 — Location-specific QR codes

**Status:** Completed, awaiting approval · 2026-11-14 · Decision: ADR-37 · API: [API.md](API.md)

### Work completed
- **Backend:**
  - `PUBLIC_BASE_URL` setting: production refuses to start unless it is https and not localhost; a `qr_printable` flag otherwise
  - QR service: random 8-character codes from the unambiguous alphabet with a collision retry; stable URL; SVG/PNG rendering with `segno` (error correction Q, quiet zone)
  - public resolver `GET /public/qr/{code}`: active / inactive / unavailable / unknown, case-insensitive, `no-store`, anonymous aggregate scan counter
  - admin API (`qr.manage`): list with "what a scan shows now" (`live`, `inactive`, `no_place`, `place_not_public`), place picker, create, re-point / relabel / switch on and off / record installation date (audited), image download with test-file naming
  - migration `7f21a1e412f8`: `qr_codes.scan_count`, `last_scanned_at`
- **Frontend:**
  - `/q/:code` landing page (language-neutral): redirects to the place in the visitor's language using `router.replace`; friendly bilingual pages for switched-off, unavailable and unknown codes with "Explore places" and "Open the map"; retry on network errors
  - admin "QR codes" screen (nav for `qr.manage`): not-printable warning showing the current address, installation-approval reminder, create form, per-code preview (same-origin SVG), SVG/PNG download, copy address, "Try it", target state with place status, re-point, installation date, scan count and last scan, switch off/on
- **Dependency:** `segno` 1.6.6 (BSD, pure Python, no dependencies).

### Tests performed (all executed on 2026-11-14)
| Check | Result |
|---|---|
| Backend `pytest` | **245 passed** (+18: active resolution + scan counted twice incl. upper-case input + `no-store`; switched-off / not-published / no-place states; deleted place keeps the code working; demo place hidden when demo is off; unknown → 404, malformed → 422; editor/approver forbidden; create/list with target states, generated code format, URL and label, `printable` false on localhost, audit; **re-pointing changes the destination but not the code or URL**; deactivate/reactivate/installation date; unknown place/QR, CSRF; place options exclude archived; **PNG bytes identical to encoding the expected URL with error correction Q**; download naming with and without a final address; production requires the https address). Two Phase 3 tests updated to supply the production address |
| Frontend `vitest` | **89 passed** (+9: scan → place in the saved language; inactive and unavailable pages; unknown code in Albanian; retry after a network error; QR screen forbidden without `qr.manage`; not-printable warning, target states, plural scan count, image and download URLs; create, re-point (correct code), switch off; image URL builder) |
| Lint, types, Prettier, build | Passed |
| Live API (dev DB, seeded demo codes) | `demx33` → `active`, `demo-museum-2` (also as `DEMX33`); `demx55` (place in review) → `unavailable`; unknown → 404; `bad0code` → 422; scan counts incremented |
| Browser (375 px) | `/q/demx33` lands on the place page in English with the code page replaced in history; `/q/demx55` shows the friendly "not available right now" page with explore/map actions |

### Not verified here
- **The staff QR screen was not opened in the browser** (that needs an admin sign-in; the developer's own admin account was not used). It is covered by component tests and the image endpoint by backend tests. Check it at `/admin/qr`.
- No camera scan of a printed or on-screen code was performed (there's no QR decoder in this environment). The generated image is asserted byte-for-byte against `segno`'s encoding of the expected URL.

### Known limitations
- **The production domain must be fixed before printing** (municipal decision).
- Admin "Try it" clicks count as scans.
- The place editor does not yet show which QR codes point to a place (the QR screen does).

### Next recommended actions
Phase 9: interactive 3D landmark (`<model-viewer>`, placeholder model until an approved one exists).

---

## Phase 9 — Interactive 3D landmark

**Status:** Completed, awaiting approval · 2026-11-14 · Details: [3D.md](3D.md) · Decision: ADR-38

### Work completed
- **Evaluation:** model-viewer vs. hand-written Three.js (controls, keyboard, accessibility, lazy reveal, maintenance). model-viewer chosen. Its CDN decoder defaults were identified and neutralised.
- **Backend:**
  - GLB validator (header, chunks, JSON, glTF 2.0, geometry present, no external URIs, no CDN-decoded compression required, size limit)
  - `POST /admin/places/{id}/model` (editing rules as for photos, one model per place, stored unchanged, files cleaned up on failure, audited)
  - public `model_3d` + `has_model_3d` (rights-confirmed only); `.glb` MIME type
  - checklist warnings (rights, > 8 MB, missing alt text); `MAX_MODEL_MB` setting
  - migration `b81b70abfc50` (one model per place); admin media now includes `size_bytes`
- **Placeholder:** `app/seed/placeholder_model.py` writes a 48 kB generic stone bridge GLB (pure Python, no dependency). The demo seed attaches it to `demo-heritage-site-1` with `is_demo` and alt text saying it is not a real landmark. `--reset` now also deletes demo media files. Tests write media to a temporary directory.
- **Frontend:**
  - `Model3DViewer`: poster + "View in 3D (size)" button with a data hint; on-demand import of model-viewer; progress bar; touch/mouse/keyboard; text alternative; instructions; caption and credit; placeholder banner; WebGL fallback; retry on error; no auto-rotate with reduced motion
  - placed above the history text on place pages; "3D model" marker in lists
  - admin `ModelManager` in the place editor (preparation guidance, upload with rights/alt/caption in both languages, edit, remove); the photo grid now shows photos only
- **Dependencies:** `@google/model-viewer` 4.4.0 (Apache-2.0) and `three` ~0.183 (MIT, its pinned peer).

### Tests performed (all executed on 2026-11-14)
| Check | Result |
|---|---|
| Backend `pytest` | **268 passed** (+23: placeholder valid and self-contained; 12 rejection cases (not GLB, wrong magic, GLB v1, truncated, glTF 1.0, no geometry, remote buffer, external texture, Draco, Basis, meshopt, unknown extension); invalid JSON; native extensions and data URIs accepted; size limit; upload hidden until rights confirmed then exposed with alt/caption in the requested language, served as `model/gltf-binary` byte-identical; one model per place and re-upload after removal; invalid model writes nothing; editing-rule permissions; checklist warnings; seed attaches one labelled placeholder idempotently, and reset deletes its file) |
| Frontend `vitest` | **99 passed** (+10: byte formatting; nothing loaded before the click and the size is shown; accessible rotatable model with instructions; no auto-rotate with reduced motion; no-WebGL fallback; retry after load failure; error from the model file; placeholder banner; admin upload sends all fields; current model shows size, demo flag and hidden-until-rights) |
| Lint, types, Prettier, build | Passed. model-viewer is a separate ≈ 279 kB gzip chunk, loaded only on demand |
| **Browser (375 px, real API, seeded placeholder)** | Before the click: placeholder warning, "View in 3D (48 KB)", no viewer code downloaded. **Bug found:** setting `meshoptDecoderLocation` made model-viewer fetch a non-existent script eagerly, so loading failed. Fixed by leaving it unset. After the fix: model loaded in ≈ 3 s, **only `localhost:5180` contacted**, no failed requests, 49 kB transferred. Canvas is focusable with `role="img"` and an accessible name (our alt text + model-viewer's hint). Screenshot reviewed: the stone colour was darkened for contrast and the credit moved to its own line |

### Not verified here
- **Keyboard rotation/zoom in a live render:** the pane rendered 0 animation frames per second while hidden, so camera movement could not be observed. The key handlers (arrows / Page Up / Page Down) were confirmed in model-viewer's source, and the focusable, labelled element was confirmed in the browser.
- Touch gestures and AR on a real phone, and performance with a real multi-MB model (Phase 15 on devices).

### Known limitations
- **No real landmark model yet**: the placeholder must be replaced once the Municipality approves a model and its rights.
- Draco/meshopt-compressed models are not accepted (by design, ADR-38). Prepare models with quantization + WebP.
- The production CSP may need `blob:` for textures embedded in GLB files (Phase 14).

### Next recommended actions
Phase 10: deterministic trip planner (filters, opening-hours validation, precomputed walking times, feasible ordering, JSON itinerary, works without an LLM).

## Phase 10 — Deterministic trip planner

**Status:** Completed, awaiting approval · 2026-11-14 · Decision: ADR-39 · API: [API.md](API.md#trip-planner-phase-10)

### Work completed
- **Engine** (`app/services/planner/engine.py`, pure, no I/O): opening windows, waiting for opening, exact DFS with pruning over ≤ 8 candidates, deterministic objective (most stops → earliest finish → slug order), never past midnight.
- **Service:**
  - Loads published places in the chosen categories, weekly hours and date exceptions, and the verified walking matrix.
  - Applies wheelchair, hours and pace rules, and gives one reason for every place left out.
  - Builds local-time timelines that are correct across daylight-saving changes. Start can be the centre, the visitor's location or a place.
  - New settings `PLANNER_START_LATITUDE` and `PLANNER_START_LONGITUDE` (town-centre default, to be confirmed by the Municipality).
- **API:** `POST /public/plan` (`no-store`).
- **Import:** `app.scripts.import_travel_times` (CSV validated first, upsert, `--symmetric`, `--dry-run`, audited).
- **Frontend `/plan`** (replaces the placeholder page):
  - Form: time, interests, start, when, pace, wheelchair.
  - Results: numbered timeline with walking (estimated vs. measured), waiting for opening, visit times, closing times, links to the place and to the map; a "Not in this plan" list with reasons; plain-language warnings.
  - Settings are kept in the URL, and shared links run straight away. The visitor's location is never in the URL; if it is refused, the plan uses the centre and says so.
  - Times are shown in Gjakova time whatever the device's time zone.
- **Removed:** the now-unused "coming soon" page and its strings.

### Tests performed (all executed on 2026-11-14)
| Check | Result |
|---|---|
| Backend `pytest` | **601 passed**. Engine: windows, waiting, midnight, budget, tie-breaks, plus a **300-seed property test against brute force** for optimality and feasibility. API (21): full Monday plan with consistent timelines inside opening hours; interests; wheelchair; short budget (`not_enough_time` vs `does_not_fit`); places shut for the rest of the trip are `closed`; date exceptions; verified times used and labelled; start at a place or location; time validation; demo warning; import script (validation, symmetric, dry run, upsert, audit) |
| Frontend `vitest` | **106 passed** (+7: URL round-trip and junk rejected; location never in the URL and centre fallback; Gjakova time ↔ instant in winter, summer and on both DST change days; full page flow with timeline, waits, closing times, exclusions, warnings and URL; shared link runs at once in Albanian; nothing fits and server error; location refused) |
| Lint, types, Prettier, build | Passed |
| **Browser (375 px, real API, demo data)** | Monday 10:00, 3 hours: 3 stops from 10:00 to 12:03, each inside its opening hours (the place closing at 12:00 visited 11:09–11:29). Albanian and English, no horizontal scroll, no console errors. **Bug found:** at 22:10, closed places were listed as "Did not fit with the other stops"; the reasons were mapped wrongly. Fixed (`closed` / `not_enough_time` / `does_not_fit`), with a regression test, and re-checked in the browser |

### Not verified here
- "My location" with a real device GPS (the refusal path is tested; the success path was tested with a mocked position).
- Walking times on real streets: no verified matrix exists yet, so all legs in the demo are estimates.

### Known limitations
- Only the 8 nearest feasible places are searched exactly. Enough for the 5-site pilot; larger catalogues need Phase 13 or a heuristic.
- Estimates ignore the river, bridges and steps. **A measured walking matrix for the pilot sites is needed** (CSV import ready).
- The town-centre start point is a placeholder coordinate until the Municipality confirms it.
- Walking only. No public transport or cycling.

### Next recommended actions
Phase 11: AI provider integration (provider abstraction, configuration, timeouts, cost limits, no secrets in code), pending the Municipality's choice of AI provider.

## Phase 11 — AI provider integration

**Status:** Completed, awaiting approval · 2026-11-14 · Details: [AI.md](AI.md) · Decision: ADR-40

### Work completed
- **Interface** (`app/ai/provider.py`): `LLMProvider` protocol, request/result types, safe error kinds (retryable or not), `AIUnavailableError` (503 `ai_unavailable`), and `DisabledProvider` (default; no network).
- **Adapter** (`app/ai/openai_compatible.py`): Chat Completions over httpx for hosted OpenAI-compatible APIs and local Ollama/vLLM/llama.cpp.
  - Structured output: `json_schema`, `json_object` or `none`.
  - Status codes and network errors are mapped to safe kinds; `Retry-After` is read.
  - Truncated or empty answers are detected; redirects are not followed, so the key cannot be forwarded.
- **Service** (`app/ai/service.py`): daily token and cost caps checked against the worst case before sending; retries with backoff (1 s, 2 s, … max 10 s) for transient errors only; Pydantic validation; aggregate usage per day/task/model; one log line without content; `generate_or_none` for fallbacks.
- **Prompts** (`app/ai/prompts.py`): versioned templates; data goes in a delimited block that cannot be closed from inside. The first template is a bilingual connection check.
- **Guard** (`app/ai/guard.py`): size limit, credential and binary detection (nothing is sent); e-mail and phone redaction for visitor text.
- **Settings** with fail-fast validation: an external server needs https and privacy approval; a cost cap needs prices.
- **Data:** table `ai_usage_daily`, migration `3c6e1f0a9d42`.
- **Admin:** permission `ai.manage` (administrator role); `GET /admin/ai`, `POST /admin/ai/check` (audited); CLI `python -m app.scripts.ai_check [--send]`.
- **Investigation:** cloud vs. local, cost formula with example prices, Albanian quality (to be measured), privacy, hosting questions ([AI.md](AI.md)).
- **Dependencies:** `httpx` moved from dev-only to runtime (already pinned at 0.28.1, planned in Phase 0). No new package.

### Tests performed (all executed on 2026-11-14)
| Check | Result |
|---|---|
| Backend `pytest` | **661 passed** (+60 AI tests):<br>• settings: off by default; local hosts; 4 invalid configurations refused at startup; blank values mean unset; key hidden<br>• adapter against `httpx.MockTransport`: request body, auth header only with a key, 3 structured modes, 13 response failure mappings with no provider text leaking, timeout and connection errors, code-fence tolerance<br>• prompt data cannot escape its block; personal-data redaction; 6 guard refusals<br>• service: disabled fallback; success validated, counted and logged without content; retries with backoff; `Retry-After` capped; no retry on non-transient errors; retries exhausted; 3 invalid-output cases; daily token cap refuses before sending; other days do not count; cost estimate and cap; a guard refusal sends nothing; plain-text templates<br>• API: status when off; key and URL path never returned; editors and approvers refused; connection check success and failure (counted, audited, CSRF required); check when off |
| Lint, types (`app/`), frontend tests and build | Passed |
| Migration | Applied to the development database; the downgrade/upgrade round-trip test passed |
| Dev server | Restarted with the new code: the AI routes are listed and refuse requests without a staff session; health OK; `ai_check` reports "switched off" |

### Not verified here
- **No real AI server was called.** No provider is chosen, Ollama is not installed on this machine, and no paid service may be used without a cost discussion. The adapter is tested against simulated responses only. The first real check is `python -m app.scripts.ai_check --send` once a server is configured.
- Albanian answer quality of any model (Phase 12 evaluation set).

### Known limitations
- Concurrent requests can pass a daily cap by at most one request each (the check happens before sending).
- No admin screen yet: status and the check are API and terminal only.
- Claude would need its own adapter with the official SDK (≈ 100 lines, one dependency).

### Next recommended actions
- Municipality: choose hosted or local (privacy policy, hardware, budget), and a model.
- Phase 12: verified knowledge base and assistant, starting with a comparison of simple verified-content retrieval vs. vector RAG for 5 sites, and a bilingual test set of known questions.

## Phase 12 — Verified knowledge base and assistant

**Status:** Completed, awaiting approval · 2026-11-14 · Details: [ASSISTANT.md](ASSISTANT.md) · Decision: ADR-41

### Work completed
- **Comparison first:** keyword retrieval vs. vector RAG for 5 sites ([ASSISTANT.md](ASSISTANT.md)). Chosen: BM25 over verified content. No embeddings or pgvector until they are justified.
- **Data:** `knowledge_documents` (draft, approved or archived; source label; optional link and place) and `knowledge_chunks` (a derived index). Migration `5a8d2c7e4b19`.
- **Indexing:**
  - Places are split into description, history and practical-information parts per language. Facts are copied from the structured fields.
  - Documents are split at headings and paragraphs.
  - Places are reindexed on edit, hours change and every workflow step; documents on edit, approve and archive. The demo seed and `app.scripts.reindex_knowledge` rebuild everything.
- **Retrieval:**
  - BM25, with title words weighted higher and Albanian/English word forms matched by shared beginnings.
  - Words naming the kind of information wanted boost that kind of part; "when", "where", "kur" and "ku" are counted even though they are stopwords.
  - Language-aware, and published or approved content only, with the demo rules.
- **Assistant:**
  - Nothing relevant: no AI call.
  - With AI, a prompt template (versioned) answers from sources only. Answers are accepted only with valid citations and every number found in the cited sources.
  - Honest fallbacks in all other cases. Personal data is redacted, and questions are not stored or logged.
- **AI layer:** the schema sent to providers drops keywords that strict modes reject (lengths are still validated locally). The AI dependency moved to `app/ai/dependencies.py`.
- **API:**
  - `POST /public/assistant`, rate-limited.
  - Admin documents CRUD and workflow (four-eyes); text extraction from .txt/.md (.pdf once `pypdf` is approved); reindex; search test.
- **Frontend:**
  - The `/ask` page: question box, examples, checked answer or sources with links and source labels, explanations, "no verified information" with links to Explore and Map, and a privacy note. "Ask" was added to the header and the bottom bar.
  - The admin **Knowledge** page: list, editor with file import, approve/archive/restore, and a search test.
- **Evaluation:** a fictional bilingual dataset (5 places, 1 leaflet, 25 questions), `app.scripts.assistant_eval [--send]` (always rolled back), and the same dataset in the tests.
- **Tooling:** a dev launch configuration `stacknova-backend-ai-off` (AI forced off). Tests force AI off whatever `backend/.env` says.

### Tests performed (all executed on 2026-11-14)
| Check | Result |
|---|---|
| Backend `pytest` | **692 passed** (+31 knowledge tests):<br>• folding, tokens, 9 word-form cases, chunking, number equivalence and the check<br>• index freshness through the real admin API: drafts not indexed; edit, hours and unpublish reindex at once; practical facts copied exactly; demo and language filters; Albanian question finds an English leaflet<br>• **known-questions retrieval: 23/25, with exactly the 2 documented "hotel room" misses**<br>• scripted model: accepted answer with sources and redacted question; 4 unchecked answers (invented time, invented price, unknown source, no source) never shown; "not in sources"; AI failing or off; off-topic questions never reach the AI; cross-language document answer<br>• documents: four-eyes, editing removes from the index, archive, validation, text extraction<br>• reindex and search endpoints; public endpoint: no-store, rate limit (`429` + `Retry-After`), none, demo hidden, AI path |
| Frontend `vitest` | **116 passed** (+10): checked answer with linked sources, source label, external link safety, other-language and demo labels, question not in the URL; the 4 explanations; "none" in Albanian via an example; rate-limit error; knowledge page approve and search test; import → draft; access closed without rights |
| Lint, types, Prettier, build | Passed |
| Retrieval evaluation (dev DB, `assistant_eval`) | 23/25 (same as the tests) |
| **Browser (375 px, real API, AI forced off)** | Albanian question "Kur hapet muzeu?" → practical information of the demo museum first, with hours; off-topic "taksi" → "no verified information" with links; question not in the URL; no horizontal scroll; the 4-item bottom bar fits (94 px each). Console errors seen during the session came from hot reload mid-edit; none after a fresh load |

### Not verified here
- **Any real AI answer**: the configured key (copied from GrantFlow) is rejected by OpenAI. With a working key: `python -m app.scripts.assistant_eval --send`.
- The admin Knowledge page in the browser: it needs a staff sign-in, and the administrator password is only known to the owner. It is covered by component tests.
- PDF import (`pypdf` not installed: adding it as a dependency needs approval).

### Known limitations
- Keyword search can show unrelated pages for paraphrased questions (labelled "may be related").
- The number check can reject a correct answer that reformats a number unexpectedly; visitors then see the sources.
- Special closures are not in the index (the answer points to the place page).
- **Real content needed:** with only demo places, the assistant has little to say. The 5 pilot sites (and any leaflets) must be entered and approved.

### Next recommended actions
- Approve `pypdf` (pure-Python PDF text extraction, BSD licence, no dependencies) if staff will import PDFs.
- Provide a working AI key (or a local model) and run the evaluation with `--send` to measure Albanian answer quality.
- Phase 13: AI-enhanced trip planner (narratives and explanations on top of the deterministic plan, validated).

## Phase 13 — AI-enhanced trip planner

**Status:** Completed, awaiting approval · 2026-11-15 · Decision: ADR-42

### Work completed
- **Responsibilities split:** the deterministic planner still chooses places, order and times. The AI only writes an intro, one text per stop and a closing line, personalised to the chosen interests and pace, in Albanian or English.
- **Prompt template** `plan_narrative` (versioned). The model gets the planned stops only (facts and verified descriptions), never the excluded places.
- **Checks before anything is shown** (`app/services/planner/narrative.py`):
  - exactly the plan's stops in the plan's order;
  - every number appears in the plan data;
  - no other published place is named (either language);
  - no links;
  - no empty texts.
  - On failure the plan is shown without text, with an honest note.
- **Endpoints:**
  - `POST /public/plan/narrative` recomputes the plan on the server and shares the AI rate limit with the assistant.
  - `GET /public/features` tells the frontend whether AI is available.
  - An in-memory cache per identical plan avoids paying twice.
- **Frontend:**
  - A "Describe my walk" button, shown only when AI is available. It sends the shown plan's exact start time.
  - The intro sits above the timeline, each stop's text sits in its card, and the closing line comes at the end, with a note that the plan itself is unchanged.
  - A description that belongs to a different plan is ignored.
  - Failures are explained in both languages.
  - The visitor's location stays in memory only.
- **Not done (by design, ADR-42):** AI-proposed alternative routes. Alternatives should first be computed by the planner and only then explained by the AI.

### Tests performed (all executed on 2026-11-15)
| Check | Result |
|---|---|
| Backend `pytest` | **712 passed** (+20):<br>• 10 check cases: valid, numbers from the data, reordered, dropped, added, invented time, invented price, other place named, link, empty<br>• cache expiry and eviction<br>• endpoint: accepted text matches the unchanged plan, and the data sent contains planned stops only; 5 rejections (reorder, extra destination, invented time, another place named, provider timeout) still return the plan; the same plan is described once (cached) and a new language is a new request; AI off and empty plans make no call; `features`; shared rate limit |
| Frontend `vitest` | **119 passed** (+3): button only with AI, same request plus the exact start time, texts placed in the right stops, times untouched; a description for a different plan is ignored; "unverified" and error notices; no button when AI is off |
| Lint, types, Prettier, build | Passed |
| Browser (real API, AI forced off) | Plan for Monday 10:00 shown as before; `features` reports AI off, so there is no button; `/plan/narrative` returns the same 3 stops with `ai_off`; no console errors |

### Not verified here
- **A real model's descriptions** (quality, Albanian, and how often the checks reject them): the configured key is rejected by OpenAI. The UI with a text was verified with component tests only.

### Known limitations
- A model could invent a place that is not in our database. Names of known places are blocked, unknown names cannot be. The prompt forbids it; check during the pilot.
- The cache is per process and lost on restart.
- No AI alternatives (see above).

### Next recommended actions
- With a working key or local model, run `python -m app.scripts.assistant_eval --send` and describe a few plans in both languages to judge quality and the rejection rate.
- Phase 14: Docker and deployment architecture.

## Phase 14 — Docker and deployment architecture

**Status:** Completed, awaiting approval · 2026-11-15 · Guide: [DEPLOYMENT.md](DEPLOYMENT.md) · Decision: ADR-43

### Work completed
- **Images:**
  - backend: two stages, exact versions from the new `requirements.lock.txt`, uid 10001, code read-only, health check;
  - web: frontend build plus unprivileged nginx (uid 101), map tiles as build arguments.
- **`docker-compose.prod.yml`:**
  - `db` → `migrate` (one-shot, as owner) → `backend` → `web`, ordered by health checks;
  - an internal network for the database (no port, no internet);
  - volumes for the database, media and certificate challenges;
  - restart policies and log rotation;
  - read-only root filesystems, `cap_drop: ALL`, `no-new-privileges`;
  - secret files.
- **Least privilege in PostgreSQL:** the API connects as `stacknova_app` (rows only), created at first start. The shared `app-grants.sql` is re-applied after restores.
- **nginx:**
  - HTTPS (TLS 1.2/1.3), redirect, HSTS, a content security policy and the other security headers;
  - request size and time limits;
  - rate limits for the API, logins and AI requests; connection limit;
  - `/media` served from the volume with long caching and correct types (`.webp`, `.glb`);
  - app shell `no-cache`, hashed assets cached for a year, gzip;
  - JSON access log with paths only; request IDs passed to the API.
- **Settings:** secrets read from `/run/secrets` (`secrets_dir`); `.env.production.example` (no secrets); `init-secrets.sh` (random passwords, never printed).
- **Backups:** `backup.sh` (dump + media + checksums + retention), `restore-test.sh` (throwaway database), `restore.sh` (confirmation, recreate, rights, restore, migrate).
- **Monitoring:** `check-health.sh` for cron (container health, HTTPS checks, certificate expiry, API errors).
- **Fixes found by the production build:**
  - `bcrypt` was missing from `requirements.txt`;
  - duplicate nginx directive;
  - Git Bash path conversion in the scripts (the scripts now also run on Windows).
- **Docs:** [DEPLOYMENT.md](DEPLOYMENT.md): architecture, first deployment, HTTPS (municipal certificate or Let's Encrypt), secrets and rotation, firewall, least privilege, limits, logs and monitoring, backups and recovery targets, updates and rollback, local test.

### Tests performed (all executed on 2026-11-15)
| Check | Result |
|---|---|
| Backend `pytest` | **713 passed** (+1: settings read Docker secret files; an empty optional secret means "not set") |
| Frontend `vitest` | **119 passed** |
| Lint, types, Prettier, build | Passed |
| **Production stack on this computer** (staging mode, self-signed certificate, ports 8081/8443, its own volumes) | Built and started: `db` healthy → `migrate` exited 0 → `backend` healthy → `web` healthy |
| HTTP → HTTPS, headers | `/healthz` ok; HTTP redirects to `PUBLIC_BASE_URL`; HSTS, CSP, X-Frame-Options, nosniff, Referrer-Policy and Permissions-Policy present; `Server: nginx` without version; `X-Request-ID` passed through |
| App, API, media | App shell served; `/api/v1/health/ready` ok; demo seed run **as the rows-only role**; 3 published places; the 3D model served by nginx from the volume as `model/gltf-binary`, cached for a year; the assistant answered in search mode |
| Least privilege | The API connects as `stacknova_app`; `CREATE TABLE` denied, `DROP TABLE audit_logs` denied, `TRUNCATE users` denied, SELECT/INSERT/DELETE allowed |
| Network | Port 5432 closed from the host; the database container cannot resolve outside names |
| Limits | 2 MB body → 413; 12 logins with 12 fake `X-Forwarded-For` addresses → 429 after 5; assistant → 429 after the per-address limit |
| Backup and restore | `backup.sh`: 56 kB dump + 1 media file + checksums. `restore-test.sh`: checksums OK, migration `5a8d2c7e4b19`, 5 places, 10 translations, 1 media, 5 QR codes, 12 knowledge chunks, 5 audit entries. **Full `restore.sh` on the test stack**: site back up, data and model file present, the role's rights intact (writes rows, still cannot create tables) |
| Monitoring | `check-health.sh`: silent with exit 0 when healthy; with `web` stopped it lists the problems and exits 1 |
| CSP compatibility | No `eval`/`new Function` in any built bundle and no inline scripts, so the strict `script-src 'self'` fits |

### Not verified here
- **The site in a browser through the production stack:** the browser pane rightly refuses the self-signed certificate. Map tiles, the 3D viewer and the admin interface under the CSP still need a look in a browser with a trusted certificate (staging server, or Phase 15).
- A real Linux server, Let's Encrypt issuance and renewal, a host firewall, file permissions on Linux (Windows ignores 700/644), and off-site backup copying.
- The `check-health.sh` certificate-expiry check (no `openssl` in Git Bash here).

### Known limitations
- One API process: rate limits and the narrative cache are per process (as designed).
- The image tags `python:3.12-slim`, `node:22-slim`, `nginx-unprivileged:1.28-alpine` and `pgvector:pg16` follow upstream security patches; pin digests if the Municipality requires fully frozen images.
- No external error tracking (needs a data decision); logs stay on the server unless forwarded.

### Next recommended actions
- Municipality: server details (OS, Docker allowed, outbound internet, backup target), the domain and certificate route, and the map tile source (affects the CSP).
- Phase 15: integration testing and MVP validation (Playwright, including a run against this production stack).

## Business and events Phase B — Database and security foundations

**Status:** Implemented, awaiting Phase C approval. [Business and events plan](BUSINESS_EVENTS_IMPLEMENTATION_PLAN.md)

Phase A's connection issue was resolved by checking the existing healthy development Compose service with Docker named-pipe access. The backend connected at 127.0.0.1:5435 and found baseline revision `5a8d2c7e4b19`. A newly named PostgreSQL test database migrated to that baseline and passed all 713 existing tests before Phase B work began. No existing database was reset, no volume was removed and no credentials were changed.

### Schema and security

- Migration `c4d29f781e65` adds immutable `users.account_kind`, verification time and optional phone. Existing users are staff. The staff-only role relation uses a checked composite foreign key, and staff login, session authentication, account administration and bootstrap enforce the staff boundary.
- New tables are `owner_sessions`, `owner_account_tokens`, `businesses`, `business_submissions` and `business_review_conflicts`. They establish separate owner sessions, hashed single-use verification and recovery tokens, ownership and managed place linkage, request identity, and known owner/staff review conflicts. New business request payloads, immutable versions and publication transitions belong to Phases C and D.
- Approvers receive business and event review permissions, and editors receive event edit permission. Review guards reject self-review by contributors and recorded conflicts. Owner lookups filter by the authenticated owner at the query boundary.
- Owner registration inputs reject fields that grant privileges or verification. Password recovery revokes owner sessions, and owner requests use session-bound CSRF. There are no owner HTTP routes in this phase.
- The private file storage root is separate from public media and the Docker volume is mounted by the backend only. Document upload is disabled. Registration identifiers are optional by default. Production business onboarding and review are disabled until an approved policy release.

### Validation

- Alembic passed populated upgrade, model parity, downgrade and re-upgrade in a disposable database. The rehearsed staff user, role and session survived. A downgrade attempt with an owner account was refused and left the current revision intact. After the regression suite passed, the local development database was upgraded to `c4d29f781e65`. Staff account, role assignment, session and place counts matched before and after.
- Backend Ruff lint and formatting and mypy passed. All 723 backend tests passed against a fresh migration to the Phase B head. The ten new tests cover protected registration fields, staff and owner authentication isolation, staff administration, database role and account-kind constraints, CSRF, expiry and logout, token hashing and replay, password-recovery revocation, owner scoping, review permissions and conflict blocks, the production gate and private media isolation.
- Frontend ESLint, Prettier, Vue type checking, all 119 Vitest tests and the production build passed. The build reported the existing large model-viewer chunk. Docker Compose configuration validation passed with the local staging env file. The production stack was not deployed.

### Files changed

| Area | Files |
|---|---|
| Schema | `backend/alembic/versions/20261120_c4d29f781e65_business_owner_foundations.py`, `backend/app/models/__init__.py`, `backend/app/models/user.py`, `backend/app/models/business.py`, `backend/app/models/owner_auth.py` |
| Authorization and services | `backend/app/core/config.py`, `backend/app/core/owner_auth.py`, `backend/app/core/permissions.py`, `backend/app/schemas/owner_auth.py`, `backend/app/scripts/create_admin.py`, `backend/app/services/auth_service.py`, `backend/app/services/business_access.py`, `backend/app/services/owner_auth.py`, `backend/app/services/user_admin_service.py` |
| Storage and deployment | `.gitignore`, `backend/.env.example`, `backend/Dockerfile`, `backend/app/services/storage.py`, `docker-compose.prod.yml` |
| Tests | `backend/tests/test_admin_users.py`, `backend/tests/test_auth.py`, `backend/tests/test_business_foundation.py` |
| Documentation | `docs/BUSINESS_EVENTS_IMPLEMENTATION_PLAN.md`, `docs/IMPLEMENTATION_PROGRESS.md` |

New files are the Alembic revision, `backend/app/core/owner_auth.py`, `backend/app/models/business.py`, `backend/app/models/owner_auth.py`, `backend/app/schemas/owner_auth.py`, `backend/app/services/business_access.py`, `backend/app/services/owner_auth.py` and `backend/tests/test_business_foundation.py`. The other listed files were modified.

### Remaining decisions and implementation

Municipal approval is needed for eligibility, categories, evidence formats and retention, conflict identification and reassignment, and verified fact sources. The owner email sender and delivery safeguards are Phase C work. Private-volume backup and restore, production file access and rows-only grants need a deployment rehearsal before real storage use. Phase B leaves public listings, versioned publishing, suspension, event screens and itinerary scheduling to their approved later phases.

## Business and events Phase C — Owner registration and submission

**Status:** Implemented, awaiting Phase D review. [Owner API contracts and local test setup](API.md#business-owner-portal-phase-c)

The repository and development database were both at Alembic revision `c4d29f781e65` before edits. The pre-change suites passed all 723 backend and 119 frontend tests.

### What was implemented

- Dedicated owner registration, verification, login, logout, recovery and profile editing. The owner client has separate session state and cookies. Development mail is written to a private filesystem outbox, with no real mail service. The backend rejects production owner portal calls until policy and delivery are approved.
- Bilingual owner dashboard, listing history, approved-snapshot display, and draft and returned submission editing. The form includes localized descriptions and business details, reusable Leaflet point selection, opening hours, accessibility, services, photos, credits, publishing rights and owner declaration.
- Owner-only proposals use optimistic revisions, row locks for writes and a database-enforced single open request per business. Submission requires a verified account and complete proposal. Submitted revisions are immutable. Owner-facing feedback and resubmission are exercised using a returned-state test fixture. No municipal decisions are exposed in Phase C.
- Private images are decoded and re-encoded as WebP, served with owner authorization and no-store, and kept outside the public media mount. One raw image per request is streamed with a byte limit after authorization. Credits and rights are revisioned with the proposal. Submission captures private owner contact details. Verification-document uploads are disabled.

### Database, endpoints and screens

Migration `e8c07a1f2953` extends `business_submissions` with status, revision, draft JSONB, category, base version, submission time and owner feedback. It adds `business_submission_versions` for frozen payloads and private owner contact with an immutability trigger, and `business_assets` for private photo metadata. The migration adds queue and ownership indexes. Downgrade refuses to proceed once it would discard proposal or photo data.

The 20 owner API operations are documented under [Phase C owner API](API.md#business-owner-portal-phase-c). They cover account registration and session endpoints, profile update, business options, listing creation/details/history, proposal editing/submission, and private photo upload/preview/removal.

The frontend mounts owner screens under `/{sq|en}/business`. Routes are `login`, `register`, `verify-email`, `forgot-password`, `reset-password`, `dashboard`, `profile`, `listings/new`, `listings/:id`, `submissions/:id` and `submissions/:id/edit`. The root redirects to the dashboard, and private routes redirect signed-out visitors to owner sign-in.

### Validation

- Alembic passed fresh upgrades, metadata parity, populated Phase B to Phase C upgrade, downgrade/re-upgrade with an empty draft, and refusal to downgrade a data-bearing draft. Local development is now at `e8c07a1f2953`, with staff, role, session, place, business and request counts preserved.
- The full backend suite passed 727 tests, including four new PostgreSQL-backed owner API flows. Existing staff and public API regressions, Ruff lint and formatting, and mypy passed.
- The frontend suite passed 124 tests, including five new owner component/flow tests. ESLint, Prettier, Vue type checking and Vite build passed. The build reported the existing large model-viewer chunk.
- The live loopback FastAPI smoke passed using PostgreSQL and synthetic data. It exercised the local verification outbox, owner login and session, draft creation, photo upload and private preview, submission, public search exclusion and logout.
- Interactive browser validation remains outstanding. The in-app browser timed out connecting to the local Vite listener. Windows browser automation stopped when it could not verify the active URL. Live browser rendering and map click/drag were not verified.

### Exact file list

| Change | Files |
|---|---|
| Added backend | `backend/alembic/versions/20261120_e8c07a1f2953_owner_submissions_and_private_photos.py`, `backend/app/api/v1/owner_auth.py`, `backend/app/api/v1/owner_business.py`, `backend/app/schemas/owner_business.py`, `backend/app/services/owner_business.py`, `backend/app/services/owner_mail.py`, `backend/tests/test_owner_api.py` |
| Modified backend | `backend/.env.example`, `backend/app/api/v1/__init__.py`, `backend/app/core/config.py`, `backend/app/core/middleware.py`, `backend/app/main.py`, `backend/app/models/__init__.py`, `backend/app/models/business.py`, `backend/app/schemas/owner_auth.py`, `backend/app/services/business_access.py`, `backend/app/services/owner_auth.py` |
| Added frontend | `frontend/src/layouts/OwnerLayout.vue`, `frontend/src/router/owner.ts`, `frontend/src/services/ownerApi.ts`, `frontend/src/stores/ownerAuth.ts`, `frontend/src/types/owner.ts`, `frontend/src/views/owner/OwnerAuthView.vue`, `frontend/src/views/owner/OwnerDashboardView.vue`, `frontend/src/views/owner/OwnerListingView.vue`, `frontend/src/views/owner/OwnerProfileView.vue`, `frontend/src/views/owner/OwnerSubmissionView.vue`, `frontend/src/views/owner/owner.spec.ts` |
| Modified frontend | `frontend/src/components/admin/OpeningHoursEditor.vue`, `frontend/src/components/layout/SiteFooter.vue`, `frontend/src/components/map/LeafletMap.vue`, `frontend/src/i18n/locales/en.json`, `frontend/src/i18n/locales/sq.json`, `frontend/src/router/index.ts`, `frontend/src/services/http.ts` |
| Modified deployment and documentation | `infrastructure/nginx/templates/default.conf.template`, `docs/API.md`, `docs/IMPLEMENTATION_PROGRESS.md` |

### Remaining work

Municipal eligibility and conflict policy, approved email delivery, evidence retention and private-volume backup/restore remain production gates. The local browser flow still needs an interactive run.

Phase D will add the municipal queue and counters, review detail and version comparison, duplicate signals, reviewer actions and immutable decision records. Approval will apply the reviewed snapshot to the public place projection atomically. Return, rejection and suspension will follow the approved publication and privacy rules. Events remain scheduled for Phase F.

## Business and events Phase D — Municipal business review and approval

**Status:** Implemented, awaiting approval before Phase E. [Municipal review API](API.md#municipal-business-review-phase-d)

### Workflow and publication

- The staff workspace adds Business Requests with a pending count, status and category filters, name search, request details and approved listing management in Albanian and English. Detail shows localized proposals, private owner information, a map, opening hours, photos and usage declarations, duplicate signals, frozen versions and the approved baseline.
- An authorized officer begins review, then approves, returns with feedback, or rejects with a reason. All decisions require conflict attestation. Owner accounts, staff without the review permission, recorded conflicts and contributors to the frozen version cannot take decisions. Retries using stale revisions return 409. Owners edit returned proposals in the existing portal and resubmit a new frozen version.
- Approval validates the frozen proposal, category, verified owner email, photograph references and rights, and requires the officer to record the private verification reference and verified visit duration. It writes the approved projection through the existing place tables. PostgreSQL locks serialize decisions. The decision, audit event and publication commit together.
- Suspend and unpublish remove the business from fresh place, search, map, itinerary, QR and public image requests. The last approved snapshot and stable place ID/slug are preserved. An authorized officer may restore an eligible listing. The existing place editor cannot directly mutate a managed projection.

### Database and routes

Revision `d31bf590ac24` adds listing publication state, revision and approved version pointer to `businesses`, creates the append-only `business_review_decisions` and the version-level `business_version_contributors` tables, and adds optional `services` to place translations. Review decisions record the reviewer, submission and snapshot IDs, decision, timestamp, note, private verification reference and resulting publication state. The generic audit entry references that immutable decision and omits private text.

Staff screens are `/admin/business-requests`, `/admin/business-requests/:id`, `/admin/businesses` and `/admin/businesses/:id`. The [API reference](API.md#municipal-business-review-phase-d) lists the staff endpoints and the public image route.

### Browser and automated validation

- **731 backend tests and 124 frontend tests passed.** Backend Ruff lint and formatting and mypy passed. Frontend ESLint, Prettier, Vue type checking and the production build passed. Vite reported the existing large model-viewer chunk.
- Alembic passed fresh and populated upgrades, model parity, rollback and re-upgrade on a populated Phase C fixture, and correctly blocked rollback once review decisions existed. The local development database was upgraded from `e8c07a1f2953` to `d31bf590ac24` with matching staff, session, place and proposal counts.

- Real Microsoft Edge via Playwright passed against a loopback Vite proxy, FastAPI and a disposable PostgreSQL database. The owner flow registered, verified local email, signed in, navigated the dashboard, entered both language versions, placed and dragged a Leaflet pin, uploaded a photo and submitted the proposal. The officer flow signed in, opened the queue, checked its pending count, opened the request, began review, approved the request, opened listing management and suspended the listing. External map tiles were blocked in this run; Leaflet interactions were exercised with the local application.
- API tests exercise unauthorized roles and owners, existing-place and registration duplicate signals, recorded owner/contributor conflicts, required reasons and verification, stale revisions, immutable history and audit, rejected edits, photo visibility, publishing to one stable place, and competing approvals in separate PostgreSQL transactions.

### Files added and modified

| Change | Files |
|---|---|
| Added backend | `backend/alembic/versions/20261120_d31bf590ac24_municipal_business_review.py`, `backend/app/api/v1/admin_businesses.py`, `backend/app/schemas/business_review.py`, `backend/app/services/business_publication.py`, `backend/app/services/business_review.py`, `backend/tests/test_business_review.py` |
| Modified backend | `backend/app/api/v1/__init__.py`, `backend/app/api/v1/public.py`, `backend/app/core/middleware.py`, `backend/app/models/__init__.py`, `backend/app/models/business.py`, `backend/app/models/place.py`, `backend/app/repositories/public_content.py`, `backend/app/services/media_service.py`, `backend/app/services/owner_business.py`, `backend/app/services/place_admin_service.py`, `backend/app/services/public_content.py` |
| Added frontend | `frontend/src/components/admin/BusinessProposal.vue`, `frontend/src/services/businessReviewApi.ts`, `frontend/src/views/admin/BusinessRequestsView.vue`, `frontend/src/views/admin/BusinessReviewView.vue` |
| Modified frontend | `frontend/src/i18n/locales/en.json`, `frontend/src/i18n/locales/sq.json`, `frontend/src/layouts/AdminLayout.vue`, `frontend/src/router/index.ts`, `frontend/src/views/owner/OwnerSubmissionView.vue` |
| Modified documentation | `docs/API.md`, `docs/IMPLEMENTATION_PROGRESS.md` |

### Production gates and Phase E

Production business onboarding and review mutations are disabled. Municipal eligibility, verification procedures, conflict identification and reassignment, evidence retention, real email delivery and a private-volume backup/restore rehearsal are still required before activation. Registration numbers remain optional unless configured. Verification-document upload remains disabled.

Phase E will add visitor-facing business type/filter presentation, localized service details and visitor acceptance tests on top of Phase D's approved place projection. Phase F will implement events.

## Business and events Phase E — Public business integration

**Status:** Implemented, awaiting approval before Phase F. [Visitor API contracts](API.md#visitor-business-discovery-phase-e)

### Visitor features and visibility

- Existing Explore and Leaflet views offer all locations, attractions and local businesses. Type and category are shareable URL filters. Explore preserves search when changing location type and searches localized business descriptions. Business previews and Explore cards use a local-business label, and Leaflet markers have a distinct centre shape.
- Existing place details display bilingual approved descriptions, localized services when supplied, approved image credits, public contact and hours/access details, a municipal review date and a directions link. Visitors continue using the same URLs, map, QR resolution and deterministic planner.
- The shared repository gates managed listings on public status, an approved snapshot, a verified place and the existing active-category and demo rules. Public image access continues to check rights and current visibility. Managed places and linked documents are excluded from the visitor assistant index and from retrieval of stale chunks. Public caching remains disabled for location responses once managed projections exist.
- The API additions are optional `kind` filters on categories, places and map, `kind` on place and nearby summaries and map markers, and localized `services` on detail. The default is combined discovery. Legacy independent places are classified as attractions. No database migration was required.

### Validation

- PostgreSQL integration suite passed all 732 backend tests. The new public business test covered mixed search, category counts, bilingual details and services, ineligible and withdrawn records, private fields, rights-checked photo access, nearby and QR exclusion, planner exclusion, restoration, and stale indexed content.
- All 127 frontend tests passed, including three new filter and detail tests. Backend Ruff lint, format and mypy and frontend ESLint, Prettier, Vue type checking and production build passed. Vite reported the existing large model-viewer chunk.
- Edge/Playwright passed against the local Vite proxy, FastAPI and disposable PostgreSQL at desktop and touch-mobile sizes. The browser exercised the owner and municipal setup, Explore type and category filters, mixed search, an actual approved photo, desktop marker selection, Albanian map/list/preview/detail navigation, and fresh Explore and detail requests after suspension. External tile requests were blocked and the external directions route was not exercised.
- The repository and local development database both remain at Alembic revision `d31bf590ac24`.

### Files added and modified

| Change | Files |
|---|---|
| Added backend test | `backend/tests/test_public_businesses.py` |
| Modified backend | `backend/app/api/v1/public.py`, `backend/app/knowledge/indexer.py`, `backend/app/knowledge/retrieval.py`, `backend/app/repositories/public_content.py`, `backend/app/schemas/public.py`, `backend/app/services/public_content.py`, `backend/tests/test_business_review.py` |
| Added frontend | `frontend/src/components/place/LocationKindFilter.vue` |
| Modified frontend | `frontend/src/assets/main.css`, `frontend/src/components/map/LeafletMap.vue`, `frontend/src/components/place/PlaceListItem.vue`, `frontend/src/i18n/locales/en.json`, `frontend/src/i18n/locales/sq.json`, `frontend/src/map/map.spec.ts`, `frontend/src/services/publicApi.ts`, `frontend/src/types/api.ts`, `frontend/src/views/places.spec.ts`, `frontend/src/views/public/ExploreView.vue`, `frontend/src/views/public/MapView.vue`, `frontend/src/views/public/PlaceView.vue` |
| Modified documentation | `docs/API.md`, `docs/IMPLEMENTATION_PROGRESS.md` |

### Production gates and Phase F

Production onboarding and municipal approval remain gated on municipal eligibility, conflict-of-interest procedures, approved email delivery, evidence retention and a private-volume backup/restore rehearsal. Confirm the public business category catalogue before activation. Use the same shared visibility pattern for events in Phase F, beginning with municipal event review and upcoming date/category filters. Keep itinerary integration for Phase G.

## Docker development and testing preparation before Phase F

**Status:** Configured and validated locally. [Development and testing runbook](DOCKER_DEVELOPMENT.md)

- The original Compose file already ran PostgreSQL 16 and the deployment stack supplied the Python runtime and migration pattern. The new development override adds the migration job, live-reload FastAPI, and Vite with a health-checked API proxy. The browser uses localhost:5180. PostgreSQL and FastAPI are internal. Production Compose was not edited.
- Development reuses `stacknova_stacknova_postgres_data`, `backend/media` and `backend/private_media`. The migration job and a separate explicit helper report the database revision before upgrading. The check project uses its own temporary PostgreSQL filesystem, unique pytest database names, and separate browser media directories. The browser reaches that stack on localhost:5182.
- Compose validation used Docker Desktop with Compose 5.6.1. PostgreSQL, the backend and frontend became healthy, the migration job exited successfully, and the UI and proxied readiness loaded. Alembic reported `d31bf590ac24` at head with no schema drift. Before and after the stack switch and PostgreSQL restart, the development volume, revision and counts matched at three accounts, five places and zero businesses.
- Docker test commands passed all 732 backend tests, the targeted public business file (one test), all 127 frontend tests, frontend lint, type checking and production build. The explicit migration helper succeeded at the existing head. The test database was confirmed on tmpfs and only Vite was bound to a development host port.
- The existing public media file served identical bytes through Vite after the stack changes.
- Edge/Playwright used real local containers and synthetic fixtures. It passed the homepage, Albanian/English switching, Leaflet selection, owner registration and email verification, both login flows, submission with a photo, municipal approval, and public Explore and map discovery. The approved listing and identical WebP bytes were available after restarting the isolated backend container. External tile requests were blocked.
- A reversible Vue template edit appeared in the existing Edge page through HMR without a page reload. A temporary Python comment caused Uvicorn to replace its worker in the same container, and readiness recovered. The source edits were restored.

| Change | Files |
|---|---|
| Compose | Added `docker-compose.dev.yml` and `docker-compose.test.yml` |
| Images and environment | Modified `backend/Dockerfile`, `backend/.dockerignore`, `frontend/.dockerignore`, and `.env.example` |
| Tooling | Added `scripts/dev.ps1`, `infrastructure/development/with_database.py`, `infrastructure/development/browser_fixture.py`, and `infrastructure/development/browser_outbox.py` |
| Browser tests | Added `tests/browser/package.json`, `tests/browser/package-lock.json`, and `tests/browser/smoke.cjs` |
| Documentation | Added `docs/DOCKER_DEVELOPMENT.md` and modified `docs/IMPLEMENTATION_PROGRESS.md` |

Playwright runs on the host using installed Edge. The test data and outbox are isolated from development. The development image build reported 11 moderate npm advisories in the existing frontend dependency tree. Dependency upgrades and external tile-provider validation were outside this preparation step.

Phase F was subsequently authorized and is recorded below.

## Business and events Phase F — Events and activities

**Status:** Approved. [Event API contracts](API.md#municipal-and-visitor-events-phase-f)

- Municipal staff can search and filter the event queue, edit bilingual drafts, link an existing place or pick a venue on the shared Leaflet map, specify schedules and flexible attendance windows, and attach rights-checked images. Events can link to separately scheduled parent events.
- The existing `events.edit` and `events.review` permissions separate drafting and review. A contributor cannot review the affected revision. Staff mutations use the existing session and CSRF protection. Expected revisions and PostgreSQL row locking protect approval and publication. Return and rejection preserve the previous public version. Cancellation and unpublishing withdraw the event and its public photos.
- The public Events pages show approved upcoming and ongoing events in Albanian and English, with category and date filters, map and list views, and detail pages. Past approved event pages remain available. Public images pass through the same visibility rule and carry no-store headers.
- Alembic revision `7e62b8a41f0d` adds `events`, `event_revisions`, `event_translations`, `event_photos` and append-only `event_decisions`. It adds indexes and constraints for status, scheduling and publication integrity without changing the business or place tables.

### Validation

- Docker PostgreSQL passed all 735 backend tests, including the migration round trip and new event checks for permissions, CSRF, stale revisions, submitted snapshot protection, approval, return, rejection, cancellation, unpublishing, private asset access, date filters, both languages and timezone validation. Backend Ruff and mypy passed.
- Edge/Playwright on the disposable Compose project passed the existing business workflow and a new event journey with separate editor and reviewer accounts. The run covered draft creation, publication, Albanian mobile map selection, English detail and withdrawal after cancellation. External tile requests were blocked for the test.
- All 127 frontend tests passed. Frontend ESLint, Prettier for the touched files and the Vue type check passed. The production build passed with the existing model-viewer chunk-size warning.
- The persistent development database upgraded from `d31bf590ac24` to `7e62b8a41f0d`. Alembic reported head with no schema drift. The API readiness check succeeded, the same four account and five place records remained, and the demo place still exposed its 3D model. The development event catalogue is empty and synthetic browser events were created in the separate check project.

### Files added and modified

| Change | Files |
|---|---|
| Added backend | `backend/alembic/versions/20261121_7e62b8a41f0d_municipal_events.py`, `backend/app/api/v1/events.py`, `backend/app/models/event.py`, `backend/app/schemas/events.py`, `backend/app/services/events.py`, `backend/tests/test_events.py` |
| Modified backend | `backend/app/api/v1/__init__.py`, `backend/app/core/middleware.py`, `backend/app/models/__init__.py` |
| Added frontend | `frontend/src/services/eventsApi.ts`, `frontend/src/views/admin/EventsAdminView.vue`, `frontend/src/views/public/EventsView.vue` |
| Modified frontend | `frontend/src/components/layout/BottomNav.vue`, `frontend/src/components/layout/publicNav.ts`, `frontend/src/i18n/locales/en.json`, `frontend/src/i18n/locales/sq.json`, `frontend/src/layouts/AdminLayout.vue`, `frontend/src/router/index.ts` |
| Modified browser checks | `infrastructure/development/browser_fixture.py`, `tests/browser/smoke.cjs` |
| Modified documentation | `docs/API.md`, `docs/IMPLEMENTATION_PROGRESS.md` |

### Phase G

Phase G adds event-aware itinerary planning with fixed start times, flexible attendance windows and deterministic ranking. Opting in can reserve up to two of the existing eight candidates for feasible events, with unused capacity returned to places. Planning requests without event opt-in follow the existing itinerary logic. The public business onboarding and review gates remain pending the municipal decisions recorded above.

## Business and events Phase G — Event-aware itinerary planning

**Status:** Implemented. Awaiting Phase H approval. [Event-aware planner API and algorithm](API.md#event-aware-itineraries-phase-g)

- The existing Plan page adds event opt-in and category choices in Albanian and English. It shows typed stops, scheduled start or flexible attendance, waiting and localized exclusion reasons. Shareable links retain the opt-in and event categories. The date and time picker uses Gjakova time and asks which occurrence a visitor means when a clock change repeats a local time.
- The planner uses the same event publication and place visibility rules as the public APIs. It uses elapsed time for event-aware planning, respects reviewed attendance windows and the municipal day boundary, and reuses verified walking times when both endpoints match place coordinates. It reserves up to two slots for events that fit directly from the starting point. The remaining slots are filled by places, within the existing eight-candidate limit. Requests without event opt-in keep the place-only planning behavior and response shape.
- Event-enabled plans bypass AI narration. Existing narrative support, business review and production gates continue using the prior settings. The database stays at `7e62b8a41f0d`. Phase G adds no migration or Compose configuration.

### Validation

- All 745 backend tests passed on Docker PostgreSQL. Coverage includes fixed attendance and waiting, late arrival, verified and estimated walking legs, conflicting stops, ongoing and multi-day sessions, midnight and both daylight-saving transitions, accessibility, visibility and candidate limits, deterministic output, request validation and the narrative bypass. Backend Ruff and mypy passed.
- All 129 Vitest tests passed, including the event form, typed stops, links, waiting, exclusions and Albanian empty state. ESLint, Vue type checks and the production build passed. Vite retained the existing model-viewer size warning.
- The development stack on port 5180 served the legacy and opt-in planner contracts through the Vite proxy and loaded both language routes. PostgreSQL was healthy at `7e62b8a41f0d` with no schema drift. The persistent database contained the same four accounts and five places, and the browser fixtures ran in the disposable check project.
- Edge/Playwright passed the existing tourism and business checks, separate editor and reviewer event approval, Albanian map discovery, English event detail and cancellation. The mobile Plan page included the event in a feasible two-hour itinerary, displayed its exact attendance times and public link, and explained the exclusion when the budget dropped to one hour. A separate live-development browser check exercised the empty catalogue. External tiles were outside the smoke run.

### Files added and modified

| Change | Files |
|---|---|
| Added backend | `backend/app/services/planner/event_schedule.py`, `backend/tests/test_event_planner.py` |
| Modified backend | `backend/app/api/v1/public.py`, `backend/app/schemas/planner.py`, `backend/app/services/planner/engine.py`, `backend/app/services/planner/service.py`, `backend/tests/test_public_businesses.py` |
| Modified frontend | `frontend/src/i18n/locales/en.json`, `frontend/src/i18n/locales/sq.json`, `frontend/src/types/api.ts`, `frontend/src/utils/plan.ts`, `frontend/src/views/plan.spec.ts`, `frontend/src/views/public/PlanView.vue` |
| Modified browser checks | `tests/browser/smoke.cjs` |
| Modified documentation | `docs/API.md`, `docs/IMPLEMENTATION_PROGRESS.md` |

The MVP planner remains single-day and walking-only. Fixed events that require attendance across midnight fall outside that scope. Flexible multi-day events need explicit reviewed time windows. Walking legs without matching verified endpoints remain estimates. Phase H covers final acceptance and demonstration preparation, including rights-cleared demo fixtures and the backup/restore rehearsal. Live business onboarding still depends on municipal policy decisions, email delivery and retention procedures.

## Phase F.5 — UX and functional polish

The [UX and functional audit](UX_FUNCTIONAL_AUDIT.md) records the prioritized findings, implemented changes and validation limits. Phase G was already present when the brief arrived, so this pass kept its scheduling and candidate selection behavior.

- Visitors have clearer event filters and map previews, keyboard-selectable Leaflet markers and shortcuts to edit or regenerate a plan.
- Owners have status filters, direct corrections links, protected draft navigation and upload-specific feedback. The existing owner API gained one additive boolean indicating a retained approved snapshot.
- Municipal editors use native event date inputs and shared map selection. Staff dashboards use real queue data. Permission-gated staff accounts and activity screens use the existing APIs. The knowledge workspace shows assistant availability to authorized admins.
- A shared notification and confirmation system uses both supported languages. API failures retain their context without displaying internal diagnostics. No schema migration or change to publication policy was required.

All 745 PostgreSQL tests and 135 frontend tests passed. Edge covered the core visitor, business owner and municipal workflows on desktop, tablet and mobile. The test used the isolated check project for writes. The real 3D model check used the development stack read-only. The audit records the limits of manual coverage. Phase F.5 is ready for review before further phase work.

## Platform UI redesign, Stage 1

The [redesign plan and Stage 1 handoff](STACKNOVA_UI_REDESIGN_PLAN.md) record the architecture audit, token decisions, changed files, responsive coverage and later stages. The design foundation now applies to the public navigation and editorial headers, owner task bar and municipal workspaces. API contracts, roles, the database and workflows are unchanged.

## Immersive geographic map prototype

The development map now offers a lazy-loaded MapLibre view of central Gjakova and directly selectable Three.js bridge geometry. It reads the public demo place and its approved placeholder asset. The existing detailed viewer opens above the map. This slice requires no database migration. Implementation files are frontend/src/components/map/CityMap.vue, frontend/src/views/public/MapView.vue, frontend/package.json, frontend/package-lock.json, frontend/public/maps/central-gjakova.geojson, frontend/public/maps/SOURCE.txt and tests/browser/immersive-city.cjs.

[Master plan](IMMERSIVE_GJAKOVA_MASTER_PLAN.md) · [Implementation](IMMERSIVE_3D_MAP_IMPLEMENTATION.md) · [Architecture](3D_MAP_ARCHITECTURE.md) · [Mobile UX](IMMERSIVE_MOBILE_UX_PLAN.md) · [Content import](HERITAGE_CONTENT_IMPORT_PLAN.md)

Frontend type checking, the production build and 135 frontend tests passed. The rebuilt Docker frontend passed the English 1280px and Albanian 390px Edge checks for direct mesh selection, detailed GLB loading and return, plus a WebGL-disabled Leaflet fallback. Run node tests/browser/immersive-city.cjs against the seeded development stack. Physical-device performance, verified building heights and a rights-cleared landmark remain open. The npm install audit reported 11 moderate and one critical finding across the dependency tree. Attribution and source terms accompany the derived OSM extract.

## Central Gjakova city environment and museum draft

The development city map renders actual building footprints with disclosed representative heights, mapped green spaces and a river, with an overview camera and searchable public places. The local vector data and rights notice live in frontend/public/maps. A checked-in placement registry connects reviewed public models to the renderer. Development media inventory contained one placeholder bridge. Museum, mosque, clock tower and bazaar asset acquisition remains open.

The [museum draft](ETHNOGRAPHIC_MUSEUM_REVIEW_DRAFT.md) draws on the supplied catalogue with bilingual original descriptions and page references. [Implementation and dependency assessment](IMMERSIVE_3D_MAP_IMPLEMENTATION.md) records the patched MapLibre runtime and the outstanding tooling advisories. The frontend type check, production build, 135 unit tests and English desktop/Albanian mobile-emulated browser journeys passed. The Docker development frontend was rebuilt. Physical devices and GPU memory profiling remain outstanding.

## Cultural heritage, digital museum and festival integration

**Status:** Implemented and verified locally. Awaiting review. Not committed. [Import workflow and blockers](HERITAGE_CONTENT_IMPORT_PLAN.md#implemented-import-workflow-november-2026) · [API](API.md#heritage-storytelling-festivals-and-saved-stops) · [Database](DATABASE.md#heritage-and-festival-extensions-revision-a4c19e7d2b30)

**Verification of the previous phase.** MapLibre 6.19.0, the CityMap Three.js layer, the placement registry, the mobile and desktop panels, the Leaflet fallback and 135 passing frontend tests matched the repository. The development database held five `[DEMO]` places, no museum place, no knowledge documents and no events.

### Features

- **Draft import.** An idempotent staff import creates the seven bilingual museum sections and the Ditët e Nëntorit overview as knowledge-document drafts only. It uses the existing second-person approval, the audit log and the assistant index. It never publishes, duplicates or overwrites documents, and never creates places.
- **Digital museum page** at `/{lang}/places/{slug}/heritage`:
  - bilingual name and history timeline
  - architectural feature cards and expandable exhibitions
  - tabbed collections with previous/next object navigation
  - sources with catalogue pages, location map, nearby attractions and *Add to itinerary*

  Empty sections are hidden. The hero shows an approved photo only, and the 3D section shows a real model only, never the placeholder.
- **Storytelling components** in `components/heritage`: `StoryTimeline`, `FactCards`, `ExpandableStory`, `CollectionBrowser` and `SourceNote`. They are reusable for other landmarks.
- **3D map**:
  - The selected marker is highlighted and the camera follows it.
  - The existing panel adds *Explore heritage*, *Explore in 3D* (Leaflet view, real models only) and *Add to itinerary*.
  - Up to 12 upcoming or ongoing events appear as distinct dashed ochre markers, with an on/off toggle. Past events never appear.
  - The event panel links to the event page and the festival page.
  - The camera position is preserved when returning from the heritage page.
- **Festivals.** An optional `series` field on event revisions links events to a festival. The festival page shows:
  - the overview and key facts, plus an approved banner when one exists
  - timing and category filters
  - the programme grouped by day
  - a venue map and related places

  The Events page lists festivals. Event pages show *Past* for finished events and link to their festival.
- **Guided tour.** *Discover Historic Gjakova* is available in both map modes. It lists only published stops and highlights the selected stop on the map. It offers previous/next, straight-line distances and *Add all to itinerary*, and is labelled as a suggested order, not a walking route.
- **Itinerary.** Saved stops are stored in the browser, up to 8 places and 8 events. The Plan page sends them to the existing planner as `places` and `events`, and the same engine prefers routes that include more of them.
- **Administration.** The Knowledge workspace adds fields for section, festival series, catalogue pages, rights note, highlights and display order. It also adds a visitor preview, Heritage and Drafts filters, and the import panel. The event editor adds *Festival series*.

### Database

Alembic revision `a4c19e7d2b30` is additive only. The development database was backed up to `backups/dev-before-a4c19e7d2b30-202611231152.dump` and then upgraded from `7e62b8a41f0d`. `alembic check` reported no drift.

### Validation

- **Backend:** 753 tests pass on Docker PostgreSQL, including the migration round trip and 6 new heritage tests. The new tests cover:
  - the import: dry run, idempotency, unauthorised users and kept editor edits
  - four-eyes approval, public visibility and language fallback
  - `has_heritage`, and linking sections to a place created after the import
  - festival timing, excluding unpublished and unrelated events
  - saved stops in the planner

  Ruff and mypy are clean.
- **Frontend:** 142 tests pass, 7 of them new. They cover the museum page, placeholder exclusion, the empty story, festival filters, itinerary limits and storage tampering, and tour filtering. The type check, ESLint and the production build pass; the existing model-viewer chunk-size warning remains. The QR redirect test failed once under full-suite load; it passed when rerun alone and in the final full run.
- **Browser:** `tests/browser/heritage.cjs` ran with Edge/Playwright on the disposable check stack (localhost:5182). It used the synthetic fixtures in `infrastructure/development/heritage_fixture.py` at 1280 and 768 px in English and at 390 px in Albanian with touch emulation. External requests were blocked. The journey covers:
  - staff import, reviewer approval in the UI, and rejection of editor self-approval
  - selecting the museum on the 3D map, then the heritage page and its collections
  - adding to the itinerary and navigating back
  - the guided tour
  - an event marker through to the festival page
  - the planner including the saved museum

  It also asserts no horizontal scroll and no page errors. Screenshots are in `tmp/heritage-browser/`. No physical Android or iOS testing was done.
- **Fixes found in the browser:**
  - The tour and event controls moved into the city-map card, so the phone sheet cannot cover them.
  - LeafletMap no longer animates its first view or while hidden, which removed a `_leaflet_pos` error on quick navigation.

### Files

- **Backend, added:**
  - `alembic/versions/20261123_a4c19e7d2b30_heritage_sections_and_festival_series.py`
  - `app/heritage/{__init__,content,importer,public}.py`
  - `app/api/v1/heritage.py`, `app/schemas/heritage.py`, `app/scripts/import_heritage.py`
  - `tests/test_heritage.py`
- **Backend, modified:**
  - `app/api/v1/__init__.py`, `app/models/{knowledge,event}.py`
  - `app/schemas/{knowledge,events,planner,public}.py`
  - `app/knowledge/documents.py`, `app/services/{events,public_content}.py`
  - `app/services/planner/{engine,service,event_schedule}.py`
- **Frontend, added:**
  - `components/heritage/*`, `components/itinerary/ItineraryToggle.vue`, `components/map/HeritageTourPanel.vue`
  - `composables/useItinerary.ts`, `map/heritageTours.ts`, `services/heritageApi.ts`
  - `views/public/{HeritageView,FestivalView}.vue`, `views/heritage.spec.ts`
- **Frontend, modified:**
  - `CityMap.vue`, `LeafletMap.vue`, `MapView.vue`, `PlaceView.vue`, `EventsView.vue`, `PlanView.vue`, `KnowledgeView.vue`, `EventsAdminView.vue`
  - `router/index.ts`, `types/api.ts`, `services/eventsApi.ts`
  - both locale files and `views/ask.spec.ts`
- **Tooling, added:** `infrastructure/development/heritage_fixture.py`, `tests/browser/heritage.cjs`

### Open items

- Museum and organiser permissions.
- The real museum place and its GLB.
- A dated festival programme.
- Verified places for the tour stops.
- Grouping of events held at the same venue on the map.
- The city map is still enabled in development builds only (`import.meta.env.DEV`), pending acceptance on physical devices.

## Map page redesign (immersive visitor experience)

**Status:** Implemented and verified locally. Awaiting review. Not committed. No backend, API, database or publication-rule changes.

### Layout and navigation

- **Full-height map.** The map fills the screen below the header, and above the bottom navigation on phones. The two filter rows were removed.
- **Floating controls.** Search (with results), a single **Filters** control with an active-count badge, and a compact 2D / 3D / List switch sit over the map. A quiet right-hand rail holds guided tour, events on/off, my itinerary (count badge), my location (2D), back to the city overview and full screen.
- **One panel at a time.** Place card, event card, guided tour, filters or saved stops share one panel. It is a side panel on tablet and desktop, and a bottom sheet on phones with peek and expanded heights. The sheet's handle can be dragged, tapped or used from the keyboard. Escape closes the panel from anywhere on the page.
- **Clear map when idle.** With nothing selected, the whole map is visible. The camera centres a selection in the part of the map the panel leaves visible.
- **List view.** It keeps type and category filters and location sorting.

### City appearance

The geometry is still the attributed OSM extract and nothing is invented.

- Warm limestone ground and a light sky and fog horizon.
- Directional light, a river with soft banks, outlined parks and cased streets by road class. Pedestrian lanes have warm paving and footpaths are dashed.
- Buildings use a limestone-to-terracotta ramp. Buildings with mapped floor counts are more saturated, so data quality stays visible.
- A soft ground glow marks published heritage places, and a halo marks the selection.
- An **Approximate 3D** disclosure explains estimated heights and plain blocks: no roofs, facades or textures. There is no terrain because no elevation data is available locally.

### Landmarks and tours

- **Landmark pins.** Heritage places get distinct pins. Labels appear on hover, focus or selection, and for heritage places when zoomed in. Event pins are dashed ochre squares. Markers at the same coordinates fan out sideways so each stays tappable.
- **Landmark card.** It shows the category, the verified name and review date, the approved photo only, and an introduction taken from the approved history. Actions are View details, Explore heritage, Explore in 3D and Add to itinerary. The development placeholder appears only as a labelled **Demo model** with an explanatory note. In 3D view, the model opens in the existing viewer over the same map instance, which keeps the camera.
- **Guided tour.** The tour opens only when it has published stops. Otherwise a short notice appears and no panel opens. An open tour shows progress (Stop n of N, with a progress bar), the current stop, previous and next, a numbered stop list and Add all to itinerary. Choosing a place outside the tour leaves the tour.

### Validation

- **Frontend:** 146 Vitest tests passed. They include new tests for the empty initial map, one panel at a time, Escape, floating search, an unavailable tour and tour progress. Type check, ESLint and the production build passed.
- **Backend:** all 753 tests passed on Docker PostgreSQL (unchanged backend).
- **Browser:** Edge/Playwright ran `tests/browser/immersive-city.cjs` on localhost:5180, read-only, at 1280, 768 and 390 px. It covered:
  - the map filling the screen with no panel at load
  - keyboard selection of the landmark pin, and direct picking of the 3D model
  - the demo model in the detailed viewer, and returning to the same map instance
  - the phone sheet handle, search, recentre and the WebGL fallback

  `tests/browser/heritage.cjs` ran on the disposable check stack (localhost:5182) and passed with the new controls. `tests/browser/map-shots.cjs` saves screenshots to `tmp/map-redesign/{5180,5182}` and reports no page errors and no horizontal scrolling.
- **Bugs fixed during the browser review:** the 3D canvas collapsed to zero height, the search icon was hidden, the phone overview was too narrow to show any pins, the 3D viewer action raced the model load, and Escape failed when the event target was the window.

### Files

- **Added:** `frontend/src/components/map/{MapSheet,LandmarkCard}.vue` and `tests/browser/map-shots.cjs`.
- **Modified:**
  - `frontend/src/views/public/MapView.vue`
  - `frontend/src/components/map/{CityMap,HeritageTourPanel}.vue`
  - both locale files (`mapUi`)
  - `frontend/src/map/map.spec.ts`
  - `tests/browser/{immersive-city,heritage}.cjs`

### Limitations

- Physical iOS and Android devices were not tested.
- The city map is still enabled in development builds only.
- There is no real terrain or building heights, and the only 3D model is the demo bridge.
- The guided tour needs published places with its slugs.
- Sheet drag uses two snap heights, without momentum.

## MVP Validation Lab readiness

Audited the four development pilot drafts without changing those records. Added sourced review copy for the Grand Bazaar and Clock Tower to the draft importer, documented two organizer-confirmed festival sessions awaiting full scheduling data, and completed the museum return-to-map action. The disposable demo now seeds the labeled bridge through the existing demo seed and detects stale pilot fixtures before creating new accounts. See the [readiness inventory and checks](MVP_FINAL_READINESS.md) and [rehearsal guide](MVP_VALIDATION_LAB_DEMO.md).

## Release readiness and authentic asset workflow

Added a separate 5183 rehearsal project and routed the development test helper to it so the prepared 5182 demonstration remains available. The 5183 browser workflow checks three public pilot stops before publication, then four after the museum is approved. Mobile sheet controls handle cancelled or multiple pointer gestures and reduced motion. Map disposal releases shared Three.js resources once. The municipal model form previews existing validated GLBs, the upload validator rejects malformed structure through normal validation, and authentic placements require a geographic anchor and matching approved URL.

Production uses the attributed bundled city extract when no tile provider is configured. The backup and restore scripts include both public and private media. Local HTTPS, migration, media type and restore were exercised on a separate release-shaped stack. See [release readiness](RELEASE_READINESS.md) for the ten-component inventory, physical-device checklist, catalogue and festival status, and the remaining approvals and asset dependencies.

Final validation passed 762 backend and 146 frontend tests, plus the heritage, MVP, immersive, responsive and owner/staff browser suites. The 5182 demo retains its original QR and pending museum. The snapshot checksums were verified. The production-shaped rehearsal restored both media volumes and the database.

## Isolated concept GLB previews

Four original CC0 concept meshes passed validation and were uploaded as staff previews in a separate disposable stack at 5184. Each relates to the existing pilot slug in that database and carries bilingual illustrative captions. An explicit staff-session media proxy applies only to that stack. The 5182 live demo was read only. The model registry remains unchanged because the supplied archive has no measured placement. See [Concept GLB preview](CONCEPT_3D_PREVIEW.md) for the asset inventory, permissions and authentic model handoff.

## Immersive V2, phases A and B: audit and municipal material (29 November 2026)

**Status:** Phases A and B are done and verified. Phases C to H are planned in [IMMERSIVE_GJAKOVA_V2_PLAN.md](IMMERSIVE_GJAKOVA_V2_PLAN.md). Nothing is committed.

### What was built

- **Repository audit and V2 plan.**
- **Idempotent municipal import** of the material received on 25 November 2026. Details are in [HERITAGE_CONTENT_IMPORT_PLAN.md](HERITAGE_CONTENT_IMPORT_PLAN.md#municipal-material-of-25-november-2026). It produced:
  - three new draft places: the Kusar caves, Shkugza park, and the White Drin canyon and Fshajtë bridge
  - the official visit conditions for Hadum Mosque and the Clock Tower
  - thirteen photographs, hidden from visitors until their rights are confirmed
  - twenty-three review items
- **"Open access" hours mode.** It is not a 24-hour claim.
- **"Municipal sources" staff page** for working through the review items.
- **Fullscreen photo gallery** on place pages: a dialog with keyboard and swipe navigation, a counter, alt text and the photo credit.
- **Price row.** When no price is known, the page now says "Price not yet confirmed" instead of showing an empty row.

### Migration

Revision `b7d3e2f41a08` is additive. The development database was backed up first, to `backups/dev-before-b7d3e2f41a08-202611292238.dump`, then upgraded, with no schema drift.

### Tests

- **Backend:** 765 passed, including three new municipal-import tests and the migration round-trip. Ruff and mypy are clean.
- **Frontend:** 147 passed, including one new test for the gallery and open-access hours. Type checking, ESLint, Prettier and the production build pass.
- **Browser, isolated rehearsal stack (5183).** `tests/browser/municipal-import.cjs` covers:
  - the import, and that a re-run creates nothing
  - photos staying hidden until their rights are confirmed
  - publication from editor to reviewer
  - resolving an item on the staff review page
  - the place page and fullscreen gallery at 1280 px in English and 390 px in Albanian
- **Browser, read-only on 5180:** `immersive-city.cjs` and `single-address.cjs` pass.
- **Physical devices:** not tested.

### Development site (5180)

The import was run there. The three new places are drafts, awaiting review and publication, and the photographs are awaiting rights confirmation.

## Immersive V2, phase C: official guided tours (29 November 2026)

**Status:** Done and verified. Nothing is committed. See [IMMERSIVE_GJAKOVA_V2_PLAN.md](IMMERSIVE_GJAKOVA_V2_PLAN.md#phase-c-result-29-november-2026).

### What was built

- **Staff-managed tours.** Tours are now stored in the database, edited by staff and published through the four-eyes workflow from a frozen snapshot.
- **Official tours imported as drafts.** Both official tours from the material of 25 November 2026 were imported as drafts. The City Tour keeps its exact schedule. All 14 Cultural Tour stops are kept, and stops without a verified place are flagged rather than dropped.
- **Visitor pages.** A tours list and a tour page provide itinerary, virtual tour, itinerary, progress, pause/resume and complete actions.
- **Map and home.** The map's tour panel now uses published tours, with official stop numbers. The home page has a "Guided tours" entry.
- **Staff editor.** The tour editor lets staff link places, reorder stops, add or remove them, and run workflow actions.

### Migration

Revision `c41f8a9d6e15`, adding tables only. The development database was backed up to `backups/dev-before-c41f8a9d6e15-202611292307.dump`, then upgraded with no schema drift. The import was run on 5180: both tours are drafts there, and 18 review items were added.

### Tests

- **Backend:** 768 passed, including 3 new tour tests (import and schedule, four-eyes publication with the frozen public version, submission requirements). Ruff and mypy are clean.
- **Frontend:** 151 passed, including 4 new tour tests. Type checking, ESLint, Prettier and the build pass.
- **Browser, isolated rehearsal (5183):** `tests/browser/tours.cjs` covers the import, submit, refused self-approval and approval; the staff editor showing all 14 Cultural Tour stops; and the tours list, tour page, progress and virtual tour on the map at 1280 px in English and 390 px in Albanian. The `municipal-import.cjs` check was run again on a fresh rehearsal database.
- **Browser, 5180 (read-only):** `immersive-city.cjs` and `single-address.cjs` pass.
- **Not tested:** physical devices.

## Immersive V2, phase D: pedestrian routing and walking navigation (30 November 2026)

**Status:** Done for central Gjakova and verified with emulated GPS. Nothing is committed. See [IMMERSIVE_GJAKOVA_V2_PLAN.md](IMMERSIVE_GJAKOVA_V2_PLAN.md#phase-d-result-30-november-2026).

### What was built

- **Built-in router.** A pedestrian router over the project's own OSM extract: graph builder, A*, segments, instructions, and an accessible option that avoids steps. A Valhalla adapter is optional and off. Results are cached in memory, and the endpoint is rate-limited.
- **API.** `GET /public/routes/walking` and `GET /public/routes/tours/{slug}`. Outside the mapped area they refuse honestly.
- **Planner.** It uses routed walking times inside the centre (`routed`, "along mapped streets"), and keeps the labelled straight-line estimate elsewhere.
- **Maps.** The 2D and 3D maps draw the open tour's routed legs.
- **Tour page.** It shows the walk before each stop, the walking total, and a Start walking navigation button.
- **Physical navigation page.** `/{lang}/tours/{slug}/navigate` is separate from the virtual tour. Location is requested only on start. It gives the next manoeuvre, distance and time left, re-routes when the visitor leaves the route, detects arrival and moves tour progress on. Albanian and English.

### Migration

None. The development database was not changed by this phase.

### Tests

- **Backend:** 778 passed, including 9 new routing tests (router geometry, outside coverage, accessible, Valhalla parsing and fallback, API, rate limit, tour legs, planner). Ruff and mypy are clean.
  - Tests keep the planner on straight-line estimates unless a test opts in (`WALKING_ROUTES_ENABLED=false` in conftest).
  - `test_saved_place_is_planned_even_outside_interests` planned from "now" and failed late in the evening, when no time was left before midnight. It now uses a fixed morning start.
- **Frontend:** 155 passed, including the new navigation spec (route progress; start only on request; guidance; re-route; arrival; outside coverage; refused location) and the updated tour spec. Type checking, ESLint, Prettier and the build pass.
- **Browser, isolated rehearsal (5183, fresh database):** `tours.cjs`, then the new `navigation.cjs`. That covers the tour route API (2 legs, 759 m along mapped ways) and the outside-coverage refusal. With emulated GPS at 1280 px in English and 390 px in Albanian, it covers start, guidance, re-routing after leaving the route, arrival and continuing, and the routed line on the map.
- **Browser, 5180 (read-only):** `single-address.cjs`, which now includes walking navigation, and `immersive-city.cjs` pass.
- **Not tested:** physical phones outdoors (real GPS drift, compass), and routing outside the centre.

## Immersive V2, phase E: street-level virtual walking (30 November 2026)

**Status:** Done and verified in the browser. Nothing is committed. See [IMMERSIVE_GJAKOVA_V2_PLAN.md](IMMERSIVE_GJAKOVA_V2_PLAN.md#phase-e-result-30-november-2026).

### What was built

- **Walk engine.** `frontend/src/map/walkEngine.ts` handles walking along the mapped network: junction choice, dead ends and walking backwards. It also handles guided walking by distance along a route, with look-ahead at corners. All positions are geographic.
- **Street walk overlay.** `frontend/src/components/map/StreetWalk.vue` provides:
  - an eye-height camera (1.7 m);
  - free and tour-route modes, with play and pause;
  - keyboard and touch controls, and a speed setting;
  - the nearby landmark card, the mini-map and fullscreen;
  - reduced-motion behaviour;
  - honest notes on coverage and flat ground.
- **City map.** `CityMap.vue` has a small walking API. It lifts the pitch, zoom and bounds limits while walking, locks map gestures, and restores the previous view on exit. Selection and saving the camera position are paused while walking.
- **Map page.** A Street walk button on the 3D view. The regular map controls are hidden while walking.
- **API.** `GET /public/routes/network`.

### Migration

None.

### Tests

- **Backend:** 779 passed, including the new network API test. Ruff and mypy are clean.
- **Frontend:** 166 passed, including 9 walk-engine tests (start direction, real distances, turning at a junction, blocked directions, walking backwards, street names and junctions, guided distance and corners, bearings) and 2 overlay tests. The overlay tests cover eye height, keyboard walking, the nearby landmark link, stopping at the end of a mapped street, exit and restore, and the tour route with play and pause. Type checking, ESLint, Prettier and the build pass.
- **Browser on 5180 (read-only):** the new `tests/browser/street-walk.cjs` passes. At 1280 px in English and 390 px in Albanian it covers guided walking (moving, then paused), free walking with a street name, the mini-map and keyboard control, and returning to the map. It also covers reduced motion (no automatic walking, while manual walking still works). `single-address.cjs` and `immersive-city.cjs` still pass.
- **Not tested:** physical phones and tablets (touch was checked with an emulated phone).
- **Fixed during testing:** keyboard events targeted at the window are now handled without error.

## Demo readiness pass: phases F, G and H, partial (30 November 2026)

**Status:** Done and verified as listed below. Nothing is committed. See [DEMO_7_MINUTES.md](DEMO_7_MINUTES.md) and the [V2 plan](IMMERSIVE_GJAKOVA_V2_PLAN.md#demo-readiness-pass-phases-f-g-and-h-partial-30-november-2026).

### Changed

- **Home:** the "Experience Gjakova" section.
- **Tour page:** a street-walk button.
- **3D tour panel:**
  - honest stop count;
  - routed leg distances;
  - a walk button;
  - a corrected note;
  - route framing.
- **Street walk:**
  - first-use hint;
  - labelled play, pause and resume;
  - phone layout;
  - richer nearby card;
  - `walk=1` deep link;
  - map controls hidden while walking.
- **Imagery and 3D:**
  - the street-imagery provider interface;
  - the municipal panorama provider and its viewer;
  - placement provenance and labels;
  - the Hadum flagship slot;
  - the GLB acceptance checker.
- **Styling:** the tourism colour tokens.
- **Offline demo:** `showcase.ps1 -OfflineMap`, with `VITE_MAP_LOCAL_EXTRACT` set from `STACKNOVA_OFFLINE_MAP` in docker-compose.dev.yml.
- **New checks:** `tests/browser/visual-sweep.cjs` and `tests/browser/offline-map.cjs`. `tests/browser/street-walk.cjs` is extended to cover the home card deep link, the tour-panel button and the hint.

### Migration

None. The development database was not reset or changed, apart from the showcase script's idempotent checks.

### Tests

- **Backend:** 779 passed.
- **Frontend:** 169 passed, including 3 new street-imagery tests. Type checking, ESLint, Prettier and the build pass.
- **Rehearsal stack (5183), fresh databases:**
  - `mvp-journey.cjs` passes: the visitor journey at 1280, 768 and 390 px, and the offline 2D basemap after a WebGL fallback.
  - On a second fresh database, `tours.cjs` and `navigation.cjs` pass.
- **5180 (read-only), after `showcase.ps1 -OfflineMap`:** `offline-map.cjs`, `single-address.cjs` (including the QR link), `immersive-city.cjs`, `street-walk.cjs` and `visual-sweep.cjs` all pass. The sweep finds no sideways scrolling and no page errors at 360, 390, 768 or 1280 px.
- **GLB checker:** run by hand against two generated files. It accepted a 14 × 10 × 12 m model with provenance, and rejected the same model in centimetres without provenance.
- **Not tested:** physical phones and tablets (touch, GPS outdoors, performance budgets), and a real panorama or authentic GLB (none supplied).

## 2D map: online first, regional offline fallback (30 November 2026)

**What changed:**
- **Fallback.** `LeafletMap` now prefers online tiles and switches automatically to the local extracts when they are unavailable (`src/map/localBasemap.ts`).
- **Regional extract.** A new regional OpenStreetMap extract covers Fshaj, Kusar and Shkugza, with village labels. Its builder is `infrastructure/maps/build_region_basemap.py`.
- **Default start.** `showcase.ps1` without `-OfflineMap` is the default again.

**Tests:**
- Frontend: 173 passed, including the new fallback rules. Type checking, ESLint, Prettier and the build pass.
- `tests/browser/offline-map.cjs` was rewritten. It shows the local regional map, with the White Drin and Fshaj, when every external request is blocked. It shows online tiles in normal conditions on an online-first start, and the local map on an `-OfflineMap` start. The 3D map and tour route load in both cases.
- `single-address.cjs`, `street-walk.cjs` and `visual-sweep.cjs` pass on 5180.
- No migration.

## 3D map: whole region with Copernicus terrain (30 November 2026)

**What changed:**
- **Regional 3D data and terrain tiles** were built from data downloaded with permission: OSM via Overpass, and Copernicus GLO-30 from the public AWS bucket. Sources and attribution are in `frontend/public/maps/SOURCE.txt`.
- **`CityMap.vue`:**
  - terrain, hillshade, forest, water and stream layers;
  - wider bounds;
  - the landscape camera for places outside the town;
  - ground-aware landmark and walk camera;
  - credits collapsed behind ⓘ.
- **Text.** The street-walk and "Approximate 3D" texts now describe the terrain source instead of "flat ground".
- **Migration:** none.

**Tests:**
- **Frontend:** 173 passed. Prettier and the build pass, and type checking and ESLint are clean.
  - A first parallel run, with browser checks running at the same time, timed out in 5 unrelated specs. Run on its own it is clean.
  - Two tests were updated for the new terrain text.
- **New `tests/browser/terrain-3d.cjs`.** At 1280 px and at 390 px (phone), 3D with terrain opens at the old town, Kusar Caves, the Fshajtë Bridge and Shkugza. Terrain tiles are served locally. Street walk runs on the terrain. There are no page errors and no fallback to 2D.
- **Other browser checks:** `single-address.cjs`, `street-walk.cjs`, `immersive-city.cjs`, `offline-map.cjs` and `visual-sweep.cjs` pass on 5180.
- **Not measured:** frame rate and memory on real phones with the larger 3D data.
