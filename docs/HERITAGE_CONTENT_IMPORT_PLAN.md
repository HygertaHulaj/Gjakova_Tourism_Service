# Heritage content and rights

Use the Ethnographic Museum as the first candidate. Obtain the catalogue file, the rights holder’s permitted uses, an approved GLB, an anchor confirmed on site, and reviewed Albanian and English descriptions. Record source, author, credit, licence, reviewer and review date. Distinguish scans, documented reconstructions, interpretations and technical placeholders.

Use Çarshia Online for source discovery and visitor navigation research. Obtain permission before importing text, imagery or model assets. The local extract provides geographic context and has separate OSM attribution.

Use the existing event workflow for Ditët e Nëntorit. Confirm edition, venue, start and end times and attendance windows with the organizer. Link sessions to a parent event and have a separate municipal reviewer approve publication. Archived editions remain historical. Introduce structured collections and artifacts once the museum supplies objects with stable identifiers and reviewed descriptions.

The 146-page bilingual catalogue was located and reviewed in the next phase. The seven [unpublished review sections](ETHNOGRAPHIC_MUSEUM_REVIEW_DRAFT.md) include page-level provenance and catalogue rights. Museum approval and placement evidence are still required before a real landmark can be enabled.

## Implemented import workflow (November 2026)

**Museum.** The seven sections of the [review draft](ETHNOGRAPHIC_MUSEUM_REVIEW_DRAFT.md) are held as reviewable source content in `backend/app/heritage/content.py`. Each section is in Albanian and English with its catalogue page references. Objects are listed only where the draft names them. A page is attached to a single object only where the draft gives that page for exactly those objects (çifteli and sharki, p. 115). Every document carries the catalogue credit and a rights note. The note records that publication permission, image reuse and current exhibition availability are unconfirmed.

**Festival.** The Ditët e Nëntorit overview paraphrases the organiser's page, read on 2026-11-23. It covers the purpose, the first edition (November 2024), the activity types and three named venues. The page publishes no dated programme, does not name an organiser in its text and states no content licence, so no sessions were imported. The Albanian summary was drafted from the page's English text and needs native-language review.

**How to run.** In Admin → Knowledge → *Import heritage drafts*, use *Check first*, then *Import as drafts*. The command-line alternative is `python -m app.scripts.import_heritage --as editor@… [--place-slug …] [--only museum|festival] [--dry-run]`.

- **Drafts and approval.** Everything is created as a DRAFT authored by the importing editor. A different person with `places.review` approves each document. Approved sections appear on `/{lang}/places/{slug}/heritage` and in the assistant index.
- **Re-running.** Re-running never overwrites or duplicates a document, whatever its status. Differences from the source are reported as *kept* for manual review.
- **Museum place.** The import reuses the museum place and never creates one. It tries an explicit slug first, then the slugs `muzeu-etnografik-gjakove`, `ethnographic-museum-gjakova` and `muzeu-etnografik`. Failing those, it uses a single non-demo place whose name mentions the Ethnographic Museum.
- **No match.** Without a match, sections are imported unlinked. A later run fills in only the missing link, and an affected approved document then needs re-approval. The place slug and its QR codes are untouched.
- **Festival sessions.** Enter sessions in Admin → Events with **Festival series** `ditet-e-nentorit`. Each needs an organiser-confirmed schedule and a verified venue (a published place or map point). Sessions go through the existing submit, review and approve steps. Past editions stay on the festival page labelled *Past*.

**Guided tour.** *Discover Historic Gjakova* (`frontend/src/map/heritageTours.ts`) uses the slugs `carshia-e-madhe`, `xhamia-e-hadumit`, `muzeu-etnografik-gjakove` and `kulla-e-sahatit`. A stop appears only when a published place with that slug exists. Either create the places with these slugs, or update the registry after confirming the published records.

### Still required before real publication

