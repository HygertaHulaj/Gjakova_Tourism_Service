# API Reference

Base path: **`/api/v1`**. Interactive docs: `/api/docs` and the OpenAPI schema at `/api/openapi.json` (both disabled when `ENVIRONMENT=production`). In development, use them through the Vite proxy at http://localhost:5180/api/docs, or directly on port 8010.

## Conventions

| Topic | Rule |
|---|---|
| Language | `?lang=sq\|en`. Without it, the first supported `Accept-Language` is used, otherwise Albanian. Text fields come back in that language, and the response says which (`locale`). A place without a translation in the requested language is not returned in it. |
| Errors | Always `{"error": {"code", "message", "details"?, "request_id"}}`. `code` is stable (use it to choose a translated message); `message` is English. Validation errors list fields and never echo submitted values. Unexpected errors return `internal_error` with no internals. |
| Request id | Every response has an `X-Request-ID` header (also exposed to the browser through CORS). A valid incoming `X-Request-ID` (8–64 chars of `A-Za-z0-9._-`) is kept, e.g. from nginx. Every log line includes it. |
| Visibility | Public endpoints return **published** places in **active** categories only. Demo rows are hidden whenever demo content isn't visible (always in production). Unpublished and non-existent places both return `404 place_not_found`. |
| Caching | Successful public responses: `Cache-Control: public, max-age=<PUBLIC_CACHE_SECONDS>` and `Vary: Accept-Language`. Errors are not cached. |
| Pagination | `?page=` (1-based, ≤ 1000) and `?size=` (1–100, default 20). Response: `{items, total, page, size, pages}`. |

## Endpoints (Phase 3)

| Method | Path | Description |
|---|---|---|
| GET | `/health` | Liveness: the process is up. Never touches the database |
| GET | `/health/ready` | Readiness: database reachable. `503 database_unavailable` otherwise |
| GET | `/public/categories` | Active categories with `place_count` of visible places |
| GET | `/public/places` | Published places. Filters: `category` (slug), `q` (search) |
| GET | `/public/places/{slug}` | Place detail with contacts, prices, accessibility, opening hours |

### Search (`q`)

Case-insensitive substring match in the name and short description, in the requested language. Albanian `ë`/`ç` match `e`/`c` both ways ("vjeter" finds "Vjetër"). LIKE wildcards are treated as literal characters. Results are ordered by name.

### Opening hours in the place detail

```json
"opening_hours": {
  "mode": "regular | always_open | by_appointment | unknown",
  "timezone": "Europe/Belgrade",
  "weekly": [{"weekday": 0, "opens_at": "09:00:00", "closes_at": "17:00:00"}],
  "exceptions": [{"date": "2026-11-28", "is_closed": true, "opens_at": null, "closes_at": null, "note": "..."}],
  "notes": "..."
}
```

`weekday` 0 = Monday. `weekly` contains only the rows valid today (seasonal rows outside their dates are omitted). `exceptions` covers today plus the next 30 days, in the municipality's time zone. `unknown` means the hours have not been verified; clients must not present the place as open.

### Example

```http
GET /api/v1/public/places?category=museums&lang=en&size=10
```
```json
{
  "items": [{
    "slug": "demo-museum-2", "locale": "en", "name": "[DEMO] Sample place 2",
    "short_description": "...", "category": {"slug": "museums", "name": "Museums"},
    "latitude": 42.3795, "longitude": 20.4318, "visit_duration_minutes": 60,
    "is_free": false, "admission_fee": "2.00", "currency": "EUR",
    "wheelchair_access": "yes", "is_demo": true
  }],
  "total": 1, "page": 1, "size": 10, "pages": 1
}
```

`admission_fee` is a decimal string, which avoids floating-point rounding of money.

## Admin endpoints (Phase 4)

All routes require a staff session cookie (set by login). POST/PUT/PATCH/DELETE also need `X-CSRF-Token`. See [SECURITY.md](SECURITY.md).

