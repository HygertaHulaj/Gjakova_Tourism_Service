// Official guided tours on the ISOLATED rehearsal stack (localhost:5183, disposable database): import, four-eyes
// publication, staff editor, tours list, tour page and virtual tour on the map at desktop and phone widths.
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
const shots = path.join(__dirname, '..', '..', 'tmp', 'tours')
fs.mkdirSync(shots, { recursive: true })
const project = ['compose', '-f', 'docker-compose.yml', '-f', 'docker-compose.dev.yml', '-f', 'docker-compose.test.yml',
  '-f', 'docker-compose.rehearsal.yml', '-p', 'stacknova-rehearsal']
const CITY = 'zbulo-zemren-e-gjakoves'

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
  const headers = { 'X-CSRF-Token': (await login.json()).csrf_token }
  return { api, post: (url, data) => api.post(url, { data, headers }) }
}

;(async () => {
  docker(['exec', '-T', '-e', 'STACKNOVA_BROWSER_RUN', '-e', 'STACKNOVA_BROWSER_PASSWORD', 'backend', 'python',
    '/dev-tools/with_database.py', 'python', '-c', "import runpy; runpy.run_path('/dev-tools/demo_lab.py', run_name='__main__')"])
  const editor = await staff('lab-editor')
  const reviewer = await staff('lab-reviewer')
  // Publish the four pilot places (demo data on this disposable stack) through the normal workflow.
  const places = (await (await editor.api.get('/api/v1/admin/places?size=100')).json()).items
  const pilot = ['xhamia-e-hadumit', 'carshia-e-madhe', 'kulla-e-sahatit', 'muzeu-etnografik-gjakove']
  for (const p of places.filter((x) => x.status === 'draft' && pilot.includes(x.slug))) {
    assert.equal((await editor.post(`/api/v1/admin/places/${p.id}/submit`)).status(), 200, p.slug)
    assert.equal((await reviewer.post(`/api/v1/admin/places/${p.id}/approve`)).status(), 200, p.slug)
  }
  const report = docker(['exec', '-T', 'backend', 'python', '/dev-tools/with_database.py', 'python', '-m',
    'app.scripts.import_municipal', '--as', email('lab-editor'), '--approver', email('lab-reviewer'),
    '--source-dir', '/municipal-sources/2026-11-25'])
  assert.match(report, /Official tours created as drafts: 2/)
  assert.equal((await fetch(`${base}/api/v1/public/tours/${CITY}`)).status, 404)

  const tours = await (await editor.api.get('/api/v1/admin/tours')).json()
  const city = tours.find((x) => x.slug === CITY)
  let detail = await (await editor.api.get(`/api/v1/admin/tours/${city.id}`)).json()
  const submitted = await editor.post(`/api/v1/admin/tours/${city.id}/submit`, { revision: detail.revision })
  assert.equal(submitted.status(), 200, await submitted.text())
  detail = await submitted.json()
  const self = await editor.post(`/api/v1/admin/tours/${city.id}/approve`, { revision: detail.revision })
  assert.ok(self.status() >= 400, 'the editor cannot approve')
  const approved = await reviewer.post(`/api/v1/admin/tours/${city.id}/approve`, { revision: detail.revision })
  assert.equal(approved.status(), 200, await approved.text())
  console.log('PASS import, submit, refused self-approval, approval by a second person')

  const browser = await chromium.launch({ channel: process.env.STACKNOVA_BROWSER_CHANNEL || 'msedge', args: ['--enable-unsafe-swiftshader'] })
  const errors = []
  try {
    const desk = await browser.newPage({ viewport: { width: 1280, height: 900 } })
    desk.on('pageerror', (e) => errors.push('admin: ' + e.message))
    await desk.goto(base + '/admin/login')
    await desk.getByLabel('Email').fill(email('lab-editor'))
    await desk.getByLabel('Password').fill(password)
    await desk.getByRole('button', { name: 'Sign in' }).click()
    await desk.waitForURL((url) => url.pathname.startsWith('/admin') && url.pathname !== '/admin/login')
    await desk.goto(base + '/admin/tours')
    await desk.getByRole('button', { name: /Cultural Tour|Turi kulturor/ }).first().click()
    await desk.getByText('Stop 14', { exact: true }).waitFor()
    await desk.screenshot({ path: path.join(shots, 'admin-tours-1280.png'), fullPage: true })
    console.log('PASS staff tour editor shows all 14 Cultural Tour stops')
    await desk.close()

    for (const [width, height, lang] of [[1280, 860, 'en'], [390, 844, 'sq']]) {
      const en = lang === 'en'
      const page = await browser.newPage({ viewport: { width, height }, hasTouch: width < 500, isMobile: width < 500 })
      page.setDefaultTimeout(20000)
      page.on('pageerror', (e) => errors.push(`${width}: ${e.message}`))
      await page.goto(`${base}/${lang}/tours`)
      await page.getByRole('link', { name: en ? 'City Tour: Discover the Heart of Gjakova' : 'Turi i qytetit: Zbulo zemrën e Gjakovës' }).click()
      await page.waitForURL(`**/tours/${CITY}`)
      await page.getByText(en ? '0:00 – 0:15' : '0:00 – 0:15').first().waitFor()
      await page.getByText(en ? '5 min to move on to the next stop' : '5 min për të kaluar te ndalesa tjetër').waitFor()
      assert.equal(await page.getByText(en ? /still completing the information/ : /ende po e plotëson/).count(), 4)
      await page.screenshot({ path: path.join(shots, `tour-${width}.png`), fullPage: true })
      await page.getByRole('button', { name: en ? 'Next stop' : 'Ndalesa tjetër' }).click()
      await page.getByText(en ? 'Stop 2 of 7' : 'Ndalesa 2 nga 7').waitFor()
      await page.getByRole('button', { name: en ? 'Continue virtual tour' : 'Vazhdo turin virtual' }).click()
      await page.waitForURL(`**tour=${CITY}*`)
      await page.waitForURL('**place=xhamia-e-hadumit*') // stop 2 has no place yet: the next stop with one
      await page.getByRole('heading', { name: en ? 'City Tour: Discover the Heart of Gjakova' : 'Turi i qytetit: Zbulo zemrën e Gjakovës' }).waitFor()
      await page.getByRole('link', { name: en ? 'Full itinerary (7 stops)' : 'Itinerari i plotë (7 ndalesa)' }).waitFor()
      // The map panel uses the official numbering (Hadum Mosque is stop 3 of the 7 official stops).
      await page.getByText(en ? 'Stop 3 of 7' : 'Ndalesa 3 nga 7').waitFor()
      await page.waitForTimeout(1200)
      await page.screenshot({ path: path.join(shots, `map-tour-${width}.png`) })
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)
      assert.ok(overflow <= 1, `no sideways scrolling at ${width}`)
      await page.close()
      console.log(`PASS tours list, tour page, progress and virtual tour on the map ${lang} ${width}px`)
    }
  } finally {
    await browser.close()
  }
  assert.deepEqual(errors, [])
  console.log('Guided tours browser check passed; screenshots in tmp/tours')
})().catch((error) => {
  console.error(error)
  process.exit(1)
})
