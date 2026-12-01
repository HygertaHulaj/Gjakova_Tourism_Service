// Walking routes and physical navigation on the ISOLATED rehearsal stack (localhost:5183). Run after tours.cjs
// (which publishes the City Tour there). Emulates GPS positions: start near the first stop, leave the route,
// re-route, arrive; checks honest refusal outside the mapped area and the routed tour line on the map.
// Usage: node tests/browser/navigation.cjs
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const { chromium } = require('playwright')

const base = 'http://localhost:5183'
const CITY = 'zbulo-zemren-e-gjakoves'
const shots = path.join(__dirname, '..', '..', 'tmp', 'navigation')
fs.mkdirSync(shots, { recursive: true })
const metres = (a, b) => {
  const lat = (((a[0] + b[0]) / 2) * Math.PI) / 180
  return Math.hypot((b[0] - a[0]) * 111320, (b[1] - a[1]) * 111320 * Math.cos(lat))
}

;(async () => {
  const tour = await (await fetch(`${base}/api/v1/public/tours/${CITY}?lang=en`)).json()
  const located = tour.stop_list.filter((s) => s.place)
  assert.ok(located.length >= 2, 'the City Tour has at least two published stops')
  const legs = await (await fetch(`${base}/api/v1/public/routes/tours/${CITY}?lang=en`)).json()
  for (const leg of legs.legs) {
    assert.ok(leg.route, `leg ${leg.from_position}→${leg.to_position} is routed`)
    const a = leg.route.geometry[0]
    const b = leg.route.geometry[leg.route.geometry.length - 1]
    assert.ok(leg.route.geometry.length > 3 && leg.route.distance_m > metres(a, b), 'follows streets, not a beeline')
  }
  console.log(`PASS tour route API: ${legs.legs.length} legs, ${Math.round(legs.distance_m)} m along mapped ways`)
  const far = await fetch(`${base}/api/v1/public/routes/walking?from=42.3805,20.4281&to=42.3505,20.4605`)
  assert.equal(far.status, 422)
  assert.equal((await far.json()).error.details.reason, 'outside_coverage')
  console.log('PASS outside the mapped area: refused with outside_coverage (no straight line)')

  const first = located[0].place
  const start = [first.latitude + 0.0012, first.longitude + 0.0008] // ~150 m away, inside the mapped centre
  const browser = await chromium.launch({ channel: 'msedge', args: ['--enable-unsafe-swiftshader'] })
  const errors = []
  try {
    for (const [width, height, lang] of [[1280, 860, 'en'], [390, 844, 'sq']]) {
      const en = lang === 'en'
      const names = (await (await fetch(`${base}/api/v1/public/tours/${CITY}?lang=${lang}`)).json()).stop_list
      const nameOf = (position) => names.find((s) => s.position === position).name
      const context = await browser.newContext({
        viewport: { width, height },
        isMobile: width < 500,
        hasTouch: width < 500,
        permissions: ['geolocation'],
        geolocation: { latitude: start[0], longitude: start[1], accuracy: 8 },
      })
      const page = await context.newPage()
      page.setDefaultTimeout(20000)
      page.on('pageerror', (e) => errors.push(`${width}: ${e.message}`))
      const routeRequests = []
      page.on('request', (r) => r.url().includes('/public/routes/walking') && routeRequests.push(r.url()))

      await page.goto(`${base}/${lang}/tours/${CITY}`)
      await page.getByTestId('walk-leg').first().waitFor()
      assert.match(await page.getByTestId('walk-leg').first().innerText(), en ? /along mapped streets/ : /rrugët e hartuara/)
      await page.getByRole('link', { name: en ? 'Start walking navigation' : 'Nis navigimin në këmbë' }).click()
      await page.waitForURL(`**/tours/${CITY}/navigate`)
      assert.equal(routeRequests.length, 0, 'no location or route request before the visitor starts')
      await page.getByRole('button', { name: en ? 'Use my location and start' : 'Përdor vendndodhjen time dhe nis' }).click()
      await page.getByTestId('nav-instruction').waitFor()
      await page.locator('path.sn-walk-route').first().waitFor()
      await page.screenshot({ path: path.join(shots, `navigating-${width}.png`) })
      console.log(`PASS ${lang} ${width}px: navigation starts on request: "${await page.getByTestId('nav-instruction').innerText()}"`)

      // Leave the route (two precise fixes ~120 m to the side, after the 10 s re-route guard): a new route.
      await page.waitForTimeout(10500)
      const off = [start[0] - 0.0011, start[1] + 0.0012]
      for (let i = 0; i < 3; i++) {
        await context.setGeolocation({ latitude: off[0] + i * 0.00001, longitude: off[1], accuracy: 8 })
        await page.waitForTimeout(1200)
      }
      await page.getByTestId('nav-instruction').waitFor()
      assert.ok(routeRequests.length >= 2, `re-routed after leaving the route (${routeRequests.length} requests)`)
      assert.match(routeRequests.at(-1), new RegExp(`from=${off[0].toFixed(4)}`))
      console.log(`PASS ${lang} ${width}px: left the route → recalculated from the new position`)

      await context.setGeolocation({ latitude: first.latitude, longitude: first.longitude, accuracy: 5 })
      await page.getByText(en ? `You have arrived at ${nameOf(located[0].position)}` : `Arritët te ${nameOf(located[0].position)}`).waitFor()
      await page.screenshot({ path: path.join(shots, `arrived-${width}.png`) })
      await page.getByRole('button', { name: en ? `Continue to stop ${located[1].position}` : `Vazhdo te ndalesa ${located[1].position}` }).click()
      const nextTitle = en ? `To stop ${located[1].position}: ` : `Te ndalesa ${located[1].position}: `
      await page.getByRole('heading', { level: 1, name: nextTitle + nameOf(located[1].position), exact: true }).waitFor()
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)
      assert.ok(overflow <= 1, `no sideways scrolling at ${width}`)
      console.log(`PASS ${lang} ${width}px: arrival detected, continued to stop ${located[1].position}`)

      // The map draws the tour's routed legs while the tour is open (2D map).
      await page.goto(`${base}/${lang}/map?tour=${CITY}`)
      await page.locator('path.sn-walk-route').first().waitFor()
      console.log(`PASS ${lang} ${width}px: tour walking route drawn on the map`)
      await context.close()
    }
  } finally {
    await browser.close()
  }
  assert.deepEqual(errors, [])
  console.log('Walking navigation browser check passed; screenshots in tmp/navigation')
})().catch((error) => {
  console.error(error)
  process.exit(1)
})
