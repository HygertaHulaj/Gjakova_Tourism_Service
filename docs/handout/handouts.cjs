// Builds the one-page pilot proposal and solution brief, in Albanian and English, as A4 PDFs.
// node docs/handout/handouts.cjs   (uses Playwright from tests/browser)  →  docs/handout/*.pdf
const fs = require('node:fs')
const path = require('node:path')
const { chromium } = require(path.join(__dirname, '..', '..', 'tests', 'browser', 'node_modules', 'playwright'))

const out = __dirname
// Fonts come from the project (OFL, @fontsource) and are embedded in each PDF; nothing is loaded from the internet.
const fontDir = path.join(__dirname, '..', '..', 'frontend', 'node_modules', '@fontsource')
const face = (family, pkg, file, weight) =>
  `@font-face{font-family:'${family}';font-weight:${weight};src:url('file:///${path.join(fontDir, pkg, 'files', file).split(path.sep).join('/')}') format('woff2')}`
const FONTS = [['Alegreya', 'alegreya', 500], ['Alegreya', 'alegreya', 700], ['Alegreya Sans', 'alegreya-sans', 400], ['Alegreya Sans', 'alegreya-sans', 700]]
  .flatMap(([f, pkg, w]) => [face(f, pkg, `${pkg}-latin-${w}-normal.woff2`, w), face(f, pkg, `${pkg}-latin-ext-${w}-normal.woff2`, w)])
  .join('')
const CSS = `
@page { size: A4; margin: 0 }
* { box-sizing: border-box; margin: 0 }
body { font-family: 'Alegreya Sans', 'Segoe UI', sans-serif; color: #2b2724; background: #faf5ec; font-size: 10.6pt; line-height: 1.36 }
.page { width: 210mm; height: 297mm; padding: 14mm 15mm 12mm; display: flex; flex-direction: column; overflow: hidden }
.band { background: #2b2724; color: #faf5ec; margin: -14mm -15mm 7mm; padding: 10mm 15mm 7mm; border-bottom: 3mm solid #82252b }
.eyebrow { font-size: 8.5pt; font-weight: 700; letter-spacing: .14em; text-transform: uppercase; color: #f3c98b }
h1 { font-family: 'Alegreya', Georgia, serif; font-size: 25pt; line-height: 1.05; margin-top: 2mm }
.sub { color: #e8dccd; margin-top: 2mm; font-size: 10.5pt }
h2 { font-family: 'Alegreya', Georgia, serif; font-size: 13pt; line-height: 1.15; color: #82252b; margin: 0 0 1.6mm; overflow-wrap: break-word }
.grid { display: grid; grid-template-columns: 1fr 1fr; gap: 4.5mm }
.box { min-width: 0; overflow: hidden; background: #fffdf8; border: .3mm solid #e2d5c6; border-radius: 3mm; padding: 4mm 4.5mm }
.box.dark { background: #82252b; border: none; color: #faf5ec }
.box.dark h2 { color: #f3c98b }
.box.green { background: #2f5a3f; border: none; color: #faf5ec }
.box.green h2 { color: #f3c98b }
.full { grid-column: 1 / 3 }
ul { padding-left: 4.5mm } li { margin: .8mm 0 }
table { width: 100%; border-collapse: collapse; font-size: 9.8pt }
th, td { text-align: left; padding: 1.4mm 2mm; border-bottom: .3mm solid #e2d5c6; vertical-align: top }
th { color: #82252b; font-size: 8.6pt; text-transform: uppercase; letter-spacing: .06em }
.foot { margin-top: auto; padding-top: 3mm; font-size: 8.3pt; color: #6b5a50; border-top: .3mm solid #e2d5c6; display: flex; justify-content: space-between; gap: 6mm }
b { color: inherit }
.tag { display: inline-block; background: #f3c98b; color: #2b2724; border-radius: 99px; padding: .3mm 2.4mm; font-size: 8.4pt; font-weight: 700 }
`
const page = (body) => `<!doctype html><html><head><meta charset="utf-8">
<style>${FONTS}${CSS}</style></head><body><div class="page">${body}</div></body></html>`

