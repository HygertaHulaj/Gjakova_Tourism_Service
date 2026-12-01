// Records the FULL demo of the live app (about 5 minutes): every visitor feature as one visitor's journey, then the
// business owner and the Municipality (approver and administrator). Smooth fades, a visible cursor, camera flights,
// a phone mock-up for GPS (simulated position, said on screen). Read-only apart from sign-ins.
//   $env:STACKNOVA_DEMO_STAFF_PASSWORD = '<staff password>'  (approver.dev and dev.admin)
//   $env:STACKNOVA_DEMO_OWNER_PASSWORD = '<owner password>'  (optional; defaults to the staff password)
//   node tests/browser/demo-full.cjs en|sq [base-url]
// Output: tmp/demo-video/StackNova-Gjakova-full-demo-<lang>.webm (1280x720).
const fs = require('node:fs')
const path = require('node:path')
const { chromium } = require('playwright')

const lang = process.argv[2] === 'sq' ? 'sq' : 'en'
const base = process.argv[3] ?? 'http://localhost:5180'
const out = path.join(__dirname, '..', '..', 'tmp', 'demo-video')
const TOUR = 'zbulo-zemren-e-gjakoves'
const MUSEUM = 'muzeu-etnografik-gjakove'
const START = { latitude: 42.3817, longitude: 20.4289 }
fs.mkdirSync(out, { recursive: true })

// Runs in every page (top frame only): a soft cursor with click ripples, a scene-fade curtain that survives page
// loads, and the caption lower-third.
function stage() {
  if (window.top !== window) return
  const css = `
  #sn-curtain{position:fixed;inset:0;background:#2b2724;z-index:2147483646;pointer-events:none;transition:opacity .7s ease}
  #sn-cursor{position:fixed;left:0;top:0;width:22px;height:22px;margin:-11px 0 0 -11px;border-radius:50%;
    background:rgba(255,250,241,.85);border:2px solid #82252b;box-shadow:0 2px 10px rgba(0,0,0,.35);
    z-index:2147483647;pointer-events:none;transition:transform .12s}
  #sn-cursor.down{transform:scale(.7)}
  .sn-ripple{position:fixed;width:16px;height:16px;margin:-8px 0 0 -8px;border-radius:50%;border:3px solid #f3c98b;
    z-index:2147483647;pointer-events:none;animation:sn-ripple .6s ease-out forwards}
  @keyframes sn-ripple{to{transform:scale(4);opacity:0}}
  #sn-caption{position:fixed;left:50%;bottom:26px;z-index:2147483645;transform:translate(-50%,12px);opacity:0;
    max-width:1040px;width:calc(100% - 80px);background:rgba(43,39,36,.93);color:#fffaf1;border-radius:18px;
    padding:14px 24px 16px;font:500 21px/1.38 'Segoe UI',system-ui,sans-serif;box-shadow:0 10px 34px rgba(0,0,0,.35);
    pointer-events:none;transition:opacity .5s ease,transform .5s ease;border-left:6px solid #82252b}
  #sn-caption.on{opacity:1;transform:translate(-50%,0)}
  #sn-caption b{display:block;font-size:13px;letter-spacing:.1em;text-transform:uppercase;color:#f3c98b;margin-bottom:4px}`
  const hold = sessionStorage.getItem('sn-hold') === '1'
  const style = document.createElement('style')
  style.textContent = css
  const curtain = document.createElement('div')
  curtain.id = 'sn-curtain'
  curtain.style.opacity = hold ? '1' : '0'
  const cursor = document.createElement('div')
  cursor.id = 'sn-cursor'
  // The overlay attaches as soon as a document exists (init scripts can run before it does) and re-checks on every
  // call, so it survives single-page navigation and full page loads alike.
  const mount = () => {
    const root = document.documentElement
    if (!root) return false
    for (const el of [style, curtain, cursor]) if (!el.isConnected) root.append(el)
    return true
  }
  if (!mount()) {
    const observer = new MutationObserver(() => mount() && observer.disconnect())
    observer.observe(document, { childList: true, subtree: true })
  }
  document.addEventListener('DOMContentLoaded', mount)
  const last = sessionStorage.getItem('sn-cursor')
  if (last) {
    const [x, y] = last.split(',')
    cursor.style.left = x + 'px'
    cursor.style.top = y + 'px'
  }
  addEventListener(
    'mousemove',
    (e) => {
      cursor.style.left = e.clientX + 'px'
      cursor.style.top = e.clientY + 'px'
      sessionStorage.setItem('sn-cursor', e.clientX + ',' + e.clientY)
    },
    true,
  )
  addEventListener(
    'mousedown',
    (e) => {
      cursor.classList.add('down')
      const r = document.createElement('div')
      r.className = 'sn-ripple'
      r.style.left = e.clientX + 'px'
      r.style.top = e.clientY + 'px'
      document.documentElement.append(r)
      setTimeout(() => r.remove(), 700)
    },
    true,
  )
  addEventListener('mouseup', () => cursor.classList.remove('down'), true)
  window.__snFade = (on) => {
    mount()
    sessionStorage.setItem('sn-hold', on ? '1' : '0')
    curtain.style.opacity = on ? '1' : '0'
  }
  window.__snSay = (label, text) => {
    mount()
    let box = document.getElementById('sn-caption')
    if (!box) {
      box = document.createElement('div')
      box.id = 'sn-caption'
      document.documentElement.append(box)
    }
    box.classList.remove('on')
    setTimeout(() => {
      box.replaceChildren()
      if (!text) return
      const b = document.createElement('b')
      b.textContent = label
      box.append(b, document.createTextNode(text))
      box.classList.add('on')
    }, 280)
  }
  try {
    localStorage.setItem('stacknova.walk.hint.v1', 'seen')
  } catch {}
}

