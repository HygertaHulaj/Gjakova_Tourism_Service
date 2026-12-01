# Seven-minute MVP demonstration

Everything runs at **http://localhost:5180** on this computer. The 2D map uses online OpenStreetMap tiles when the internet is available and switches by itself to the local map data when it isn't. That data covers Gjakova and its surroundings, including Fshaj, Kusar and Shkugza. The 3D view and the street walk always use local data and cover the old town only.

## Before you present (10 minutes)

1. Start Docker Desktop. Then, from the repository folder:
   ```powershell
   .\scripts\showcase.ps1
   ```
   This starts the latest code on the development database, keeping all records. Add `-OfflineMap` to use only the local map data, which is useful if the venue's internet is unreliable. It also makes sure the official City Tour is published as **demo data**. The last lines print the museum QR link.
2. Check that everything is ready:
   ```powershell
   node tests/browser/offline-map.cjs
   ```
   ```powershell
   node tests/browser/single-address.cjs <qr-code from step 1>
   ```
3. Open Edge at `http://localhost:5180/en`. Keep a second window ready at phone size (390 px, F12 device mode) for the mobile minute.
4. Close the "How to walk" card once beforehand so it doesn't appear during the talk. Or leave it, if you want to show it.

## Script

| Time | Show | Click | Say |
|---|---|---|---|
| 0:00 | Home page | `/en`, then switch **Shqip ↔ English** | "A municipal service in Albanian and English, one connected journey: the official tour, a 3D street walk and the museum story." |
| 0:45 | Official tour | **Experience Gjakova → See the itinerary** | "The Municipality's 90–120 minute City Tour with its official times, including the five-minute transition. Stops still being completed are listed honestly. The walking legs follow mapped streets." |
| 1:45 | 3D map with the route | **Start virtual tour** (or Map → **3D**) | "Real OpenStreetMap buildings and the walking route. The panel says 7 stops, 3 on the map so far: the rest await municipal information." |
| 2:30 | Street walk | **Walk this route at street level**, then **Walk the route** | "Eye level, 1.7 m. It follows the tour route. We pass the Clock Tower and the nearby card links to its story." Pause, then switch to **Free walk** and hold ↑: "You can walk only along mapped streets, so never through buildings or the river." |
| 3:45 | Back to map | **Back to map** | "It returns exactly to the view you left." |
| 4:00 | Museum story | Select the museum, then **Explore heritage**, or the home card | "Approved catalogue summaries, timeline and collections, with sources." |
| 4:45 | Itinerary and planner | **Add to itinerary**, then **Plan a visit** | "Saved stops are planned first. Times inside the centre say 'along mapped streets', and outside it 'estimated'." |
| 5:30 | Phone | 390 px window: tour page → **Start walking navigation** | "A separate mode for walking in the city with real GPS. It routes, re-routes if you leave the path, and detects arrival. Location stays on the phone." (Do not press start here: the presenter is not in Gjakova.) |
| 6:15 | QR | Open the printed QR link | "A printed code opens the place in the visitor's language." |
| 6:40 | Close | Admin sign-in page (optional) | "Everything public passes the editor → different approver workflow, with an audit log." |

## Fallbacks

| Problem | Do this |
|---|---|
| 3D view does not appear (old GPU, WebGL blocked) | The page switches to the 2D map automatically. Show the tour route and the tour page, then the screenshots `tmp/street-walk/guided-1280.png` and `tmp/street-walk/free-1280.png`. |
| Street walk is slow on the laptop | Set **Speed → Fast**, or skip to **Free walk** and hold ↑ for two seconds. |
| No internet | Nothing to do: the 2D map switches to the local map data automatically (roads, rivers and village names around Gjakova). |
| Docker not running or the page doesn't load | Start Docker Desktop and run `.\scripts\showcase.ps1` again (about 1 minute once built). Screenshots: `tmp/visual-sweep/` (360, 390, 768 and 1280 px), `tmp/navigation/`, `tmp/tours/`. |
| Someone asks about GPS navigation live | Show `tmp/navigation/navigating-390.png` and `arrived-390.png`. These were made with emulated GPS; real-phone testing outdoors is still to be done. |

## Say this clearly

- **Demo data.** The four pilot places and the published City Tour are labelled demonstration data on this computer. The Municipality still has to review the content and supply opening hours.
- **Photos.** The 13 municipal photographs received on 25 November are imported but not shown, because publication rights have not been confirmed yet.
- **3D.** Buildings are OpenStreetMap footprints with estimated heights. There are no authentic landmark models yet; the only model is a generic bridge labelled **Demo model**. The ground is flat because no elevation data is available.
- **Coverage.** Walking routes cover central Gjakova only. Kusar, Shkugëza and Fshaj are outside the mapped area, and the app says so.

## Story video (about 2.5 minutes)

A captioned film of the running app in Albanian, telling one visitor's day in seven acts:
1. Planning at home: the home page and the official City Tour.
2. Exploring in 3D: the camera orbiting the town, the tour stops, then the street walk on the tour route.
3. Beyond the town: camera flights to the Kusar Caves and the Fshajtë Bridge.
4. Walking with GPS on a phone, through to arrival. The position is simulated, and the caption says so.
5. The museum via its QR code.
6. The visit planner.
7. The municipal team, with sign-in and guided tours.

Scenes fade into each other, a visible cursor glides to each control, and the closing card gives the figures and next steps. Everything shown is the live app at 5180.

- **File:** `tmp/demo-video/StackNova-Gjakova-story.webm` (1280 × 720). It plays in Edge, Chrome and the Windows Media Player. For an MP4 (PowerPoint), open it in Clipchamp, which is built into Windows 11, and export.
- **Record it again:**
  ```powershell
  $env:STACKNOVA_DEMO_STAFF_PASSWORD = '<approver.dev password>'
  node tests/browser/demo-story.cjs
  ```
  It needs a visible desktop session, because it records a real browser window.
- **The shorter 2-minute tour** is still available with `node tests/browser/demo-video.cjs`, which writes `StackNova-Gjakova-demo.webm`.
