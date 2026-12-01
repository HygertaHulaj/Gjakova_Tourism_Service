# Release readiness · 24 November 2026

The live-approval rehearsal uses 5182. A separate rehearsal on 5183 runs approval and other write-based checks. The release rehearsal uses another PostgreSQL database, separate media volumes, generated credentials, and loopback-only HTTPS. Existing development and demo records are reviewed read-only.

| Component | Implemented | Tested | Content approved | Demo-ready | Production-ready | Blocker |
|---|---|---|---|---|---|---|
| 2D and 3D city maps | Leaflet and MapLibre, selected landmarks, events, retained city camera, local fallback | Edge camera, markers and fallback | Only the approved feed is shown | Yes | 2D conditional, 3D gated | Wider-area tile licensing, phone and asset budgets |
| Mobile | Accessible sheet, drag and keyboard controls, reduced motion | Edge emulation | Applies to approved places | Yes | Pending field acceptance | Physical iOS and Android |
| Four pilot attractions | Existing unique draft records and cited importer | Read-only database audit and isolated approval journey | Three fixture publications on 5182 | Yes | Pending content | Official opening hours, coordinates, accessibility, approved photos and editor review |
| Ethnographic Museum | Existing digital heritage page and back-to-map action | Isolated rehearsal | Awaiting live place approval on 5182 | Yes | Pending content | Catalogue and publication permission, official practical data |
| Museum catalogue | Seven sections, fourteen Albanian and English drafts | Approval, visibility and idempotency tests | Draft in development | Yes in isolated demo | Pending rights | Museum and author confirmation |
| Historic Gjakova tour | Published-stop filtering, ordered navigation, itinerary | Isolated three-to-four-stop transition | Three current demo stops | Yes | Pending real publication | Published places and pedestrian route geometry |
| Itinerary and QR | Saved stops, deterministic schedule, QR resolution | Existing tests and isolated journeys | Demo links | Yes | Conditional | Verified walking legs and approved HTTPS domain before physical signs |
| Festival | Approved Albanian overview, English draft and sourced incomplete sessions | Existing festival fixtures and source review | No 2026 sessions published from this work | Overview | Pending schedule | Confirm end times, venue coordinates, poster rights |
| Authentic 3D landmarks | Existing rights workflow, staff preview, placement registry | Placeholder and validation tests | No authentic model located | Labeled bridge | Pending asset | Museum, mosque, tower and bazaar GLBs with measured anchors and approved distribution |
| Deployment | Images, Compose, HTTPS and database configuration, private media backup support | Local release rehearsal | Actual production content review pending | Local only | Pending external deployment acceptance | Domain and tiles, off-site retention, monitoring and approval |

## Content handoff

All four development places remain non-demo and unpublished with unknown hours. The mosque and museum each have two saved descriptions. The bazaar and tower have review copy in the importer source, while the existing records still have their original short labels. No place in this set has media or a QR association in development. The map points remain provisional OSM references. The [pilot inventory and catalogue review](MVP_FINAL_READINESS.md) lists coordinates, source URLs and page references.

