# Geographic rendering

CityMap uses MapLibre GL JS 6, the project's Three.js renderer and GLTFLoader. MapLibre owns the canvas and camera. The custom layer applies the projection matrix to a Mercator anchor from the published place coordinates. Convert metres with meterInMercatorCoordinateUnits, reverse the geographic Y axis and rotate the glTF Y-up model onto the map. The demo assumes ground altitude zero and identity heading. Actual placement requires surveying height, heading, origin and scale against the building footprint.

The configured fixture is the seeded public demo place with a placeholder asset. Authentic entries require a geographic anchor and an exact match to the approved model URL. Filters remove it when the place leaves the result set. A ray transformed through the inverse projection handles model selection. Release map and scene resources on unmount. A published implementation will need versioned anchor validation and differentiated source, GPU and asset errors.

The central extract uses OSM roads and closed building ways. Extrusion uses explicit positive metric heights where present, then mapped floor counts, then a disclosed representative height. Multi-polygon relation members are excluded until proper assembly is implemented. See the data notice alongside the extract.

## Central city pilot revision

The current renderer uses MapLibre 6.19.0 and a same-origin Vite-built module worker. MapLibre tiles the local GeoJSON in its worker. Its source is the attributed OSM API extract. Twenty-five closed footprints have mapped floor counts, none has an explicit metric height. Buildings now use the visualization rules in public/maps/SOURCE.txt. The map displays an approximation notice. River width and street line widths are cartographic symbols. Buildings and the bridge are geographically anchored to their source coordinates. The bridge location and scale represent a development fixture.

The renderer checks public place visibility, model classification and the configured approved asset URL before loading a non-demo asset. The placement registry accepts a geographic origin, altitude, clockwise heading and metres per model unit. The first planned record is the Ethnographic Museum, followed by Hadum Mosque, the Clock Tower and Çarshia e Madhe. Each requires a published place, a rights-confirmed model, measured placement, and approval of its map preview. The current implementation renders one configured model at a time. Simultaneous rendering and staff editing of placements are follow-up work.

The model request waits for the landmark to be within the map bounds at neighbourhood zoom. Unmount releases the map, geometry, materials, textures and renderer. GPU memory consumption across devices has not been profiled.

## Capture and municipal handoff for an authentic asset

1. Obtain approval for exterior or interior capture and for public reuse of the mesh, textures and reference photos. Record the rights holder and any location or season restrictions.
2. Record surveyed control points, ground elevation, reference dimensions, origin and north orientation. For photogrammetry, collect overlapping photographs with independent reference measurements and document occluded areas.
3. Reconstruct, remove stray geometry, correct scale and normals, simplify the mesh and optimize textures. Export a self-contained glTF 2.0 GLB. Keep the archival master separate from the web delivery file. The upload limit is 25 MB by default and the editor flags models over 8 MB for mobile review.
4. Upload through the existing municipal model form, record bilingual alternative text, credit, license and rights, and open the interactive staff preview. Keep confidential source assets in private storage. The existing tourism media endpoint serves unlisted files by URL, so upload only assets cleared for that storage.
5. Have a reviewer compare the preview against the measured footprint and record the approved model URL, geographic origin, ground elevation, clockwise heading and metres per model unit in the placement registry. An asset change requires placement revalidation. Check mesh selection and the return camera at several map angles.
6. Measure download and GPU performance on physical Android and iOS. Record provenance and approval before any public rollout.

Available material is the museum catalogue and its architectural reference pages. The development storage inventory contains only the clearly labeled 49,584-byte bridge placeholder. No capture, authentic reconstruction or verified placement was established by this work.
