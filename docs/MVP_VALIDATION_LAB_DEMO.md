# MVP Validation Lab demonstration (3 December 2026)

> **For the seven-minute presentation, use [DEMO_7_MINUTES.md](DEMO_7_MINUTES.md)** (one address, `showcase.ps1 -OfflineMap`). This page keeps the longer script and the older disposable-stack procedure.

The demo runs locally on the **disposable demo stack** at `http://localhost:5182`. Once Docker images are built and running, the visitor journey works offline with local map data, fonts and 3D assets.

**What visitors see.** The four pilot places use real OpenStreetMap coordinates, and their text is cited (see the [readiness report](MVP_FINAL_READINESS.md)). The Municipality has not yet supplied opening hours, and the bazaar and tower descriptions await review. On the demo stack these places therefore carry the **Demo data** badge and a sample-information banner. Opening-hours notes say "DEMO" on screen. Nothing on the demo stack reaches the development or production databases.

## Quick start: one address

Everything runs at **http://localhost:5180** (`http://127.0.0.1:5180` works too). With Docker Desktop running, from the repository folder:

```powershell
.\scripts\showcase.ps1
```

It starts the latest code on the development database, keeping all accounts and records. It also makes sure the pilot tour is published as clearly labelled **demo data** through the real editor-to-approver workflow (first set up on 29 November 2026; a backup was taken first). Use `.\scripts\showcase.ps1 -Stop` to stop it.

| What | Address |
|---|---|
| Visitor site | `http://localhost:5180/en` · `http://localhost:5180/sq` |
| 3D city map and tour | `http://localhost:5180/en/map?view=city` |
| Museum story | `http://localhost:5180/en/places/muzeu-etnografik-gjakove/heritage` |
| Staff (editor.dev, approver.dev, dev.admin) | `http://localhost:5180/admin/login` |
| Business owners | `http://localhost:5180/sq/business` |

Before any real launch, an administrator must clear the demo flag on the four pilot places, and the Municipality must provide real opening hours and review the content. The older disposable demo stack (5182), described below, is optional and no longer needed for showing the product.

## Before the session (about 10 minutes)

1. Start Docker Desktop and the disposable checks stack.
   ```powershell
   docker compose -f docker-compose.yml -f docker-compose.dev.yml -f docker-compose.test.yml -p stacknova-checks up -d --build --wait
   ```
2. Reset the demo database, then prepare the demo data. Stopping the database clears its temporary storage, and the next `up` re-runs the migrations. Choose your own password of 12 or more characters; it is not printed.
   ```powershell
   docker compose -f docker-compose.yml -f docker-compose.dev.yml -f docker-compose.test.yml -p stacknova-checks stop frontend backend db
   docker compose -f docker-compose.yml -f docker-compose.dev.yml -f docker-compose.test.yml -p stacknova-checks up -d --wait
   ```
   ```powershell
   $env:DEMO_PREPARE = '1'
   $env:STACKNOVA_DEMO_PASSWORD = '<choose one>'
   node tests/browser/mvp-journey.cjs
   Remove-Item Env:DEMO_PREPARE, Env:STACKNOVA_DEMO_PASSWORD
   ```
   The script imports the pilot places, museum sections and festival overview as drafts, through the real import. The editor submits the places, and a different reviewer approves three of them and the heritage texts. **The Ethnographic Museum is left awaiting approval** so that it can be approved live. The script prints the reviewer, editor and administrator sign-ins, the museum's admin link and its QR link.
3. Run the automated rehearsal once on a separate reset to confirm the build. Afterwards reset and prepare again, as in step 2.
   ```powershell
   node tests/browser/mvp-journey.cjs
   ```
4. Open Edge at `http://localhost:5182/en`. Use a 390 px device view, or a phone with separately configured access to the development host, for the mobile part.

## Script (about 12 minutes)

