# StackNova UI redesign

## Current architecture and findings

Vue 3 and Vite serve three experiences. Locale-prefixed visitor routes use `PublicLayout`, a sticky header, mobile bottom navigation and a shared footer. Owner routes nest inside the public layout and use `OwnerLayout` for authenticated tasks. Municipal routes use a separate sign-in layout and a permission-filtered workspace. The QR landing route redirects active codes to the existing public place URL.

Tailwind v4 supplies most component styles through `frontend/src/assets/main.css`. The older cool palette and river teal are shared by all routes. Existing Alegreya and Alegreya Sans fonts cover both languages. The main visitor headline scale is large on narrow phones, the tablet header switches to full navigation before long labels reliably fit, and the visitor, owner and staff shells lack consistent spacing and surface hierarchy. The old design favors text rows even when approved photos exist.

Route guards, separate Pinia owner and staff sessions, the same-origin Axios client and server permission checks already enforce access. Keep those controls intact. Phase F.5 provides shared notifications and confirmations, form safeguards, keyboard-accessible Leaflet pins, local-time event editors, role-aware dashboards and readable activity history. Keep those implementations and the existing FastAPI, PostgreSQL, Leaflet, QR, 3D, assistant and deterministic planner contracts.

## Design foundation

Use the reference’s warm ivory, burgundy, cream and espresso. Name the new tokens by semantic role and retain compatibility aliases for existing utility classes. Use warm subtle borders for decoration and a darker border for controls. Use a distinct keyboard focus ring, 44-pixel action targets, mobile gutters, a shared content width, compact type on phones and restrained shadows. Keep the current local Latin and Latin Extended fonts.

The public shell can support photography and more editorial composition. Owner pages use white work surfaces and visible task actions. The municipal workspace uses a compact navigation rail, warm content surfaces and tighter queue layouts. Preserve the mobile bottom bar and make space for device safe areas. Keep form labels, accessible dialog behavior, locale switching, current-route semantics and reduced-motion support.

For photography, use openly licensed and attributed Gjakova imagery for editorial context. Destination and event cards must use their approved API photography or a neutral empty-image treatment. Never substitute a city photo for a specific event or silently fabricate listings.

## Page and component plan

| Surface | Existing experience | Planned direction |
|---|---|---|
| Home and Explore | Arch panel, text-first rows and separate filters | Editorial hero with search, real destination photography, discovery chips, compact cards, featured events and heritage, accessible list and map actions. |
| Events and details | Basic list and date inputs, no search, photos mostly on details | Strongest visual match to the reference. Image-led hero, search and category/date filters, clear count and sorting, real photos, map preview, accessible event detail and directions. |
| Map and place details | Shared Leaflet, visitor previews, photo/model sections | Preserve marker, geolocation and deep-link behavior. Refine preview sheets and information hierarchy, gallery, opening hours, accessibility, verified labels and nearby cards. |
| Plan, assistant and QR | Feature-complete flows with mixed visual density | Refine preference groups, timed itinerary cards, source-backed responses, unavailable states and QR continuation. Keep the current scheduler and citation checks. |
| Owner | Shared authentication forms, listing cards and long draft form | Branded authentication surfaces, clear task-first cards and consistent form sections, photo states and review history. |
| Municipal | Permission-based sidebar, real dashboard, queue/list/form pages | Responsive rail, dense but readable queues, clear status and action groups for places, events, business reviews, QR, knowledge, staff and activity. |

Reuse the existing button, text field, status badge, notification and confirmation hosts. Introduce cards, chips, editorial headers and filter primitives only where used by actual pages. Keep responsive data lists readable at 320 pixels. Use native date and time inputs with existing validation. Avoid adding a framework or duplicating Leaflet.

## Stages and acceptance