- Written permission from the museum and authors to publish the summaries. A rights-cleared hero photograph is optional; without one, none is shown.
- The museum place, with surveyed coordinates and opening hours. It is absent from the development database.
- An approved museum GLB, with measured placement in `landmarkPlacements.ts`. The development bridge placeholder is never shown as the museum.
- Confirmation of the festival organiser's identity and of permission to reuse the description. An approved banner and the current edition's dated programme, with verified venue coordinates.
- Verified places for the Clock Tower, Hadum Mosque and Çarshia e Madhe.

## Municipal material of 25 November 2026

**Sources.** The Directorate of Economic Development (Tourism Sector) sent:
- "1. Pesë pikat turistike që Drejtoria i sugjeron për pilotin.pdf": five pilot destinations, with locations, descriptions and hours.
- "City Tour: Discover the Heart of Gjakova (90–120 Minutes)": seven stops with timings.
- "Cultural Tour of Gjakova.doc": ten city destinations and four outside the city.
- Thirteen photographs.

The originals are kept unchanged and out of git in `municipal_sources/2026-11-25/` (with a `SHA256SUMS` file). Each is registered in `content_sources` with its SHA-256, and its rights status starts as "unreviewed".

**Locations.** On 29 November 2026 the five official Google Maps short links were resolved, and the stored point is each link's pin.
- Hadum Mosque and the Clock Tower agree with the earlier OSM points to within 8 m and 6 m.
- The difference is stored as a proposal, not an overwrite.

**Places.**
- **New drafts, from the municipal Albanian text.** Shpellat e Kusarit; Parku i Mbrojtur Shkugza; Drini i Bardhë (Kanioni dhe Ura e Fshajtë). The English text is a StackNova translation, flagged for review.
- **Visit conditions, as stated by the Municipality.**
  - Caves, park and canyon: open access. This is a new hours mode and is never shown or stored as 24-hour opening. The caves' safety and access still need to be verified.
  - Hadum Mosque: every day 08:00–15:00, closed during prayer times.
  - Clock Tower: visits by prior request to the Directorate for Culture, Youth and Sport.
- **Existing Hadum Mosque and Clock Tower records.** Only their labelled "DEMO" placeholder hours were replaced by the official conditions. Their texts differ from the municipal text, so those became review proposals.
- **Grand Bazaar and Ethnographic Museum:** unchanged.

**Photographs.** Each photograph was matched to its place by inspection:
- 2 of the Hadum Mosque exterior (taken at 14:09)
- 4 of the Kusar caves
- 3 of Shkugza
- 4 of the White Drin canyon and bridge

They went through the existing pipeline: validation, WebP at 480, 960 and 1600 px, metadata removed, and alt text in both languages. Each keeps its credit, the SHA-256 of the original, a visual hash (dHash) and a link to its source. **Usage rights are not confirmed**, so visitors see none until a reviewer confirms them in the place's photo manager.

**Duplicates (both pairs kept and listed for review).**
- The visual hash flagged one near-duplicate cave pair: 14.18.17 and 14.18.18 (1), 5 of 64 bits different.
- Inspection by eye found a second pair at Shkugza: 14.18.19 and 14.18.19 (2), the same aerial with different framing.

**Review items (Admin → Municipal sources).**
- **Dates:**
  - Clock Tower: "19th century" against "late-16th-century".
  - Hadum Mosque: 1594/95 against 1594–1596.
  - Museum house: 1830 against 1810 in OSM.
- **Spelling:** the bridge appears as Fshajtë, Fshenjtë and Fshejtë.
- **Missing details:**
  - mosque visiting days and prayer times
  - accessibility at the caves, park and canyon
  - interior imagery of the Hadum Mosque
  - any photograph of the Clock Tower
- **Other:** the English translations, and the coordinate and description proposals.

Running the import again creates nothing new.

**Still needed from the Municipality:**
- written permission to publish each photograph and the 3D interior material
- review of the English texts
- a decision on the conflicting dates
- the mosque's visiting days and prayer times
- on-site safety and accessibility details for the outdoor sites