const STAFF = process.env.STACKNOVA_DEMO_STAFF_PASSWORD
const OWNER = process.env.STACKNOVA_DEMO_OWNER_PASSWORD ?? STAFF
const L = lang === 'sq'

// Captions: [label, text] per scene, in the video's language.
const C = L
  ? {
      title: ['Vizito Gjakovën', 'Demo e plotë e platformës: nga vizitori te Komuna'],
      t1: 'Historia e një vizite dhe e ekipit që e mban',
      home: ['1 · Faqja kryesore', 'Arta planifikon një fundjavë në Gjakovë. Faqja është në shqip dhe anglisht.'],
      lang: ['1 · Faqja kryesore', 'Një prekje ndërron gjuhën; adresa dhe faqja mbeten të njëjta.'],
      cards: ['1 · Faqja kryesore', 'Turi zyrtar, ecja në 3D dhe historia e muzeut, të lidhura në një përvojë.'],
      explore: ['2 · Eksploro', 'Të gjitha vendet e publikuara, me kërkim dhe filtra sipas kategorive.'],
      search: ['2 · Eksploro', 'Kërkimi gjen vendin menjëherë.'],
      place: ['3 · Faqja e vendit', 'Përshkrim i miratuar, oraret, aksesueshmëria, vendet afër, harta.'],
      save: ['3 · Faqja e vendit', 'Arta e ruan në itinerarin e saj, pa llogari.'],
      events: ['4 · Ngjarjet', 'Ngjarjet dhe festivalet e Komunës; programi i ri shfaqet sapo publikohet.'],
      festival: ['4 · Festivali', 'Ditët e Nëntorit: përshkrimi i miratuar dhe vendet ku zhvillohet.'],
      ask: ['5 · Pyetni', 'Asistenti përgjigjet vetëm nga informacioni i verifikuar. Aktivizohet kur Komuna zgjedh ofruesin e AI.'],
      tours: ['6 · Turet zyrtare', 'Dy ture zyrtare të Komunës: Turi i qytetit dhe Turi kulturor.'],
      tour: ['6 · Turi i qytetit', '7 ndalesa me orarin zyrtar, 90–120 minuta.'],
      legs: ['6 · Turi i qytetit', 'Ecja ndërmjet ndalesave llogaritet nëpër rrugët e vërteta.'],
      tourSave: ['6 · Turi i qytetit', 'I gjithë turi shtohet në itinerar me një prekje.'],
      map2d: ['7 · Harta 2D', 'Të gjitha vendet në hartë, me filtra; punon edhe pa internet.'],
      list: ['7 · Lista', 'E njëjta përmbajtje si listë, për ata që nuk duan hartë.'],
      map3d: ['8 · Harta 3D', '23 000 ndërtesa mbi relievin real të terrenit, me rrugën e turit.'],
      next: ['8 · Harta 3D', 'Ndalesa pas ndalese, kamera e shoqëron turin.'],
      walk: ['9 · Ecje në rrugë', 'Në lartësinë e syve, përgjatë rrugës së turit.'],
      walkNear: ['9 · Ecje në rrugë', 'Pikat e njohura shfaqen ndërsa kalon pranë tyre.'],
      free: ['9 · Ecje e lirë', 'Vetëm nëpër rrugët e hartuara: kurrë përmes ndërtesave apo lumit.'],
      back: ['9 · Ecje në rrugë', 'Kthehet saktësisht te pamja ku ishte.'],
      region: ['10 · Përtej qytetit', 'Fluturim drejt Shpellave të Kusarit, rreth 6 km nga Gjakova.'],
      fshaj: ['10 · Përtej qytetit', 'Kanioni i Drinit të Bardhë dhe Ura e Fshajtë.'],
      plan: ['11 · Planifikuesi', 'Itinerar sipas kohës, orareve dhe ecjes reale; ndalesat e ruajtura vijnë të parat.'],
      planOut: ['11 · Planifikuesi', 'Çdo ndalesë me orë, kohë ecjeje dhe orar hapjeje.'],
      phoneTitle: '12 · Në Gjakovë, në këmbë',
      phoneH: 'E shtuna në mëngjes. Arta del në rrugë.',
      phoneP: 'Navigimi në këmbë e udhëzon kthesë pas kthese dhe e rillogarit rrugën nëse devijon.',
      phoneNote: 'Vendndodhja mbetet në telefon dhe nuk ruhet. (Pozicioni në këtë video është i simuluar.)',
      qr: ['13 · Kodi QR', 'Te muzeu skanon një kod QR; faqja hapet në gjuhën e saj.'],
      museum: ['13 · Muzeu Etnografik', 'Historia, arkitektura dhe koleksionet, nga tekste të miratuara me burime.'],
      ownerTitle: 'Biznesi lokal',
      ownerH: 'Një biznes në Çarshi do të shfaqet pranë trashëgimisë.',
      owner: ['14 · Portali i bizneseve', 'Pronari hyn në portalin e vet.'],
      ownerDash: ['14 · Portali i bizneseve', 'Krijon listimin, shton fotot dhe e dërgon për shqyrtim te Komuna.'],
      staffTitle: 'Pas skenës: Komuna',
      staffH: 'Gjithçka që sheh vizitori kalon nga stafi komunal.',
      login: ['15 · Paneli komunal', 'Aprovuesi hyn në panel.'],
      dash: ['15 · Paneli komunal', 'Pasqyra: çfarë pret shqyrtim.'],
      places: ['16 · Vendet', 'Vendet sipas gjendjes: draft, në shqyrtim, publikuar, arkivuar.'],
      placeEdit: ['16 · Vendet', 'Redaktori plotëson në dy gjuhë; një person tjetër publikon pas listës së kontrollit.'],
      biz: ['17 · Bizneset', 'Kërkesat e bizneseve verifikohen para se të shfaqen në hartë.'],
      bizDetail: ['17 · Bizneset', 'Shqyrtimi: të dhënat, fotot dhe konfirmimi i verifikimit.'],
      adminTours: ['18 · Turet', 'Komuna menaxhon turet zyrtare, ndalesat dhe oraret.'],
      sources: ['19 · Burimet komunale', 'Dokumentet dhe fotot e Komunës, me çështjet që presin informacion.'],
      events2: ['20 · Ngjarjet', 'Ngjarjet komunale krijohen dhe miratohen këtu.'],
      adminLogin: ['21 · Administratori', 'Administratori menaxhon llogaritë, kodet QR dhe regjistrin.'],
      staff: ['21 · Administratori', 'Llogaritë e stafit me role: redaktor, aprovues, administrator.'],
      qrAdmin: ['21 · Kodet QR', 'Kodet QR krijohen, shkarkohen (SVG/PNG) dhe çaktivizohen.'],
      activity: ['21 · Regjistri', 'Çdo veprim i stafit regjistrohet.'],
      knowledge: ['22 · Njohuritë', 'Tekstet e miratuara që përdor asistenti.'],
      endH: 'Vizito Gjakovën',
      stats: [['8', 'vende të publikuara'], ['2', 'ture zyrtare'], ['23 000', 'ndërtesa në 3D'], ['2', 'gjuhë']],
      endP: 'Shënim: vendet pilot janë të dhëna shembull (Demo) derisa Komuna t’i verifikojë; modeli 3D është shembull; GPS-i është i simuluar.',
      thanks: 'Faleminderit',
    }
  : {
      title: ['Visit Gjakova', 'Full platform demo: from the visitor to the Municipality'],
      t1: 'The story of one visit, and of the team behind it',
      home: ['1 · Home', 'Arta is planning a weekend in Gjakova. The site is in Albanian and English.'],
      lang: ['1 · Home', 'One tap switches the language; the page and its address stay the same.'],
      cards: ['1 · Home', 'The official tour, the 3D street walk and the museum story, linked as one journey.'],
      explore: ['2 · Explore', 'All published places, with search and category filters.'],
      search: ['2 · Explore', 'Search finds a place instantly.'],
      place: ['3 · Place page', 'Approved description, opening hours, accessibility, nearby places, map.'],
      save: ['3 · Place page', 'Arta saves it to her itinerary, no account needed.'],
      events: ['4 · Events', 'Municipal events and festivals; new programmes appear as soon as they are published.'],
      festival: ['4 · Festival', 'November Days: the approved overview and its venues.'],
      ask: ['5 · Ask', 'The assistant answers only from verified information. It is switched on once the Municipality chooses an AI provider.'],
      tours: ['6 · Official tours', 'Two official tours from the Municipality: the City Tour and the Cultural Tour.'],
      tour: ['6 · City Tour', '7 stops with the official schedule, 90–120 minutes.'],
      legs: ['6 · City Tour', 'Walking between stops is measured along real streets.'],
      tourSave: ['6 · City Tour', 'The whole tour goes into the itinerary with one tap.'],
      map2d: ['7 · 2D map', 'Every place on the map, with filters; it also works offline.'],
      list: ['7 · List', 'The same content as a list, for anyone who prefers no map.'],
      map3d: ['8 · 3D map', '23,000 buildings on real terrain, with the tour route.'],
      next: ['8 · 3D map', 'Stop by stop, the camera follows the tour.'],
      walk: ['9 · Street walk', 'At eye level, along the tour route.'],
      walkNear: ['9 · Street walk', 'Landmarks appear as you pass them.'],
      free: ['9 · Free walk', 'Only along mapped streets: never through buildings or the river.'],
      back: ['9 · Street walk', 'Back to exactly the view you left.'],
      region: ['10 · Beyond the town', 'A flight to the Kusar Caves, about 6 km from Gjakova.'],
      fshaj: ['10 · Beyond the town', 'The White Drin canyon and the Fshajtë Bridge.'],
      plan: ['11 · Visit planner', 'An itinerary by time, opening hours and real walking; saved stops come first.'],
      planOut: ['11 · Visit planner', 'Each stop with its time, walking time and opening hours.'],
      phoneTitle: '12 · In Gjakova, on foot',
      phoneH: 'Saturday morning. Arta heads out.',
      phoneP: 'Walking navigation guides her turn by turn and re-routes if she strays.',
      phoneNote: 'Location stays on the phone and is never stored. (The position in this video is simulated.)',
      qr: ['13 · QR code', 'At the museum she scans a QR code; the page opens in her language.'],
      museum: ['13 · Ethnographic Museum', 'History, architecture and collections, from approved texts with sources.'],
      ownerTitle: 'A local business',
      ownerH: 'A business in the Bazaar wants to appear next to the heritage.',
      owner: ['14 · Business portal', 'The owner signs in to their own portal.'],
      ownerDash: ['14 · Business portal', 'They create a listing, add photos and send it to the Municipality for review.'],
      staffTitle: 'Behind the scenes: the Municipality',
      staffH: 'Everything visitors see goes through municipal staff.',
      login: ['15 · Municipal panel', 'The approver signs in.'],
      dash: ['15 · Municipal panel', 'The overview: what is waiting for review.'],
      places: ['16 · Places', 'Places by status: draft, in review, published, archived.'],
      placeEdit: ['16 · Places', 'The editor fills in both languages; a second person publishes after the checklist.'],
      biz: ['17 · Businesses', 'Business requests are verified before they appear on the map.'],
      bizDetail: ['17 · Businesses', 'The review: details, photos and the verification record.'],
      adminTours: ['18 · Tours', 'The Municipality manages official tours, stops and schedules.'],
      sources: ['19 · Municipal sources', 'The Municipality’s documents and photos, with items awaiting information.'],
      events2: ['20 · Events', 'Municipal events are created and approved here.'],
      adminLogin: ['21 · Administrator', 'The administrator manages accounts, QR codes and the audit log.'],
      staff: ['21 · Administrator', 'Staff accounts with roles: editor, approver, administrator.'],
      qrAdmin: ['21 · QR codes', 'QR codes are created, downloaded (SVG/PNG) and switched off.'],
      activity: ['21 · Audit log', 'Every staff action is recorded.'],
      knowledge: ['22 · Knowledge', 'The approved texts the assistant answers from.'],
      endH: 'Visit Gjakova',
      stats: [['8', 'published places'], ['2', 'official tours'], ['23,000', 'buildings in 3D'], ['2', 'languages']],
      endP: 'Note: the pilot places are sample data (Demo) until the Municipality verifies them; the 3D model is a sample; GPS is simulated.',
      thanks: 'Thank you',
    }
