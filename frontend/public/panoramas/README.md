# Municipal 360° panoramas

`manifest.json` lists the authorised panoramas that the street walk offers ("360° · …" button when the visitor is within 30 m). It is empty: none have been supplied or authorised yet.

Each entry looks like this:

```json
{
  "id": "hadum-courtyard",
  "latitude": 42.379204,
  "longitude": 20.427291,
  "heading": 90,
  "title_sq": "Oborri i Xhamisë së Hadumit",
  "title_en": "Hadum Mosque courtyard",
  "image": "/panoramas/hadum-courtyard.webp",
  "attribution": "Komuna e Gjakovës",
  "licence": "Published with written permission",
  "captured_at": "2026-12-01",
  "approved": true,
  "width": 8000,
  "height": 4000
}
```

Rules, all enforced by `src/map/streetImagery.ts`:
- Only `approved: true` entries that have an attribution and a licence are shown.
- The image must be equirectangular, exactly 2:1. An ordinary photograph is never presented as a 360° view.
- Images live in this folder, and the measured position and heading come from the capture.
- With no entry nearby, nothing is shown, so no imagery is implied where none exists.
