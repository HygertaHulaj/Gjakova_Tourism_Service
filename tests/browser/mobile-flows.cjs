// Mobile interaction test: taps through every visitor, owner and staff flow on a phone viewport and reports
// what fails. Does not create, approve or delete data.
//   $env:STACKNOVA_DEMO_STAFF_PASSWORD='...'; node tests/browser/mobile-flows.cjs [width=375] [lang=en]
const fs = require('node:fs')
const path = require('node:path')
const { chromium } = require('playwright')

const base = process.env.STACKNOVA_BASE ?? 'http://localhost:5180'
const PASS = process.env.STACKNOVA_DEMO_STAFF_PASSWORD
const OWNER_EMAIL = process.env.STACKNOVA_OWNER_EMAIL ?? 'hygertahulaj03@gmail.com'
const OWNER_PASS = process.env.STACKNOVA_DEMO_OWNER_PASSWORD ?? PASS
const W = Number(process.argv[2] ?? 375)
const L = process.argv[3] ?? 'en'
const out = path.join(__dirname, '..', '..', 'tmp', 'mobile-flows')
fs.mkdirSync(out, { recursive: true })
const en = L === 'en'
const T = (a, b) => (en ? a : b)

;(async () => {
  const browser = await chromium.launch({ channel: 'msedge' })
  const ctx = await browser.newContext({
    viewport: { width: W, height: Math.round(W * 2.16) }, isMobile: true, hasTouch: true, deviceScaleFactor: 2,
    geolocation: { latitude: 42.3836, longitude: 20.4306 }, permissions: ['geolocation'], locale: en ? 'en-GB' : 'sq-AL',
  })
  const page = await ctx.newPage()
  const errs = []
  page.on('pageerror', (e) => errs.push('PAGEERROR ' + e.message.slice(0, 200)))
  page.on('console', (m) => {
    if (m.type() === 'error' && !/401|Failed to load resource.*404/.test(m.text())) errs.push(m.text().slice(0, 200))
  })
  const results = []
  let n = 0
  const step = async (name, fn) => {
    errs.length = 0
    n += 1
    try {
      await fn()
      await page.waitForTimeout(350)
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)
      const issues = [...errs]
      if (overflow > 0) issues.push(`horizontal overflow ${overflow}px`)
      results.push({ name, ok: !issues.length, issues })
      console.log(`${issues.length ? 'WARN' : ' ok '} ${name}${issues.length ? ' :: ' + issues.join(' | ') : ''}`)
    } catch (e) {
      results.push({ name, ok: false, issues: [e.message.split('\n')[0]] })
      console.log(`FAIL ${name} :: ${e.message.split('\n')[0].slice(0, 220)}`)
      await page.screenshot({ path: path.join(out, `${W}-${L}-fail-${String(n).padStart(2, '0')}.png`) }).catch(() => {})
    }
  }
  const go = (u) => page.goto(base + u, { waitUntil: 'domcontentloaded' }).then(() => page.waitForLoadState('networkidle', { timeout: 8000 }).catch(() => {}))
  const tap = (loc) => loc.first().tap({ timeout: 6000 })
  const expectUrl = async (re) => {
    await page.waitForURL(re, { timeout: 8000 })
  }
  const visible = async (loc, ms = 6000) => loc.first().waitFor({ state: 'visible', timeout: ms })
  const shot = (name) => page.screenshot({ path: path.join(out, `${W}-${L}-${name}.png`) })
  const main = page.locator('main')
  const nav = page.locator('nav').filter({ has: page.getByRole('link', { name: T('Plan a visit', 'Planifiko vizitën') }) }).last()

  // ---------------------------------------------------------------- Visitor
  await step('home loads', async () => { await go(`/${L}`); await visible(page.locator('h1')) })
  await step('language switch to other and back', async () => {
    await tap(page.locator(`header button[lang="${en ? 'sq' : 'en'}"]`))
    await expectUrl(new RegExp(`/${en ? 'sq' : 'en'}`))
    await tap(page.locator(`header button[lang="${L}"]`))
    await expectUrl(new RegExp(`/${L}`))
  })
  await step('hero: start exploring', async () => { await tap(main.getByRole('link', { name: T('Start exploring', 'Fillo eksplorimin') })); await expectUrl(/explore/) })
  await step('hero: open the map', async () => { await go(`/${L}`); await tap(main.getByRole('link', { name: T('Open the map', 'Hap hartën') })); await expectUrl(/\/map/) })
  await step('hero: guided tours', async () => { await go(`/${L}`); await tap(main.getByRole('link', { name: T('Guided tours', 'Ture me udhëzues') })); await expectUrl(/\/tours/) })
  await step('home: experience cards', async () => {
    await go(`/${L}`)
    await tap(main.getByRole('link', { name: T(/See the itinerary/, /Shihni itinerarin/) }))
    await expectUrl(/\/tours\//)
  })
  await step('home: category row opens filtered explore', async () => {
    await go(`/${L}`)
    await tap(main.getByRole('link', { name: T(/^Museums\s*\d*$/, /^Muze\s*\d*$/) }))
    await expectUrl(/explore/)
  })
  for (const [label, re] of [[T('Explore', 'Eksploro'), /explore/], [T('Events', 'Ngjarje'), /events/], [T('Map', 'Harta'), /\/map/], [T('Plan a visit', 'Planifiko vizitën'), /\/plan/], [T('Ask', 'Pyetni'), /\/ask/]]) {
    await step(`bottom nav: ${label}`, async () => { await tap(nav.getByRole('link', { name: label, exact: true })); await expectUrl(re) })
  }

  await step('explore: search', async () => {
    await go(`/${L}/explore`)
    await main.getByRole('searchbox').first().fill(T('Clock', 'Sahat')).catch(async () => main.locator('input').first().fill(T('Clock', 'Sahat')))
    await tap(main.getByRole('button', { name: T('Search', 'Kërko'), exact: true }))
    await visible(main.getByRole('heading', { name: T('Clock Tower', 'Kulla e Sahatit') }))
  })
  await step('explore: type & category chips', async () => {
    await go(`/${L}/explore`)
    for (const name of [T('Attractions', 'Vende turistike'), T('Local businesses', 'Biznese lokale'), T('All locations', 'Të gjitha vendndodhjet')]) await tap(main.getByRole('button', { name }))
    await tap(main.getByRole('button', { name: T(/^Museums/, /^Muze/) }))
    await visible(main.getByText(T('Ethnographic Museum of Gjakova', 'Muzeu Etnografik i Gjakovës')))
    await shot('explore-filtered')
  })
  await step('explore: open a place card', async () => {
    await tap(main.getByRole('link', { name: T(/Ethnographic Museum/, /Muzeu Etnografik/) }))
    await expectUrl(/places\//)
  })

  await step('place: add/remove itinerary', async () => {
    await go(`/${L}/places/kulla-e-sahatit`)
    const b = main.getByRole('button', { name: T(/itinerary/i, /itinerar/i) }).first()
    await b.tap(); await page.waitForTimeout(400); await b.tap()
  })
  await step('place: show on the map', async () => {
    await tap(main.getByRole('link', { name: T('Show on the map', 'Shfaq në hartë') }).or(main.getByRole('button', { name: T('Show on the map', 'Shfaq në hartë') })))
    await expectUrl(/\/map/)
    await page.waitForTimeout(1500)
    await shot('place-on-map')
  })
  await step('place: nearby link', async () => {
    await go(`/${L}/places/kulla-e-sahatit`)
    await tap(main.getByRole('link', { name: T(/Grand Bazaar/, /Çarshia e Madhe/) }))
    await expectUrl(/carshia-e-madhe/)
  })

  await step('events: filters and show map', async () => {
    await go(`/${L}/events`)
    await main.locator('select').first().selectOption({ index: 1 })
    await main.locator('select').first().selectOption({ index: 0 })
    await main.locator('input[type=date]').first().fill('2026-12-01')
    await tap(main.getByRole('button', { name: T(/Show map/, /Shfaq hartën|Trego hartën/) }))
    await page.waitForTimeout(1200)
    await shot('events-map')
  })
  await step('events: festival card', async () => {
    await go(`/${L}/events`)
    await tap(main.getByRole('link', { name: /Nëntorit/ }))
    await expectUrl(/festivals\//)
  })

  await step('tours: open itinerary', async () => {
    await go(`/${L}/tours`)
    await tap(main.getByRole('link', { name: T('View the itinerary', 'Shiko itinerarin') }))
    await expectUrl(/tours\/.+/)
  })
  await step('tour: next / previous / pause / complete', async () => {
    await go(`/${L}/tours/zbulo-zemren-e-gjakoves`)
    await tap(main.getByRole('button', { name: T(/^Next stop/, /^Ndalesa tjetër/) }))
    await tap(main.getByRole('button', { name: T(/^Previous/, /^Mbrapa|^E mëparshme|^Para/) }))
    await tap(main.getByRole('button', { name: T(/^Pause/, /^Pushim|^Ndal/) }))
    await shot('tour-player')
  })
  await step('tour: add tour to itinerary', async () => { await tap(main.getByRole('button', { name: T(/Add tour to my itinerary|Remove tour/, /Shto turin|Hiq turin/) })) })
  await step('tour: view historical information', async () => {
    await tap(main.getByRole('link', { name: T('View historical information', /Shiko informacionin historik/) }).or(main.getByRole('button', { name: T('View historical information', /informacionin historik/) })))
    await page.waitForTimeout(800)
    await shot('tour-history')
  })
  await step('tour: start virtual tour', async () => {
    await go(`/${L}/tours/zbulo-zemren-e-gjakoves`)
    await tap(main.getByRole('link', { name: T(/(Start|Continue) virtual tour/, /(Fillo|Vazhdo) turin virtual/) }).or(main.getByRole('button', { name: T(/(Start|Continue) virtual tour/, /(Fillo|Vazhdo) turin virtual/) })))
    await expectUrl(/\/map/)
    await page.waitForTimeout(3500)
    await shot('virtual-tour')
  })
  await step('virtual tour: start / next stop', async () => {
    // A tour left on its last stop by an earlier run: step back first (Next is correctly disabled there).
    const next = page.getByRole('button', { name: T(/^(Start|Next stop)$/, /^(Fillo|Ndalesa tjetër)$/) }).first()
    if (await next.isDisabled()) await tap(page.getByRole('button', { name: T(/^Previous$/, /^Mbrapa$/) }))
    await page.waitForTimeout(800)
    await tap(page.getByRole('button', { name: T(/^(Start|Next stop)$/, /^(Fillo|Ndalesa tjetër)$/) }))
    await page.waitForTimeout(1500)
    await tap(page.getByRole('button', { name: T(/^(Previous)$/, /^(Mbrapa)$/) }))
    await page.waitForTimeout(1500)
    await shot('virtual-tour-next')
  })
  await step('tour: walk at street level', async () => {
    await go(`/${L}/tours/zbulo-zemren-e-gjakoves`)
    await tap(main.getByRole('link', { name: T('Walk this route at street level', /Ec këtë rrugë/) }).or(main.getByRole('button', { name: T('Walk this route at street level', /Ec këtë rrugë/) })))
    await page.waitForTimeout(5000)
    await shot('street-walk')
    const gotIt = page.getByRole('button', { name: T('Got it', 'E kuptova') })
    if (await gotIt.isVisible()) await gotIt.tap()
    const back = page.getByRole('button', { name: T(/Back to map/, /Kthehu te harta/) })
    await tap(back)
    await page.waitForTimeout(1200)
  })
  await step('tour: start walking navigation', async () => {
    await go(`/${L}/tours/zbulo-zemren-e-gjakoves`)
    await tap(main.getByRole('link', { name: T('Start walking navigation', 'Nis navigimin në këmbë') }).or(main.getByRole('button', { name: T('Start walking navigation', 'Nis navigimin në këmbë') })))
    await expectUrl(/navigate/)
  })
  await step('navigate: use my location and start', async () => {
    const running = main.getByRole('button', { name: T(/Stop navigation/, /Ndal navigimin/) })
    if (await running.isVisible()) await running.tap()
    await tap(main.getByRole('button', { name: T(/Use my location and start/, /vendndodhjen/) }))
    await page.waitForTimeout(3000)
    await shot('navigate-started')
    await visible(main.getByRole('button', { name: T(/Stop navigation/, /Ndal navigimin/) }))
  })
  await step('navigate: stop', async () => { await tap(main.getByRole('button', { name: T(/Stop navigation/, /Ndal navigimin/) })) })

  // Map
  await step('map: filters drawer', async () => {
    await go(`/${L}/map`)
    await page.waitForTimeout(1500)
    await tap(page.getByRole('button', { name: T(/Filters/, /Filtrat/) }))
    await tap(page.getByRole('button', { name: T('Museums', 'Muze'), exact: true }))
    await shot('map-filters')
    await tap(page.getByRole('button', { name: T(/^Show \d+ place/, /^Shfaq \d+ vend/) }))
    await page.waitForTimeout(600)
    await tap(page.getByRole('button', { name: T(/Filters/, /Filtrat/) }))
    await tap(page.getByRole('button', { name: T('All', 'Të gjitha'), exact: true }))
    await tap(page.getByRole('button', { name: T(/^Show \d+ place/, /^Shfaq \d+ vend/) }))
  })
  await step('map: search and choose', async () => {
    await page.locator('#map-search').fill('Kusar')
    await tap(page.getByRole('option', { name: T(/Kusar Caves/, /Shpellat e Kusarit/) }))
    await page.waitForTimeout(1800)
    await shot('map-chosen')
    await visible(page.getByRole('link', { name: T('View details', 'Shiko detajet') }).or(page.getByRole('button', { name: T('View details', 'Shiko detajet') })))
  })
  await step('map: place panel view details', async () => {
    await tap(page.getByRole('link', { name: T('View details', 'Shiko detajet') }).or(page.getByRole('button', { name: T('View details', 'Shiko detajet') })))
    await expectUrl(/places\//)
  })
  await step('map: list view', async () => {
    await go(`/${L}/map`)
    await page.waitForTimeout(1200)
    await tap(page.getByRole('button', { name: T(/List|Show as list/, /Lista|Listë/) }))
    await page.waitForTimeout(900)
    await shot('map-list')
  })
  await step('map: 3D view', async () => {
    await go(`/${L}/map`)
    await page.waitForTimeout(1200)
    await tap(page.getByRole('button', { name: '3D', exact: true }))
    await page.waitForTimeout(4000)
    await shot('map-3d')
  })
  await step('map: right rail buttons', async () => {
    const rail = page.locator('[role=toolbar][aria-orientation=vertical]')
    const count = await rail.locator('button').count()
    for (let i = 0; i < count; i++) {
      const b = rail.locator('button').nth(i)
      const label = (await b.getAttribute('aria-label')) || ''
      if (/full ?screen|ekran/i.test(label)) continue
      if (await b.isVisible()) {
        await b.tap({ timeout: 4000 })
        await page.waitForTimeout(900)
        await shot(`map-rail-${i}`)
        await page.keyboard.press('Escape')
        await page.waitForTimeout(300)
      }
    }
  })

  await step('plan: build a plan', async () => {
    await go(`/${L}/plan`)
    await main.getByText(T('3 hours', '3 orë'), { exact: true }).first().tap()
    await main.getByText(T('Cultural heritage', 'Trashëgimi kulturore'), { exact: true }).first().tap()
    await main.getByText(T('Choose a date and time', /Zgjidh/)).first().tap()
    await main.locator('input[type=datetime-local]').first().fill('2026-12-05T10:00')
    await tap(main.getByRole('button', { name: T('Plan my visit', /Planifiko/) }))
    await page.waitForTimeout(2000)
    await shot('plan-result')
    await visible(main.getByText(T(/Walk \d|min walk|Visit for/, /Ec|vizitë|min/)))
  })
  await step('plan: my location start', async () => {
    await main.getByText(T('My location', /Vendndodhja ime/)).first().tap()
    await tap(main.getByRole('button', { name: T('Plan my visit', /Planifiko/) }))
    await page.waitForTimeout(2000)
  })

  await step('ask: example and submit', async () => {
    await go(`/${L}/ask`)
    await tap(main.getByRole('button', { name: T('When is the museum open?', /muzeu/) }))
    await page.waitForTimeout(600)
    const ask = main.getByRole('button', { name: T('Ask', 'Pyet'), exact: true })
    if (await ask.isEnabled()) await ask.tap()
    await page.waitForTimeout(2000)
    await shot('ask-result')
  })

  await step('heritage: section tabs, exhibitions, collections', async () => {
    await go(`/${L}/places/muzeu-etnografik-gjakove/heritage`)
    const tabs = main.locator('nav a, [role=tab]')
    const c = Math.min(await tabs.count(), 5)
    for (let i = 0; i < c; i++) { await tabs.nth(i).tap(); await page.waitForTimeout(400) }
    await main.getByText(T('Historical artifacts', 'Objekte historike'), { exact: true }).first().tap()
    await page.waitForTimeout(600)
    await shot('heritage')
  })
  await step('qr code opens place', async () => { await go('/q/h7jc5vs8'); await expectUrl(/places\//) })
  await step('not-found home button', async () => { await go(`/${L}/nope`); await tap(main.getByRole('link', { name: T(/home page/, /faqen kryesore|ballina/) })); await expectUrl(new RegExp(`/${L}/?$`)) })

  // ---------------------------------------------------------------- Business owner
  await step('owner: login links', async () => {
    await go(`/${L}/business/login`)
    await tap(main.getByRole('link', { name: T('Create a business account', 'Krijo llogari biznesi') }))
    await expectUrl(/register/)
    await tap(main.getByRole('link', { name: T('Sign in', 'Hyr'), exact: true }))
    await expectUrl(/login/)
    await tap(main.getByRole('link', { name: T(/Forgot your password/, /harruar/) }))
    await expectUrl(/forgot/)
  })
  await step('owner: sign in', async () => {
    await go(`/${L}/business/login`)
    await main.locator('input[type=email]').fill(OWNER_EMAIL)
    await main.locator('input[type=password]').fill(OWNER_PASS)
    await tap(main.locator('form button[type=submit]'))
    await expectUrl(/dashboard/)
  })
  await step('owner: status tabs', async () => {
    for (const name of [T('Awaiting review', 'Në pritje'), T('Needs corrections', /korrigjim/), T('Approved', /Miratuar/), T('All on this page', /Të gjitha/)]) {
      await tap(main.getByRole('button', { name }).or(main.getByRole('tab', { name })))
    }
  })
  await step('owner: continue draft opens editor', async () => {
    await tap(main.getByRole('link', { name: T('Continue draft', 'Vazhdo me projektin') }))
    await page.waitForTimeout(1500)
    await visible(main.locator('input, textarea').first())
    await shot('owner-draft')
  })
  await step('owner: view business', async () => {
    await go(`/${L}/business/dashboard`)
    await tap(main.getByRole('link', { name: T('View business', 'Shih biznesin') }))
    await page.waitForTimeout(1200)
  })
  await step('owner: profile and tabs', async () => {
    await tap(main.getByRole('link', { name: T('Owner profile', 'Profili i pronarit') }))
    await expectUrl(/profile/)
    await tap(main.getByRole('link', { name: T('My businesses', 'Bizneset e mia') }))
    await expectUrl(/dashboard/)
  })
  await step('owner: new listing page', async () => {
    await tap(main.getByRole('link', { name: T('New business listing', /Listim i ri/) }).or(main.getByRole('button', { name: T('New business listing', /Listim i ri/) })))
    await expectUrl(/listings\/new/)
  })
  await step('owner: sign out', async () => {
    await tap(main.getByRole('button', { name: T('Sign out', 'Dil') }))
    await page.waitForTimeout(1500)
  })

  // ---------------------------------------------------------------- Staff
  const signIn = async (email) => {
    await go('/admin/login')
    await page.locator('input[type=email]').fill(email)
    await page.locator('input[type=password]').fill(PASS)
    await tap(page.locator('form button[type=submit]'))
    await expectUrl(/\/admin\/?$/)
  }
  const menuGo = async (name, re) => {
    await tap(page.getByRole('button', { name: /menu|menyja|menynë/i }))
    await page.waitForTimeout(400)
    await tap(page.getByRole('link', { name, exact: true }))
    await expectUrl(re)
    await page.waitForTimeout(600)
    const stillOpen = await page.getByRole('link', { name, exact: true }).first().isVisible()
    const dialogOpen = await page.locator('[role=dialog]').filter({ has: page.getByRole('link', { name, exact: true }) }).count()
    if (stillOpen && dialogOpen) throw new Error('menu did not close after navigating')
  }
  await step('admin: sign in (approver)', async () => { await signIn('approver.dev@stacknova.test'); await shot('admin-dash') })
  await step('admin: open menu', async () => {
    await tap(page.getByRole('button', { name: /menu|menyja|menynë/i }))
    await page.waitForTimeout(500)
    await shot('admin-menu')
    await page.keyboard.press('Escape')
  })
  const adminNav = [
    [T('Places', 'Vendet'), /admin\/places/], [T('Business Requests', 'Kërkesat e bizneseve'), /business-requests/],
    [T('Municipal events', 'Ngjarjet komunale'), /admin\/events/], [T('Knowledge', 'Njohuri'), /knowledge/],
    [T('Guided tours', 'Turet'), /admin\/tours/], [T('Municipal sources', 'Burimet komunale'), /content-review/],
    [T('Overview', 'Pasqyra'), /\/admin\/?$/],
  ]
  for (const [name, re] of adminNav) await step(`admin menu: ${name}`, () => menuGo(name, re))
  await step('admin: dashboard queue links', async () => {
    await tap(main.getByRole('link', { name: T(/Business requests awaiting/, /Kërkesat e bizneseve në pritje/) }))
    await expectUrl(/business-requests/)
  })
  await step('admin places: tabs + search + open editor', async () => {
    await go('/admin/places')
    for (const name of [T('Draft', 'Draft'), T('Waiting for review', /Në pritje/), T('Published', /Publikuar/), T('Archived', /Arkivuar/), T('All', 'Të gjitha')]) {
      await tap(main.getByRole('tab', { name, exact: typeof name === 'string' }).or(main.getByRole('button', { name, exact: typeof name === 'string' })).or(main.getByRole('link', { name, exact: typeof name === 'string' })))
    }
    await main.locator('input[type=search], input').first().fill('Kulla')
    await page.keyboard.press('Enter')
    await page.waitForTimeout(800)
    await tap(main.getByRole('link', { name: 'Kulla e Sahatit' }))
    await expectUrl(/admin\/places\/[0-9a-f-]{36}/)
  })
  await step('admin place editor: language tabs, map picker', async () => {
    await tap(main.getByRole('tab', { name: 'English' }).or(main.getByRole('button', { name: 'English', exact: true })))
    await tap(main.getByRole('tab', { name: 'Shqip' }).or(main.getByRole('button', { name: 'Shqip', exact: true })))
    await tap(main.getByRole('button', { name: T('Choose on map', 'Zgjidh në hartë') }))
    await page.waitForTimeout(1500)
    await shot('admin-map-picker')
    await page.keyboard.press('Escape')
  })
  await step('admin business requests: tabs + details', async () => {
    await go('/admin/business-requests')
    for (const name of [T(/^Submitted/, /^E dorëzuar/), T(/^Approved ·/, /^E miratuar ·/), T(/^Pending review/, /^Në pritje të shqyrtimit/)]) await tap(main.getByRole('button', { name }).or(main.getByRole('link', { name })).or(main.getByRole('tab', { name })))
    await tap(main.getByRole('link', { name: T('View details', 'Shiko hollësitë') }))
    await expectUrl(/business-requests\/.+/)
    await shot('admin-biz-detail')
  })
  await step('admin tours: choose tour shows editor', async () => {
    await go('/admin/tours')
    await tap(main.getByRole('button', { name: /Turi i qytetit/ }))
    await page.waitForTimeout(1200)
    const inView = await main.getByText(T('Title', 'Titulli'), { exact: true }).first().evaluate((e) => { const r = e.getBoundingClientRect(); return r.top < innerHeight && r.bottom > 0 })
    await shot('admin-tour-editor')
    if (!inView) throw new Error('tour editor opened below the fold (not scrolled into view)')
  })
  await step('admin knowledge: choose document shows editor', async () => {
    await go('/admin/knowledge')
    for (const name of [T('Heritage', /Trashëgimi/), T('Drafts', /Drafte/), T('All', 'Të gjitha')]) await tap(main.getByRole('button', { name, exact: true }))
    await tap(main.getByRole('button', { name: /Arkitektura tradicionale/ }).or(main.getByRole('link', { name: /Arkitektura tradicionale/ })))
    await page.waitForTimeout(1200)
    await shot('admin-knowledge-editor')
    const inView = await page.evaluate(() => { const f = document.querySelector('main [aria-label] input, main textarea'); if (!f) return false; const r = f.getBoundingClientRect(); return r.top < innerHeight && r.bottom > 0 })
    if (!inView) throw new Error('knowledge editor opened below the fold (not scrolled into view)')
  })
  await step('admin events: filters', async () => {
    await go('/admin/events')
    await main.locator('select').first().selectOption({ index: 1 })
    await tap(main.getByRole('button', { name: T('Search events', 'Kërko ngjarje') }))
  })
  await step('admin content review: status tabs', async () => {
    await go('/admin/content-review')
    for (const name of [T('Resolved', 'Të zgjidhura'), T('Dismissed', 'Të hedhura poshtë'), T('All', 'Të gjitha'), T('Open', 'Të hapura')]) await tap(main.getByRole('button', { name, exact: typeof name === 'string' }))
    await shot('admin-review')
  })
  await step('admin: sign out (approver)', async () => {
    await tap(page.getByRole('button', { name: /menu|menyja|menynë/i }))
    await tap(page.getByRole('button', { name: T('Sign out', 'Dil') }))
    await expectUrl(/login/)
  })

  await step('admin: sign in (administrator)', () => signIn('dev.admin@stacknova.test'))
  for (const [name, re] of [[T('QR codes', 'Kodet QR'), /admin\/qr/], [T('Staff accounts', 'Llogaritë e stafit'), /admin\/staff/], [T('Staff activity', 'Veprimtaria e stafit'), /admin\/activity/]]) await step(`admin menu: ${name}`, () => menuGo(name, re))
  await step('admin activity: filter + next page', async () => {
    await main.locator('select').first().selectOption({ index: 1 })
    await page.waitForTimeout(800)
    await main.locator('select').first().selectOption({ index: 0 })
    await page.waitForTimeout(800)
    await tap(main.getByRole('button', { name: T('Next', 'Tjetra') }).or(main.getByRole('link', { name: T('Next', 'Tjetra') })))
  })
  await step('admin staff: edit account dialog opens/closes', async () => {
    await go('/admin/staff')
    await tap(main.getByRole('button', { name: T('Edit account', 'Redakto llogarinë') }))
    await page.waitForTimeout(700)
    await shot('admin-staff-edit')
    await page.keyboard.press('Escape')
  })
  await step('admin qr: copy, try it', async () => {
    await go('/admin/qr')
    await tap(main.getByRole('button', { name: T('Copy address', 'Kopjo adresën') }))
    const [popup] = await Promise.all([page.waitForEvent('popup', { timeout: 5000 }).catch(() => null), tap(main.getByRole('link', { name: T('Try it', 'Provoje') }))])
    if (popup) await popup.close()
  })

  fs.writeFileSync(path.join(out, `${W}-${L}.json`), JSON.stringify(results, null, 1))
  console.log(`\n${results.filter((r) => r.ok).length}/${results.length} passed`)
  await browser.close()
})()
