# MVP Validation Lab readiness

Target 3 December 2026. The checks stack uses a separate temporary PostgreSQL database on port 5182. The development inventory below was read without altering records. No schema migration was added for this pass.

| Feature | Implemented | Tested | Approved content | Ready for demo | Blocker |
|---|---|---|---|---|---|
| Four pilot places | Draft importer and staff checklist | Import and visibility tests | Development has four unpublished drafts | Disposable fixtures | Official hours and municipal review |
| Map | 2D, List, search and geographic pins | Browser checks | Published places only | Yes | Production tiles |
| 3D city | MapLibre, local footprints, approximate building heights | Edge at 390, 768 and 1280 px | Approved place markers | Yes | Physical phones and production performance |
| Museum | Seven bilingual catalogue sections with page-level citations, collections and artifact navigation | Import and content-approval tests | Publication rights pending | Disposable review workflow | Museum approval and approved photos |
| 3D landmark | Existing rights-checked GLB viewer and demo bridge | Browser selection and viewer | Bridge is a technical placeholder | Yes, as demo | Authentic museum GLB, licence and measured placement |
| Historic guided tour | Four configured stops and published-place filtering | Visitor and planner coverage | Zero eligible pilot stops in development | Disposable fixtures | Municipal publication |
| Festival | Bilingual sourced overview and dated event handling | Heritage API tests | Two official session starts sourced | Overview and synthetic date fixtures | End times, venue coordinates and poster rights |
| Itinerary | Saved stops and deterministic planning | Frontend and backend tests | Uses published places | Yes with demo data | Verified pedestrian routes |
| QR | Stable place resolution, public visibility enforced | Browser journey | Demo links only | Yes | Final HTTPS domain and sign approval |
| Municipal approval | Editor and separate reviewer workflow | Backend permissions and visibility | Municipal signoff pending | Disposable rehearsal | Approver availability |
| Mobile usability | Responsive visitor journeys | Edge emulation | Applies to public content | Yes for browser emulation | Physical Android and iOS |
| Production deployment | Docker deployment configuration | Isolated development validation | Content signoff pending | Local demo only | HTTPS hosting, licensed tiles, backup/restore rehearsal and production-size GLB performance |

## Development pilot inventory

| Albanian / English | Slug and category | Provisional OSM point | Saved copy and provenance |
|---|---|---|---|
| Xhamia e Hadumit / Hadum Mosque | xhamia-e-hadumit · religious-sites | 42.379204, 20.427291 · way 490743943 | Description and history in both languages · Wikipedia, CC BY-SA 4.0 |
| Çarshia e Madhe / Grand Bazaar (Çarshia e Madhe) | carshia-e-madhe · heritage | 42.379217, 20.427975 · node 11773457481 | Saved short labels. New bilingual review text in importer source · Kosovo Council for Cultural Heritage |
| Kulla e Sahatit / Clock Tower | kulla-e-sahatit · heritage | 42.380511, 20.428147 · way 491084607 | Saved short labels and street only. New bilingual review text in importer source · Ministry of Culture inventory entry 2708 |
| Muzeu Etnografik i Gjakovës / Ethnographic Museum of Gjakova | muzeu-etnografik-gjakove · museums | 42.379464, 20.430605 · way 275466162 | Description and history in both languages · 2024 catalogue pp. 16–17 and 22–23 |

Every development record is non-demo, draft and therefore ineligible for public discovery and the tour. Hours are unknown for all four, and the inventory returned zero media, rights-cleared media and QR associations for each. Municipal review must confirm coordinates, addresses, accessibility and practical visitor information. The importer leaves existing records intact. The municipal editor can review the newly sourced copy for the bazaar and tower and apply it through the usual workflow.

## Ditët e Nëntorit III · review drafts

The organizer's booking page confirms two starts and the venue. Local times are Gjakova time (CET, UTC+1 on these dates). Checked 24 November 2026. Both dates precede the 3 December rehearsal. [Organizer booking page](https://appfondacionipergjakoven.org/)

