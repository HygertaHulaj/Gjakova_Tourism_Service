// Read-only check of the single development address (http://localhost:5180): visitor journey in both languages
// at phone/tablet/desktop widths, the QR link, and the business sign-in under both local host names.
// Usage: node tests/browser/single-address.cjs <qr-code>
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const { chromium } = require('playwright')

const base = 'http://localhost:5180'
const qr = process.argv[2]
const MUSEUM = 'muzeu-etnografik-gjakove'
const shots = path.join(__dirname, '..', '..', 'tmp', 'single-address')
fs.mkdirSync(shots, { recursive: true })

;(async () => {
  const browser = await chromium.launch({ channel: 'msedge', args: ['--enable-unsafe-swiftshader'] })
  const errors = []
  try {
    for (const [width, height, lang] of [[1280, 860, 'en'], [768, 1024, 'en'], [390, 844, 'sq']]) {
      const en = lang === 'en'
      // Emulated GPS ~150 m from the Clock Tower (inside the mapped centre), used only after the visitor presses start.
      const context = await browser.newContext({
        viewport: { width, height },
        hasTouch: width < 500,
        isMobile: width < 500,
        permissions: ['geolocation'],
        geolocation: { latitude: 42.3817, longitude: 20.4289, accuracy: 8 },
      })
      const page = await context.newPage()
      page.setDefaultTimeout(20000)
      page.on('pageerror', (e) => errors.push(`${width}: ${e.message}`))
      const museumName = en ? 'Ethnographic Museum of Gjakova' : 'Muzeu Etnografik i Gjakovës'

      await page.goto(`${base}/${lang}/map?view=city`)
      await page.locator('.maplibregl-canvas').waitFor()
      await page.getByRole('button', { name: en ? 'City Tour: Discover the Heart of Gjakova' : 'Turi i qytetit: Zbulo zemrën e Gjakovës' }).first().click()
      // The published official City Tour drives the map tour (official numbering, 7 stops).
      await page.getByText(en ? 'Stop 1 of 7' : 'Ndalesa 1 nga 7').waitFor()
      await page.waitForTimeout(1200)
      await page.screenshot({ path: path.join(shots, `tour-${width}.png`) })

      // Guided tours: the approved City Tour with its official schedule.
      await page.goto(`${base}/${lang}/tours`)
      await page
        .getByRole('link', { name: en ? 'City Tour: Discover the Heart of Gjakova' : 'Turi i qytetit: Zbulo zemrën e Gjakovës' })
        .click()
      await page.waitForURL('**/tours/zbulo-zemren-e-gjakoves')
      await page.getByText('0:00 – 0:15').first().waitFor()
      await page.getByText(en ? '5 min to move on to the next stop' : '5 min për të kaluar te ndalesa tjetër').waitFor()
      await page.screenshot({ path: path.join(shots, `city-tour-${width}.png`), fullPage: true })

      // Walking legs along mapped streets, and physical navigation as its own mode.
      await page.getByTestId('walk-leg').first().waitFor()
      await page.getByRole('link', { name: en ? 'Start walking navigation' : 'Nis navigimin në këmbë' }).click()
      await page.waitForURL('**/tours/zbulo-zemren-e-gjakoves/navigate')
      await page.getByRole('button', { name: en ? 'Use my location and start' : 'Përdor vendndodhjen time dhe nis' }).click()
      await page.getByTestId('nav-instruction').waitFor()
      await page.locator('path.sn-walk-route').first().waitFor()
      await page.screenshot({ path: path.join(shots, `navigation-${width}.png`) })

      await page.goto(`${base}/${lang}/places/${MUSEUM}/heritage`)
      await page.getByRole('heading', { level: 1, name: museumName }).waitFor()
      assert.ok((await page.getByRole('tab').count()) >= 4, 'museum collections')
      await page.screenshot({ path: path.join(shots, `museum-${width}.png`), fullPage: true })

      if (qr) {
        await page.goto(`${base}/q/${qr}`)
        await page.waitForURL(`**/${lang}/places/${MUSEUM}`)
      }
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)
      assert.ok(overflow <= 1, `no sideways scrolling at ${width}`)
      await context.close()
      console.log(`PASS ${lang} ${width}px: 3D map, official City Tour on the map, its tour page and walking navigation, museum story${qr ? ', QR link' : ''}`)
    }
    for (const host of ['http://localhost:5180', 'http://127.0.0.1:5180']) {
      const page = await browser.newPage()
      await page.goto(`${host}/sq/business/login`).catch(() => page.goto(`${host}/sq/business`))
      const status = await page.evaluate(async () => {
        const r = await fetch('/api/v1/owner/auth/login', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ email: 'nobody@example.invalid', password: 'not-a-real-password-1' }),
        })
        return [r.status, (await r.json()).error?.code]
      })
      assert.notEqual(status[1], 'invalid_origin', `${host} must not give the origin error`)
      console.log(`PASS business sign-in reachable at ${host} (test login answered ${status[0]} ${status[1]})`)
      await page.close()
    }
  } finally {
    await browser.close()
  }
  assert.deepEqual(errors, [])
  console.log('All checks passed at one address. Screenshots: tmp/single-address')
})().catch((error) => {
  console.error(error)
  process.exit(1)
})
