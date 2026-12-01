# Database Design

PostgreSQL 16 · SQLAlchemy 2 (async, asyncpg) · Alembic. Models: `backend/app/models/`. Migrations: `backend/alembic/versions/`.

## Entity relationship diagram

```mermaid
erDiagram
    users ||--o{ user_roles : has
    roles ||--o{ user_roles : grants
    categories ||--o{ category_translations : "named in"
    categories ||--o{ places : classifies
    places ||--o{ place_translations : "described in"
    places ||--o{ place_media : shows
    places ||--o{ opening_hours : "open on"
    places ||--o{ opening_hours_exceptions : "differs on"
    places ||--o{ place_travel_times : "from / to"
    places |o--o{ qr_codes : "target of"
    users |o--o{ places : "created / submitted / approved / verified"
    users |o--o{ place_media : uploaded
    users |o--o{ audit_logs : performed

    users {
        uuid id PK
        string email "unique, case-insensitive"
        string full_name
        string password_hash
        bool is_active
        timestamptz last_login_at
    }
    roles {
        uuid id PK
        string code UK "admin | editor | approver"
        string name
    }
    user_roles {
        uuid user_id PK,FK
        uuid role_id PK,FK
    }
    categories {
        uuid id PK
        string slug UK
        string icon
        int sort_order
        bool is_active
    }
    category_translations {
        uuid id PK
        uuid category_id FK
        string locale "UK with category_id"
        string name
    }
    places {
        uuid id PK
        string slug UK "stable public URL"
        uuid category_id FK "RESTRICT"
        numeric latitude "9,6"
        numeric longitude "9,6"
        smallint visit_duration_minutes "5..600"
        string phone
        string email
        string website
        bool is_free
        numeric admission_fee ">= 0"
        string currency "EUR"
        string wheelchair_access "yes|limited|no|unknown"
        string opening_hours_mode "regular|always_open|by_appointment|unknown"
        string status "draft|in_review|published|archived"
        bool is_demo
        string verification_source
        timestamptz verified_at
        timestamptz submitted_at
        timestamptz approved_at
        timestamptz published_at
        text review_note "approver feedback (Phase 6)"
    }
    place_translations {
        uuid id PK
        uuid place_id FK "CASCADE"
        string locale "UK with place_id"
        string name
        string short_description
        text description
        text history
        string address
        string price_notes
        string accessibility_notes
        string opening_notes
    }
    place_media {
        uuid id PK
        uuid place_id FK "CASCADE"
        string kind "image|model_3d|panorama"
        string storage_key UK
        string mime_type
        int size_bytes
        int sort_order
        bool is_primary "one per place"
        jsonb alt_text "per locale"
        jsonb caption "per locale"
        string credit
        string license
        bool rights_confirmed
        bool is_demo
    }
    opening_hours {
        uuid id PK
        uuid place_id FK "CASCADE"
        smallint weekday "0=Mon..6=Sun"
        time opens_at
        time closes_at "> opens_at"
        date valid_from
        date valid_to
    }
    opening_hours_exceptions {
        uuid id PK
        uuid place_id FK "CASCADE"
        date date "UK with place_id"
        bool is_closed
        time opens_at
        time closes_at
        string note
    }
    place_travel_times {
        uuid from_place_id PK,FK
        uuid to_place_id PK,FK
        string mode PK "walking|driving"
        int duration_seconds
        int distance_meters
        string source
        timestamptz computed_at
    }
    qr_codes {
        uuid id PK
        string code UK "6-12 unambiguous chars"
        uuid place_id FK "SET NULL"
        bool is_active
        bool is_demo
        timestamptz installed_at
        timestamptz deactivated_at
    }
    audit_logs {
        uuid id PK
        uuid user_id FK "SET NULL"
        string action
        string entity_type
        uuid entity_id "no FK"
        jsonb metadata
        timestamptz created_at
    }
```

Every table except `user_roles` and `place_travel_times` has `created_at`. Every table except those two and `audit_logs` also has `updated_at`. All primary keys are UUIDs, except the composite keys on those two tables.

## Relationships and rules

| Relationship | On delete | Why |
|---|---|---|
| place → category | **RESTRICT** | A category with places can't disappear by accident. Deactivate it instead (`is_active`) |
| translations, media, hours, exceptions, travel times → place | **CASCADE** | They have no meaning without the place |
| qr_code → place | **SET NULL** | A printed sign must keep working. The scan then shows a friendly "no longer available" page |
| places / media / audit → user (created_by, approved_by, …) | **SET NULL** | Removing a staff account must not erase content or history |
| user_roles → user / role | CASCADE | Join rows only |
| audit_logs.entity_id | *no FK* | The audit trail outlives the entity it describes |

## Design decisions

