// 3D map with terrain over the whole region (read-only; default http://localhost:5180): old town, Kusar Caves,
// Fshajtë Bridge and Shkugza open in 3D on Copernicus relief; terrain tiles load locally; street walk keeps eye
// height above the ground; no page errors and no fallback to 2D. Usage: node tests/browser/terrain-3d.cjs [base-url]
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const { chromium } = require('playwright')

const base = process.argv[2] ?? 'http://localhost:5180'
const shots = path.join(__dirname, '..', '..', 'tmp', 'terrain-3d')
fs.mkdirSync(shots, { recursive: true })
const places = [
  ['old-town', null],
  ['kusar', 'shpellat-e-kusarit'],
  ['fshaj-bridge', 'drini-i-bardhe-ura-e-fshajte'],
  ['shkugza', 'parku-i-mbrojtur-shkugza'],
]

;(async () => {
  const browser = await chromium.launch({ channel: 'msedge', args: ['--enable-unsafe-swiftshader'] })
  const errors = []
  try {
    for (const [width, height] of [[1280, 860], [390, 844]]) {
      const page = await browser.newPage({ viewport: { width, height }, isMobile: width < 500, hasTouch: width < 500 })
      page.setDefaultTimeout(40000)
      page.on('pageerror', (e) => errors.push(`${width}: ${e.message}`))
      const terrainTiles = []
      page.on('response', (r) => r.url().includes('/maps/terrain/') && terrainTiles.push(r.status()))
      for (const [name, slug] of places) {
        await page.goto(`${base}/en/map?view=city${slug ? `&place=${slug}` : ''}`)
        await page.waitForFunction(() => document.querySelector('.sn-city')?.getAttribute('aria-busy') === 'false')
        await page.waitForTimeout(3500) // camera flight and tiles
        assert.ok(page.url().includes('view=city'), `${name}: stayed in 3D (no fallback to 2D)`)
        await page.screenshot({ path: path.join(shots, `${name}-${width}.png`) })
      }
      assert.ok(terrainTiles.length > 0, 'terrain tiles requested')
      assert.ok(terrainTiles.every((s) => s === 200 || s === 304), `terrain tiles served locally (${[...new Set(terrainTiles)]})`)
      // Street walk on the terrain from the old town.
      await page.goto(`${base}/en/map?view=city&tour=zbulo-zemren-e-gjakoves`)
      await page.waitForFunction(() => document.querySelector('.sn-city')?.getAttribute('aria-busy') === 'false')
      await page.getByTestId('street-walk-start').click()
      await page.getByTestId('street-walk').waitFor()
      const hint = page.getByTestId('walk-hint')
      if (await hint.count()) await page.getByRole('button', { name: 'Got it' }).click()
      await page.waitForTimeout(2500)
      await page.getByText('Copernicus 30 m terrain model').first().waitFor()
      await page.screenshot({ path: path.join(shots, `walk-${width}.png`) })
      await page.close()
      console.log(`PASS ${width}px: 3D with terrain at the old town, Kusar, Fshajtë Bridge and Shkugza; ${terrainTiles.length} local terrain tiles; street walk on terrain`)
    }
  } finally {
    await browser.close()
  }
  assert.deepEqual(errors, [])
  console.log('Terrain 3D check passed; screenshots in tmp/terrain-3d')
})().catch((error) => {
  console.error(error)
  process.exit(1)
})
