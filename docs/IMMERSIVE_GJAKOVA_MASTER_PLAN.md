# Immersive Gjakova implementation plan

## Repository audit

The Vue public Map page owns locale, category, place and list selection. Leaflet is also used by event discovery and editors. The place detail API supplies approved media, bilingual descriptions and nearby places. ModelManager handles existing GLB uploads and Model3DViewer provides the detailed viewer. Keep one place record and one media URL for each landmark.

FastAPI, PostgreSQL, Alembic and Docker already support owner sessions, municipal review, event scheduling, published places, stable QR resolution and deterministic visit planning. The new visitor renderer reads the public API. Staff sessions and private media have no role in this request path.

## Delivery order

1. Test map rendering and selection using the existing demo bridge on port 5180.
2. Obtain museum rights, model and surveyed placement. Add versioned placement and municipal preview to the existing media editor.
3. Import reviewed museum objects and verified festival sessions. Reuse event translations, parent events and publication decisions.
4. Connect walking-route geometry to itinerary stops. The current planner uses verified walking minutes or distance estimates, which cannot determine street geometry.
5. Run physical-device, accessibility, migration and publication checks before enabling the immersive mode for visitors in production.
