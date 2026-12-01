# Immersive Gjakova V2: plan, audit and phase status

Scope: extend the existing platform (Vue 3, TypeScript, FastAPI, PostgreSQL and Alembic; MapLibre 6.19.0, Leaflet 1.9 and Three.js 0.183; Docker). This is not a rebuild. Phases run in the order A to H. Each phase ends with tests, browser evidence and a written report.

## A. Repository audit (29 November 2026)

**Reusable:**

| Area | What already exists |
|---|---|
| Rendering and map state | `CityMap.vue`: MapLibre over the local OSM extract, with a Three.js custom layer, landmark picking and resource cleanup. `LeafletMap.vue` is the 2D view and the fallback. `MapView.vue` keeps the URL state: `place`, `event`, `tour`, `view`, `category`, `kind`. `MapSheet.vue` is the single panel: a side panel on desktop and a draggable sheet on phones. |
| Models and placement | `Model3DViewer.vue` (model-viewer) is the GLB viewer. `ModelManager.vue` and `services/glb.py` handle staff GLB upload and validation. `landmarkPlacements.ts` holds the geographic anchors. |
| Content and planning | Places have a four-eyes workflow and a publish checklist. Photos go through the WebP pipeline (480/960/1600 px) with rights-gated visibility. The knowledge, heritage-section and festival-series documents, events, the planner and its saved stops, and QR codes are all in place. |

**Limitations found:**

| Area | Limitation |
|---|---|
| Tours | Guided tours are hard-coded (`heritageTours.ts`). They have no timing, no administration and no versioning. |
| Hours and sources | There was no honest way to store "open, no set hours" (fixed in B). There was no register of received sources (fixed in B). |
| Routing | There is no pedestrian routing. The planner uses a verified travel-time matrix or straight-line estimates. |
| Geometry | The OSM extract covers about 1.1 × 1 km of the centre only. Kusar, Shkugza and the Fshajtë canyon are outside it. There is no terrain (DEM) data. |
| Imagery | There is no imagery provider and no panorama viewer. The only 3D model is the demo bridge. The four concept GLBs (on the stopped 5184 copy) are unmeasured and rights-unchecked. |
| Production gating | The 3D city view is gated to development builds. |

**Regression risks to guard:**
- the URL contract of the map page,
- the rule that unpublished content and unconfirmed media never reach public endpoints,
- the single-address development site (5180),
- the Validation Lab and rehearsal stacks (5182 and 5183),
- the existing 765 backend and 147 frontend tests, and the browser journeys.

## B. Municipal content and photographs: done

The municipal material (three documents and thirteen photographs, received on 25 November 2026) is imported by an idempotent importer:

```powershell
docker compose -p stacknova -f docker-compose.yml -f docker-compose.dev.yml exec -T backend python /dev-tools/with_database.py python -m app.scripts.import_municipal --as editor.dev@stacknova.test --approver approver.dev@stacknova.test --source-dir /municipal-sources/2026-11-25
```

