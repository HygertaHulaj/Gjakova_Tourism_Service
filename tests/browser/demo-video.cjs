// Records a ~2-minute narrated (captioned) demonstration video of the running app for the Municipality.
// Read-only apart from a staff sign-in. Albanian interface and captions.
//   $env:STACKNOVA_DEMO_STAFF_PASSWORD = '<approver.dev password>'; node tests/browser/demo-video.cjs [base-url]
// Output: tmp/demo-video/StackNova-Gjakova-demo.webm (1280x720). Everything shown is the live product; the GPS
// position on the navigation page is simulated near the Clock Tower and the caption says so.
const fs = require('node:fs')
const path = require('node:path')
const { chromium } = require('playwright')

const base = process.argv[2] ?? 'http://localhost:5180'
const out = path.join(__dirname, '..', '..', 'tmp', 'demo-video')
const TOUR = 'zbulo-zemren-e-gjakoves'
const MUSEUM = 'muzeu-etnografik-gjakove'
const password = process.env.STACKNOVA_DEMO_STAFF_PASSWORD
fs.mkdirSync(out, { recursive: true })

const CAPTION_CSS = `
#sn-demo-caption{position:fixed;left:50%;bottom:22px;transform:translateX(-50%);z-index:2147483647;
max-width:1080px;width:calc(100% - 64px);background:rgba(43,39,36,.92);color:#fffaf1;border-radius:16px;
padding:14px 22px;font:500 20px/1.35 system-ui,'Segoe UI',sans-serif;box-shadow:0 8px 30px rgba(0,0,0,.35);
pointer-events:none;transition:opacity .35s}
#sn-demo-caption b{display:block;font-size:13px;letter-spacing:.08em;text-transform:uppercase;color:#f3c98b;margin-bottom:3px}
`

async function caption(page, label, text, step) {
  await page.evaluate(
    ([css, label, text, step]) => {
      if (!document.getElementById('sn-demo-style')) {
        const style = document.createElement('style')
        style.id = 'sn-demo-style'
        style.textContent = css
        document.head.appendChild(style)
      }
      let box = document.getElementById('sn-demo-caption')
      if (!box) {
        box = document.createElement('div')
        box.id = 'sn-demo-caption'
        document.body.appendChild(box)
      }
      box.replaceChildren()
      const b = document.createElement('b')
      b.textContent = `${step} · ${label}`
      box.append(b, document.createTextNode(text))
    },
    [CAPTION_CSS, label, text, step],
  )
}

async function card(page, title, lines, ms) {
  await page.setContent(`<!doctype html><html><body style="margin:0;height:100vh;display:grid;place-items:center;
    background:radial-gradient(circle at 30% 20%,#82252b,#2b2724 70%);color:#fffaf1;font-family:Georgia,'Times New Roman',serif">
    <div style="text-align:center;max-width:980px;padding:0 40px">
      <div style="font:600 18px system-ui,sans-serif;letter-spacing:.14em;text-transform:uppercase;color:#f3c98b">Komuna e Gjakovës</div>
      <h1 style="font-size:64px;margin:14px 0 18px;line-height:1.05">${title}</h1>
      ${lines.map((l) => `<p style="font:400 24px/1.45 system-ui,sans-serif;margin:6px 0;color:#efe4d6">${l}</p>`).join('')}
    </div></body></html>`)
  await page.waitForTimeout(ms)
}

const ready3d = (page) =>
  page.waitForFunction(() => document.querySelector('.sn-city')?.getAttribute('aria-busy') === 'false', null, {
    timeout: 45000,
  })

