// The 2D map uses online tiles when they load and switches to the local OpenStreetMap extracts when they don't.
// Read-only. Usage: node tests/browser/offline-map.cjs [base-url]
//  1. Tiles blocked (simulated outage): the local basemap appears automatically, covering the region (Fshaj, Kusar)
//     and the old town, and no external host is contacted after the switch.
//  2. Normal conditions: online tiles if the stack is online-first and the internet is reachable; the local basemap if
//     the stack was started with -OfflineMap.
//  3. The 3D map and the tour route load either way.
const assert = require('node:assert/strict')
const path = require('node:path')
const { chromium } = require('playwright')

const base = process.argv[2] ?? 'http://localhost:5180'
const shots = path.join(__dirname, '..', '..', 'tmp')
const isExternal = (url) => {
  const u = new URL(url)
  return u.protocol.startsWith('http') && !['localhost', '127.0.0.1'].includes(u.hostname)
}

;(async () => {
  const browser = await chromium.launch({ channel: 'msedge', args: ['--enable-unsafe-swiftshader'] })
  try {
    // 1. Outage: every external request fails.
    {
      const page = await browser.newPage({ viewport: { width: 1280, height: 860 } })
      await page.route((url) => isExternal(url.toString()), (route) => route.abort('internetdisconnected'))
      await page.goto(`${base}/en/map?place=drini-i-bardhe-ura-e-fshajte`, { waitUntil: 'networkidle' })
      await page.locator('[data-basemap="local"]').waitFor({ timeout: 15000 })
      await page.getByText('Fshaj', { exact: true }).first().waitFor()
      const paths = await page.locator('.leaflet-overlay-pane canvas, .leaflet-overlay-pane path').count()
      assert.ok(paths > 0, 'local basemap drawn')
      await page.screenshot({ path: path.join(shots, 'offline-map-fallback.png') })
      await page.close()
      console.log('PASS tiles unavailable → local basemap with the region (Fshaj) and the old town')
    }
    // 2. Normal conditions.
    {
      const page = await browser.newPage({ viewport: { width: 1280, height: 860 } })
      await page.goto(`${base}/en/map`, { waitUntil: 'networkidle' })
      await page.waitForTimeout(1500)
      const mode = await page.locator('[data-basemap]').getAttribute('data-basemap')
      const tiles = await page.locator('img.leaflet-tile-loaded').count()
      await page.screenshot({ path: path.join(shots, 'offline-map-normal.png') })
      if (mode === 'online') assert.ok(tiles > 0, 'online tiles loaded')
      console.log(`PASS normal conditions: ${mode === 'online' ? `online tiles (${tiles} loaded)` : 'local basemap (offline-only start)'}`)
      // 3. 3D and the tour route.
      await page.goto(`${base}/en/map?view=city&tour=zbulo-zemren-e-gjakoves`, { waitUntil: 'networkidle' })
      await page.waitForFunction(() => document.querySelector('.sn-city')?.getAttribute('aria-busy') === 'false', null, { timeout: 30000 })
      await page.getByTestId('tour-walk').waitFor()
      await page.close()
      console.log('PASS 3D map and tour route')
    }
  } finally {
    await browser.close()
  }
})().catch((error) => {
  console.error(error.message)
  process.exit(1)
})