| Method | Path | Permission | Description |
|---|---|---|---|
| POST | `/admin/auth/login` | — | `{email, password}` → sets cookies, returns `{user, csrf_token, expires_at}`. `401 invalid_credentials`, `429 rate_limited` (+ `Retry-After`) |
| POST | `/admin/auth/logout` | session | Ends the session, clears cookies. `204` |
| GET | `/admin/auth/me` | session | Current user (roles, permissions, `must_change_password`), CSRF token, `expires_at` |
| POST | `/admin/auth/password` | session | `{current_password, new_password}`. Allowed with a temporary password. Ends other sessions. `204` |
| GET | `/admin/users` | `users.manage` | Staff accounts |
| POST | `/admin/users` | `users.manage` | `{email, full_name, roles[], temporary_password}` → `201`. `409 email_taken`, `422 weak_password` |
| PATCH | `/admin/users/{id}` | `users.manage` | `{full_name?, roles?, is_active?}`. `422 self_lockout`, `422 last_admin` |
| POST | `/admin/users/{id}/password-reset` | `users.manage` | `{temporary_password}`. Ends that user's sessions. `204` |
| GET | `/admin/audit-logs` | `audit.read` | Newest first. Filters: `action`, `entity_type`, `entity_id`, `user_id`. Paginated (size ≤ 200) |

Auth error codes: `not_authenticated`, `session_expired` (401), `csrf_failed`, `insufficient_permission`, `password_change_required` (403).

## Public additions (Phase 6)

- `PlaceSummary.image`: the cover photo, or `null`. `PlaceDetail.images`: all photos, cover first. **Only photos with confirmed usage rights are ever returned.** Each image has `urls` (`sm` 480 px, `md` 960 px, `lg` 1600 px WebP), `width`, `height`, `alt` (in the requested language), `caption` and `credit`.
- `PlaceDetail.nearby`: up to 4 visible places within 3 km, closest first, with `distance_meters` (straight line, rounded to 10 m; **not** a walking distance).
- Photos are served from `/media/...` (FastAPI static files in development, nginx in production). File names are random UUIDs.

## 3D models (Phase 9)

- Public: `PlaceSummary.has_model_3d`; `PlaceDetail.model_3d` = `{url, size_bytes, alt, caption, credit, is_placeholder}` or `null` (rights-confirmed only). The file is served as `model/gltf-binary` from `/media/...`.
- Admin: `POST /admin/places/{id}/model` (multipart): `file` (.glb, ≤ 25 MB), `rights_confirmed`, `alt_sq`, `alt_en`, `caption_sq`, `caption_en`, `credit`, `license`. Same editing rules as photos. One model per place (`409 model_exists`). Validation errors: `unsupported_model_type`, `invalid_model`, `model_external_reference`, `model_compression_unsupported`, `model_unsupported`, `file_too_large`. Edit or remove with `PATCH` / `DELETE /admin/media/{id}`. Checklist warnings: `model_rights_unconfirmed`, `model_large` (> 8 MB), `model_missing_alt_text`. See [3D.md](3D.md).

## Map markers (Phase 7)

`GET /public/map?lang=&category=`: **every** visible place in one response (no paging, capped at 500), sorted by name. Each marker has `slug`, `name`, `short_description`, `category`, `category_icon`, `latitude`, `longitude`, `visit_duration_minutes`, `is_free`, `wheelchair_access`, `is_demo`, `thumbnail` (480 px cover URL or `null`; rights-confirmed only) and `thumbnail_alt`. Cacheable like the other public endpoints.

## QR codes (Phase 8)

A printed code encodes **`<PUBLIC_BASE_URL>/q/<code>`**: 8 characters from an alphabet without 0/o/1/l/i. The frontend route `/q/<code>` calls the resolver and opens the place in the visitor's preferred language.

| Method | Path | Permission | Description |
|---|---|---|---|
| GET | `/public/qr/{code}` | — | `{code, status, place_slug}` with `status` = `active` (open `place_slug`), `inactive` (switched off) or `unavailable` (no place / not public; the reason is not disclosed). Unknown → `404 qr_not_found`. Upper case accepted. `Cache-Control: no-store`. **Each call is counted** (aggregate count + last scan time only) |
| GET | `/admin/qr` | `qr.manage` | `{base_url, printable, items[]}`. Each item: `code`, `url`, `label`, `is_active`, `place` (name, status), `target_state` (`live` / `inactive` / `no_place` / `place_not_public`), `installed_at`, `scan_count`, `last_scanned_at` |
| GET | `/admin/qr/place-options` | `qr.manage` | Non-archived places for the "opens" picker |
| POST | `/admin/qr` | `qr.manage` | `{place_id?, label?}` → new code |
| PATCH | `/admin/qr/{id}` | `qr.manage` | `{place_id?, label?, is_active?, installed_at?}`. Re-pointing changes the destination, never the code |
| GET | `/admin/qr/{id}/image.svg` / `.png` | `qr.manage` | Error correction Q (~25% damage tolerated), 4-module quiet zone. `?scale=1..40`, `?download=true`. File names end in `-TEST-NOT-FOR-PRINT` while `printable` is false |

