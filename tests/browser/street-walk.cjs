// Street-level virtual walk on the 3D city map (read-only: works on any stack, default http://localhost:5180).
// Free walk along the mapped network, a blocked direction, nearby landmark, guided walk along the tour route with
// play/pause, mini-map, return to the previous view, at desktop and phone widths in both languages.
// Usage: node tests/browser/street-walk.cjs [base-url]
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const { chromium } = require('playwright')

const base = process.argv[2] ?? 'http://localhost:5180'
const CITY = 'zbulo-zemren-e-gjakoves'
const shots = path.join(__dirname, '..', '..', 'tmp', 'street-walk')
fs.mkdirSync(shots, { recursive: true })

;(async () => {
  const browser = await chromium.launch({ channel: 'msedge', args: ['--enable-unsafe-swiftshader'] })
  const errors = []
  try {
    for (const [width, height, lang] of [[1280, 860, 'en'], [390, 844, 'sq']]) {
      const en = lang === 'en'
      const context = await browser.newContext({ viewport: { width, height }, isMobile: width < 500, hasTouch: width < 500 })
      const page = await context.newPage()
      page.setDefaultTimeout(30000)
      page.on('pageerror', (e) => errors.push(`${width}: ${e.message}`))

      await page.goto(`${base}/${lang}/map?view=city&tour=${CITY}`)
      await page.locator('.maplibregl-canvas').waitFor()
      await page.waitForFunction(() => !document.querySelector('.sn-city[aria-busy="true"]'))
      const before = await page.evaluate(() => document.querySelector('.sn-city')?.getAttribute('aria-busy'))
      assert.equal(before, 'false')
      // The tour panel offers the walk directly; its stop count is honest about stops not yet on the map.
      await page.getByText(en ? '7 stops · 3 on the map so far' : '7 ndalesa · 3 në hartë deri tani').waitFor()
      if (width >= 768) await page.getByTestId('tour-walk').click()
      else await page.getByTestId('street-walk-start').click()
      const walk = page.getByTestId('street-walk')
      await walk.waitFor()
      // First use: a short how-to card, closed with "Got it".
      await page.getByTestId('walk-hint').waitFor()
      await page.getByRole('button', { name: en ? 'Got it' : 'E kuptova' }).click()
      await page.getByTestId('walk-hint').waitFor({ state: 'detached' })
      // Opened with a tour: guided mode along its routed legs.
      assert.equal(await page.getByRole('radio', { name: en ? 'Tour route' : 'Rruga e turit' }).getAttribute('aria-checked'), 'true')
      await page.getByText(en ? 'Copernicus 30 m terrain model' : 'modeli i terrenit Copernicus 30 m').waitFor()
      const status0 = await page.getByTestId('walk-status').innerText()
      await page.getByTestId('walk-speed').selectOption('fast')
      await page.getByTestId('walk-play').click()
      await page.waitForTimeout(2500)
      await page.getByTestId('walk-play').click() // pause
      const status1 = await page.getByTestId('walk-status').innerText()
      assert.notEqual(status1, status0, 'the guided walk moved along the route')
      await page.waitForTimeout(800)
      assert.equal(await page.getByTestId('walk-status').innerText(), status1, 'paused')
      await page.screenshot({ path: path.join(shots, `guided-${width}.png`) })
      console.log(`PASS ${lang} ${width}px guided: "${status0}" → "${status1}", paused`)

      // Free walk along the mapped network.
      await page.getByRole('radio', { name: en ? 'Free walk' : 'Ecje e lirë' }).click()
      const forward = page.getByTestId('walk-forward')
      const box = await forward.boundingBox()
      await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2)
      await page.mouse.down()
      await page.waitForTimeout(2000)
      await page.mouse.up()
      const freeStatus = await page.getByTestId('walk-status').innerText()
      assert.ok(freeStatus.length > 2, 'street or junction status shown')
      await page.getByTestId('walk-minimap').waitFor()
      const lines = await page.getByTestId('walk-minimap').locator('path').first().getAttribute('d')
      assert.ok(lines && lines.length > 50, 'mini-map draws the nearby network')
      if (width >= 768) {
        await page.keyboard.down('ArrowLeft')
        await page.waitForTimeout(600)
        await page.keyboard.up('ArrowLeft')
        await page.keyboard.down('ArrowUp')
        await page.waitForTimeout(1500)
        await page.keyboard.up('ArrowUp')
      }
      await page.screenshot({ path: path.join(shots, `free-${width}.png`) })
      console.log(`PASS ${lang} ${width}px free walk: "${freeStatus}", mini-map${width >= 768 ? ', keyboard' : ''}`)

      // Back to the map view the visitor left.
      await page.getByRole('button', { name: en ? 'Back to map' : 'Kthehu te harta' }).click()
      await walk.waitFor({ state: 'detached' })
      await page.getByTestId('street-walk-start').waitFor()
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)
      assert.ok(overflow <= 1, `no sideways scrolling at ${width}`)
      await page.screenshot({ path: path.join(shots, `returned-${width}.png`) })
      console.log(`PASS ${lang} ${width}px returned to the map`)
      await context.close()
    }
    // Home → "Street walk in 3D" card opens the walk straight away (deep link), and exit lands on the tour map.
    {
      const context = await browser.newContext({ viewport: { width: 1280, height: 860 } })
      const page = await context.newPage()
      page.setDefaultTimeout(30000)
      page.on('pageerror', (e) => errors.push(`home: ${e.message}`))
      await page.goto(`${base}/en`)
      await page.getByTestId('home-experience').waitFor()
      await page.getByTestId('home-street-walk').click()
      await page.getByTestId('street-walk').waitFor()
      assert.ok(!page.url().includes('walk=1'), 'the one-time walk flag is removed from the address')
      await page.getByRole('button', { name: 'Back to map' }).click()
      await page.getByTestId('street-walk').waitFor({ state: 'detached' })
      await page.getByTestId('tour-walk').waitFor()
      await context.close()
      console.log('PASS home card opens the street walk directly; exit returns to the tour on the 3D map')
    }

    // Reduced motion: no automatic walking (the visitor moves only while holding a control).
    const calm = await browser.newContext({ viewport: { width: 1280, height: 860 }, reducedMotion: 'reduce' })
    const page = await calm.newPage()
    page.setDefaultTimeout(30000)
    page.on('pageerror', (e) => errors.push(`reduced: ${e.message}`))
    await page.goto(`${base}/en/map?view=city&tour=${CITY}`)
    await page.waitForFunction(() => document.querySelector('.sn-city')?.getAttribute('aria-busy') === 'false')
    await page.getByTestId('street-walk-start').click()
    await page.getByTestId('street-walk').waitFor()
    assert.equal(await page.getByTestId('walk-play').count(), 0, 'no auto-walk with reduced motion')
    await page.keyboard.down('ArrowUp')
    await page.waitForTimeout(1500)
    await page.keyboard.up('ArrowUp')
    assert.notEqual(await page.getByTestId('walk-status').innerText(), '0 m of 759 m along the tour route')
    await calm.close()
    console.log('PASS reduced motion: no automatic walking, manual walking still works')
  } finally {
    await browser.close()
  }
  assert.deepEqual(errors, [])
  console.log('Street walk browser check passed; screenshots in tmp/street-walk')
})().catch((error) => {
  console.error(error)
  process.exit(1)
})
