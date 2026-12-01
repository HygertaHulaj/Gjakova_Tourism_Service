// Mobile audit: every page at phone widths. Reports horizontal overflow, small tap targets, console errors,
// and saves screenshots to tmp/mobile-audit/.
//   $env:STACKNOVA_DEMO_STAFF_PASSWORD='...'; node tests/browser/mobile-audit.cjs [widths=320,360,390,414] [filter]
const fs = require('node:fs')
const path = require('node:path')
const { chromium } = require('playwright')

const base = process.env.STACKNOVA_BASE ?? 'http://localhost:5180'
const PASS = process.env.STACKNOVA_DEMO_STAFF_PASSWORD
const OWNER_EMAIL = process.env.STACKNOVA_OWNER_EMAIL ?? 'hygertahulaj03@gmail.com'
const OWNER_PASS = process.env.STACKNOVA_DEMO_OWNER_PASSWORD ?? PASS
const widths = (process.argv[2] ?? '320,360,390,414').split(',').map(Number)
const filter = process.argv[3] ?? ''
const out = path.join(__dirname, '..', '..', 'tmp', 'mobile-audit')
fs.mkdirSync(out, { recursive: true })

const publicRoutes = (l) => [
  ['home', `/${l}`], ['explore', `/${l}/explore`], ['events', `/${l}/events`],
  ['festival', `/${l}/festivals/ditet-e-nentorit`], ['map', `/${l}/map`], ['plan', `/${l}/plan`],
  ['ask', `/${l}/ask`], ['place', `/${l}/places/kulla-e-sahatit`], ['tours', `/${l}/tours`],
  ['tour', `/${l}/tours/zbulo-zemren-e-gjakoves`], ['tour2', `/${l}/tours/turi-kulturor`], ['navigate', `/${l}/tours/zbulo-zemren-e-gjakoves/navigate`],
  ['heritage', `/${l}/places/muzeu-etnografik-gjakove/heritage`], ['notfound', `/${l}/nope`],
  ['owner-login', `/${l}/business/login`], ['owner-register', `/${l}/business/register`],
  ['owner-forgot', `/${l}/business/forgot-password`],
]
const adminRoutes = [
  ['admin-dash', '/admin'], ['admin-places', '/admin/places'], ['admin-place-new', '/admin/places/new'],
  ['admin-business', '/admin/business-requests'], ['admin-businesses', '/admin/businesses'],
  ['admin-events', '/admin/events'], ['admin-event-new', '/admin/events/new'], ['admin-tours', '/admin/tours'],
  ['admin-review', '/admin/content-review'], ['admin-knowledge', '/admin/knowledge'], ['admin-password', '/admin/password'],
]
const adminOnly = [['admin-qr', '/admin/qr'], ['admin-staff', '/admin/staff'], ['admin-activity', '/admin/activity']]

const probe = () => {
  const W = document.documentElement.clientWidth
  const off = []
  const inScroller = (el) => {
    for (let p = el.parentElement; p && p !== document.body; p = p.parentElement) {
      const s = getComputedStyle(p)
      if (/(auto|scroll|hidden|clip)/.test(s.overflowX) && p.clientWidth < p.scrollWidth + 1) return true
    }
    return false
  }
  for (const el of document.querySelectorAll('body *')) {
    const r = el.getBoundingClientRect()
    if (!r.width || !r.height) continue
    const s = getComputedStyle(el)
    if (s.position === 'fixed' && r.left >= W) continue
    if (r.right > W + 1 || r.left < -1) {
      if (inScroller(el)) continue
      off.push(`${el.tagName.toLowerCase()}${el.id ? '#' + el.id : ''}.${[...el.classList].slice(0, 2).join('.')} [${Math.round(r.left)}..${Math.round(r.right)}] "${(el.textContent || '').trim().slice(0, 30)}"`)
    }
  }
  const small = []
  for (const el of document.querySelectorAll('button, a[href], input:not([type=hidden]), select, [role=button], [role=tab]')) {
    const r = el.getBoundingClientRect()
    const s = getComputedStyle(el)
    if (!r.width || s.visibility === 'hidden' || r.bottom < 0) continue
    if (el.closest('.leaflet-control-attribution, .maplibregl-ctrl-attrib, .leaflet-container .leaflet-marker-pane')) continue
    if (r.height < 32 || r.width < 32) {
      const inline = s.display === 'inline' && el.tagName === 'A' && el.closest('p, li, td')
      if (!inline) small.push(`${el.tagName.toLowerCase()} ${Math.round(r.width)}x${Math.round(r.height)} "${(el.getAttribute('aria-label') || el.textContent || el.getAttribute('placeholder') || '').trim().slice(0, 28)}"`)
    }
  }
  return {
    scrollW: document.documentElement.scrollWidth, W,
    off: off.slice(0, 12), offCount: off.length, small: [...new Set(small)].slice(0, 15), smallCount: small.length,
    title: document.querySelector('h1')?.textContent?.trim().slice(0, 50) ?? '(no h1)',
    noAccess: /No access|Nuk keni qasje|Nuk ke qasje/.test(document.body.innerText),
  }
}

