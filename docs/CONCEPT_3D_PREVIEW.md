# Concept GLB preview

Open http://localhost:5184/admin/login in a separate browser profile. The development stacks share the localhost cookie host. Sign in as concept-editor@stacknova.test using the password in the ignored tmp/stacknova-concept-preview folder. Open a place and choose Preview 3D model, then View in 3D.

| Original model | Existing pilot slug | File bytes | Meshes | Triangles estimated by the backend |
|---|---|---:|---:|---:|
| Ethnographic Museum | muzeu-etnografik-gjakove | 10,864 | 14 | 268 |
| Hadum Mosque | xhamia-e-hadumit | 16,988 | 9 | 704 |
| Clock Tower | kulla-e-sahatit | 8,456 | 13 | 152 |
| Historic Bazaar Shop | carshia-e-madhe | 7,580 | 12 | 140 |

The Bazaar Shop concept illustrates one shop and is associated with the existing bazaar place. The archive contains original CC0 geometry and four unmeasured GLBs designated for development preview. Each draft has one model and matching Albanian and English concept captions and alt text. Publication rights remain unchecked. Public place responses are 404, the public map feed is empty and the media route requires a staff session on this preview stack. The raw media route is blocked. No map-placement entry or production metadata was added for any concept because the archive supplies no geographic anchor, measured scale, elevation or orientation.

The preview uses the existing ModelManager upload, GLB validator, detailed viewer, storage and draft importer. Run node tests/browser/concept-preview.cjs to check upload, malformed-file handling, staff-only delivery and viewer rotation on the preview. At an emulated 390 px viewport, the local viewer loaded the four files in about 0.48 to 0.91 seconds after the load button was pressed during the test run. These figures omit WAN and physical-phone performance. On port 5182 the museum was already published when checked in this pass. No concept media exists on any of the four live demo places.

## Clock Tower candidate

The indexed listing can be identified, but its page returned HTTP 403 during inspection. The uploader, model-specific licence, available download formats, triangle count, textures, dimensions and orientation remain unverified. The general licence restricts map use and standalone distribution unless expressly authorized. Obtain explicit permission covering StackNova's browser-served geographic map, conversion to GLB and access to the GLB file. No candidate asset was downloaded or redistributed.

If permission is secured, request the author's original SKP or an authorized interchange export. SketchUp documents SKP and, where available, COLLADA as general download options. Import into an approved conversion tool, verify geometry and dimensions against surveyed references, embed materials in a glTF 2.0 GLB and run StackNova's validator. Check model origin, north alignment, altitude, scale, texture memory and load time on representative physical phones. Only then use the municipal rights and publication workflow and add the exact approved model URL to the geographic placement registry.

[Candidate listing](https://3dwarehouse.sketchup.com/model/26b0692a320a3046adb61d01c100cc04/Kulla-e-Sahatit-Gjakov%C3%AB) · [3D Warehouse licence](https://3dwarehouse.sketchup.com/tos/) · [File formats](https://help.sketchup.com/en/3d-warehouse/downloading-model-file-formats)

## Validation results

All four GLBs passed backend validation and rotated in the detailed viewer at 390 px in Edge emulation with automatic rotation disabled. The invalid Clock Tower upload returned HTTP 422. Anonymous requests to the preview and raw media URLs returned 401. Exactly four pilot drafts remain in the preview database, each with one concept and publication rights unchecked. The live demo still shows all seven reviewed museum sections in each language and has zero concept media records.

The full backend suite passed 762 tests and the frontend suite passed 146. TypeScript, ESLint and fixture Ruff checks passed. The 5183 smoke suite passed QR, planner and municipal review workflows. The development immersive suite passed at desktop, tablet and emulated phone widths, including WebGL fallback, on rerun.
