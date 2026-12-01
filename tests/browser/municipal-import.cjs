// Municipal import (25 Nov 2026) on the ISOLATED rehearsal stack (localhost:5183, disposable database):
// import as editor, review items in the staff page, rights confirmation, editor -> reviewer publication, and the
// fullscreen gallery at phone and desktop widths. Never touches the development database on 5180.
const assert = require('node:assert/strict')
const { execFileSync } = require('node:child_process')
const { randomBytes } = require('node:crypto')
const fs = require('node:fs')
const path = require('node:path')
const { chromium, request } = require('playwright')

const base = 'http://localhost:5183'
const run = randomBytes(6).toString('hex')
const password = `Local-Test-${randomBytes(20).toString('hex')}`
const email = (name) => `${name}-${run}@example.invalid`
const shots = path.join(__dirname, '..', '..', 'tmp', 'municipal-import')
fs.mkdirSync(shots, { recursive: true })
const project = ['compose', '-f', 'docker-compose.yml', '-f', 'docker-compose.dev.yml', '-f', 'docker-compose.test.yml',
  '-f', 'docker-compose.rehearsal.yml', '-p', 'stacknova-rehearsal']

function docker(args) {
  return execFileSync('docker', [...project, ...args], {
    env: { ...process.env, STACKNOVA_BROWSER_RUN: run, STACKNOVA_BROWSER_PASSWORD: password, MSYS_NO_PATHCONV: '1' },
    encoding: 'utf8',
    stdio: ['ignore', 'pipe', 'pipe'],
  }).trim()
}
async function staff(name) {
  const api = await request.newContext({ baseURL: base })
  const login = await api.post('/api/v1/admin/auth/login', { data: { email: email(name), password } })
  assert.equal(login.status(), 200, await login.text())
  const csrf = (await login.json()).csrf_token
  const headers = { 'X-CSRF-Token': csrf }
  return {
    api,
    post: (url, data) => api.post(url, { data, headers }),
    patch: (url, data) => api.patch(url, { data, headers }),
  }
}

