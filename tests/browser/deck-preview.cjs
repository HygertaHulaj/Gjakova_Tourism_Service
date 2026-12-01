// Local preview of the presentation deck's slide files (screenshots for checking layout). JavaScript off in the page.
// node tests/browser/deck-preview.cjs <deck-folder-with-project/> <out-dir> <blob-map.json>
const fs = require('node:fs')
const path = require('node:path')
const { pathToFileURL } = require('node:url')
const { chromium } = require('playwright')

const [deckDir, outDir, mapFile] = process.argv.slice(2)
const deck = JSON.parse(fs.readFileSync(path.join(deckDir, 'project', 'deck.json'), 'utf8'))
const blobs = JSON.parse(fs.readFileSync(mapFile, 'utf8'))
const css = fs.readFileSync(path.join(deckDir, 'project', 'deck.css'), 'utf8')
fs.mkdirSync(outDir, { recursive: true })
let slides = ''
for (const id of deck.order) {
  const file = path.join(deckDir, 'project', 'slides', `${id}.html`)
  if (!fs.existsSync(file)) continue
  let html = fs.readFileSync(file, 'utf8')
  for (const [blob, local] of Object.entries(blobs)) html = html.split(blob).join(pathToFileURL(local).href)
  slides += html
}
const page = `<!doctype html><html><head><meta charset="utf-8">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Alegreya:wght@500;700&family=Alegreya+Sans:wght@400;500;700&display=swap">
<style>* { margin: 0 } body { font: 32px/1.2 sans-serif }
body > section { width: 1920px !important; height: 1080px !important; overflow: hidden !important; box-sizing: border-box !important; position: relative; isolation: isolate }
section[hidden], aside { display: none !important }
h1 { font-size: 96px; font-weight: 600 } h2 { font-size: 64px; font-weight: 600 } h3 { font-size: 44px; font-weight: 600 }
table { width: 100%; border-collapse: separate; border-spacing: 0; border: solid #0003; border-width: 2px 0 0 2px }
th, td { padding: .35em .6em; text-align: left; border: solid #0003; border-width: 0 2px 2px 0 }
x-shape, x-icon { display: block } x-shape { background: currentColor }
${css}</style></head><body>${slides}</body></html>`
const pageFile = path.join(outDir, 'preview.html')
fs.writeFileSync(pageFile, page)
;(async () => {
  const browser = await chromium.launch({ channel: 'msedge' })
  const context = await browser.newContext({ viewport: { width: 1920, height: 1080 }, javaScriptEnabled: false })
  const p = await context.newPage()
  await p.goto(pathToFileURL(pageFile).href)
  await p.waitForTimeout(1500)
  const sections = await p.locator('body > section').all()
  for (const [i, s] of sections.entries()) {
    await s.scrollIntoViewIfNeeded()
    await s.screenshot({ path: path.join(outDir, `${String(i + 1).padStart(2, '0')}.png`), animations: 'disabled' })
  }
  await browser.close()
  console.log(`${sections.length} slides -> ${outDir}`)
})()