| Date and start | Draft title in Albanian / English | Venue | Posted admission |
|---|---|---|---|
| 27 November 2026 at 20:00 | Nata Ulqinake / Ulcinj Night | Pallati i Kulturës “Asim Vokshi”, Gjakovë | €10 |
| 28 November 2026 at 20:00 | Eli Fara dhe Ansambli Artistik “Skënderbeu” i Korçës / Eli Fara and the Skënderbeu Artistic Ensemble from Korçë | Pallati i Kulturës “Asim Vokshi”, Gjakovë | €15 |

The booking page gives no end times. Confirm durations, venue coordinates and rights before submitting sessions in the existing event editor. The planner needs an actual attendance window. The annual overview describes the inaugural November 2024 edition. The existing filter separates published past sessions from upcoming ones. [Festival overview](https://fondacionipergjakoven.org/ditet-e-nentorit/)

## After 3 December

Confirm municipal data and publication rights for the four places and their tour, then publish the verified subset through separate editor and reviewer accounts. Follow with physical-device acceptance, the authentic museum model and an HTTPS deployment rehearsal.

## Validation record

- The 146-page catalogue was checked against cited text for all seven sections, including the 1951 foundation date, the two-storey house and enclosed balconies, copper vessels, guest room and collection examples. No source corrections were needed. Development contains fourteen museum documents, all draft. In development the festival overview is approved in Albanian and draft in English. The English public API returns the explicitly labelled Albanian fallback and zero sessions.
- Heritage browser rehearsal passed after the checks database was reset. It exercised staff import and approval, museum collections, the tour and festival timing. The full MVP browser journey passed at 1280 and 768 px in English and 390 px in Albanian with external requests blocked. The demo seed reuses the separately labelled bridge GLB. Browser tests exercised return from the digital museum to its selected map context. The 3D renderer restores the most recent city camera for the same map URL.
- Edge also passed the dedicated immersive checks and the WebGL-disabled fallback. The redesign rehearsal passed 56 route and viewport checks. Earlier fixture runs failed because the disposable database already contained pilot places. Demo setup now reports that condition before creating new accounts.
- Alembic reports head a4c19e7d2b30 with no schema drift. Ruff and Mypy passed. The production frontend build previously flagged large lazy-loaded chunks. Physical devices and production-size GPU performance remain untested.
- Final backend suite passed 755 checks, including the new rollback regression for a failed museum link after pilot place writes had begun. The checks stack serves the local extract in Leaflet. Returning from a failed WebGL setup invalidates the Leaflet viewport once it is visible.

## Source links for the inventory

- [Hadum Mosque](https://en.wikipedia.org/wiki/Hadum_Mosque) and [mapped footprint](https://www.openstreetmap.org/way/490743943).
- [Grand Bazaar heritage context](https://kktk.rks-gov.net/en/location/hadum-aga-mosque/) and [mapped point](https://www.openstreetmap.org/node/11773457481).
- [Clock Tower inventory entry 2708](https://www.mkrs-ks.org/repository/docs/CULTURAL_HERITAGE_LIST_UNDER_TEMPORARY_PROTECTION__2022-2023.pdf) and [mapped footprint](https://www.openstreetmap.org/way/491084607).
- [Ethnographic Museum catalogue review draft](ETHNOGRAPHIC_MUSEUM_REVIEW_DRAFT.md) and [mapped footprint](https://www.openstreetmap.org/way/275466162).

OSM geometry is attributed under ODbL. The review drafts use original summaries of the cited institutional sources. The institutional links are sources for facts and confer no media reuse permission.

The final frontend run passed TypeScript, ESLint, Prettier, the production build and all 146 Vitest tests. The final MVP rehearsal passed all three viewport journeys, including the museum return button and QR resolution after approval. Its separate test disabled WebGL and confirmed the Leaflet canvas displayed the local basemap with zero external requests. The map screenshot pass showed one contextual panel and zero horizontal overflow at 390, 768 and 1280 px.