## Admin: places (Phase 6)

Readable with any of `places.edit`, `places.review` or `media.manage`. What may be **changed** depends on the place's status (ADR-33):

| Status | Content and hours | Photos | Workflow |
|---|---|---|---|
| `draft` | `places.edit` | `media.manage` | `submit` (places.edit), `archive` (places.review) |
| `in_review` | locked | locked | `approve` (places.review, **not the submitter**), `reject` (places.review, note required) |
| `published` | `places.review` (live immediately, audited per field) | `places.review` | `unpublish`, `archive` |
| `archived` | locked | locked | `restore` |

| Method | Path | Description |
|---|---|---|
| GET | `/admin/categories` | Categories for the form (`id`, `slug`, `name_sq`, `name_en`) |
| GET | `/admin/places` | All statuses. Filters `status`, `category`, `q` (name or slug). Paginated |
| POST | `/admin/places` | Create a draft: core fields + `translations` (`sq` and/or `en`). The slug is generated from the name if omitted. `409 slug_taken` |
| GET | `/admin/places/{id}` | Full detail + `issues` (publish checklist), `editable`, `media_editable`, `allowed_actions`, submitter/approver |
| PUT | `/admin/places/{id}` | Update core fields and translations (a locale set to `null` removes it). `422 slug_locked` after first publication; published places can't become incomplete (`422 publish_requirements`) |
| PUT | `/admin/places/{id}/hours` | Replace `{mode, weekly[], exceptions[]}`. Validated: no overlaps, closing after opening, unique dates, slots only in `regular` mode |
| POST | `/admin/places/{id}/{action}` | `submit`, `approve`, `reject`, `unpublish`, `archive`, `restore`. Optional body `{note}` (required for `reject`). Errors: `invalid_transition`, `own_submission`, `publish_requirements` (with the blocking issues in `details`), `note_required` |
| POST | `/admin/places/{id}/media` | multipart: `file` (JPEG/PNG/WebP ≤ 12 MB, ≥ 320 px), `rights_confirmed`, `alt_sq`, `alt_en`, `credit`, `license`. Re-encoded to WebP; metadata (EXIF/GPS) removed. The first photo becomes the cover |
| PATCH | `/admin/media/{id}` | `alt_text`, `caption`, `credit`, `license`, `rights_confirmed`, `is_primary` (cover), `sort_order` |
| DELETE | `/admin/media/{id}` | Removes the row, then the files. If the cover is removed, the next photo becomes the cover |

Publish checklist codes: blocking `missing_translation`, `missing_description`, `missing_verification_source`, `opening_hours_unknown`, `opening_hours_missing`; warnings `outside_gjakova`, `demo_content`, `no_public_photo`, `photo_rights_unconfirmed`, `photo_missing_alt_text`.

## Trip planner (Phase 10)

`POST /public/plan?lang=` (not cached, `Cache-Control: no-store`). Body:

| Field | Type | Default | Notes |
|---|---|---|---|
| `minutes` | int 30–720 | required | Time available |
| `categories` | slug[] | `[]` (all) | Interests |
| `start` | `{type:"centre"}` \| `{type:"location", latitude, longitude}` \| `{type:"place", slug}` | centre | Location is used for this request only |
| `start_at` | ISO datetime with offset \| null | now, rounded up to 5 min | `start_time_needs_timezone`, `start_time_in_past`, `start_time_too_far` (> 60 days) |
| `pace` | `relaxed` \| `normal` \| `quick` | `normal` | Visit time × 1.3 / 1.0 / 0.75 (min 5 min) |
| `mode` | `walking` | `walking` | Only mode for now |
| `wheelchair` | bool | `false` | Only places with confirmed access (`yes`) |

The response has `start_at`, `end_at` (local time with offset), `budget_minutes`, `used_minutes` and `unused_minutes`, plus:
- `stops[]`: `order`, `place` {slug, name, category, latitude, longitude, thumbnail, is_demo}, `travel` {minutes, meters, estimated}, `arrive_at`, `wait_minutes`, `visit_start_at`, `depart_at`, `visit_minutes`, `closes_at`
- `excluded[]`: `{slug, name, reason}`
- `warnings[]`: `estimated_travel`, `demo_content`, `no_stops`, `start_point_approximate`
- `assumptions`: time zone, pace factor, walking speed, detour factor, start point

