const path = require('node:path'); const { chromium } = require('playwright')
const base = 'http://localhost:5180'
;(async () => {
  const b = await chromium.launch({ channel: 'msedge' }); const page = await b.newPage({ viewport: { width: 1280, height: 720 } })
  await page.goto(base + '/admin/login'); await page.locator('input[type=email]').fill('approver.dev@stacknova.test'); await page.locator('input[type=password]').fill('Password123123123'); await page.locator('form button[type=submit]').click(); await page.waitForTimeout(2500)
  for (const [name, url] of [['places','/admin/places'],['business','/admin/business-requests'],['events','/admin/events'],['tours','/admin/tours'],['review','/admin/content-review']]) {
    await page.goto(base + url, { waitUntil: 'networkidle' }); await page.waitForTimeout(1200)
    const t = await page.evaluate(() => [...document.querySelectorAll('main a, main button, main h1, main h2')].map(e => (e.tagName+':'+(e.textContent||'').trim().replace(/\s+/g,' ')).slice(0,60)).filter(s=>s.length>3))
    console.log('== '+name+' '+page.url()+'\n'+[...new Set(t)].slice(0,30).join(' | '))
    await page.screenshot({ path: path.join(__dirname,'..','..','tmp','demo-scout','appr-'+name+'.png') })
  }
  const href = await page.goto(base + '/admin/places').then(()=>page.waitForTimeout(1200)).then(()=>page.locator('a[href*="/admin/places/"]').first().getAttribute('href'))
  console.log('first place link', href)
  await b.close() })()
