// English phone screenshot of the home page for the English deck. node tests/browser/deck-shot-en.cjs
const path = require('node:path')
const { chromium } = require('playwright')
;(async () => {
  const browser = await chromium.launch({ channel: 'msedge' })
  const ctx = await browser.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true, locale: 'en-GB' })
  const page = await ctx.newPage()
  await page.goto('http://localhost:5180/en')
  await page.waitForTimeout(1500)
  await page.screenshot({ path: path.join(__dirname, '..', '..', 'tmp', 'deck-shots', 'phone-home-en.png') })
  await browser.close()
  console.log('saved')
})()
