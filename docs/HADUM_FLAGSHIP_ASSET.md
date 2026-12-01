# Hadum Mosque flagship: what is needed for an authentic 3D model

**Status:** awaiting the authentic asset and written rights. Nothing about the mosque is shown in 3D today. The slot is prepared as `HADUM_FLAGSHIP` in `frontend/src/map/landmarkPlacements.ts`.

## What must be supplied

| Item | From | Notes |
|---|---|---|
| Written permission to capture and publish | Islamic Community of Kosovo (BIK) and the Municipality | It must cover the exterior and the interior, and publication on the web. |
| Exterior capture | Photogrammetry contractor or the Municipality | Two rings of photos at different heights, 70–80% overlap, overcast light. A drone needs civil aviation approval. |
| Interior capture | Same | Overlapping photos of the prayer hall, mihrab, minbar and wall decorations, plus 360° panoramas at four or more positions. |
| Measurements | Surveyor | Plan and dome geometry. Secondary sources give a dome of about 13.5 m; this must be measured, not assumed. Include a few GNSS points for placement. |
| The model | Processing (RealityCapture, Metashape or WebODM) | A binary glTF (`.glb`) in **metres**, **Y up**, with the origin at the centre of the prayer-hall floor at entrance level. Textures are embedded, compressed (Draco or meshopt, with KTX2 if possible), and the file is **8 MB or smaller** for phones. |
| Provenance sidecar | Whoever delivers it | `<model>.provenance.json` with `method` (`measured-scan` or `conceptual-reconstruction`), `capturedBy`, `capturedAt`, `rightsHolder`, `licence`, `approvedBy` and `approvedAt`. |

## Acceptance check

```powershell
node frontend/tools/check-landmark-glb.mjs path\to\hadum.glb
```

It rejects the file if any of these apply:
- it isn't a binary glTF 2.0 file;
- it's over the size budget;
- it uses external textures;
- its footprint is outside 8–40 m or its height is over 45 m, which usually means wrong units or a wrong axis;
- the provenance sidecar is missing or incomplete.

It never changes the file.

## Enabling it, after acceptance

1. Upload the model through Admin → place → 3D model, and confirm the rights. Only rights-confirmed models are public.
2. A reviewer adds a `placements` entry with these values:
   - `slug: 'xhamia-e-hadumit'`
   - `placeholder: false`
   - `modelUrl` set to the approved model's URL
   - the measured `anchor`, `heading` and `altitude`
   - `provenance: 'measured-scan'`
   - `credit`
3. The map card then reads "3D model from a measured scan of the building". An interim illustrative model may only be enabled with `provenance: 'conceptual-reconstruction'`. It is then labelled "Conceptual reconstruction: illustrative, not a measured survey".