An unknown start place gives `404`. Verified walking times are imported with:

```bash
python -m app.scripts.import_travel_times walking.csv --source "Municipality survey 2026" [--symmetric] [--dry-run]
```

The CSV has columns `from_slug,to_slug,minutes,meters`. Rows are validated before anything is written, existing pairs are updated, and the import is audited.

## AI administration (Phase 11)

Permission `ai.manage` (administrator role). Details: [AI.md](AI.md).
- `GET /admin/ai`: `enabled`, `provider`, `model`, `host` (host name only), `host_is_local`, `external_data_approved`, `api_key_configured` (never the key), `structured_output`, the limits, and `usage_today` {`day`, `requests`, `failures`, `input_tokens`, `output_tokens`, `token_limit`, `estimated_cost`, `cost_limit`}.
- `POST /admin/ai/check` (CSRF): sends one short fixed bilingual test request. Returns `{ok, reason, model, latency_ms, input_tokens, output_tokens, sample_sq, sample_en}`. When AI is off or failing it returns `ok: false` with a safe `reason`. Audited as `ai.check`.

## Visitor assistant and knowledge (Phase 12)

Details: [ASSISTANT.md](ASSISTANT.md).

- `POST /public/assistant?lang=` with `{question}` (3–500 characters). Not cached; 6 per minute per IP (`429` + `Retry-After`).
  - The response is `{mode, answer, sources[], notice}`.
  - `mode` is `ai` (a checked answer), `search` (matching verified sources only) or `none` (no verified information).
  - `notice` explains a `search` result: `ai_off`, `ai_unavailable`, `not_in_sources` or `unverified_answer`.
  - Each source has `id`, `type` (`place`/`document`), `title`, `place_slug`, `place_name`, `source_label`, `source_url`, `snippet`, `locale` and `is_demo`.
- Admin, `/admin/knowledge`:
  - `GET /documents`: editors, approvers and `ai.manage`.
  - `POST /documents`, `PUT /documents/{id}`: `places.edit`. Editing an approved document returns it to draft.
  - `POST /documents/{id}/workflow` `{action: approve|archive|restore}`: `places.review`. You cannot approve your own document (`own_submission`).
  - `POST /extract` (multipart `file`: .txt/.md/.pdf, at most 5 MB) returns `{text, pages, warnings}` and stores nothing. PDFs return `pdf_extraction_unavailable` until `pypdf` is installed.
  - `POST /reindex` (`places.review` or `ai.manage`, audited) and `GET /search?q=&lang=` (scored results, no AI).

## Plan descriptions (Phase 13)

- `GET /public/features` returns `{ai}`: whether AI-written texts can be requested. Cacheable.
- `POST /public/plan/narrative?lang=` takes the same body as `/public/plan`. Pass the shown plan's `start_at` to get the same plan.
  - The response is `{plan, narrative, notice}`. `narrative` is `{intro, stops: [{slug, text}], closing}` or `null`. `notice` is `ai_off`, `ai_unavailable`, `unverified` (the text failed the checks), `no_stops`, or `null`.
  - Not cached (`no-store`). It shares the per-IP limit with `/public/assistant`.
  - The plan in the response is always the deterministic one; the text never changes it (ADR-42).

## Not yet available

Nothing visitor-facing is pending from the brief's AI phases. Next: deployment (Phase 14).

## Business owner portal (Phase C)

All routes are under `/api/v1/owner`. The portal returns `Cache-Control: no-store`. The owner session and CSRF cookies are scoped to the owner API and separated from staff login. Private mutations require `X-CSRF-Token` from the owner login or session response. Cross-site browser mutations are rejected. Production onboarding remains disabled.

