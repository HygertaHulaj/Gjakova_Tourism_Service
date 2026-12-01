# Maps: basemap tiles, markers and routing

## What is built (Phase 7)

- **Leaflet 1.9.4** (BSD-2) with a configurable raster basemap. Leaflet and its CSS load only on the map page.
- **Markers** come from `GET /api/v1/public/map`: published places only, coordinates from PostgreSQL entered and checked by staff, cover thumbnail only if photo rights are confirmed.
- Preview card, category filter, "Show my location" (computed in the browser, never sent to the server), nearby places (straight line, within 3 km), and a **list view** with the same places for people who can't use a map. Markers are keyboard-focusable buttons with the place name.
- Deep links: `/en/map?place=<slug>&category=<slug>&view=list` (used by "Show on the map" on place pages).

## Tile source: the decision the Municipality needs to make

The map image (the "basemap") is separate from our data. Each map view downloads 10–30 tile images from a tile provider.

| Option | Cost | Limits / conditions | Third-party requests from visitors | Effort |
|---|---|---|---|---|
| **A. OpenStreetMap Foundation tiles** (`tile.openstreetmap.org`) | free | No numeric limit, but **heavy use is forbidden**, access can be blocked without notice, no SLA. A production website is generally considered heavy use. **Development only.** | yes (OSMF) | none (current default) |
| **B. Self-hosted vector tiles (Protomaps PMTiles)** | server disk only | Data is OpenStreetMap (ODbL, attribution required). One file for a Kosovo/Gjakova extract (cut with the `pmtiles` CLI from the daily planet build), served by **our own nginx** with HTTP range requests. | **none** | moderate: add `protomaps-leaflet` (or move to MapLibre GL), schedule periodic refreshes |
| **C. Commercial raster/vector provider** (e.g. MapTiler, Stadia Maps, Thunderforest) | free tiers exist but conditions vary (some non-commercial only); paid plans from roughly $20–30/month | API key restricted to our domain; quotas | yes (provider) | small: set three environment variables |
| D. Own raster tile server (renderd/mod_tile, or pre-rendered tiles) | server + maintenance | full control | none | high (database import, rendering, updates) |

Pricing and free-tier terms for option C come from third-party summaries and **must be checked on the vendors' official pricing pages** before choosing.

**Recommendation: option B (self-hosted PMTiles)** for the municipal deployment. It needs no keys, has no quotas or ongoing fees, makes no third-party requests from visitors (privacy, and the CSP stays `'self'`), and fits the "municipal infrastructure, Docker" requirement. For the five-site pilot, if time is short, option C with a domain-restricted key is a valid interim choice. Option A must not be used in production.

Open points for B: the size of the extract (to be measured; a city-region extract at street zoom is typically small) and a refresh schedule (e.g. quarterly). Downloading the planet build needs a one-off approval (a large download).

## How to switch the basemap (raster providers, today)

Build-time variables (`frontend/.env`, or Docker build args in Phase 14):

```bash
VITE_MAP_TILE_URL=https://tiles.example.org/{z}/{x}/{y}.png
VITE_MAP_TILE_ATTRIBUTION=&copy; OpenStreetMap contributors &copy; Example
VITE_MAP_MAX_ZOOM=19
```

The attribution is always shown (the providers require it). If the provider is on another domain, set `MAP_TILE_ORIGIN` in `.env.production` so nginx's Content-Security-Policy allows it in `img-src` ([DEPLOYMENT.md](DEPLOYMENT.md)). Option B needs no CSP change.

## Routing is separate from tiles

Tiles only draw the map. Walking times between places (Phase 10, ADR-11) come from a **precomputed travel-time matrix** stored in PostgreSQL. That matrix is computed offline, once (e.g. with OSRM or OpenRouteService on OpenStreetMap data), then reviewed. No routing service is called while visitors use the site, and the "nearby" distances shown today are clearly labelled straight-line distances.

## Bundled production basemap

With an empty VITE_MAP_TILE_URL, the production Leaflet map renders the attributed central Gjakova extract bundled with the application. Beyond the extract, the background has no street geometry and the place markers remain available. Normal development may use the public development raster tiles. For wider production coverage configure an approved source and its attribution.