For how it works, see [HERITAGE_CONTENT_IMPORT_PLAN.md](HERITAGE_CONTENT_IMPORT_PLAN.md#municipal-material-of-25-november-2026). The originals are kept unchanged and out of git in `municipal_sources/2026-11-25/`, with a `SHA256SUMS` file.

## C. Official guided tours: done (see below)

- **Data model.** Versioned `tours` and `tour_revisions`, with bilingual translations and `tour_stops` (a place reference or a draft stop, planned minutes, a transition gap and order). They use the existing four-eyes workflow and audit. `heritageTours.ts` stays only as a fallback until a published tour exists.
- **City Tour import.** The seven stops keep their schedule (15, 10, 15, 10, then a five-minute gap, then 15, 10, then the final visit). Stops not yet in the database become draft stops flagged "missing verified information": Loma e Drithit, the Tourism Office and artisan shops, Oda e Zejtarëve and Hani i Haraçisë.
- **Cultural Tour import.** Ten city stops and four outside the city. Existing places are reused: the museum, the Hadum complex, the Bazaar shops and the Kusar caves. The others become drafts, none silently dropped: Kulla e Avdullah Pashë Drenit, the Krena promenade, the tekkes, the churches, Ura e Terezive and Liqeni i Radoniqit.
- **Visitor actions.** View itinerary, start virtual tour, start physical navigation (once phase D exists), add the tour to my itinerary, next and previous, pause and resume, history, and complete. No account is needed; progress stays in the browser.

## D. Pedestrian routing: done for central Gjakova (see "Phase D result")

**Built:** a self-contained pedestrian router over the project's own OpenStreetMap extract (ODbL, attributed), exposed through FastAPI (`/public/routes`). It needs no new service or download. A Valhalla adapter is ready behind `VALHALLA_URL` and is off by default.

**Still a decision for you:** whether to run Valhalla with a Kosovo extract (Geofabrik). That means a new container of roughly 1 GB RAM, extract build time, and hosting cost. It is the only way to route to the destinations outside the centre. Nothing was downloaded.

Straight lines are never shown as walking routes. Outside the mapped area the API says so (`outside_coverage`).

## E. First-person virtual walking: done (see "Phase E result")

This extends `CityMap.vue`: a street-level walk with the camera at 1.7 m eye height, positioned with MapLibre's `calculateCameraOptionsFromCameraLngLatAltRotation`. Movement is limited to mapped geometry: free walking follows the mapped pedestrian network, and guided walking follows the tour's routed legs. The extract has building footprints but no verified walkable surfaces, so walking off the network is not offered. There is no terrain: no elevation model is available locally, and the UI says so.

## F. Mobile visual system

**Tokens to add:**
- forest green `#2f5a3f`,
- terracotta `#b5532f`,
- warm ivory `#faf5ec`,
- antique gold `#a8873f`,
- charcoal `#2b2724`.

These go alongside the existing Erenik and Ochre palette, which is not replaced. Checks run at 360, 390, 768 and 1280 px.

**Performance budgets** (measured on real devices):

| Measure | Budget |
|---|---|
| First 2D map | ≤ 2.5 s on Fast 3G (mid-range Android) |
| JS before 3D | ≤ 350 kB gzip |
| City and landmark GPU memory | ≤ 150 MB |
| Landmark GLB | ≤ 8 MB |
| Interaction frame rate | 50 fps or more |

## G. Authentic imagery and the Hadum flagship

**Imagery adapter interface:**
- `ImageryProvider.coverage(bbox)`,
- `ImageryProvider.scene(id)`,
- `ImageryProvider.attribution()`.

**Providers:**
- **Mapillary** (CC BY-SA). Only after coverage and quality are checked for the Bazaar. Its client token stays on the server.
- **Self-hosted municipal 360° panoramas.** Pannellum (MIT, about 20 kB, lazy-loaded) shows equirectangular images, with hotspots, scene links and bilingual information.

Gaps are shown as "no street imagery here". Conventional photographs are never presented as 360°.

**Hadum Mosque interior, required assets:**
- authorised interior photographs (overlapping, for photogrammetry, 70–80% overlap), and exterior rings at two heights,
- equirectangular 360° panoramas at four or more interior positions,
- measured plan and dome geometry (diameter about 13.5 m according to secondary sources; to be measured),
- the mihrab and minbar, the wall decorations, and the entrance and courtyard,
- written use and publication rights from the Islamic Community (BIK) and the Municipality.

Any interim model is labelled "conceptual reconstruction".

## H. Regression and release readiness

This phase repeats the full suites and the browser journeys (immersive-city, heritage, MVP, smoke, municipal-import and single-address).

**Not done yet: testing on real phones** (Android Chrome and iPhone Safari), including reduced motion. Those results will be reported only once they are actually performed.

## Phase C result (29 November 2026)

**Tours are now database records.** Tours, their translations and their ordered stops are stored in the database (revision `c41f8a9d6e15`). Staff manage them in Admin → Guided tours.
- Editors save and submit their changes.
- A different approver publishes them.
- Approval freezes a public snapshot, so later edits never reach visitors until they are approved again.
- Every action is recorded in the audit log.

**Imported as drafts, from the material received on 25 November 2026.**
- **City Tour.** All seven stops keep the official schedule, including the five-minute gap before Oda e Zejtarëve. Three stops link to existing places. Four (Loma e Drithit, the Tourism Office and artisan shops, Oda e Zejtarëve and Hani i Haraçisë) are kept and flagged "missing verified information".
- **Cultural Tour.** All 14 destinations are kept: 10 in the city and 4 outside it. Six link to existing places, and the other eight are flagged.

**What visitors get.**
- A tours list at `/{lang}/tours`, and a tour page at `/{lang}/tours/{slug}`.
- Each tour page has: the itinerary with official times, start or continue the virtual tour, add the tour to my itinerary, previous and next, pause and resume, complete and start again, and links to historical information.
- Progress is kept in the browser and needs no account.
- On the map, the tour panel uses the published tour, with the official stop numbers and a link to the full itinerary. It falls back to the built-in pilot list only while no tour is published.
- At the time of Phase C there was no physical navigation button. It was added in Phase D (see below).

## Phase D result (30 November 2026)

**Router.** `app/routing/build_graph.py` turns the OSM extract already in the repository into a pedestrian graph: 1,350 vertices, 1,437 edges and 243 ways, one connected network. Only ways a pedestrian may use are kept; `foot=no` and private ways are dropped. `app/routing/router.py` runs A* over it.
- **Geometry.** Every inner point of a route is a mapped OSM node. The short connectors from the requested points to the network are marked as such.
- **Each route has:** distance, time (75 m/min, the planner's pace; steps count double), segments by street, and turn-by-turn instructions (depart, turn, continue, arrive). Instruction text is localised in the browser.
- **Accessible option.** It avoids mapped steps and says only that. Kerbs, slopes and surfaces are not mapped reliably, so the app does not claim them.
- **Coverage.** The central extract (about 1 km x 1 km). Shpellat e Kusarit, Parku i mbrojtur Shkugëza and Ura e Fshajtë are outside it and get `outside_coverage`, never a line.
- **Valhalla.** An optional adapter (pedestrian costing, wheelchair type for the accessible option). If it is not configured or does not answer, the local graph answers.
- **Caching and limits.** Results are cached in memory (512 routes). The walking endpoint is rate-limited to 120 requests per minute per IP. A route takes about 0.5 ms.

**API.**
- `GET /public/routes/walking?from=lat,lng&to=lat,lng&accessible=`
- `GET /public/routes/tours/{slug}?accessible=` returns the legs between consecutive stops that have a published place. `complete` is false while a stop has no place or a leg has no route.

**Itinerary planner.** When both ends are inside the mapped area, legs use routed walking times (`travel.routed = true`, shown as "along mapped streets"). Outside it, the existing straight-line estimate stays and is still labelled "estimated". Verified matrix times still take precedence.

**Maps.** Both the 2D (Leaflet) and the 3D (MapLibre) maps draw the open tour's routed legs. Legs without a route are not drawn.

**Tour page.** Each stop shows the walk before it ("Walk 410 m · about 6 min along mapped streets"), or an honest note when there is no mapped route. The page also gives the walking total and the OSM attribution. A **Start walking navigation** button replaces the earlier "coming later" note.

**Physical navigation** (`/{lang}/tours/{slug}/navigate`). This is a separate mode from the virtual tour, which needs no location.
- Location is requested only when the visitor presses start. It is kept in memory and never stored.
- The page routes from the visitor's position to the current stop, or the next stop that has a place.
- It shows the next manoeuvre, the distance to it, and the distance and time left. It warns when the route includes steps and has an "Avoid steps" option.
- Leaving the route by more than 35 m on two precise fixes (accuracy 50 m or better) triggers a new route, at most once every 10 s.
- Arrival is detected within 25 m. The visitor can then continue to the next stop, and tour progress moves with them.
- Refused location, unsupported browsers and positions outside the mapped area each get a plain message.

**Not done in this phase:**
- Testing on physical phones outdoors. GPS was emulated in the browser.
- Voice guidance.
- Routing to the stops outside the centre, which needs the Valhalla decision above.
- Entrance coordinates. Routes end at the place's published point, because no verified entrance points exist yet.

## Phase E result (30 November 2026)

**What the visitor does.** On the 3D city map, a new **Street walk** button (footprints icon) puts the camera at eye height (1.7 m) on the nearest mapped street. "Back to map" restores exactly the view they left.

**Two modes.**
- **Free walk.** Movement follows the mapped pedestrian network from Phase D (OpenStreetMap walkable ways). At a junction the visitor turns towards the street they want. A street is taken if it lies within 70 degrees of their direction; otherwise they stop, and the panel says "No mapped street in this direction". Nothing off the network can be entered, so it is impossible to walk through buildings, the river or private ground.
  - This is the honest version of "free walking within verified walkable areas". The extract has no verified walkable surfaces (squares, courtyards or pavements as areas), so open-area walking is not claimed.
- **Tour route.** Offered when a guided tour is open on the map. The visitor follows the tour's routed walking legs with play and pause, forward and back, and a look-around that eases back to the direction of travel.

**Controls.**
- Forward, back, turn left and turn right, by holding the on-screen buttons (touch or mouse) or with the keyboard (arrows or W/A/S/D).
- Space pauses the route walk. Escape returns to the map.
- Speed: slow 0.8 m/s, walking 1.4 m/s, fast 3 m/s.
- Fullscreen. Turns are smoothed, and the camera follows the street's bends unless the visitor is turning on purpose.

**Around the visitor.**
- The current street name, with steps flagged.
- A nearby landmark card (within 35 m) linking to the place or its heritage story.
- A north-up mini-map showing 150 m of the network, the tour route and a direction arrow.
- OpenStreetMap attribution.
- The statement that the ground is shown flat because there is no elevation data.

**Reduced motion.** There is no automatic route walking, and turns are not smoothed. The visitor moves only while holding a control.

**Data.** `GET /public/routes/network` serves the mapped pedestrian network: 1,350 nodes, 1,437 edges and 243 ways, about 66 KB, cached for a day. The browser loads it the first time Street walk is opened.

**Not done in this phase:**
- Terrain and elevation (no DEM is available).
- Detailed Three.js interiors (the existing landmark model still loads on the map).
- Tests on physical phones.
- Walking in the 2D view (Street walk is part of the 3D view, which is enabled in development builds).

## Demo readiness pass: phases F, G and H, partial (30 November 2026)

This pass prepares the seven-minute demonstration ([DEMO_7_MINUTES.md](DEMO_7_MINUTES.md)) without adding new product areas.

**F. Mobile visual system: done for the demo; device budgets not yet measured.**
- The five tourism tokens (forest, terracotta, ivory, gold, charcoal) are added alongside the existing palette. The home "Experience Gjakova" cards use them.
- A visual sweep at 360, 390, 768 and 1280 px (`tests/browser/visual-sweep.cjs`) finds no sideways scrolling and no page errors.
- Street walk on phones:
  - the title row holds exit and fullscreen;
  - speed sits in the top panel;
  - the nearby card is compact;
  - the first-use hint overlays the view instead of pushing the controls off screen;
  - the map's zoom buttons are hidden while walking.
- The 3D code stays lazy: MapLibre loads only with the 3D view, and Three.js only with 3D or a panorama. The performance budgets on real devices are **not measured yet**.

**Connected visitor journey.**
- **Home page.** "Experience Gjakova" links the official tour, a direct street walk of its route (`/map?view=city&tour=…&walk=1`) and the museum story. Each card appears only if its content is published.
- **Tour page.** A "Walk this route at street level" button.
- **3D tour panel.**
  - An honest count ("7 stops · 3 on the map so far").
  - Routed distances between stops ("… along mapped streets"); the straight-line label remains only where there is no route.
  - A street-walk button and a corrected footnote.
  - The camera now frames the route beside the panel.
- **Street walk.**
  - A first-use "How to walk" card.
  - A labelled Walk the route / Pause / Resume / Walk again button.
  - The nearby card shows the category and a short description.

**G. Authentic imagery: interfaces ready, no authentic assets yet.**
- **Imagery providers.** `StreetImageryProvider` (`coverage`, `scene`, `attribution`) lives in `frontend/src/map/streetImagery.ts`, with a municipal 360° provider.
  - The provider reads `public/panoramas/manifest.json`. It shows only approved, attributed, licensed 2:1 images; nothing appears where there is no imagery.
  - A lazy Three.js `PanoramaViewer` is included.
  - The manifest is empty.
- **Hadum flagship slot.** `HADUM_FLAGSHIP` is defined, and placements now carry `provenance` (`measured-scan` or `conceptual-reconstruction`), shown on the map card.
  - `frontend/tools/check-landmark-glb.mjs` checks a delivered GLB: size, units and axis plausibility, embedded textures, and a provenance and rights sidecar.
  - The requirements are in [HADUM_FLAGSHIP_ASSET.md](HADUM_FLAGSHIP_ASSET.md).
- **Photos.** The 13 municipal photographs remain hidden until their rights are confirmed.

**H. Regression: run again; physical devices still outstanding** (see IMPLEMENTATION_PROGRESS.md).

**Offline demonstration.** `.\scripts\showcase.ps1 -OfflineMap` serves the 2D map from the local extract. `tests/browser/offline-map.cjs` confirms that no online tiles are loaded and no external host is contacted.

**2D basemap, online-first with automatic fallback (30 November 2026).**
- **Online-first.** The 2D map uses online tiles. It switches to the local OpenStreetMap extracts when the browser is offline, when tiles fail before any has loaded, or when the connection drops. The local data is fetched only when needed. `-OfflineMap` (`VITE_MAP_LOCAL_EXTRACT=true`) still forces the local map.
- **New regional extract.** `frontend/public/maps/gjakova-region.geojson` (632 kB, 108 kB gzip) was downloaded from the Overpass API with permission on 30 November 2026. It covers bbox 42.30–42.41, 20.38–20.58: classified roads, tracks, rivers, streams, lakes and 39 town and village names. It is built reproducibly by `infrastructure/maps/build_region_basemap.py`, with ODbL attribution in `SOURCE.txt`.
- **3D.** The 3D view still covers only the central extract, because there are no buildings for the outlying areas.

**3D for the whole region, with terrain (30 November 2026).**
- **Coverage.** The 3D view covers the whole city and the areas of Shkugza, Kusar and Fshaj (bounds 20.36–20.60, 42.29–42.42). The data is `frontend/public/maps/gjakova-3d.geojson`: 6.0 MB, about 1 MB gzip. It is the unchanged old-town extract plus 20,533 OSM buildings, 2,440 roads and tracks, rivers, streams, 9 lakes, 72 forests and 55 parks.
- **Terrain.** Copernicus DEM GLO-30 (about 30 m, surface model) is served as 68 local Terrarium tiles (`frontend/public/maps/terrain`, 7.7 MB). It is used for MapLibre terrain with a soft hillshade, and tiles are requested only inside their bounds.
  - Buildings, roads, routes and markers sit on the terrain.
  - The landmark model and the street-walk camera are placed relative to the ground (`queryTerrainElevation`).
- **Camera.** Places outside the town open in a wider, steeper landscape view.
- **Credits.** The OpenStreetMap and Copernicus credits are behind the ⓘ button.
- **Builders.** `infrastructure/maps/build_3d_basemap.py` and `build_terrain_tiles.py`. The DEM tool needs numpy, tifffile, imagecodecs and Pillow in a separate environment.
- **Limits.**
  - Heights of unmapped buildings are illustrative.
  - The 30 m surface model smooths the canyon and small slopes.
  - Street walk's free walking still covers only the central pedestrian network.
  - There are no authentic landmark models outside the old town.
- **Next for more realism.** The AKK terrain model (5–10 m), the AKK orthophoto, and drone scans of the Fshajtë Bridge and the Kusar Caves.