| Method | Path | Contract |
|---|---|---|
| POST | `/auth/register` | Owner email, full name, password. Generic 202 for new and duplicate email addresses. |
| POST | `/auth/verification/resend`, `/auth/password/forgot` | Email only. Generic 202. Rate limits return 429 and `Retry-After`. |
| POST | `/auth/verification/confirm`, `/auth/password/reset` | One-time token, plus new password for recovery. Returns 204. Password recovery revokes active owner sessions. |
| POST, GET, POST | `/auth/login`, `/auth/me`, `/auth/logout` | Sign in, recover the current owner profile and CSRF token, or revoke the session. |
| PATCH | `/profile` | Update the owner's name and optional phone. |
| GET | `/business-options` | Active bilingual categories allowed by configuration, registration number requirement and image limits. |
| GET, POST | `/businesses` | Owner's paginated listings with latest request summaries, or create a business and empty draft together. The summaries include `has_approved_listing` when a business retains an approved snapshot, independently of its latest request. |
| GET | `/businesses/{business_id}` | Owned listing, request history and approved snapshot when available. |
| POST | `/businesses/{business_id}/submissions` | Start a new proposal using the last approved snapshot, or a rejected proposal when no approval exists. One open request per business. |
| GET, PUT | `/submissions/{request_id}` | Read private detail and frozen history, or replace the draft with `{revision, draft}`. |
| POST | `/submissions/{request_id}/submit` | Submit or resubmit with `{revision}`. Requires a verified email and complete bilingual, hours, location, photo and declaration fields. |
| POST | `/submissions/{request_id}/assets?revision=` | Stream one raw JPEG, PNG or WebP body as `application/octet-stream`. The service validates and re-encodes the image. The response is the updated draft with a new photo reference. |
| GET, DELETE | `/submissions/{request_id}/assets/{asset_id}` | Private WebP preview (`variant=sm\|md\|lg`), or unlink an image with `?revision=`. Shared history retains referenced photos. |

Foreign owner IDs return 404. A stale revision or locked workflow state returns 409. The approved architecture uses private previews and immutable submissions. The upload endpoint accepts a single bounded raw body so it can authorize and enforce the byte limit before decoding. Photo credits, rights and cover selection are saved in the revisioned draft. Owner declarations and account contact details remain private. There is no verification-document upload route.

For local acceptance tests, use the owner routes on `http://localhost:5180/{sq|en}/business`. Verification and recovery write `.eml` files under `PRIVATE_MEDIA_DIR/owner-outbox` from the backend's working directory. Open the link as written, using the matching `PUBLIC_BASE_URL` and browser host. Token values live in the URL fragment and expire after 24 hours for verification and 30 minutes for password recovery. Keep the outbox local and remove expired test messages according to the test environment's retention practice.

## Municipal business review (Phase D)

These staff routes require `businesses.review` and a current staff session. Mutations also require staff CSRF, the expected revision and `conflict_attested: true`. Review and listing responses are private and use `Cache-Control: no-store`.

| Method | Path | Contract |
|---|---|---|
| GET | `/admin/business-requests` | Page of submitted and historical requests. Filters include `status` (`pending`, `submitted`, `under_review`, `returned`, `approved`, `rejected`), category UUID, and `q` for name. |
| GET | `/admin/business-requests/counts` | Pending total, individual request-state counts and suspended listing count. |
| GET | `/admin/business-requests/{request_id}` | Latest frozen proposal, owner contact, frozen versions, approved baseline, changed fields, duplicate signals and decision history. |
| GET | `/admin/business-requests/{request_id}/assets/{asset_id}` | WebP preview of a photo linked to a submitted version. Supports `variant=sm\|md\|lg`. |
| POST | `/admin/business-requests/{request_id}/actions/{action}` | `begin-review`, `approve`, `return`, `reject`. Body includes `revision` and conflict attestation. Return/rejection require `note`. Approval requires `verification_reference` and `visit_duration_minutes` (5–600). |
| GET | `/admin/businesses`, `/admin/businesses/{business_id}` | Page of approved listings, or the approved snapshot with listing state, proposal history, decisions and allowed publication actions. |
| POST | `/admin/businesses/{business_id}/actions/{action}` | `suspend`, `unpublish`, `restore`. Send the listing revision, conflict attestation and a reason. |
| GET | `/public/business-assets/{asset_id}` | WebP variant of a rights-cleared photo while its approved place is public and the category active. An unavailable photo returns 404. Uses `Cache-Control: no-store`. |

The request flow is submitted → under review → approved, returned, or rejected. Owners can edit returned requests and submit a new frozen version. Approval updates the same place on subsequent approvals and preserves its slug; a rejected update leaves the approved version intact. Approving a correction to an already withdrawn listing preserves its withdrawal until an explicit restore. Ineligible actions and stale revisions return 409. Recorded owner conflicts and frozen-version staff contributions block the officer from taking action. Approval, the projection, the append-only decision and the audit event commit together.

