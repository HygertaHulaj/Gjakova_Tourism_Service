// Scouts the pages for the full demo: screenshots + visible button/link labels. node tests/browser/demo-scout.cjs <lang>
const fs = require('node:fs')
const path = require('node:path')
const { chromium } = require('playwright')
const base = 'http://localhost:5180'
const lang = process.argv[2] ?? 'en'
const out = path.join(__dirname, '..', '..', 'tmp', 'demo-scout')
fs.mkdirSync(out, { recursive: true })
;(async () => {
  const browser = await chromium.launch({ channel: 'msedge' })
  const page = await browser.newPage({ viewport: { width: 1280, height: 720 } })
  const labels = async (name) => {
    const t = await page.evaluate(() =>
      [...document.querySelectorAll('main button, main a, main h1, main h2, main [role=tab], main input, main label')]
        .map((e) => (e.tagName + ':' + (e.getAttribute('aria-label') || e.textContent || e.getAttribute('placeholder') || '').trim().replace(/\s+/g, ' ')).slice(0, 70))
        .filter((s) => s.length > 3),
    )
    console.log(`== ${name}\n` + [...new Set(t)].slice(0, 45).join(' | '))
    await page.screenshot({ path: path.join(out, `${lang}-${name}.png`) })
  }
  for (const [name, url] of [
    ['explore', `/${lang}/explore`], ['events', `/${lang}/events`], ['festival', `/${lang}/festivals/ditet-e-nentorit`],
    ['ask', `/${lang}/ask`], ['place', `/${lang}/places/kulla-e-sahatit`], ['plan', `/${lang}/plan`],
    ['owner-login', `/${lang}/business/login`], ['admin-login', `/admin/login`],
  ]) {
    await page.goto(base + url, { waitUntil: 'networkidle' })
    await page.waitForTimeout(600)
    await labels(name)
  }
  // owner
  await page.goto(`${base}/${lang}/business/login`, { waitUntil: 'networkidle' })
  await page.locator('input[type=email]').fill('hygertahulaj03@gmail.com')
  await page.locator('input[type=password]').fill('Password123123123')
  await page.locator('form button[type=submit]').click()
  await page.waitForTimeout(2500)
  await labels('owner-dashboard')
  // admin
  await page.goto(`${base}/admin/login`, { waitUntil: 'networkidle' })
  await page.locator('input[type=email]').fill('dev.admin@stacknova.test')
  await page.locator('input[type=password]').fill('Password123123123')
  await page.locator('form button[type=submit]').click()
  await page.waitForTimeout(2500)
  for (const [name, url] of [
    ['admin-dash', '/admin'], ['admin-places', '/admin/places'], ['admin-business', '/admin/business-requests'],
    ['admin-events', '/admin/events'], ['admin-tours', '/admin/tours'], ['admin-review', '/admin/content-review'],
    ['admin-qr', '/admin/qr'], ['admin-staff', '/admin/staff'], ['admin-activity', '/admin/activity'], ['admin-knowledge', '/admin/knowledge'],
  ]) {
    await page.goto(base + url, { waitUntil: 'networkidle' })
    await page.waitForTimeout(900)
    await labels(name)
  }
  await browser.close()
})()
