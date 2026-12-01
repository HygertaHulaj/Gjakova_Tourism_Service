// Records the storytelling demonstration video (about 2.5 minutes, Albanian) of the live app for the Municipality:
// one visitor's day, from planning at home, to exploring in 3D, walking the town with GPS, the museum, and the
// municipal team behind it. Smooth fades between scenes, a visible cursor that glides to each control, camera flights
// in one continuous 3D session, and a phone mock-up for the GPS walk (the position is simulated; the caption says so).
//   $env:STACKNOVA_DEMO_STAFF_PASSWORD = '<approver.dev password>'; node tests/browser/demo-story.cjs [base-url]
// Output: tmp/demo-video/StackNova-Gjakova-story.webm (1280x720). Read-only apart from a staff sign-in.
const fs = require('node:fs')
const path = require('node:path')
const { chromium } = require('playwright')

const base = process.argv[2] ?? 'http://localhost:5180'
const out = path.join(__dirname, '..', '..', 'tmp', 'demo-video')
const TOUR = 'zbulo-zemren-e-gjakoves'
const MUSEUM = 'muzeu-etnografik-gjakove'
const START = { latitude: 42.3817, longitude: 20.4289 } // ~150 m from the Clock Tower
const password = process.env.STACKNOVA_DEMO_STAFF_PASSWORD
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