The organizer confirms 27 and 28 November 2026 at 20:00 at Asim Vokshi Palace of Culture. Booking prices are €10 and €15 respectively. The booking page gives no end times. OpenStreetMap identifies the theatre at 42.3846193, 20.4304152 as a candidate venue point, checked on 24 November 2026. The organizer should confirm the visitor entrance. [OSM theatre node](https://www.openstreetmap.org/node/3751747431) The English overview remains a draft. The schedule remains a review handoff, since the event editor requires a real end time for scheduling and public classification. [Organizer overview](https://fondacionipergjakoven.org/ditet-e-nentorit/) · [Booking source](https://appfondacionipergjakoven.org/) · [28 November schedule cross-check](https://kapodalim.com/en/event/eli-fara-skenderbeu-ditet-e-nentorit-gjakove-2026-11-28)

## Physical device acceptance

- Android Chrome. Use a mid-range phone and a second lower-memory device. Open 3D from a cold load over a throttled mobile connection. Rotate, tilt, select and open the bridge viewer. Use Android Back and check camera restoration. Background and resume the browser and verify resource recovery. Repeat with 2D and airplane mode on the isolated LAN demo with the server still reachable.
- iPhone Safari. Use both portrait and landscape. Check safe-area spacing around the navigation and bottom-sheet controls. Drag the sheet, scroll its content without accidentally dismissing it, and check that VoiceOver can expand, collapse and close it. Repeat with Reduce Motion enabled.
- Both. Switch English and Albanian mid-journey. Add the tour to the itinerary twice, generate a plan and scan a test QR to an HTTPS place. Record OS, browser, device, model bytes, time to map and model interaction, and any rendering errors. Use a licensed production-size model before public 3D rollout.

## Safe Validation Lab recovery

The rehearsal override keeps 5183 in its own Compose project and media paths. Run the write-based journeys there with STACKNOVA_REHEARSAL=1. The live 5182 run retains its existing reviewer and QR link. If the live disposable database is lost or an explicit reset is approved, use the preparation steps in [MVP Validation Lab](MVP_VALIDATION_LAB_DEMO.md) to create a new reviewer and QR. Verify three public stops and the museum returning HTTP 404 before the live approval.


## Operations findings

The isolated production-shaped stack built, migrated and served HTTPS. Its full restore reapplied the database grants, restored the database, then returned both synthetic public and private media files byte-for-byte. A direct public request for the private probe returned 404. Staff GLB preview uses the existing tourism media URL, which is unlisted and statically served. Use rights-cleared assets for that storage. Authenticated storage and delivery for embargoed landmark files remain a separate requirement.

External monitoring, municipal DNS and certificate provisioning, off-site retention and representative production-load testing still need acceptance. The production build warns about large lazy-loaded chunks. No new migration was required.

## Files changed in this pass

- Maps and model workflow: frontend/src/components/map/MapSheet.vue, frontend/src/components/map/CityMap.vue, frontend/src/components/map/LeafletMap.vue, frontend/src/map/landmarkPlacements.ts, frontend/src/components/admin/ModelManager.vue, frontend/src/views/admin/PlaceEditView.vue, frontend/src/i18n/locales/en.json and frontend/src/i18n/locales/sq.json.
- Validation and isolation: backend/app/services/glb.py, backend/tests/test_model3d.py, docker-compose.rehearsal.yml, scripts/dev.ps1, infrastructure/development/demo_lab.py, infrastructure/development/browser_fixture.py, infrastructure/development/heritage_fixture.py, tests/browser/mvp-journey.cjs, tests/browser/immersive-city.cjs, tests/browser/heritage.cjs and tests/browser/smoke.cjs.
- Operations: .env.production.example, infrastructure/nginx/Dockerfile, infrastructure/backup/backup.sh, infrastructure/backup/restore.sh and infrastructure/backup/restore-test.sh.
- Documentation: docs/RELEASE_READINESS.md, docs/IMPLEMENTATION_PROGRESS.md, docs/3D_MAP_ARCHITECTURE.md, docs/DEPLOYMENT.md, docs/MAPS.md, docs/MVP_VALIDATION_LAB_DEMO.md and docs/DOCKER_DEVELOPMENT.md.

No database migrations were added.

## Verified checks

- Edge on the isolated rehearsal passed museum and festival coverage, staff GLB preview, three-to-four pilot eligibility, end-to-end itinerary and QR resolution, and 390, 768 and 1280 px journeys. The immersive check also verified keyboard rotation and tilt, selection, GLB viewing and WebGL fallback.
- Production image build passed. The rebuilt release served the bundled 2D map with zero external browser requests when no provider was configured. Public 3D mode stayed gated. npm reported zero production dependency advisories. PyPI metadata returned no advisories for the 35 pinned backend runtime versions checked.
- The 5182 recovery snapshot checksums match all three downloaded files. A full production-shaped restore used synthetic probes in independent volumes. The live 5182 database itself was never restored or reset.

The final regression totals were 762 backend tests and 146 frontend tests. Ruff, Mypy, TypeScript, ESLint and frontend Prettier checks passed. Alembic current and check passed at a4c19e7d2b30. Edge passed heritage, MVP, immersive city, 56 responsive route checks and the re-run owner, municipal and event smoke workflow. The smoke test now waits for the event detail route before comparing itinerary links.