Duplicate signals mark normalized name, coordinates within 75 metres, website host and matching registration identifiers in another frozen request. Existing places may contribute name, location or host signals. The response omits matching identifiers and never auto-rejects. A verification reference and decision notes stay private. Return and rejection feedback is available to the owner through the existing portal.

Published business records use the existing place, search, map, QR and itinerary infrastructure. Business images use the visibility-checked API rather than static media. Once a managed business projection exists, place lists, detail, categories and map data use no-store so later withdrawals are reflected on fresh requests. Existing legacy place editing is unchanged. Managed places are edited through business proposals.

`ENVIRONMENT=production` blocks owner onboarding and municipal business mutations. Before changing that gate, obtain municipal approval for eligibility criteria, category selection, conflict identification and reassignment, evidence and retention policy, and verification procedures. Configure `BUSINESS_CATEGORY_SLUGS`, decide whether to enable `BUSINESS_REGISTRATION_NUMBER_REQUIRED`, approve a real email delivery mechanism, and rehearse backup/restore for the private media volume. Document upload remains disabled.

## Visitor business discovery (Phase E)

The existing place catalogue includes approved, verified businesses alongside attractions. Location type is based on a municipal business-to-place relationship. Existing independent place records retain the attraction type. An omitted `kind` preserves combined discovery.

| Method | Path | Additive contract |
|---|---|---|
| GET | `/public/places` | Optional `kind=attraction\|business`, composable with category, locale and pagination. Search matches names and short descriptions, plus the localized full description of businesses. Place summaries include `kind`. |
| GET | `/public/categories` | Optional `kind=attraction\|business`. Filtered counts include visible locations of that type in the requested language. The active category catalogue and combined count behavior remain as before. |
| GET | `/public/map` | Optional `kind=attraction\|business`, composable with category and locale. Markers include `kind` and use existing preview and detail links. |
| GET | `/public/places/{slug}` | Includes `kind`, localized `services` where supplied for a business, and `kind` on nearby summaries. The existing `verified_at` and usage-cleared photo credits support public verification display. |

Details, nearby suggestions, search, maps, QR lookup and planner candidates apply the same publication rule. A managed business needs an approved version, public status, a verified place, and an active category. Images additionally require confirmed usage rights and remain served by the visibility-checked asset route. Owner contacts, registration identifiers, internal verification references and decisions are private. Published place discovery uses no-store once managed listings exist, and business imagery always uses no-store. Managed places and documents linked to them remain outside the visitor assistant index in this phase. Retrieval also excludes stale chunks already present in the index.

## Municipal and visitor events (Phase F)

Staff event routes use the existing staff session. Mutations require staff CSRF and an expected revision for existing records. A stale revision or locked state returns 409. Editors create, update and submit drafts. Independent reviewers begin review and decide whether to approve, return, reject, unpublish or cancel. Contributors to the affected revision cannot review it.

| Method | Path | Contract |
|---|---|---|
| GET, POST | `/admin/events` | List latest event summaries with `status`, `category`, `q`, `page` and `size`, or create a draft. Search matches titles in both languages. |
| GET, PUT | `/admin/events/{id}` | Read the current draft or submitted snapshot, version summaries, photos and decision history, or save an editable draft. |
| POST | `/admin/events/{id}/actions/{action}` | Use `revise`, `submit`, `begin-review`, `approve`, `return`, `reject`, `unpublish` or `cancel` with `{revision, note}`. A note is required for return, rejection, unpublish and cancellation. |
| POST | `/admin/events/{id}/assets` | Send a raw JPEG, PNG or WebP with `revision`, `credit` and `rights_confirmed` as query parameters. Images are validated, re-encoded to WebP and stored privately. |
| GET, DELETE | `/admin/events/{id}/assets/{asset_id}` | Staff preview of a referenced photo, or unlink it from the editable draft with `?revision=`. |
| GET | `/public/events`, `/public/events/map` | Upcoming and ongoing events, ordered by start time then slug. Query parameters include `lang`, `category`, `from`, `to`, `page` and `size`. Date filters are inclusive calendar dates in the configured municipal timezone. |
| GET | `/public/events/categories` | Stable event category codes. The visitor UI supplies Albanian and English labels. |
| GET | `/public/events/{slug}` | Approved localized details, even after a scheduled event ends. A linked place or parent event URL is included when that target is publicly visible. |
| GET | `/public/events/assets/{asset_id}` | Rights-cleared photo from a currently public approved version. Returns 404 for private, superseded or withdrawn photos. |