;(async () => {
  const browser = await chromium.launch({ channel: 'msedge', headless: false, args: ['--window-size=1296,820'] })
  const context = await browser.newContext({
    viewport: { width: 1280, height: 720 },
    recordVideo: { dir: out, size: { width: 1280, height: 720 } },
    locale: 'sq-AL',
    permissions: ['geolocation'],
    geolocation: { ...START, accuracy: 8 },
  })
  await context.addInitScript(stage)
  const page = await context.newPage()
  page.setDefaultTimeout(45000)
  const t0 = Date.now()
  const mark = (s) => console.log(`${String(Math.round((Date.now() - t0) / 1000)).padStart(4)} s  ${s}`)
  const wait = (ms) => page.waitForTimeout(ms)
  let mouse = { x: 640, y: 360 }

  const say = (label, text) => page.evaluate(([l, t]) => window.__snSay?.(l, t), [label, text])
  const fade = async (on) => {
    await page.evaluate((v) => window.__snFade?.(v), on)
    await wait(750)
  }
  async function go(url, ready) {
    await fade(true)
    await page.goto(url)
    if (ready) await ready()
    await wait(400)
    await fade(false)
  }
  async function glide(locator, { click = true, steps = 28 } = {}) {
    await locator.scrollIntoViewIfNeeded()
    const box = await locator.boundingBox()
    const x = box.x + box.width / 2
    const y = box.y + box.height / 2
    await page.mouse.move(x, y, { steps })
    mouse = { x, y }
    await wait(250)
    if (click) await page.mouse.click(x, y)
  }
  async function scrollSmooth(px, ms = 1800) {
    await page.evaluate((d) => window.scrollBy({ top: d, behavior: 'smooth' }), px)
    await wait(ms)
  }
  const ready3d = () =>
    page.waitForFunction(() => document.querySelector('.sn-city')?.getAttribute('aria-busy') === 'false', null, { timeout: 45000 })
  async function orbit(dx, ms) {
    // Right-button drag rotates the 3D camera, as a visitor would.
    await page.mouse.move(900, 420)
    await page.mouse.down({ button: 'right' })
    await page.mouse.move(900 + dx, 400, { steps: Math.round(ms / 16) })
    await page.mouse.up({ button: 'right' })
  }
  async function storyCard(html, ms, { cursor = false } = {}) {
    await fade(true)
    // Title cards hide the cursor with a rule in the card itself (setContent reuses the document).
    await page.setContent(cursor ? html : html.replace('<body', '<style>#sn-cursor{display:none!important}</style><body'))
    await wait(300)
    await fade(false)
    await wait(ms)
  }

  try {
    // ---- Opening ------------------------------------------------------------------------------------------
    mark('opening')
    await storyCard(
      `<!doctype html><html><body style="margin:0;height:100vh;overflow:hidden;background:#2b2724;font-family:Georgia,serif">
      <img src="${base}/editorial/gjakova-bazaar-1280.webp" style="position:absolute;inset:0;width:100%;height:100%;
        object-fit:cover;animation:kb 9s ease-out forwards;filter:brightness(.62)">
      <style>@keyframes kb{from{transform:scale(1.02)}to{transform:scale(1.12) translate(-1.5%,-1%)}}
      @keyframes up{from{opacity:0;transform:translateY(18px)}to{opacity:1;transform:none}}</style>
      <div style="position:absolute;left:80px;bottom:110px;color:#fffaf1;max-width:820px">
        <div style="font:600 17px 'Segoe UI',sans-serif;letter-spacing:.16em;text-transform:uppercase;color:#f3c98b;animation:up 1s .3s both">Komuna e Gjakovës · Vizito Gjakovën</div>
        <h1 style="font-size:64px;line-height:1.05;margin:12px 0;animation:up 1s .7s both">Gjakova, mes çarshisë dhe lumit</h1>
        <p style="font:400 25px/1.4 'Segoe UI',sans-serif;color:#efe4d6;animation:up 1s 1.3s both">Historia e një vizite — nga plani në shtëpi, deri te hapat në Çarshinë e Madhe.</p>
      </div>
      <div style="position:absolute;right:16px;bottom:10px;font:12px 'Segoe UI',sans-serif;color:#d8cbbd">Foto: Shkëlzen Rexha · CC BY-SA 3.0</div>
      </body></html>`,
      6500,
    )

    // ---- Act 1: planning at home ----------------------------------------------------------------------------
    mark('home')
    await go(`${base}/sq`)
    await say('1 · Para udhëtimit', 'Arta po planifikon një fundjavë në Gjakovë. Hap Vizito Gjakovën — në shqip ose anglisht.')
    await wait(3200)
    await scrollSmooth(470)
    await say('1 · Para udhëtimit', 'Faqja e parë e lidh gjithçka: turin zyrtar, ecjen në 3D dhe historinë e muzeut.')
    await wait(2800)
    await glide(page.getByRole('link', { name: /Turi i qytetit/ }).first())
    await page.waitForURL(`**/tours/${TOUR}`)
    mark('tour')
    await say('Turi zyrtar i qytetit', 'Orari i Komunës: 7 ndalesa, 90–120 minuta, nga Sahat Kulla deri te Muzeu Etnografik.')
    await wait(3500)
    await scrollSmooth(620, 2200)
    await say('Turi zyrtar i qytetit', 'Ecja ndërmjet ndalesave llogaritet nëpër rrugët e vërteta — jo në vijë ajrore.')
    await wait(3200)
    await scrollSmooth(-900, 1600)

    // ---- Act 2: exploring in 3D -----------------------------------------------------------------------------
    mark('3d')
    await glide(page.getByRole('button', { name: /Fillo turin virtual|Vazhdo turin virtual/ }))
    await page.waitForURL('**/map**')
    await ready3d()
    await say('2 · Eksploron virtualisht', 'Harta 3D e Gjakovës: 23 000 ndërtesa nga OpenStreetMap mbi relievin real të terrenit.')
    await wait(1500)
    await orbit(260, 3800)
    await wait(800)
    await say('2 · Eksploron virtualisht', 'Vija e kuqe është rruga e turit. Ndalesa pas ndalese, kamera e shoqëron.')
    await glide(page.getByRole('button', { name: 'Ndalesa tjetër' }))
    await wait(2800)

    mark('street walk')
    await glide(page.getByTestId('tour-walk'))
    await page.getByTestId('street-walk').waitFor()
    await say('Ecje në rrugë', 'Tani ecën vetë rrugën, në lartësinë e syve — 1.7 metra mbi tokë.')
    await wait(1200)
    await glide(page.getByTestId('walk-speed'), { click: false })
    await page.getByTestId('walk-speed').selectOption('fast')
    await glide(page.getByTestId('walk-play'))
    await wait(4500)
    await say('Ecje në rrugë', 'Pikat e njohura shfaqen ndërsa kalon pranë tyre: Kulla e Sahatit, Çarshia, Xhamia e Hadumit.')
    await wait(5000)
    await glide(page.getByTestId('walk-play'))
    await wait(600)
    await glide(page.getByRole('button', { name: 'Kthehu te harta' }))
    await say('Ecje në rrugë', 'Një prekje dhe kthehet saktësisht te pamja ku ishte.')
    await wait(2600)

    // ---- Act 3: beyond the town ------------------------------------------------------------------------------
    mark('region')
    await glide(page.getByRole('button', { name: 'Mbyll' }).first()).catch(() => {})
    await say('3 · Përtej qytetit', 'Gjithë rajoni është në hartë: shpellat, parqet dhe kanioni i Drinit të Bardhë.')
    const search = page.locator('#map-search')
    await glide(search)
    await search.pressSequentially('Kusar', { delay: 110 })
    await wait(500)
    await glide(page.getByRole('option', { name: /Shpellat e Kusarit/ }))
    await say('3 · Përtej qytetit', 'Fluturim drejt Shpellave të Kusarit, 9 km nga qyteti — relievi nga modeli Copernicus.')
    await wait(6500)
    await glide(search)
    await search.fill('')
    await search.pressSequentially('Fshaj', { delay: 110 })
    await wait(500)
    await glide(page.getByRole('option', { name: /Ura e Fshajtë/ }))
    await say('3 · Përtej qytetit', 'Pastaj te kanioni i Drinit të Bardhë dhe Ura e Fshajtë.')
    await wait(5000)
    await say('3 · Përtej qytetit', 'Çdo vend ka përshkrimin e miratuar nga Komuna. Harta 2D punon edhe pa internet.')
    await wait(3000)

    // ---- Act 4: in Gjakova, on foot (phone) -------------------------------------------------------------------
    mark('phone')
    // On the day she starts the tour from the beginning (the 3D preview moved her progress along).
    await page.evaluate(() => localStorage.removeItem('stacknova.tour-progress.v1'))
    const route = await (
      await fetch(`${base}/api/v1/public/tours/${TOUR}?lang=sq`)
    ).json()
    const first = route.stop_list.find((s) => s.place).place
    const walk = await (
      await fetch(
        `${base}/api/v1/public/routes/walking?from=${START.latitude},${START.longitude}&to=${first.latitude},${first.longitude}`,
      )
    ).json()
    await storyCard(
      `<!doctype html><html><body style="margin:0;height:100vh;overflow:hidden;font-family:'Segoe UI',sans-serif;
        background:linear-gradient(120deg,#f3ebe4,#e8dccf)">
        <div style="position:absolute;left:90px;top:150px;max-width:520px;color:#30231f">
          <div style="font:600 15px 'Segoe UI';letter-spacing:.14em;text-transform:uppercase;color:#82252b">4 · Në Gjakovë, në këmbë</div>
          <h2 style="font:700 46px/1.1 Georgia,serif;margin:12px 0 16px">E shtuna në mëngjes. Arta del në rrugë.</h2>
          <p style="font-size:22px;line-height:1.45;color:#5a4a42">Navigimi në këmbë e udhëzon kthesë pas kthese deri te ndalesa e parë — dhe e rillogarit rrugën nëse devijon.</p>
          <p style="font-size:15px;color:#7a6a62;margin-top:22px">Vendndodhja mbetet në telefon dhe nuk ruhet. (Pozicioni në këtë video është i simuluar.)</p>
        </div>
        <div style="position:absolute;right:150px;top:24px;width:330px;height:672px;border-radius:44px;background:#1d1a18;
          box-shadow:0 30px 60px rgba(0,0,0,.35);padding:14px">
          <iframe id="phone" src="${base}/sq/tours/${TOUR}/navigate" allow="geolocation"
            style="width:100%;height:100%;border:0;border-radius:32px;background:#faf7f3"></iframe>
        </div></body></html>`,
      1500,
      { cursor: true },
    )
    const phone = page.frameLocator('#phone')
    await glide(phone.getByRole('button', { name: 'Përdor vendndodhjen time dhe nis' }))
    await phone.getByTestId('nav-instruction').waitFor()
    // Keep the instruction and the map in view on the phone screen.
    await page
      .frameLocator('#phone')
      .locator('[data-testid="nav-panel"]')
      .evaluate((el) => {
        el.scrollIntoView({ block: 'start' })
        window.scrollBy(0, -78)
      })
    await wait(2500)
    const points = walk.geometry
    const picks = [0.2, 0.4, 0.6, 0.8, 1].map((f) => points[Math.min(points.length - 1, Math.round(f * (points.length - 1)))])
    for (const [lat, lng] of picks) {
      await context.setGeolocation({ latitude: lat, longitude: lng, accuracy: 6 })
      await wait(2100)
    }
    await phone.getByText(/Arritët te/).waitFor()
    await wait(2500)

    // ---- Act 5: the museum -------------------------------------------------------------------------------------
    mark('museum')
    await go(`${base}/q/h7jc5vs8`, () => page.waitForURL(`**/places/${MUSEUM}`))
    await say('5 · Në muze', 'Në hyrje të Muzeut Etnografik skanon një kod QR — faqja hapet në gjuhën e saj.')
    await wait(3500)
    await glide(page.getByRole('link', { name: /trashëgimi/i }).first())
    await page.waitForURL(`**/places/${MUSEUM}/heritage`)
    await say('5 · Në muze', 'Historia e shtëpisë, kronologjia dhe koleksionet — nga tekste të miratuara, me burime.')
    await wait(1500)
    await scrollSmooth(560, 2400)
    await wait(2200)

    // ---- Act 6: the rest of the day -----------------------------------------------------------------------------
    mark('planner')
    await go(`${base}/sq/plan?minutes=180`)
    await say('6 · Pjesa tjetër e ditës', 'Kanë mbetur tri orë. Planifikuesi ndërton itinerarin sipas orareve dhe ecjes reale.')
    const tomorrow = new Date(Date.now() + 86400000).toISOString().slice(0, 10)
    await page.locator('input[type="radio"][value="later"]').check()
    await page.locator('input[type="datetime-local"]').fill(`${tomorrow}T10:00`)
    await wait(800)
    await glide(page.getByRole('button', { name: /Planifiko/ }).first())
    await wait(2500)
    await scrollSmooth(380, 1600)
    await wait(2000)

    // ---- Act 7: the Municipality behind it -----------------------------------------------------------------------
    if (password) {
      mark('municipality')
      await go(`${base}/admin/login`)
      await say('7 · Pas skenës: Komuna', 'Gjithçka që sheh vizitori kalon nga stafi komunal.')
      await glide(page.getByLabel(/^(Email|Email-i)$/))
      await page.getByLabel(/^(Email|Email-i)$/).pressSequentially('approver.dev@stacknova.test', { delay: 35 })
      await glide(page.getByLabel(/^(Password|Fjalëkalimi)$/))
      await page.getByLabel(/^(Password|Fjalëkalimi)$/).pressSequentially(password, { delay: 35 })
      await glide(page.getByRole('button', { name: /^(Sign in|Hyr)$/ }))
      await page.waitForURL((u) => u.pathname.startsWith('/admin') && u.pathname !== '/admin/login')
      await wait(1800)
      await glide(page.getByRole('link', { name: 'Turet' }))
      await say('7 · Pas skenës: Komuna', 'Redaktori përgatit, një aprovues tjetër publikon — çdo veprim regjistrohet në auditim.')
      await wait(4200)
    }

    // ---- Closing -------------------------------------------------------------------------------------------------
    mark('closing')
    await storyCard(
      `<!doctype html><html><body style="margin:0;height:100vh;display:grid;place-items:center;
        background:radial-gradient(circle at 30% 20%,#82252b,#2b2724 70%);color:#fffaf1;font-family:Georgia,serif">
        <style>@keyframes up{from{opacity:0;transform:translateY(14px)}to{opacity:1;transform:none}}
        .n{display:inline-block;margin:0 22px;text-align:center}.n b{display:block;font-size:40px}.n span{font:15px 'Segoe UI';color:#e8d8c8}</style>
        <div style="text-align:center;max-width:1000px">
          <h1 style="font-size:58px;margin:0 0 26px;animation:up 1s .2s both">Vizito Gjakovën</h1>
          <div style="animation:up 1s .7s both">
            <div class="n"><b>8</b><span>vende të publikuara</span></div>
            <div class="n"><b>2</b><span>ture zyrtare</span></div>
            <div class="n"><b>23 000</b><span>ndërtesa në 3D</span></div>
            <div class="n"><b>2</b><span>gjuhë</span></div>
          </div>
          <p style="font:400 21px/1.5 'Segoe UI';color:#efe4d6;margin-top:30px;animation:up 1s 1.2s both">
            Hapat e ardhshëm me Komunën: oraret, lejet për fotot, modele 3D autentike dhe testimi në telefona.</p>
          <p style="font:600 26px 'Segoe UI';color:#f3c98b;margin-top:18px;animation:up 1s 1.6s both">Faleminderit</p>
        </div></body></html>`,
      7000,
    )
    await fade(true)
    mark('end')
  } finally {
    const video = page.video()
    await context.close()
    await browser.close()
    if (video) {
      const target = path.join(out, 'StackNova-Gjakova-story.webm')
      fs.rmSync(target, { force: true })
      fs.renameSync(await video.path(), target)
      console.log(`Video: ${target}`)
    }
  }
})().catch((error) => {
  console.error(error)
  process.exit(1)
})
