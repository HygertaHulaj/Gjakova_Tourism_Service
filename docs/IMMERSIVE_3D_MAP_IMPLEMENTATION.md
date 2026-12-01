# Development prototype

Open /en/map?view=city or /sq/map?view=city on the development frontend at localhost:5180. The 3D control loads CityMap asynchronously. The style reads a local geographic extract, so a live external tile account is unnecessary. Seeded development data must include the published demo heritage site and its placeholder media for the bridge interaction.

Select the bridge mesh or its keyboard-accessible button to highlight the model and open the existing place panel. Explore in 3D opens the detailed viewer in the same map instance. Returning preserves the camera. The map and list controls provide the existing discovery views.

Validate on desktop and phone with rotation, zoom, model selection, language switching, missing media, filters and WebGL loss. The first release still needs a surveyed landmark, real building heights and physical-device acceptance.

## Dependency assessment

The original npm audit identified GHSA-jrc7-96c5-q579 in maplibre-gl 5.24.1, a direct browser runtime dependency. The vulnerable sanitizer is used for map attribution. The application provided constant attribution in source code, loaded a local geographic extract and exposed city mode only in development. Inspection found no untrusted attribution input reaching this renderer. A future configurable source could change exposure.

The vendor identifies 6.4.1 as the first fixed release. There is no patched 5.x release in the advisory. A targeted upgrade to 6.19.0 required bundling the module worker explicitly with Vite. No forced dependency upgrade was used. The post-upgrade audit found zero runtime advisories and eleven moderate findings in the full dependency tree. Keep the full-tree findings in tooling maintenance. Regression checks cover source loading, projection, direct mesh picking, GLB rendering, camera controls, search, detail return and software WebGL fallback. [Vendor advisory](https://github.com/maplibre/maplibre-gl-js/security/advisories/GHSA-jrc7-96c5-q579)

## Local data and pilot review

OSM attribution remains visible on the map and the downloadable extract includes a source and licence notice alongside it. The immersive renderer makes its own vector tiles from the local extract. OSMF's public raster tile service is separate from this mode. [Attribution guidance](https://osmfoundation.org/wiki/Licence/Attribution_Guidelines) · [Tile service policy](https://operations.osmfoundation.org/policies/tiles/)

The bilingual [museum draft](ETHNOGRAPHIC_MUSEUM_REVIEW_DRAFT.md) cites the 146-page 2024 catalogue. A read-only query of development place_media found one rights-confirmed model, the seeded bridge. The museum asset, measured anchor and rights documentation are outstanding.
