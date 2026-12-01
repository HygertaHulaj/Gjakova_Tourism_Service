// Clean Albanian screenshots of the live app for the presentation deck (no captions, no cursor). Read-only apart from
// a staff sign-in. $env:STACKNOVA_DEMO_STAFF_PASSWORD = '…'; node tests/browser/deck-shots.cjs [base-url]
// Output: tmp/deck-shots/*.png
const fs = require('node:fs')
const path = require('node:path')
const { chromium } = require('playwright')

const base = process.argv[2] ?? 'http://localhost:5180'
const out = path.join(__dirname, '..', '..', 'tmp', 'deck-shots')
const TOUR = 'zbulo-zemren-e-gjakoves'
fs.mkdirSync(out, { recursive: true })
const ready3d = (page) =>
  page.waitForFunction(() => document.querySelector('.sn-city')?.getAttribute('aria-busy') === 'false', null, { timeout: 45000 })

;(async () => {
  const browser = await chromium.launch({ channel: 'msedge', headless: false })
  const desk = await browser.newContext({ viewport: { width: 1600, height: 900 }, locale: 'sq-AL' })
  await desk.addInitScript(() => {
    try {
      localStorage.setItem('stacknova.walk.hint.v1', 'seen')
    } catch {}
  })
  const page = await desk.newPage()
  page.setDefaultTimeout(45000)
  const shot = async (name) => {
    await page.waitForTimeout(900)
    await page.screenshot({ path: path.join(out, `${name}.png`) })
    console.log('saved', name)
  }

  await page.goto(`${base}/sq`)
  await shot('home')
  await page.goto(`${base}/sq/tours/${TOUR}`)
  await shot('tour')
  await page.goto(`${base}/sq/map?view=city&tour=${TOUR}`)
  await ready3d(page)
  await page.waitForTimeout(3500)
  await shot('map3d')
  await page.getByTestId('tour-walk').click()
  await page.getByTestId('street-walk').waitFor()
  await page.getByTestId('walk-speed').selectOption('fast')
  await page.getByTestId('walk-play').click()
  await page.waitForTimeout(6000)
  await page.getByTestId('walk-play').click()
  await shot('streetwalk')
  await page.goto(`${base}/sq/map?view=city&place=shpellat-e-kusarit`)
  await ready3d(page)
  await page.waitForTimeout(5000)
  await shot('kusar')
  await page.goto(`${base}/sq/places/muzeu-etnografik-gjakove/heritage`)
  await shot('museum')
  await page.goto(`${base}/sq/plan?minutes=180`)
  const tomorrow = new Date(Date.now() + 86400000).toISOString().slice(0, 10)
  await page.locator('input[type="radio"][value="later"]').check()
  await page.locator('input[type="datetime-local"]').fill(`${tomorrow}T10:00`)
  await page.getByRole('button', { name: /Planifiko/ }).first().click()
  await page.waitForTimeout(2500)
  await shot('planner')

  const password = process.env.STACKNOVA_DEMO_STAFF_PASSWORD
  if (password) {
    await page.goto(`${base}/admin/login`)
    await page.getByLabel(/^(Email|Email-i)$/).fill('approver.dev@stacknova.test')
    await page.getByLabel(/^(Password|Fjalëkalimi)$/).fill(password)
    await page.getByRole('button', { name: /^(Sign in|Hyr)$/ }).click()
    await page.waitForURL((u) => u.pathname.startsWith('/admin') && u.pathname !== '/admin/login')
    await shot('admin-dashboard')
    await page.goto(`${base}/admin/business-requests`)
    await shot('admin-business')
    await page.goto(`${base}/admin/qr`)
    await shot('admin-qr')
  }
  await desk.close()

  // Phone views.
  const phone = await browser.newContext({
    viewport: { width: 390, height: 844 },
    deviceScaleFactor: 2,
    isMobile: true,
    hasTouch: true,
    locale: 'sq-AL',
    permissions: ['geolocation'],
    geolocation: { latitude: 42.3817, longitude: 20.4289, accuracy: 8 },
  })
  const mobile = await phone.newPage()
  mobile.setDefaultTimeout(45000)
  await mobile.goto(`${base}/sq`)
  await mobile.waitForTimeout(900)
  await mobile.screenshot({ path: path.join(out, 'phone-home.png') })
  await mobile.goto(`${base}/sq/tours/${TOUR}/navigate`)
  await mobile.getByRole('button', { name: 'Përdor vendndodhjen time dhe nis' }).click()
  await mobile.getByTestId('nav-instruction').waitFor()
  await mobile.locator('[data-testid="nav-panel"]').evaluate((el) => {
    el.scrollIntoView({ block: 'start' })
    window.scrollBy(0, -80)
  })
  await mobile.waitForTimeout(1500)
  await mobile.screenshot({ path: path.join(out, 'phone-navigate.png') })
  await mobile.goto(`${base}/q/h7jc5vs8`)
  await mobile.waitForURL('**/places/muzeu-etnografik-gjakove')
  await mobile.waitForTimeout(900)
  await mobile.screenshot({ path: path.join(out, 'phone-qr-place.png') })
  console.log('saved phone views')
  await browser.close()
})().catch((error) => {
  console.error(error)
  process.exit(1)
})