Event timestamps must include an explicit UTC offset. The editor defaults to the IANA zone `Europe/Belgrade`. UTC timestamps are accepted, and other offsets must match the event zone at the supplied instant. An event may span multiple days, contain flexible attendance windows or point to a separately scheduled parent event. A venue can use coordinates or link to an existing place. Approved coordinates are captured in the version.

Approval requires both translations, a verification source and rights confirmation for all photos. Demo events cannot be approved in production and follow the existing demo visibility setting elsewhere. Approved versions stay public while an update is reviewed. Cancel and unpublish withdraw the current public version and its photos. Public responses with event data and all staff event responses use `Cache-Control: no-store`. The verification source and decision notes are staff-only.

## Event-aware itineraries (Phase G)

`POST /public/plan?lang=sq|en` accepts two optional fields in addition to the existing trip planner request.

| Field | Default | Meaning |
|---|---|---|
| `include_events` | `false` | Opt in to itinerary stops drawn from publicly visible, verified events. |
| `event_categories` | `[]` | Stable codes from `GET /public/events/categories`. An empty list matches all categories. Applied when events are enabled. |

When events are omitted or disabled, the response keeps the original place-only shape and planning behavior. An opted-in response includes `include_events: true` and typed stops with `type` and `id`. Place stops add `type: "place"` and `id: "place:<slug>"` to the existing fields. Event stops use `type: "event"` and `id: "event:<slug>"`. The `event` object includes its slug, localized title, category code, venue, coordinates, scheduled start and end, IANA time zone, attendance mode, demo flag and localized `detail_url`. Common stop fields report travel, arrival, waiting, attendance start, departure, visit duration and the applicable closing time. Minute totals and waits may be fractional if a reviewed event time includes seconds. Old responses retain integer minutes. Event exclusion entries use typed IDs and reasons such as `outside_visit`, `late_arrival`, `no_attendance_window`, `not_enough_time`, `accessibility`, `candidate_limit` and `does_not_fit`.

The visit is limited to the selected local day in the configured municipal time zone, `Europe/Belgrade` by default. The planner compares actual elapsed time against opening hours and reviewed event times. A fixed event requires arrival by its start and room for the full attendance. Flexible events require explicit reviewed attendance windows and enough remaining time for a complete visit in one window. Events without reviewed flexible hours are excluded. The planner never assumes that the full span of a multi-day event is continuously open.

Up to two of the eight exact-search slots are reserved for events that fit when approached directly from the visitor's start. Eligible events rank by their last feasible arrival time, then by typed ID. The closest eligible places fill the remaining slots. Search prefers a route containing an event, then maximizes stops, minimizes finish time and walking time, and breaks ties by typed IDs. A verified walking leg can be used when both ends match visible place coordinates. Other legs use the existing straight-line distance model and are marked estimated. The pace setting continues to adjust place visit duration. Reviewed event attendance stays fixed.

`POST /public/plan/narrative` returns the deterministic plan, `narrative: null` and `notice: "events_enabled"` for opted-in requests. The provider is bypassed. Plans use `Cache-Control: no-store`.

## Heritage storytelling, festivals and saved stops

All additions are backwards compatible (new endpoints, optional request fields, defaulted response fields).

| Method and path | Access | Purpose |
|---|---|---|
| `GET /public/places/{slug}/heritage?lang=` | Public, published place | Approved heritage sections in display order. Each section falls back to the other language when only that version is approved, and says so in `locale`. Drafts and archived documents never appear. `no-store`. |
| `GET /public/festivals?lang=` | Public | Festivals with an approved overview, with the count of upcoming or ongoing published events. |
| `GET /public/festivals/{series}?lang=` | Public | Approved overview plus every published event whose revision has that `series`, earliest first, each with `timing` = `upcoming`, `ongoing` or `past`. 404 when neither exists. |
| `POST /admin/knowledge/heritage-import` | `places.edit` + CSRF | Body `{scopes: ["museum","festival"], place_slug?, dry_run}`. Creates the reviewed museum sections (7 × sq/en) and festival overview (sq/en) as DRAFT knowledge documents. Idempotent by `import_key`; never overwrites or duplicates; only fills a missing museum link. Reports `created`, `linked`, `unchanged`, `kept_changed`. Audited as `knowledge.heritage_import`. |