;(async () => {
  docker(['exec', '-T', '-e', 'STACKNOVA_BROWSER_RUN', '-e', 'STACKNOVA_BROWSER_PASSWORD', 'backend', 'python',
    '/dev-tools/with_database.py', 'python', '-c', "import runpy; runpy.run_path('/dev-tools/demo_lab.py', run_name='__main__')"])
  const importArgs = ['exec', '-T', 'backend', 'python', '/dev-tools/with_database.py', 'python', '-m',
    'app.scripts.import_municipal', '--as', email('lab-editor'), '--approver', email('lab-reviewer'),
    '--source-dir', '/municipal-sources/2026-11-25']
  const first = docker(importArgs)
  assert.match(first, /Places created as drafts: 3/)
  assert.match(first, /Photos imported \(rights NOT confirmed\): 13/)
  const second = docker(importArgs)
  assert.match(second, /Photos already present: 13/)
  assert.match(second, /Review items created: 0/)
  console.log('PASS import (3 drafts, 13 photos) and idempotent re-run')

  const editor = await staff('lab-editor')
  const reviewer = await staff('lab-reviewer')
  const places = (await (await editor.api.get('/api/v1/admin/places?size=100')).json()).items
  const caves = places.find((p) => p.slug === 'shpellat-e-kusarit')
  assert.ok(caves, 'Kusar caves draft exists')
  assert.equal((await fetch(`${base}/api/v1/public/places/shpellat-e-kusarit?lang=en`)).status, 404)
  const detail = await (await editor.api.get(`/api/v1/admin/places/${caves.id}`)).json()
  const photos = detail.media.filter((m) => m.kind === 'image')
  assert.equal(photos.length, 4)
  assert.ok(photos.every((m) => !m.rights_confirmed))
  // A reviewer has confirmed the municipality's permission (simulated here); the editor records it, then submits.
  for (const m of photos) assert.equal((await editor.patch(`/api/v1/admin/media/${m.id}`, { rights_confirmed: true })).status(), 200)
  assert.equal((await editor.post(`/api/v1/admin/places/${caves.id}/submit`)).status(), 200)
  assert.equal((await reviewer.post(`/api/v1/admin/places/${caves.id}/approve`)).status(), 200)
  const published = await (await fetch(`${base}/api/v1/public/places/shpellat-e-kusarit?lang=en`)).json()
  assert.equal(published.images.length, 4)
  assert.equal(published.opening_hours.mode, 'open_access')
  console.log('PASS rights-gated photos and editor -> reviewer publication')

  const browser = await chromium.launch({ channel: process.env.STACKNOVA_BROWSER_CHANNEL || 'msedge' })
  const errors = []
  try {
    const desk = await browser.newPage({ viewport: { width: 1280, height: 900 } })
    desk.on('pageerror', (e) => errors.push('admin: ' + e.message))
    await desk.goto(base + '/admin/login')
    await desk.getByLabel('Email').fill(email('lab-reviewer'))
    await desk.getByLabel('Password').fill(password)
    await desk.getByRole('button', { name: 'Sign in' }).click()
    await desk.waitForURL((url) => url.pathname.startsWith('/admin') && url.pathname !== '/admin/login')
    await desk.goto(base + '/admin/content-review')
    await desk.getByRole('heading', { name: 'Municipal sources and review' }).waitFor()
    await desk.getByText('Construction date', { exact: false }).first().waitFor()
    await desk.screenshot({ path: path.join(shots, 'admin-review-1280.png'), fullPage: true })
    const before = await desk.getByRole('button', { name: 'Mark resolved' }).count()
    await desk.getByRole('button', { name: 'Mark resolved' }).first().click()
    await desk.getByText('Marked as resolved.').waitFor()
    // The list reloads after the confirmation; wait for the resolved item to leave the open list.
    await desk.waitForFunction(
      (expected) => [...document.querySelectorAll('button')].filter((b) => b.textContent.trim() === 'Mark resolved').length === expected,
      before - 1,
    )
    console.log('PASS staff review page lists discrepancies and resolves an item')
    await desk.close()

    for (const [width, height, lang] of [[1280, 860, 'en'], [390, 844, 'sq']]) {
      const page = await browser.newPage({ viewport: { width, height }, hasTouch: width < 500, isMobile: width < 500 })
      page.on('pageerror', (e) => errors.push(`${width}: ${e.message}`))
      await page.goto(`${base}/${lang}/places/shpellat-e-kusarit`)
      await page.getByRole('heading', { level: 1, name: lang === 'en' ? 'Kusar Caves' : 'Shpellat e Kusarit' }).waitFor()
      await page.getByText(lang === 'en' ? 'Open access, no set opening hours' : 'E hapur, pa orar të caktuar').first().waitFor()
      await page.screenshot({ path: path.join(shots, `place-${width}.png`), fullPage: true })
      await page.locator('figure button').first().click()
      const dialog = page.getByRole('dialog')
      await dialog.getByText(lang === 'en' ? 'Photo 1 of 4' : 'Foto 1 nga 4').waitFor()
      await page.keyboard.press('ArrowRight')
      await dialog.getByText(lang === 'en' ? 'Photo 2 of 4' : 'Foto 2 nga 4').waitFor()
      await page.waitForTimeout(400)
      await page.screenshot({ path: path.join(shots, `gallery-${width}.png`) })
      await page.keyboard.press('Escape')
      assert.equal(await page.getByRole('dialog').count(), 0)
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)
      assert.ok(overflow <= 1, `no sideways scrolling at ${width}`)
      await page.close()
      console.log(`PASS place page and fullscreen gallery ${lang} ${width}px`)
    }
  } finally {
    await browser.close()
  }
  assert.deepEqual(errors, [])
  console.log('Municipal import browser check passed; screenshots in tmp/municipal-import')
})().catch((error) => {
  console.error(error)
  process.exit(1)
})