const B = (en, sq) => (L ? sq : en) // a label in the video's language

;(async () => {
  const browser = await chromium.launch({ channel: 'msedge', headless: false, args: ['--window-size=1296,820'] })
  const context = await browser.newContext({
    viewport: { width: 1280, height: 720 },
    recordVideo: { dir: out, size: { width: 1280, height: 720 } },
    locale: L ? 'sq-AL' : 'en-GB',
    permissions: ['geolocation'],
    geolocation: { ...START, accuracy: 8 },
  })
  await context.addInitScript(stage)
  const page = await context.newPage()
  page.setDefaultTimeout(45000)
  const t0 = Date.now()
  const mark = (s) => console.log(`${String(Math.round((Date.now() - t0) / 1000)).padStart(4)} s  ${s}`)
  const wait = (ms) => page.waitForTimeout(ms)
  const say = (c) => page.evaluate(([l, t]) => window.__snSay?.(l, t), c)
  const fade = async (on) => {
    await page.evaluate((v) => window.__snFade?.(v), on)
    await wait(750)
  }
  async function go(url, ready) {
    await fade(true)
    await page.goto(url)
    if (ready) await ready()
    await wait(500)
    await fade(false)
  }
  async function glide(locator, { click = true, steps = 26 } = {}) {
    await locator.scrollIntoViewIfNeeded()
    const box = await locator.boundingBox()
    await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2, { steps })
    await wait(220)
    if (click) await page.mouse.click(box.x + box.width / 2, box.y + box.height / 2)
  }
  const scrollSmooth = async (px, ms = 1700) => {
    await page.evaluate((d) => window.scrollBy({ top: d, behavior: 'smooth' }), px)
    await wait(ms)
  }
  const ready3d = () =>
    page.waitForFunction(() => document.querySelector('.sn-city')?.getAttribute('aria-busy') === 'false', null, { timeout: 45000 })
  async function orbit(dx, ms) {
    await page.mouse.move(900, 420)
    await page.mouse.down({ button: 'right' })
    await page.mouse.move(900 + dx, 400, { steps: Math.round(ms / 16) })
    await page.mouse.up({ button: 'right' })
  }
  async function card(html, ms, { cursor = false } = {}) {
    await fade(true)
    await page.setContent(cursor ? html : html.replace('<body', '<style>#sn-cursor{display:none!important}</style><body'))
    await wait(300)
    await fade(false)
    await wait(ms)
  }
  const chapter = (title, heading) =>
    card(
      `<!doctype html><html><body style="margin:0;height:100vh;display:grid;place-items:center;background:#2b2724;color:#faf5ec;font-family:Georgia,serif">
      <style>@keyframes up{from{opacity:0;transform:translateY(14px)}to{opacity:1;transform:none}}</style>
      <div style="text-align:center;max-width:980px"><div style="font:600 17px 'Segoe UI',sans-serif;letter-spacing:.16em;text-transform:uppercase;color:#f3c98b;animation:up .9s .2s both">${title}</div>
      <h1 style="font-size:54px;line-height:1.1;margin:14px 0 0;animation:up .9s .5s both">${heading}</h1></div></body></html>`,
      2600,
    )
  async function staffSignIn(email) {
    // Sign in through the app's own API (same origin); the page then shows that staff member's panel.
    await page.evaluate(async ([e, p]) => {
      await fetch('/api/v1/admin/auth/logout', { method: 'POST' }).catch(() => {})
      const r = await fetch('/api/v1/admin/auth/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email: e, password: p }),
      })
      if (!r.ok) throw new Error('sign-in failed ' + r.status)
    }, [email, STAFF])
  }

  try {
    // ---------------------------------------------------------------- Opening
    mark('opening')
    await card(
      `<!doctype html><html><body style="margin:0;height:100vh;overflow:hidden;background:#2b2724;font-family:Georgia,serif">
      <img src="${base}/editorial/gjakova-bazaar-1280.webp" style="position:absolute;inset:0;width:100%;height:100%;object-fit:cover;animation:kb 9s ease-out forwards;filter:brightness(.6)">
      <style>@keyframes kb{from{transform:scale(1.02)}to{transform:scale(1.12) translate(-1.5%,-1%)}}@keyframes up{from{opacity:0;transform:translateY(18px)}to{opacity:1;transform:none}}</style>
      <div style="position:absolute;left:80px;bottom:110px;color:#fffaf1;max-width:860px">
        <div style="font:600 17px 'Segoe UI',sans-serif;letter-spacing:.16em;text-transform:uppercase;color:#f3c98b;animation:up 1s .3s both">StackNova · ${L ? 'Komuna e Gjakovës' : 'Municipality of Gjakova'}</div>
        <h1 style="font-size:70px;line-height:1.05;margin:12px 0;animation:up 1s .7s both">${C.title[0]}</h1>
        <p style="font:400 26px/1.4 'Segoe UI',sans-serif;color:#efe4d6;animation:up 1s 1.2s both">${C.title[1]}</p>
        <p style="font:400 19px 'Segoe UI',sans-serif;color:#d8cbbd;animation:up 1s 1.6s both">${C.t1}</p>
      </div><div style="position:absolute;right:16px;bottom:10px;font:12px 'Segoe UI',sans-serif;color:#d8cbbd">Foto: Shkëlzen Rexha · CC BY-SA 3.0</div></body></html>`,
      5500,
    )

    // ---------------------------------------------------------------- 1. Home + language
    mark('home')
    await go(`${base}/${L ? 'en' : 'sq'}`)
    await say(C.home)
    await wait(2800)
    await glide(page.locator(`header button[lang="${lang}"]`).first())
    await page.waitForURL(`**/${lang}`)
    await say(C.lang)
    await wait(2600)
    await scrollSmooth(470)
    await say(C.cards)
    await wait(3200)

    // ---------------------------------------------------------------- 2. Explore
    mark('explore')
    await glide(page.getByRole('link', { name: B('Explore', 'Eksploro'), exact: true }).first())
    await page.waitForURL('**/explore**')
    await say(C.explore)
    await wait(2000)
    await glide(page.getByRole('button', { name: new RegExp(B('^Museums', '^Muze')) }).first())
    await wait(1800)
    await glide(page.getByRole('button', { name: new RegExp(B('^All$', '^Të gjitha$')) }).last())
    await wait(800)
    const q = page.locator('main input[type="search"], main input').first()
    await glide(q)
    await q.pressSequentially(B('Clock', 'Sahat'), { delay: 120 })
    await q.press('Enter')
    await say(C.search)
    await wait(2200)

    // ---------------------------------------------------------------- 3. Place page
    mark('place')
    await glide(page.getByRole('link', { name: B('Clock Tower', 'Kulla e Sahatit') }).first())
    await page.waitForURL('**/places/kulla-e-sahatit')
    await say(C.place)
    await wait(2200)
    await scrollSmooth(420)
    await wait(1500)
    await glide(page.getByRole('button', { name: B('Add to itinerary', 'Shto në itinerar') }).first())
    await say(C.save)
    await wait(2400)

    // ---------------------------------------------------------------- 4. Events + festival
    mark('events')
    await glide(page.getByRole('link', { name: B('Events', 'Ngjarje'), exact: true }).first())
    await page.waitForURL('**/events**')
    await say(C.events)
    await wait(2600)
    await glide(page.getByRole('link', { name: /Ditët e Nëntorit/ }).first())
    await page.waitForURL('**/festivals/**')
    await say(C.festival)
    await wait(2000)
    await scrollSmooth(380)
    await wait(1600)

    // ---------------------------------------------------------------- 5. Ask
    mark('ask')
    await glide(page.getByRole('link', { name: B('Ask', 'Pyetni'), exact: true }).first())
    await page.waitForURL('**/ask')
    await say(C.ask)
    await wait(4200)

    // ---------------------------------------------------------------- 6. Tours
    mark('tours')
    await go(`${base}/${lang}/tours`)
    await say(C.tours)
    await wait(2600)
    await glide(page.getByRole('link', { name: B(/City Tour/, /Turi i qytetit/) }).first())
    await page.waitForURL(`**/tours/${TOUR}`)
    await say(C.tour)
    await wait(2800)
    await page.getByTestId('walk-leg').first().scrollIntoViewIfNeeded()
    await scrollSmooth(-160, 900)
    await say(C.legs)
    await wait(2800)
    await scrollSmooth(-2000, 1200)
    await glide(page.getByRole('button', { name: B('Add tour to my itinerary', 'Shto turin në itinerarin tim') }))
    await say(C.tourSave)
    await wait(2200)

    // ---------------------------------------------------------------- 7. 2D map + list
    mark('2d map')
    await go(`${base}/${lang}/map`)
    await say(C.map2d)
    await wait(3000)
    await glide(page.getByRole('button', { name: B('Filters', 'Filtrat') }).first())
    await wait(1600)
    await page.keyboard.press('Escape')
    await wait(500)
    await glide(page.getByRole('button', { name: B('List', 'Lista'), exact: true }).first())
    await say(C.list)
    await wait(2600)

    // ---------------------------------------------------------------- 8. 3D map + 9. street walk
    mark('3d')
    await go(`${base}/${lang}/map?view=city&tour=${TOUR}`, ready3d)
    await say(C.map3d)
    await wait(1200)
    await orbit(260, 3600)
    await wait(600)
    await say(C.next)
    await glide(page.getByRole('button', { name: B(/^(Next stop|Start)$/, /^(Ndalesa tjetër|Fillo)$/) }).first())
    await wait(2800)
    mark('street walk')
    await glide(page.getByTestId('tour-walk'))
    await page.getByTestId('street-walk').waitFor()
    await say(C.walk)
    await page.getByTestId('walk-speed').selectOption('fast')
    await glide(page.getByTestId('walk-play'))
    await wait(4200)
    await say(C.walkNear)
    await wait(4200)
    await glide(page.getByTestId('walk-play'))
    await glide(page.getByRole('radio', { name: B('Free walk', 'Ecje e lirë') }))
    await say(C.free)
    await page.keyboard.down('ArrowUp')
    await wait(3000)
    await page.keyboard.up('ArrowUp')
    await glide(page.getByRole('button', { name: B('Back to map', 'Kthehu te harta') }))
    await say(C.back)
    await wait(2400)

    // ---------------------------------------------------------------- 10. Region
    mark('region')
    await glide(page.getByRole('button', { name: B('Close', 'Mbyll') }).first()).catch(() => {})
    const s = page.locator('#map-search')
    await glide(s)
    await s.pressSequentially('Kusar', { delay: 110 })
    await wait(400)
    await glide(page.getByRole('option', { name: B(/Kusar Caves/, /Shpellat e Kusarit/) }))
    await say(C.region)
    await wait(6000)
    await glide(s)
    await s.fill('')
    await s.pressSequentially('Fshaj', { delay: 110 })
    await wait(400)
    await glide(page.getByRole('option', { name: /Fshaj/ }))
    await say(C.fshaj)
    await wait(5500)

    // ---------------------------------------------------------------- 11. Planner
    mark('planner')
    await go(`${base}/${lang}/plan?minutes=180`)
    await say(C.plan)
    const tomorrow = new Date(Date.now() + 86400000).toISOString().slice(0, 10)
    await page.locator('input[type="radio"][value="later"]').check()
    await page.locator('input[type="datetime-local"]').fill(`${tomorrow}T10:00`)
    await wait(1600)
    await glide(page.getByRole('button', { name: B('Plan my visit', 'Planifiko vizitën') }).first())
    await wait(2400)
    await say(C.planOut)
    await scrollSmooth(420, 1700)
    await wait(2200)

    // ---------------------------------------------------------------- 12. GPS on the phone
    mark('phone')
    await page.evaluate(() => localStorage.removeItem('stacknova.tour-progress.v1'))
    const route = await (await fetch(`${base}/api/v1/public/tours/${TOUR}?lang=${lang}`)).json()
    const first = route.stop_list.find((x) => x.place).place
    const walkRoute = await (
      await fetch(`${base}/api/v1/public/routes/walking?from=${START.latitude},${START.longitude}&to=${first.latitude},${first.longitude}`)
    ).json()
    await card(
      `<!doctype html><html><body style="margin:0;height:100vh;overflow:hidden;font-family:'Segoe UI',sans-serif;background:linear-gradient(120deg,#f3ebe4,#e8dccf)">
      <div style="position:absolute;left:90px;top:150px;max-width:520px;color:#30231f">
        <div style="font:600 15px 'Segoe UI';letter-spacing:.14em;text-transform:uppercase;color:#82252b">${C.phoneTitle}</div>
        <h2 style="font:700 46px/1.1 Georgia,serif;margin:12px 0 16px">${C.phoneH}</h2>
        <p style="font-size:22px;line-height:1.45;color:#5a4a42">${C.phoneP}</p>
        <p style="font-size:15px;color:#7a6a62;margin-top:22px">${C.phoneNote}</p></div>
      <div style="position:absolute;right:150px;top:24px;width:330px;height:672px;border-radius:44px;background:#1d1a18;box-shadow:0 30px 60px rgba(0,0,0,.35);padding:14px">
        <iframe id="phone" src="${base}/${lang}/tours/${TOUR}/navigate" allow="geolocation" style="width:100%;height:100%;border:0;border-radius:32px;background:#faf7f3"></iframe></div></body></html>`,
      1500,
      { cursor: true },
    )
    const phone = page.frameLocator('#phone')
    const startBtn = phone.getByRole('button', { name: B('Use my location and start', 'Përdor vendndodhjen time dhe nis') })
    await startBtn.evaluate((el) => el.scrollIntoView({ block: 'center' }))
    await wait(600)
    await glide(startBtn)
    await phone.getByTestId('nav-instruction').waitFor()
    await phone.locator('[data-testid="nav-panel"]').evaluate((el) => {
      el.scrollIntoView({ block: 'start' })
      window.scrollBy(0, -78)
    })
    await wait(2400)
    const pts = walkRoute.geometry
    for (const f of [0.25, 0.5, 0.75, 1]) {
      const [lat, lng] = pts[Math.min(pts.length - 1, Math.round(f * (pts.length - 1)))]
      await context.setGeolocation({ latitude: lat, longitude: lng, accuracy: 6 })
      await wait(2000)
    }
    await phone.getByText(B(/You have arrived at/, /Arritët te/)).waitFor()
    await wait(2400)

    // ---------------------------------------------------------------- 13. QR + museum
    mark('museum')
    await go(`${base}/q/h7jc5vs8`, () => page.waitForURL(`**/places/${MUSEUM}`))
    await say(C.qr)
    await wait(3200)
    await glide(page.getByRole('link', { name: B(/heritage/i, /trashëgimi/i) }).first())
    await page.waitForURL(`**/places/${MUSEUM}/heritage`)
    await say(C.museum)
    await wait(1400)
    await scrollSmooth(560, 2200)
    await glide(page.getByRole('tab').nth(2)).catch(() => {})
    await wait(2200)

    // ---------------------------------------------------------------- 14. Business owner
    if (OWNER) {
      mark('owner')
      await chapter(C.ownerTitle, C.ownerH)
      await go(`${base}/${lang}/business/login`)
      await say(C.owner)
      await glide(page.locator('input[type=email]'))
      await page.locator('input[type=email]').pressSequentially('hygertahulaj03@gmail.com', { delay: 30 })
      await glide(page.locator('input[type=password]'))
      await page.locator('input[type=password]').pressSequentially(OWNER, { delay: 30 })
      await glide(page.locator('form button[type=submit]'))
      await page.waitForURL('**/business/dashboard**')
      await say(C.ownerDash)
      await wait(3200)
      await glide(page.getByRole('link', { name: B('View business', 'Shih biznesin') }).first())
      await wait(3200)
    }

    // ---------------------------------------------------------------- 15–20. Municipality (approver)
    if (STAFF) {
      mark('municipality')
      await chapter(C.staffTitle, C.staffH)
      await go(`${base}/admin/login`)
      await say(C.login)
      await glide(page.locator('input[type=email]'))
      await page.locator('input[type=email]').pressSequentially('approver.dev@stacknova.test', { delay: 30 })
      await glide(page.locator('input[type=password]'))
      await page.locator('input[type=password]').pressSequentially(STAFF, { delay: 30 })
      await glide(page.locator('form button[type=submit]'))
      await page.waitForURL((u) => u.pathname.startsWith('/admin') && u.pathname !== '/admin/login')
      await say(C.dash)
      await wait(2800)
      await go(`${base}/admin/places`)
      await say(C.places)
      await wait(2600)
      await glide(page.locator('a[href*="/admin/places/"]').filter({ hasText: /Kulla e Sahatit|Clock Tower/ }).first())
      await wait(1500)
      await say(C.placeEdit)
      await scrollSmooth(500, 2000)
      await wait(2200)
      await go(`${base}/admin/business-requests`)
      await say(C.biz)
      await wait(2400)
      await glide(page.getByRole('link', { name: B('View details', 'Shiko hollësitë') }).first()).catch(() => {})
      await wait(1200)
      await say(C.bizDetail)
      await scrollSmooth(420, 1800)
      await wait(1600)
      await go(`${base}/admin/tours`)
      await say(C.adminTours)
      await glide(page.getByRole('button', { name: /Turi i qytetit|City Tour/ }).first())
      await wait(3200)
      await go(`${base}/admin/content-review`)
      await say(C.sources)
      await wait(2200)
      await scrollSmooth(380, 1600)
      await wait(1400)
      await go(`${base}/admin/events`)
      await say(C.events2)
      await wait(2600)

      // ---------------------------------------------------------------- 21–22. Administrator
      mark('administrator')
      await staffSignIn('dev.admin@stacknova.test')
      await go(`${base}/admin/staff`)
      await say(C.adminLogin)
      await wait(2200)
      await say(C.staff)
      await wait(2600)
      await go(`${base}/admin/qr`)
      await say(C.qrAdmin)
      await wait(3200)
      await go(`${base}/admin/activity`)
      await say(C.activity)
      await wait(2800)
      await go(`${base}/admin/knowledge`)
      await say(C.knowledge)
      await wait(3000)
    }

    // ---------------------------------------------------------------- Closing
    mark('closing')
    await card(
      `<!doctype html><html><body style="margin:0;height:100vh;display:grid;place-items:center;background:radial-gradient(circle at 30% 20%,#82252b,#2b2724 70%);color:#fffaf1;font-family:Georgia,serif">
      <style>@keyframes up{from{opacity:0;transform:translateY(14px)}to{opacity:1;transform:none}}.n{display:inline-block;margin:0 22px;text-align:center}.n b{display:block;font-size:40px}.n span{font:15px 'Segoe UI';color:#e8d8c8}</style>
      <div style="text-align:center;max-width:1040px"><h1 style="font-size:58px;margin:0 0 26px;animation:up 1s .2s both">${C.endH}</h1>
      <div style="animation:up 1s .7s both">${C.stats.map(([n, t]) => `<div class="n"><b>${n}</b><span>${t}</span></div>`).join('')}</div>
      <p style="font:400 18px/1.5 'Segoe UI';color:#efe4d6;margin-top:30px;animation:up 1s 1.2s both">${C.endP}</p>
      <p style="font:600 26px 'Segoe UI';color:#f3c98b;margin-top:16px;animation:up 1s 1.6s both">${C.thanks}</p>
      <p style="font:400 16px 'Segoe UI';color:#d8cbbd;margin-top:8px;animation:up 1s 1.9s both">StackNova · Arlinda Aliqkaj · Hygerta Hulaj · Leonita Murati · Leonita Mataj</p></div></body></html>`,
      7000,
    )
    await fade(true)
    mark('end')
  } finally {
    const video = page.video()
    await context.close()
    await browser.close()
    if (video) {
      const target = path.join(out, `StackNova-Gjakova-full-demo-${lang}.webm`)
      fs.rmSync(target, { force: true })
      fs.renameSync(await video.path(), target)
      console.log(`Video: ${target}`)
    }
  }
})().catch((error) => {
  console.error(error)
  process.exit(1)
})