const TEAM = 'Arlinda Aliqkaj · Hygerta Hulaj · Leonita Murati · Leonita Mataj'

const docs = {
  'Propozimi_pilot_StackNova': page(`
<div class="band"><p class="eyebrow">StackNova · Propozim për pilot</p>
<h1>Vizito Gjakovën – piloti 6-javor me Komunën</h1>
<p class="sub">Qëllimi është të testojmë platformën në kushte reale: sa e dobishme është për vizitorët, sa lehtë menaxhohet nga Komuna dhe si ndihmon në promovimin e bizneseve lokale.</p></div>
<div class="grid">
<div class="box"><h2>Çfarë do të testojmë?</h2><ul>
<li><b>Përvojën e vizitorëve:</b> hartën 2D dhe 3D, navigimin me GPS, informacionet për atraksionet dhe planifikimin e vizitave.</li>
<li><b>Kodet QR në 4 lokacione:</b> Sahat Kulla, Xhamia e Hadumit, Çarshia e Madhe dhe Muzeu Etnografik.</li>
<li><b>Menaxhimin nga Komuna:</b> shtimin, përditësimin, përkthimin dhe miratimin e informacioneve.</li>
<li><b>Bizneset lokale:</b> regjistrimin dhe publikimin në hartë pas miratimit nga Komuna.</li></ul></div>
<div class="box"><h2>Kush do të përfshihet?</h2><ul>
<li><b>2–4 punonjës të Komunës</b> për menaxhimin dhe miratimin e përmbajtjes.</li>
<li><b>Zyra e informimit turistik</b> dhe Muzeu Etnografik.</li>
<li><b>Vizitorë vendas dhe ndërkombëtarë,</b> diaspora dhe studentë, në shqip dhe anglisht.</li>
<li><b>5–10 biznese lokale:</b> restorante, hotele dhe zejtarë.</li></ul></div>
<div class="box full"><h2>Plani i realizimit – 6 javë</h2>
<table><tr><th style="width:16%">Java</th><th>Aktiviteti</th></tr>
<tr><td>1</td><td>Trajnimi i stafit, plotësimi i informacioneve dhe publikimi në një adresë testuese.</td></tr>
<tr><td>2</td><td>Vendosja e kodeve QR dhe hapja e portalit për bizneset lokale.</td></tr>
<tr><td>3–5</td><td>Testimi nga vizitorët, mbledhja e përshtypjeve dhe përmirësimi i platformës.</td></tr>
<tr><td>6</td><td>Analiza e rezultateve, raporti përfundimtar dhe vendimi i përbashkët për vazhdimin.</td></tr></table></div>
<div class="box"><h2>Si do ta matim suksesin?</h2><ul>
<li><b>200+</b> vizita në platformë dhe <b>100+</b> skanime të kodeve QR.</li>
<li><b>70%+</b> e vizitorëve të anketuar e vlerësojnë platformën si të dobishme (4 ose 5 nga 5).</li>
<li>Stafi publikon një atraksion të ri brenda <b>30 minutave</b>, pa ndihmën tonë.</li>
<li>Informacione të verifikuara për të gjitha <b>7 ndalesat</b> e turit të qytetit.</li>
<li><b>5+</b> biznese të verifikuara në hartë.</li></ul>
<p style="margin-top:1.5mm;font-size:8.8pt;color:#6b5a50">Objektivat janë orientuese dhe përcaktohen në bashkëpunim me Komunën.</p></div>
<div class="box dark"><h2>Çfarë na duhet nga Komuna?</h2><ul>
<li>Një person kontakti dhe kohë për dy seanca trajnimi.</li>
<li>Informacione zyrtare për atraksionet, historinë dhe oraret e vizitave.</li>
<li>Leje me shkrim për përdorimin e fotografive.</li>
<li>Leje për vendosjen e kodeve QR në monumente.</li>
<li>Adresë interneti dhe infrastrukturë për publikimin e platformës, ose miratim për një zgjidhje të përkohshme.</li>
<li>Mbështetje për përfshirjen e vizitorëve dhe bizneseve lokale.</li></ul></div>
</div>
<div class="foot"><span>StackNova: ${TEAM}</span><span>Validation Lab · 3 dhjetor 2026</span></div>`),

  'StackNova_Pilot_Proposal_EN': page(`
<div class="band"><p class="eyebrow">StackNova · Pilot proposal</p>
<h1>Visit Gjakova – a 6-week municipal pilot</h1>
<p class="sub">Our goal is to test the platform in real conditions: how useful it is for visitors, how easily the Municipality can manage it, and how it helps promote local businesses.</p></div>
<div class="grid">
<div class="box"><h2>What will we test?</h2><ul>
<li><b>Visitor experience:</b> 2D and 3D maps, GPS navigation, attraction information and visit planning.</li>
<li><b>QR codes at 4 locations:</b> Clock Tower, Hadum Mosque, Grand Bazaar and Ethnographic Museum.</li>
<li><b>Municipal management:</b> adding, updating, translating and approving information.</li>
<li><b>Local businesses:</b> registration and publication on the map following municipal approval.</li></ul></div>
<div class="box"><h2>Who will be involved?</h2><ul>
<li><b>2–4 municipal employees</b> to manage and approve content.</li>
<li><b>Tourist Information Office</b> and the Ethnographic Museum.</li>
<li><b>Domestic and international visitors,</b> the diaspora and students, in Albanian and English.</li>
<li><b>5–10 local businesses:</b> restaurants, hotels and artisans.</li></ul></div>
<div class="box full"><h2>Implementation plan – 6 weeks</h2>
<table><tr><th style="width:16%">Week</th><th>Activity</th></tr>
<tr><td>1</td><td>Staff training, completion of information and publication on a test website.</td></tr>
<tr><td>2</td><td>Installation of QR codes and launch of the local business portal.</td></tr>
<tr><td>3–5</td><td>Visitor testing, feedback collection and platform improvements.</td></tr>
<tr><td>6</td><td>Analysis of results, final report and a joint decision on next steps.</td></tr></table></div>
<div class="box"><h2>How will we measure success?</h2><ul>
<li><b>200+</b> platform visits and <b>100+</b> QR code scans.</li>
<li><b>70%+</b> of surveyed visitors rate the platform as useful (4 or 5 out of 5).</li>
<li>Staff publish a new attraction within <b>30 minutes</b> without our assistance.</li>
<li>Verified information for all <b>7 stops</b> on the city tour.</li>
<li><b>5+</b> verified businesses on the map.</li></ul>
<p style="margin-top:1.5mm;font-size:8.8pt;color:#6b5a50">Targets are indicative and will be agreed with the Municipality.</p></div>
<div class="box dark"><h2>What we need from the Municipality</h2><ul>
<li>A contact person and time for two training sessions.</li>
<li>Official information on attractions, history and opening hours.</li>
<li>Written permission to use photographs.</li>
<li>Permission to install QR codes at monuments.</li>
<li>A web address and hosting infrastructure, or approval for a temporary solution.</li>
<li>Support in involving visitors and local businesses.</li></ul></div>
</div>
<div class="foot"><span>StackNova: ${TEAM}</span><span>Validation Lab · 3 December 2026</span></div>`),

  'solution-brief-sq': page(`
<div class="band"><p class="eyebrow">StackNova · Përmbledhje e zgjidhjes</p>
<h1>Vizito Gjakovën</h1>
<p class="sub">Një faqe dhe aplikacion në ueb ku vizitori gjen gjithçka për Gjakovën në një vend: trashëgiminë, turet zyrtare, ngjarjet dhe bizneset lokale, të verifikuara nga Komuna, në shqip dhe anglisht.</p></div>
<div class="grid">
<div class="box full"><h2>Çfarë bën platforma</h2>
<div class="grid" style="gap:2mm 6mm"><ul>
<li><b>Harta e qytetit në 2D dhe 3D</b>, me relievin real dhe vendet e publikuara; punon edhe pa internet.</li>
<li><b>Turet zyrtare</b> të Komunës, me orar dhe rrugë ecjeje nëpër rrugë reale.</li>
<li><b>Navigim në këmbë me GPS</b>, kthesë pas kthese, deri te çdo ndalesë.</li>
<li><b>Ecje virtuale</b> nëpër rrugët e qytetit, për ta parë para vizitës.</li></ul><ul>
<li><b>Historia e vendeve dhe e Muzeut Etnografik</b>, nga tekste të miratuara.</li>
<li><b>Planifikuesi i vizitës</b> sipas kohës, interesave dhe orareve.</li>
<li><b>Kode QR</b> te monumentet, që hapin faqen në gjuhën e vizitorit.</li>
<li><b>Ngjarjet dhe bizneset lokale</b> në hartë, pas verifikimit nga Komuna.</li></ul></div></div>
<div class="box"><h2>Kush e përdor</h2><ul>
<li><b>Vizitorët</b> (turistë, diaspora): falas, pa llogari, në telefon ose kompjuter.</li>
<li><b>Komuna:</b> përgatit dhe miraton përmbajtjen. Asgjë nuk publikohet pa miratimin e një personi të dytë dhe çdo veprim regjistrohet.</li>
<li><b>Bizneset lokale:</b> aplikojnë vetë në portal; Komuna i verifikon.</li></ul></div>
<div class="box green"><h2>Pse ndryshe nga Google Maps</h2><ul>
<li>Informacion <b>zyrtar dhe i verifikuar</b> nga Komuna.</li>
<li>Ture me orar, histori nga muzeu, kode QR te monumentet.</li>
<li>Gjakova në 3D dhe hartë që punon pa internet.</li>
<li>Komuna kontrollon përmbajtjen dhe të dhënat.</li></ul></div>
<div class="box"><h2>Çfarë i duhet për të funksionuar</h2><ul>
<li><b>Financim për përfundimin:</b> platforma është prototip; zhvillimi deri në publikim dhe mirëmbajtja rreth <b>€15 000–20 000</b>.</li>
<li><b>Kosto mujore:</b> hosting rreth €80–150 në muaj dhe domeni €20–50 në vit.</li>
<li><b>Opsionale:</b> asistenti AI (€50–150/muaj, me limit) dhe skanime 3D me dron (€2 000–6 000).</li>
<li><b>Përmbajtje nga Komuna:</b> përshkrime, orare, foto me leje, ture, ngjarje.</li></ul>
<p style="margin-top:1.5mm;font-size:8.6pt;color:#6b5a50">Shumat janë orientuese dhe përcaktohen bashkë me Komunën.</p></div>
<div class="box dark"><h2>Ku jemi sot</h2><ul>
<li><b>Prototip funksional</b>, i testuar në kompjuter dhe në browser; ende <b>jo gati për publikim</b>.</li>
<li><b>Të dhëna shembull:</b> 4 vendet e para pilot dhe turi i qytetit janë shënuar <span class="tag">Demo</span> derisa Komuna t’i verifikojë.</li>
<li><b>Ende jo autentike:</b> modelet 3D të monumenteve (modeli i vetëm është një urë shembull) dhe 13 foto pa leje publikimi.</li>
<li>GPS-i në video është i simuluar; testimi në telefona në terren mbetet.</li></ul></div>
</div>
<div class="foot"><span>Ekipi StackNova: ${TEAM}</span><span>Hartat: © OpenStreetMap · Terreni: Copernicus</span></div>`),

  'StackNova_Pilot_Solution_EN': page(`
<div class="band"><p class="eyebrow">StackNova · Solution brief</p>
<h1>Visit Gjakova</h1>
<p class="sub">A website and web app where visitors find everything about Gjakova in one place: heritage, official tours, events and local businesses, verified by the Municipality, in Albanian and English.</p></div>
<div class="grid">
<div class="box full"><h2>What the platform does</h2>
<div class="grid" style="gap:2mm 6mm"><ul>
<li><b>A 2D and 3D city map</b> with real terrain and the published places; it also works offline.</li>
<li><b>The Municipality’s official tours</b>, with their schedule and walking routes along real streets.</li>
<li><b>Walking navigation with GPS</b>, turn by turn, to each stop.</li>
<li><b>A virtual walk</b> through the city’s streets, to preview the visit.</li></ul><ul>
<li><b>The history of places and of the Ethnographic Museum</b>, from approved texts.</li>
<li><b>A visit planner</b> based on available time, interests and opening hours.</li>
<li><b>QR codes</b> at monuments that open the page in the visitor’s language.</li>
<li><b>Events and local businesses</b> on the map, after the Municipality verifies them.</li></ul></div></div>
<div class="box"><h2>Who uses it</h2><ul>
<li><b>Visitors</b> (tourists, the diaspora): free, no account, on a phone or computer.</li>
<li><b>The Municipality:</b> prepares and approves the content. Nothing is published without a second person’s approval, and every action is logged.</li>
<li><b>Local businesses:</b> apply through the portal; the Municipality verifies them.</li></ul></div>
<div class="box green"><h2>Why not just Google Maps</h2><ul>
<li><b>Official, verified</b> information from the Municipality.</li>
<li>Scheduled tours, museum history, QR codes at monuments.</li>
<li>Gjakova in 3D, and a map that works offline.</li>
<li>The Municipality controls the content and the data.</li></ul></div>
<div class="box"><h2>What it needs to operate</h2><ul>
<li><b>Funding to complete it:</b> the platform is a prototype; development to launch and maintenance cost about <b>€15,000–20,000</b>.</li>
<li><b>Running costs:</b> hosting about €80–150 a month and a domain at €20–50 a year.</li>
<li><b>Optional:</b> the AI assistant (€50–150/month, capped) and 3D drone scans (€2,000–6,000).</li>
<li><b>Content from the Municipality:</b> descriptions, opening hours, photos with permission, tours, events.</li></ul>
<p style="margin-top:1.5mm;font-size:8.6pt;color:#6b5a50">Amounts are indicative and will be agreed with the Municipality.</p></div>
<div class="box dark"><h2>Where it stands today</h2><ul>
<li>A <b>working prototype</b>, tested on computers and in browsers; <b>not yet ready for public launch</b>.</li>
<li><b>Sample data:</b> the first 4 pilot places and the City Tour are labelled <span class="tag">Demo</span> until the Municipality verifies them.</li>
<li><b>Not yet authentic:</b> 3D models of the monuments (the only model is a sample bridge) and 13 photos awaiting permission.</li>
<li>GPS in the video is simulated; field testing on phones is still to do.</li></ul></div>
</div>
<div class="foot"><span>StackNova team: ${TEAM}</span><span>Maps: © OpenStreetMap · Terrain: Copernicus</span></div>`),
}

;(async () => {
  const browser = await chromium.launch({ channel: 'msedge' })
  const p = await browser.newPage({ viewport: { width: 794, height: 1123 } })
  for (const [name, html] of Object.entries(docs)) {
    const file = path.join(out, `${name}.html`)
    fs.writeFileSync(file, html)
    await p.goto('file:///' + file.replace(/\\/g, '/'), { waitUntil: 'networkidle' })
    const overflow = await p.evaluate(() => {
      const el = document.querySelector('.page')
      return el.scrollHeight - el.clientHeight
    })
    await p.pdf({ path: path.join(out, `${name}.pdf`), format: 'A4', printBackground: true, pageRanges: '1' })
    await p.screenshot({ path: path.join(out, `${name}.png`), fullPage: true })
    console.log(`${name}: ${overflow > 0 ? `OVERFLOW ${overflow}px` : 'fits on one page'}`)
  }
  await browser.close()
})()