;(async () => {
  const browser = await chromium.launch({ channel: 'msedge' })
  const report = []
  for (const w of widths) {
    const ctx = await browser.newContext({
      viewport: { width: w, height: Math.round(w * 2.16) }, isMobile: true, hasTouch: true, deviceScaleFactor: 2,
      geolocation: { latitude: 42.3803, longitude: 20.4308 }, permissions: ['geolocation'],
    })
    const page = await ctx.newPage()
    const errors = []
    page.on('console', (m) => m.type() === 'error' && errors.push(m.text().slice(0, 160)))
    page.on('pageerror', (e) => errors.push('PAGEERROR ' + e.message.slice(0, 160)))
    const visit = async (name, url) => {
      if (filter && !name.includes(filter)) return
      errors.length = 0
      try {
        await page.goto(base + url, { waitUntil: 'networkidle', timeout: 30000 })
      } catch {
        /* map pages keep loading tiles */
      }
      await page.waitForTimeout(name.includes('map') || name.includes('navigate') ? 2500 : 900)
      const r = await page.evaluate(probe)
      r.errors = [...new Set(errors)].slice(0, 5)
      r.name = name; r.w = w; r.url = url
      report.push(r)
      if (w === 360 || widths.length === 1) await page.screenshot({ path: path.join(out, `${w}-${name}.png`), fullPage: !/map|navigate/.test(name) })
      const flag = r.scrollW > r.W ? `OVERFLOW ${r.scrollW}>${r.W}` : ''
      console.log(`${w} ${name.padEnd(18)} ${flag} off=${r.offCount} small=${r.smallCount} err=${r.errors.length}${r.noAccess ? ' NOACCESS' : ''} | ${r.title}`)
    }
    for (const l of ['sq', 'en']) for (const [n, u] of publicRoutes(l)) await visit(`${l}-${n}`, u)
    await visit('qr', '/q/h7jc5vs8')
    await visit('admin-login', '/admin/login')

    // Business owner
    await page.goto(`${base}/en/business/login`, { waitUntil: 'networkidle' })
    await page.locator('input[type=email]').fill(OWNER_EMAIL)
    await page.locator('input[type=password]').fill(OWNER_PASS)
    await page.locator('form button[type=submit]').click()
    await page.waitForTimeout(2500)
    await visit('owner-dash', '/en/business/dashboard')
    const ownerLinks = await page.evaluate(() => [...new Set([...document.querySelectorAll('a[href]')].map((a) => a.getAttribute('href')).filter((h) => /business\/(listings|submissions)\//.test(h)))])
    await visit('owner-profile', '/en/business/profile')
    await visit('owner-new', '/en/business/listings/new')
    for (const [i, h] of ownerLinks.slice(0, 3).entries()) await visit(`owner-item${i}`, h)

    // Staff
    const signIn = async (email) => page.evaluate(async ([e, p]) => {
      await fetch('/api/v1/admin/auth/logout', { method: 'POST' }).catch(() => {})
      const r = await fetch('/api/v1/admin/auth/login', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ email: e, password: p }) })
      return r.status
    }, [email, PASS])
    console.log('approver sign-in', await signIn('approver.dev@stacknova.test'))
    for (const [n, u] of adminRoutes) await visit(n, u)
    await page.goto(`${base}/admin/places`, { waitUntil: 'networkidle' })
    const placeHref = await page.evaluate(() => [...document.querySelectorAll('a[href]')].map((a) => a.getAttribute('href')).find((h) => /\/admin\/places\/[0-9a-f-]{36}/.test(h)))
    if (placeHref) await visit('admin-place-edit', placeHref)
    await page.goto(`${base}/admin/business-requests`, { waitUntil: 'networkidle' })
    const bizHref = await page.evaluate(() => [...document.querySelectorAll('a[href]')].map((a) => a.getAttribute('href')).find((h) => /\/admin\/business-requests\/./.test(h)))
    if (bizHref) await visit('admin-business-detail', bizHref)
    console.log('admin sign-in', await signIn('dev.admin@stacknova.test'))
    for (const [n, u] of [...adminOnly, ['admin-dash-admin', '/admin']]) await visit(n, u)
    await ctx.close()
  }
  fs.writeFileSync(path.join(out, 'report.json'), JSON.stringify(report, null, 1))
  await browser.close()
})()