;(async () => {
  const browser = await chromium.launch({ channel: 'msedge', headless: false, args: ['--window-size=1296,820'] })
  const context = await browser.newContext({
    viewport: { width: 1280, height: 720 },
    recordVideo: { dir: out, size: { width: 1280, height: 720 } },
    locale: 'sq-AL',
    permissions: ['geolocation'],
    geolocation: { latitude: 42.3817, longitude: 20.4289, accuracy: 8 },
  })
  // The short "how to walk" card is shown in person; skip it in the video.
  await context.addInitScript(() => {
    try {
      localStorage.setItem('stacknova.walk.hint.v1', 'seen')
    } catch {}
  })
  const page = await context.newPage()
  page.setDefaultTimeout(45000)
  const started = Date.now()
  const mark = (name) => console.log(`${((Date.now() - started) / 1000).toFixed(0).padStart(4)} s  ${name}`)

  try {
    // 0. Title
    mark('title')
    await card(
      page,
      'Vizito Gjakovën',
      ['Shërbim digjital turistik · prototipi MVP', 'StackNova · dhjetor 2026'],
      5000,
    )

    // 1. Home
    mark('home')
    await page.goto(`${base}/sq`)
    await caption(page, 'Faqja kryesore', 'Në shqip dhe anglisht: turi zyrtar, ecja 3D dhe muzeu, të lidhura në një përvojë.', '1 / 11')
    await page.waitForTimeout(3500)
    await page.mouse.wheel(0, 560)
    await page.waitForTimeout(4500)

    // 2. Official tour
    mark('tour')
    await page.goto(`${base}/sq/tours/${TOUR}`)
    await caption(page, 'Turi zyrtar i qytetit', 'Orari i Komunës, 90–120 minuta, me 7 ndalesa dhe progres për vizitorin.', '2 / 11')
    await page.waitForTimeout(4000)
    await page.getByTestId('walk-leg').first().scrollIntoViewIfNeeded()
    await page.mouse.wheel(0, -120)
    await caption(page, 'Turi zyrtar i qytetit', 'Ecja ndërmjet ndalesave ndjek rrugët e hartuara: distanca dhe koha reale.', '2 / 11')
    await page.waitForTimeout(4500)

    // 3. 3D map with the tour route
    mark('3d map')
    await page.goto(`${base}/sq/map?view=city&tour=${TOUR}`)
    await ready3d(page)
    await caption(page, 'Harta 3D e qytetit', 'Ndërtesat nga OpenStreetMap mbi relievin real; rruga e turit e vizatuar mbi rrugë.', '3 / 11')
    await page.waitForTimeout(6500)

    // 4. Street walk
    mark('street walk')
    await page.getByTestId('tour-walk').click()
    await page.getByTestId('street-walk').waitFor()
    await page.getByTestId('walk-speed').selectOption('fast')
    await caption(page, 'Ecje virtuale në rrugë', 'Në lartësinë e syve (1.7 m) përgjatë rrugës së turit, me pikat e njohura përreth.', '4 / 11')
    await page.getByTestId('walk-play').click()
    await page.waitForTimeout(8000)
    await page.getByTestId('walk-play').click()
    await page.getByRole('radio', { name: 'Ecje e lirë' }).click()
    await caption(page, 'Ecje e lirë', 'Vetëm nëpër rrugët e hartuara: kurrë përmes ndërtesave apo lumit.', '4 / 11')
    await page.keyboard.down('ArrowUp')
    await page.waitForTimeout(3500)
    await page.keyboard.up('ArrowUp')
    await page.waitForTimeout(800)
    await page.getByRole('button', { name: 'Kthehu te harta' }).click()
    await page.waitForTimeout(1500)

    // 5. Terrain outside the town
    mark('terrain')
    await page.goto(`${base}/sq/map?view=city&place=shpellat-e-kusarit`)
    await ready3d(page)
    await caption(page, 'Relievi i terrenit', 'Gjithë rajoni në 3D me terren Copernicus 30 m: Shpellat e Kusarit.', '5 / 11')
    await page.waitForTimeout(5500)
    await page.goto(`${base}/sq/map?view=city&place=drini-i-bardhe-ura-e-fshajte`)
    await ready3d(page)
    await caption(page, 'Relievi i terrenit', 'Kanioni i Drinit të Bardhë dhe Ura e Fshajtë.', '5 / 11')
    await page.waitForTimeout(5500)

    // 6. 2D map of the region
    mark('2d map')
    await page.goto(`${base}/sq/map`)
    await page.waitForTimeout(1500)
    await caption(page, 'Harta 2D', 'Të gjitha vendet e publikuara; funksionon edhe pa internet me të dhëna lokale.', '6 / 11')
    await page.waitForTimeout(5000)

    // 7. Museum story
    mark('museum')
    await page.goto(`${base}/sq/places/${MUSEUM}/heritage`)
    await caption(page, 'Muzeu Etnografik', 'Histori, kronologji dhe koleksione nga tekste të miratuara, me burime.', '7 / 11')
    await page.waitForTimeout(3500)
    await page.mouse.wheel(0, 520)
    await page.waitForTimeout(4000)

    // 8. Visit planner
    mark('planner')
    await page.goto(`${base}/sq/plan?minutes=180`)
    await caption(page, 'Planifikuesi i vizitës', 'Itinerar sipas kohës që keni dhe orareve, me kohë ecjeje nëpër rrugë reale.', '8 / 11')
    const tomorrow = new Date(Date.now() + 24 * 3600 * 1000).toISOString().slice(0, 10)
    await page.locator('input[type="radio"][value="later"]').check()
    await page.locator('input[type="datetime-local"]').fill(`${tomorrow}T10:00`)
    await page.waitForTimeout(1000)
    await page.getByRole('button', { name: /Planifiko/ }).first().click()
    await page.waitForTimeout(2500)
    await page.mouse.wheel(0, 420)
    await page.waitForTimeout(4000)

    // 9. GPS walking navigation (simulated position)
    mark('navigation')
    await page.goto(`${base}/sq/tours/${TOUR}/navigate`)
    await page.getByRole('button', { name: 'Përdor vendndodhjen time dhe nis' }).click()
    await page.getByTestId('nav-instruction').waitFor()
    await caption(page, 'Navigim në këmbë me GPS', 'Udhëzime kthesë pas kthese, rillogaritje dhe mbërritje (pozicion i simuluar për video).', '9 / 11')
    await page.waitForTimeout(7000)

    // 10. QR
    mark('qr')
    await page.goto(`${base}/q/h7jc5vs8`)
    await page.waitForURL(`**/places/${MUSEUM}`)
    await caption(page, 'Kodet QR', 'Një kod i printuar hap vendin në gjuhën e vizitorit.', '10 / 11')
    await page.waitForTimeout(4500)

    // 11. Staff workflow
    mark('admin')
    if (password) {
      await page.goto(`${base}/admin/login`)
      await caption(page, 'Paneli komunal', 'Redaktori përgatit, një aprovues tjetër publikon; çdo veprim regjistrohet.', '11 / 11')
      await page.getByLabel(/^(Email|Email-i)$/).fill('approver.dev@stacknova.test')
      await page.getByLabel(/^(Password|Fjalëkalimi)$/).fill(password)
      await page.getByRole('button', { name: /^(Sign in|Hyr)$/ }).click()
      await page.waitForURL((u) => u.pathname.startsWith('/admin') && u.pathname !== '/admin/login')
      await caption(page, 'Paneli komunal', 'Redaktori përgatit, një aprovues tjetër publikon; çdo veprim regjistrohet.', '11 / 11')
      await page.waitForTimeout(3500)
      await page.goto(`${base}/admin/tours`)
      await caption(page, 'Paneli komunal', 'Turet zyrtare, vendet, ngjarjet, bizneset dhe kodet QR menaxhohen këtu.', '11 / 11')
      await page.waitForTimeout(4500)
    }

    // Closing
    mark('closing')
    await card(
      page,
      'Faleminderit',
      [
        'Gati për Validation Lab · 3 dhjetor 2026',
        'Në pritje nga Komuna: orare, leje për fotot, modele 3D autentike',
      ],
      6000,
    )
    mark('end')
  } finally {
    const video = page.video()
    await context.close()
    await browser.close()
    if (video) {
      const target = path.join(out, 'StackNova-Gjakova-demo.webm')
      fs.rmSync(target, { force: true })
      fs.renameSync(await video.path(), target)
      console.log(`Video: ${target}`)
    }
  }
})().catch((error) => {
  console.error(error)
  process.exit(1)
})
