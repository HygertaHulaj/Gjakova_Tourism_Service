// Read-only visual sweep of the visitor journey at 360, 390, 768 and 1280 px (default http://localhost:5180):
// screenshots, sideways scrolling, overlapping fixed controls and page errors. Usage:
//   node tests/browser/visual-sweep.cjs [base-url]
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const { chromium } = require('playwright')

const base = process.argv[2] ?? 'http://localhost:5180'
const out = path.join(__dirname, '..', '..', 'tmp', 'visual-sweep')
fs.mkdirSync(out, { recursive: true })
const TOUR = 'zbulo-zemren-e-gjakoves'
const pages = [
  ['home', '/en'],
  ['explore', '/en/explore'],
  ['tours', '/en/tours'],
  ['tour', `/en/tours/${TOUR}`],
  ['navigate', `/en/tours/${TOUR}/navigate`],
  ['museum', '/en/places/muzeu-etnografik-gjakove/heritage'],
  ['place', '/en/places/xhamia-e-hadumit'],
  ['plan', '/en/plan'],
  ['map2d', '/en/map'],
  ['map3d', `/en/map?view=city&tour=${TOUR}`],
]

// Visible, interactive elements whose boxes overlap (ignores nesting); a sign of controls covering each other.
function overlaps() {
  const items = [...document.querySelectorAll('button, a, input, select')].filter((el) => {
    const r = el.getBoundingClientRect()
    const s = getComputedStyle(el)
    return r.width > 4 && r.height > 4 && s.visibility !== 'hidden' && s.display !== 'none' && r.bottom > 0 && r.top < innerHeight
  })
  const hits = []
  for (let i = 0; i < items.length; i++)
    for (let j = i + 1; j < items.length; j++) {
      const a = items[i]
      const b = items[j]
      if (a.contains(b) || b.contains(a)) continue
      const r = a.getBoundingClientRect()
      const q = b.getBoundingClientRect()
      const x = Math.min(r.right, q.right) - Math.max(r.left, q.left)
      const y = Math.min(r.bottom, q.bottom) - Math.max(r.top, q.top)
      if (x > 6 && y > 6) {
        // Only report when the top-most element at the overlap centre hides one of them.
        const cx = Math.max(r.left, q.left) + x / 2
        const cy = Math.max(r.top, q.top) + y / 2
        const top = document.elementFromPoint(cx, cy)
        if (top && (a.contains(top) || b.contains(top)))
          hits.push(`${(a.getAttribute('aria-label') || a.textContent || a.tagName).trim().slice(0, 30)} × ${(b.getAttribute('aria-label') || b.textContent || b.tagName).trim().slice(0, 30)}`)
      }
    }
  return hits
}

;(async () => {
  const browser = await chromium.launch({ channel: 'msedge', args: ['--enable-unsafe-swiftshader'] })
  const report = []
  const errors = []
  try {
    for (const width of [360, 390, 768, 1280]) {
      const height = width < 500 ? 800 : width < 1000 ? 1024 : 860
      const context = await browser.newContext({ viewport: { width, height }, isMobile: width < 500, hasTouch: width < 500 })
      const page = await context.newPage()
      page.on('pageerror', (e) => errors.push(`${width} ${page.url()}: ${e.message}`))
      for (const [name, url] of pages) {
        await page.goto(base + url, { waitUntil: 'networkidle' }).catch(() => {})
        if (name === 'map3d') await page.waitForFunction(() => document.querySelector('.sn-city')?.getAttribute('aria-busy') === 'false', null, { timeout: 30000 }).catch(() => {})
        await page.waitForTimeout(800)
        const overflow = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)
        const hits = await page.evaluate(overlaps)
        report.push({ width, name, overflow, overlaps: hits })
        await page.screenshot({ path: path.join(out, `${name}-${width}.png`), fullPage: !name.startsWith('map') && name !== 'navigate' })
      }
      // Street walk state on the 3D map.
      await page.goto(`${base}/en/map?view=city&tour=${TOUR}`)
      await page.waitForFunction(() => document.querySelector('.sn-city')?.getAttribute('aria-busy') === 'false', null, { timeout: 30000 }).catch(() => {})
      const start = page.getByTestId('street-walk-start')
      if (await start.count()) {
        await start.click()
        await page.getByTestId('street-walk').waitFor({ timeout: 15000 }).catch(() => {})
        await page.waitForTimeout(1200)
        report.push({ width, name: 'walk', overflow: await page.evaluate(() => document.documentElement.scrollWidth - innerWidth), overlaps: await page.evaluate(overlaps) })
        await page.screenshot({ path: path.join(out, `walk-${width}.png`) })
      }
      await context.close()
    }
  } finally {
    await browser.close()
  }
  for (const r of report) console.log(`${r.overflow > 1 || r.overlaps.length ? 'CHECK' : 'ok   '} ${r.width} ${r.name} overflow=${r.overflow}${r.overlaps.length ? ' overlaps: ' + r.overlaps.join(' | ') : ''}`)
  console.log(errors.length ? `Page errors:\n${errors.join('\n')}` : 'No page errors')
  assert.ok(report.every((r) => r.overflow <= 1), 'no sideways scrolling')
})().catch((error) => {
  console.error(error)
  process.exit(1)
})