| # | Step | Where | Say |
|---|---|---|---|
| 1 | Visitor homepage | `/en` | A municipal tourism service for visitors, in Albanian and English. |
| 2 | Switch language | **Shqip** / **English** in the header | Every visitor page has both languages and keeps its address. |
| 3 | Search | `/en/explore`, type "Hadum" | Only published places appear. |
| 4 | Standard map | `/en/map` | Full-screen map with floating search, filters and controls. |
| 5 | Immersive 3D map | **3D** button | Local OSM footprints. Heights are approximate; open **Approximate 3D** to show the disclosure. |
| 6 | Select an attraction | Search "Clock" or tap a pin | One card. The camera keeps the place visible beside the panel or above the sheet. |
| 7 | Live municipal approval | Admin → place link printed in step 2, **Approve and publish** (as reviewer) | Editors draft and a different person approves. The publish checklist enforces translations, sources and hours. |
| 8 | Cultural information | Map → select the museum → **Explore heritage** | Approved catalogue summaries with page references, a timeline, collections and object navigation. |
| 9 | 3D content | Museum page, then a demo place on the 3D map | No approved museum model exists, so none is shown. The generic bridge appears only as a labelled **Demo model** and opens in the detailed viewer. |
| 10 | Itinerary | **Add to itinerary**, then **Discover Historic Gjakova** → **Add all to itinerary** | The tour lists only published stops, with progress. Without published stops it does not open. |
| 11 | Visit plan | `/en/plan?minutes=180` → **Plan my visit** | Saved stops are planned first, using the existing planner. Walking times say "estimated" (straight line), and demo data is flagged. |
| 12 | QR code | QR link printed in step 2 | A language-neutral printed code opens the place in the visitor's language. Production codes wait for the final domain. |

### Fallbacks

- **3D fails** (old GPU, WebGL blocked): the map switches to the 2D map automatically. Continue with the 2D map and the List view; every step except 5 and 9 works the same. The pre-recorded screenshots are in `tmp/mvp-journey/` and `tmp/map-redesign/`.
- **Demo stack fails:** the development stack on `http://localhost:5180` can show the public sample places and the bridge. The four real pilot records there are unpublished drafts, so use the screenshots to show the four-stop tour and museum workflow.
- **No network:** nothing is needed. Do not open external links, such as the festival source page.

## What is what

| Category | Items |
|---|---|
| Working, production-intended | Bilingual visitor site; places, search and filters; 2D map; list view; place and heritage pages; itinerary and planner; QR resolution; events and festival pages; municipal drafting, review, approval and audit; rights-checked media; demo content blocked in production. |
| Development or demo data | `[DEMO]` places on 5180. On the demo stack: hours and placeholder texts marked "DEMO", and the bridge placeholder model. |
| Awaiting official assets or decisions | Opening hours; descriptions for Çarshia e Madhe and the Clock Tower; photographs; museum and catalogue permission; real 3D models; the dated festival programme; production domain, tiles and hosting. |
| Next phase | Enabling the 3D map in production after phone acceptance; measured building heights; walking-route data; more tours. |

The checks frontend uses the OSM extract for both 2D and 3D. The offline basemap covers central Gjakova. Maps outside the extract still show available place pins. The development and production basemap configuration uses its existing tile setting.

## Separate regression rehearsal

Use this project for write-based browser checks while keeping the prepared live demo on 5182:

```powershell
docker compose -f docker-compose.yml -f docker-compose.dev.yml -f docker-compose.test.yml -f docker-compose.rehearsal.yml -p stacknova-rehearsal up -d --build --wait
$env:STACKNOVA_REHEARSAL = '1'
node tests/browser/mvp-journey.cjs
Remove-Item Env:STACKNOVA_REHEARSAL
```

The 5183 rehearsal has its own temporary PostgreSQL container and media directories. When a fresh test needs empty data, reset only this rehearsal project. For live demo recovery, use the preparation workflow on 5182 only after an explicit decision to rebuild its disposable data.

### Saved recovery snapshot

A read-only snapshot of the prepared stack is in tmp/validation-lab-recovery/daily/20261124T102447Z. It includes the database, both media archives and checksums. Keep it local because it includes staff password hashes and private media. The snapshot was taken while the three pilot stops were public and the museum was pending.

To rehearse recovery, verify SHA256SUMS, restore the dump into an empty database on an isolated project using pg_restore with --no-owner, --no-acl and --exit-on-error, then extract both media archives into the recovery backend's separate media volumes. Point the recovery backend at the restored database and run its migration and readiness checks. Confirm the three public pilot stops, private museum, reviewer sign-in and original QR target before moving traffic. Use the existing 5182 preparation workflow if the snapshot cannot be recovered. That creates new credentials and a new QR, so update the presenter handoff.