1. Audit and establish the foundation. Apply new tokens, fluid headings, layouts, sidebar, header/footer, safe-area navigation and common interaction surfaces. Validate routes, locale changes, keyboard focus, width constraints and the production build.
2. Extend shared primitives using real screen requirements. Verify empty/loading states, focus behavior and responsive spacing.
3. Redesign visitor pages, starting with Events and the home page. Verify real records, search/filter behavior, map/details handoffs, QR, planner and assistant states.
4. Redesign owner pages and work through registration, draft, photos and submission against isolated fixtures.
5. Redesign municipal pages and work through editing and separate approval, queue filters, permissions and account/activity controls.
6. Test 320, 375, 390, 430, 768, 1024, 1280 and 1440 pixels, including English and Albanian, keyboard and reduced motion.
7. Run complete regressions, verify Docker startup without modifying persistent records and save representative 390- and 1440-pixel screenshots.

Report the outcome of each stage before opening the next. A visual check does not count as functional workflow validation.

## Stage 1 handoff

The semantic palette, fluid typography and shell geometry are in use. Public navigation has a compact mobile bar and a wider desktop switch point. The owner task bar, staff shell and authentication workspace share the new surfaces and spacing. The shared button and input treatments retain their existing props and behavior. Home and Events use a shared editorial header with responsive, locally hosted photography as the first working application of the foundation.

| Change | Files |
|---|---|
| Tokens and brand | `frontend/src/assets/main.css`, `frontend/public/favicon.svg` |
| Shared shell and feedback | `frontend/src/components/layout/BrandMark.vue`, `EditorialHeader.vue`, `SiteHeader.vue`, `SiteFooter.vue`, `BottomNav.vue`, `LanguageSwitcher.vue`; `frontend/src/components/ui/AppButton.vue`, `TextField.vue`, `NotificationHost.vue` |
| Layouts | `frontend/src/layouts/PublicLayout.vue`, `OwnerLayout.vue`, `AdminLayout.vue`, `AdminAuthLayout.vue` |
| Visitor introductions and copy | `frontend/src/views/public/HomeView.vue`, `EventsView.vue`; `frontend/src/i18n/locales/en.json`, `sq.json` |
| Editorial assets and credit | `frontend/public/editorial/gjakova-bazaar-720.webp`, `gjakova-bazaar-1280.webp`, `LICENSE.md` |
| Checks and documentation | `tests/browser/redesign-stage1.cjs`, `tests/browser/smoke.cjs`, `docs/DESIGN.md`, `docs/IMPLEMENTATION_PROGRESS.md`, and this plan |

Edge checked seven representative routes at 320, 375, 390, 430, 768, 1024, 1280 and 1440 pixels. It verified no horizontal overflow on those screens, native language metadata in Albanian, keyboard skip navigation, event view toggling, sign-in protection and selection of the appropriate photo source. There were no unhandled browser errors or server 5xx responses during those checks. The screenshots are in `tmp/stacknova-ui-stage1` and show Home, Events and staff sign-in at 390 and 1440 pixels.

All 135 Vitest and 745 PostgreSQL tests passed. ESLint, Vue type checking and the production build passed. The build retained its existing model-viewer chunk warning. The isolated Edge workflow covered visitor navigation and QR, owner registration and submission, municipal business and event approval, cancellation, public discovery, itinerary behavior and staff account creation. The staff menu moved focus into its links and restored it to the trigger on Escape. The rebuilt development stack is healthy on port 5180 at migration `7e62b8a41f0d`, with the same four accounts and five places.

The development account `dev.admin@stacknova.test` is active and has only the Administrator role. In the current policy, Editor grants `events.edit` and Approver grants `events.review`. No role or approval guard changed during the redesign foundation.

Stage 2 expands the shared component set. The full Events results redesign, page-by-page owner and staff layouts, tablet and mobile map preview refinements and final accessibility audit remain in their planned stages. The persistent development database has no event records, so Stage 1 Events screenshots show the real empty catalogue. Event creation, approval and discovery are checked using isolated fixtures.
