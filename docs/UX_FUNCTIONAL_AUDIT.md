# StackNova UX and functional audit

## Priorities before implementation

| Priority | Affected surfaces | Findings and planned correction |
|---|---|---|
| 1 | Shared feedback, owner submissions, staff review | Inline alerts expose request identifiers. Success feedback varies across pages and can disappear on navigation. Introduce a shared notification host. Keep failures actionable in context. Require confirmation before actions that remove public content or uploaded media. |
| 1 | Owner and municipal editors | Several actions rely only on disabled buttons for duplicate protection. Route changes and review transitions can discard edits. Compare the draft with its saved state and warn before leaving. Keep editable input after validation errors. |
| 1 | Municipal events | Staff must enter ISO timestamp strings and locate numeric coordinates manually. Make the schedule and venue controls accessible to nontechnical staff while preserving exact times, explicit offsets and server validation. Show publication status and dated history in place of revision identifiers. |
| 2 | Owner and municipal dashboards | Owner cards emphasize dates over next actions. The municipal dashboard emphasizes session details and permissions. Surface returned requests, public listings and real review queues with permission-aware shortcuts. |
| 2 | Visitor browse, maps and planner | Event filters lack a reset action, map preview context is sparse and planner preferences are hard to revisit on a phone. Clarify results, expose direct next actions and retain the existing map and scheduler. |
| 3 | Feature and regression coverage | Route review covers visitor home, explore, map, place, 3D, QR, events, plan and assistant, owner authentication, dashboard, profile and submissions, and staff authentication, venues, businesses, events, QR and knowledge. The staff API already supported user management and audit logs, but had no corresponding screens. Expose authorized controls with friendly labels. |

Phase G had already been implemented when this brief arrived. This pass keeps the existing planner capabilities and concentrates on the F.5 presentation and interaction work.

## Changes delivered

| Area | What changed |
|---|---|
| Shared feedback | One bilingual notification host handles success, error, warning and information messages. Success follows API confirmation. This host deduplicates visible messages and lets users dismiss them. Important errors remain beside the relevant control. Error text uses translated messages, including password rules. Request references remain in diagnostic handling. |
| Confirmations and drafts | Native confirmation dialogs return focus to their trigger and support Escape. Destructive workflows ask before withdrawing a listing, cancelling an event, removing media, switching off a QR code or deactivating an account. Guarded editors warn on navigation. A failed QR creation preserves the entered label. |
| Municipal events | Native local date/time inputs replace timestamp strings. Daylight-saving gaps show field errors and repeated times ask which occurrence to use. Map or existing place selection is the main venue path. Coordinate and time-zone entry are under advanced controls. Publication feedback and dated history replace revision numbers. |
| Visitors | Event browse has a filter reset and a fuller map preview. Shared Leaflet pins work with Enter and Space and preserve keyboard focus during selection. The Plan view exposes result focus, an edit-preferences shortcut and a generate-again action. Existing itineraries, event logic, public links and route providers remain in place. |
| Business owners | The dashboard shows pending, returned and approved listings on the current page and links directly to drafts or returned requests. Business and profile forms provide saved feedback and protect in-progress edits. A retained approved listing is indicated even when its latest request is returned or pending. |
| Municipal staff | The dashboard now links to real queues, published locations and common actions. Existing staff account, audit and AI administration APIs back permission-gated screens. The activity view displays dates, actors and friendly descriptions while internal payloads stay in the API. The knowledge workspace shows whether the assistant is available and offers a connection check when enabled. |

## Validation scope and remaining limits

| Check | Result |
|---|---|
| Docker PostgreSQL suite | 745 passed. The migration head remains `7e62b8a41f0d`. |
| Vue suite | 135 passed. Added notification, confirmation, unsaved navigation, date validation, duplicate planner request and QR failure coverage. |
| Build and schema | ESLint, Vue type checking, production build, Ruff and mypy passed. Vite retained its existing 3D viewer chunk-size warning. Alembic detected no schema drift. The four development accounts and five places were preserved. |
| Edge desktop | Visitor language switching, keyboard map selection, QR resolution, business registration and verification, owner draft protection, photo submission, municipal approval, public discovery and photo persistence across a backend restart passed. |
| Edge tablet | Staff account creation, role choice, activity history and a narrow-layout overflow check passed. |
| Edge mobile | Separate event editing and approval, public event detail and Albanian map, itinerary timing and exclusion, and cancellation confirmation passed. A read-only check on the development stack loaded the actual GLB, confirmed reduced-motion behavior and found no horizontal overflow on the demo place page. |

Automated coverage and browser acceptance cover the documented core paths. The route and control audit did not exhaust every possible data state, permission combination or destructive action in a physical browser. Full screen-reader and WCAG conformance testing, live email delivery, an enabled external AI provider and third-party map tiles or directions were outside this run. Municipal business onboarding and approval retain their production gates.

Owner dashboard filters apply to the loaded page of businesses. The activity view uses a friendly category label for actions without a dedicated translation. The synthetic content and credentials used for any write workflow stay in the separate check project.