Field additions:

- Knowledge documents (`/admin/knowledge/documents`): optional `section` (`history`, `architecture`, `exhibitions`, `crafts`, `artifacts`, `textiles`, `household`, `festival`), `series_slug` (required for `festival`), `source_pages`, `rights_note`, `highlights` (`[{title, detail, pages}]`, max 40), `sort_order`. Output adds these plus `import_key`. Approval still requires `places.review` and a person other than the author or last editor.
- Events: `EventWrite.series` and `PublicEvent.series` (optional slug). It is versioned with the revision and goes through the existing event review.
- `GET /public/map` markers add `has_model_3d` and `has_heritage`; place detail adds `has_heritage`.
- `POST /public/plan` accepts `places` and `events` (up to 8 slugs each) saved by the visitor. They stay candidates outside the interest or event-category filter. The existing engine prefers routes that include more of them, and saved events take the two event slots first. `events` requires `include_events`. No route geometry is produced; legs remain verified matrix times or straight-line estimates.

## Municipal sources and content review

These endpoints are for staff only. No public endpoint exposes sources or review items.

| Method and path | Access | Purpose |
|---|---|---|
| `GET /admin/content-review?status=` | `places.edit` or `places.review` | Lists received sources and review items, with place and source names |
| `POST /admin/content-review/{id}` | `places.review` plus CSRF | Resolves, dismisses or reopens an item. Body: `{action, note?}`. Audited as `content_review.<action>`. |

Two related changes:
- In public place responses, `opening_hours.mode` can now be `open_access`.
- The import runs from the command line: `python -m app.scripts.import_municipal`.

## Guided tours

| Method and path | Access | Purpose |
|---|---|---|
| `GET /public/tours?lang=` | Public | List of published tours |
| `GET /public/tours/{slug}?lang=` | Public | The approved snapshot. Each stop includes `start_minute`, `planned_minutes` and `gap_before_minutes`. It also includes `place`, which is set only while that place is itself public, and `pending_information`. |
| `GET /admin/tours`, `GET /admin/tours/{id}` | `places.edit` or `places.review` | Tours with their stops, readiness issues and the actions you may take |
| `PUT /admin/tours/{id}` | `places.edit` + CSRF | Save texts, timing and stops. The body must carry `revision`; a stale revision returns 409. Saving a published tour turns it back into a draft, but visitors keep the snapshot. |
| `POST /admin/tours/{id}/{submit\|approve\|return\|archive\|restore}` | Editor: submit. Approver: the other actions. | Four-eyes approval: nobody approves their own submission. `return` requires a note. Every action is audited as `tour.<action>`. |

## Walking routes

Routes follow mapped OpenStreetMap ways (© OpenStreetMap contributors, ODbL). A straight line is never returned as a route.

| Method and path | Access | Purpose |
|---|---|---|
| `GET /public/routes/walking?from=lat,lng&to=lat,lng&accessible=` | Public, 120 per minute per IP | Returns `geometry` as [lat, lng] pairs, `distance_m`, `duration_min`, `segments` (street, `steps`, `connector`), `instructions` (`depart`/`turn`/`continue`/`arrive` with a `modifier` and `street`; the text is localised by the client), `steps_avoided`, `provider` and `attribution`. Outside the mapped centre, or when there is no connection, it returns 422 `route_unavailable` with `details.reason` set to `outside_coverage` or `not_connected`. `Cache-Control: public, max-age=3600`. |
| `GET /public/routes/tours/{slug}?lang=&accessible=` | Public | Walking legs between consecutive stops of a published tour that have a public place. Each leg has a `route`, or `null` with `unavailable` giving the reason. Also returns `distance_m`, `duration_min`, and `complete`, which is false while a stop has no place or a leg has no route. |
| `GET /public/routes/network` | Public | The mapped pedestrian network used by the virtual Street walk. Returns `nodes` as [lat, lng] pairs, `edges` as [a, b, way index], `ways` (`name`, `highway`, `steps`), `bbox` and `attribution`. `Cache-Control: public, max-age=86400`. |

Settings: `WALKING_ROUTES_ENABLED` (default true; it also makes the planner use routed legs), and `VALHALLA_URL` (optional self-hosted Valhalla; blank means off, and the local graph is the fallback). Planner legs carry `travel.routed`.