- **Translations in tables, not columns.** `place_translations` and `category_translations` have one row per locale. Anything the visitor reads is translated, including the address, because street names differ between Albanian and English. Coordinates, contacts, prices and accessibility level are language-neutral and stay on `places`. Media alt text and captions are short labels that are never queried, so they use per-locale JSONB to avoid another table.
- **Locales.** The database accepts any `xx` or `xx-Script` code (CHECK constraint). The supported and required locales (`sq`, `en`) are defined in code (`app/models/enums.py`), so adding Serbian later needs no migration.
- **Enums are VARCHAR + named CHECK constraints**, not native PostgreSQL enums. Adding a value is a simple constraint change.
- **Publication safety in the database:** `status = 'published'` requires `approved_at` and `published_at` (CHECK). The rule that an approver cannot approve their own change, and that both `sq` and `en` translations must exist before publishing, depends on who performs the action, so it is enforced in the service layer (Phase 6). Every public query will go through one published-content repository function.
- **Verification fields** (`verification_source`, `verified_at`, `verified_by_id`) record where each place's facts were confirmed. Demo data never has them.
- **Media rights:** `rights_confirmed` defaults to false. Media without it must not be shown publicly (Phase 6).
- **Opening hours:** a weekly schedule with optional seasonal validity and split hours (several rows per day), plus date exceptions for holidays and closures. `opening_hours_mode` distinguishes places with no hours (`always_open`, e.g. a bridge) from places whose hours are `unknown`; the planner never assumes `unknown` means open. Opening past midnight is not supported in the MVP.
- **Coordinates:** `Numeric(9,6)` with range checks and a B-tree index. At this scale (tens of places), "nearby" is a simple distance calculation; PostGIS isn't justified.
- **Travel times** are precomputed between pairs of places (ADR-11). The table is filled in Phase 10.
- **QR codes** use an alphabet without ambiguous characters (no 0/o, 1/l/i) so a code can be typed in by hand.
- **Not created yet** (deliberately): `knowledge_documents` / `knowledge_chunks` (Phase 12, only if needed, ADR-14) and `itineraries` (planner is stateless, ADR-12). Login-security fields such as failed-login counters are added in Phase 4.

## Demo data

```bash
cd backend
python -m alembic upgrade head
python -m app.seed.demo           # idempotent
python -m app.seed.demo --reset   # removes demo places and demo QR codes only
```

The seed creates:
- **A proposed category taxonomy** (6 categories in sq + en). These are labels only, with no facts; the Municipality should confirm them.
- **5 invented demo places.** Names start with `[DEMO]`, `is_demo = true`, and there is no verification source. Their coordinates are placeholder offsets around an approximate town-centre point, and their hours and prices are invented. They cover the published, in-review and draft states and every opening-hours mode except "regular with exceptions".
- **5 demo QR codes** (`demx22` … `demx66`).

The seed refuses to run when `ENVIRONMENT=production`. **No real tourism information is stored anywhere in the code.**

## Heritage and festival extensions (revision `a4c19e7d2b30`)

Additive and nullable or defaulted; no existing column changed and no data rewritten. Downgrade removes only the new columns.

| Table | Column | Notes |
|---|---|---|
| `knowledge_documents` | `section` varchar(30) | CHECK in the eight section values; NULL = assistant-only document as before |
| | `series_slug` varchar(120), indexed | slug format CHECK; required when `section = 'festival'` |
| | `import_key` varchar(120), unique | stable key of an imported draft, e.g. `ethnographic-museum-gjakova:history:en` |
| | `source_pages` varchar(100), `rights_note` varchar(500) | catalogue pages; staff-only rights/permission note |
| | `highlights` JSONB, default `[]` | CHECK array; `[{title, detail, pages}]` |
| | `sort_order` smallint, default 0 | display order on the heritage page |
| `event_revisions` | `series` varchar(120), indexed | optional festival slug; slug format CHECK |

Museum sections and festival overviews reuse the knowledge workflow (draft → approval by a second person → indexed for the assistant and shown on the visitor page). Editions and sessions reuse events: `series` groups them, and `parent_event_id` can still link a session to its edition.

## Municipal sources and open access (revision `b7d3e2f41a08`)

All changes are additive.
- **`places.opening_hours_mode`** accepts `open_access`: public, with no staffed hours. Unlike `always_open` it makes no 24-hour claim. The planner schedules such a place during the visitor's chosen time.
- **`content_sources`** stores one row per received item: key (unique), kind (document, photo or link), title, filename, `sha256`, provider, `received_on`, `rights_status` (unreviewed, permitted or restricted) and notes.
- **`content_review_items`** holds staff-only review items:
  - key (unique, which keeps re-runs idempotent) and kind (discrepancy, proposal, missing, duplicate or translation)
  - field, message, and the current and proposed values
  - status (open, resolved or dismissed), who resolved it, when, and the decision note
- **`place_media`** gains:
  - `content_sha256` (indexed)
  - `perceptual_hash` (a 64-bit dHash, stored as hex)
  - `source_id`, linking to `content_sources`

## Guided tours (revision `c41f8a9d6e15`)

This revision only adds tables.
- **`tours`:** slug, status (`draft`, `in_review`, `published` or `archived`), revision, duration range, source, `import_key`, `published_snapshot` (JSONB) and `published_revision`, plus who submitted and approved it and when.
- **`tour_translations`:** title, summary and description per locale (`sq` or `en`).
- **`tour_stops`:** position (unique per tour), an optional link to a place, names, location and highlights in both languages, `start_minute`, `planned_minutes`, `outside_city` and `missing_info`.

Visitors read only `published_snapshot`.



```bash
python -m alembic revision --autogenerate -m "describe change"   # then review the file by hand
python -m alembic upgrade head
python -m alembic check        # fails if models and migrations differ (also run by the test suite)
```
