// Validation Lab journey on the DISPOSABLE stack (localhost:5182). Data: infrastructure/development/demo_lab.py.
// Staff: editor submits the pilot places, a different reviewer approves (one live in the admin UI), administrator
// creates a QR code. Visitor (Albanian and English, 390/768/1280 px): home → language switch → search → 2D map →
// 3D map → select the museum → heritage story → itinerary → guided tour → plan → QR scan.
const assert = require("node:assert/strict");
const { execFileSync } = require("node:child_process");
const { randomBytes } = require("node:crypto");
const fs = require("node:fs");
const path = require("node:path");
const { chromium, request } = require("playwright");

const isolated = process.env.STACKNOVA_REHEARSAL === "1";
const base = isolated ? "http://localhost:5183" : "http://localhost:5182";
const run = randomBytes(6).toString("hex");
// DEMO_PREPARE=1 prepares the Validation Lab stack and stops before the live approval; the presenter then signs
// in with STACKNOVA_DEMO_PASSWORD (chosen by them, never printed). Otherwise a random password is used.
const prepareOnly = process.env.DEMO_PREPARE === "1";
const password = prepareOnly
  ? process.env.STACKNOVA_DEMO_PASSWORD
  : `Local-Test-${randomBytes(20).toString("hex")}`;
if (prepareOnly && (!password || password.length < 12)) {
  console.error(
    "Set STACKNOVA_DEMO_PASSWORD (12+ characters) for the demo accounts.",
  );
  process.exit(2);
}
const email = (name) => `${name}-${run}@example.invalid`;
const shots = path.join(__dirname, "..", "..", "tmp", "mvp-journey");
fs.mkdirSync(shots, { recursive: true });
const project = [
  "compose",
  "-f",
  "docker-compose.yml",
  "-f",
  "docker-compose.dev.yml",
  "-f",
  "docker-compose.test.yml",
  ...(isolated ? ["-f", "docker-compose.rehearsal.yml"] : []),
  "-p",
  isolated ? "stacknova-rehearsal" : "stacknova-checks",
];
const PILOT = [
  "xhamia-e-hadumit",
  "carshia-e-madhe",
  "kulla-e-sahatit",
  "muzeu-etnografik-gjakove",
];
const MUSEUM = "muzeu-etnografik-gjakove";

async function publicPilotStops() {
  const response = await fetch(base + "/api/v1/public/map?lang=en");
  assert.equal(response.status, 200);
  const places = new Set((await response.json()).map((place) => place.slug));
  return PILOT.filter((slug) => places.has(slug));
}

function docker(args) {
  return execFileSync("docker", [...project, ...args], {
    env: {
      ...process.env,
      STACKNOVA_BROWSER_RUN: run,
      STACKNOVA_BROWSER_PASSWORD: password,
    },
    encoding: "utf8",
    stdio: ["ignore", "pipe", "pipe"],
  }).trim();
}
async function staff(name) {
  const api = await request.newContext({ baseURL: base });
  const login = await api.post("/api/v1/admin/auth/login", {
    data: { email: email(name), password },
  });
  assert.equal(login.status(), 200, await login.text());
  const csrf = (await login.json()).csrf_token;
  return {
    api,
    post: (url, data) =>
      api.post(url, { data, headers: { "X-CSRF-Token": csrf } }),
  };
}
async function noOverflow(page) {
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - innerWidth,
  );
  assert.ok(
    overflow <= 1,
    `horizontal overflow ${overflow}px at ${page.url()}`,
  );
}

async function main() {
  docker([
    "exec",
    "-T",
    "-e",
    "STACKNOVA_BROWSER_RUN",
    "-e",
    "STACKNOVA_BROWSER_PASSWORD",
    "backend",
    "python",
    "/dev-tools/with_database.py",
    "python",
    "-c",
    "import runpy; runpy.run_path('/dev-tools/demo_lab.py', run_name='__main__')",
  ]);

  // --- Staff workflow (real rules: editor submits, a different person approves) -----------------------------
  const editor = await staff("lab-editor");
  const reviewer = await staff("lab-reviewer");
  const admin = await staff("lab-admin");
  const places = (
    await (await editor.api.get("/api/v1/admin/places?size=100")).json()
  ).items;
  const ids = Object.fromEntries(
    places.filter((p) => PILOT.includes(p.slug)).map((p) => [p.slug, p.id]),
  );
  assert.equal(Object.keys(ids).length, 4, "the four pilot drafts exist");
  const bridge = await (
    await fetch(`${base}/api/v1/public/places/demo-heritage-site-1?lang=en`)
  ).json();
  assert.equal(bridge.model_3d?.is_placeholder, true);
  assert.equal((await fetch(new URL(bridge.model_3d.url, base))).status, 200);
  for (const slug of PILOT) {
    const submitted = await editor.post(
      `/api/v1/admin/places/${ids[slug]}/submit`,
    );
    assert.equal(submitted.status(), 200, `${slug}: ${await submitted.text()}`);
  }
  const self = await editor.post(`/api/v1/admin/places/${ids[MUSEUM]}/approve`);
  assert.ok([403, 422].includes(self.status()), "an editor cannot approve"); // no self-review
  for (const slug of PILOT.filter((s) => s !== MUSEUM)) {
    const approved = await reviewer.post(
      `/api/v1/admin/places/${ids[slug]}/approve`,
    );
    assert.equal(approved.status(), 200, `${slug}: ${await approved.text()}`);
  }
  const docs = await (
    await reviewer.api.get("/api/v1/admin/knowledge/documents")
  ).json();
  for (const doc of docs.filter((d) => d.import_key && d.status === "draft")) {
    assert.equal(
      (
        await reviewer.post(
          `/api/v1/admin/knowledge/documents/${doc.id}/workflow`,
          { action: "approve" },
        )
      ).status(),
      200,
    );
  }
  assert.equal(
    await (
      await fetch(`${base}/api/v1/public/places/${MUSEUM}?lang=en`)
    ).status,
    404,
  ); // not yet public

  assert.deepEqual(await publicPilotStops(), PILOT.slice(0, -1));
  if (prepareOnly) {
    const qr = await admin.post("/api/v1/admin/qr", {
      place_id: ids[MUSEUM],
      label: "Validation Lab demo",
    });
    assert.equal(qr.status(), 201, await qr.text());
    console.log("Validation Lab stack ready at " + base);
    console.log(
      "  reviewer (approves the museum live): " + email("lab-reviewer"),
    );
    console.log(
      "  editor: " +
        email("lab-editor") +
        "   administrator: " +
        email("lab-admin"),
    );
    console.log(
      "  museum awaiting approval: " + base + "/admin/places/" + ids[MUSEUM],
    );
    console.log(
      "  QR link for the museum: " + base + "/q/" + (await qr.json()).code,
    );
    return;
  }
  const browser = await chromium.launch({
    channel: process.env.STACKNOVA_BROWSER_CHANNEL || "msedge",
    args: ["--enable-unsafe-swiftshader"],
  });
  const errors = [];
  try {
    // Live approval of the museum in the admin UI (the Validation Lab step).
    const desk = await browser.newPage({
      viewport: { width: 1280, height: 900 },
    });
    desk.on("pageerror", (e) => errors.push("admin: " + e.message));
    await desk.goto(base + "/admin/login");
    await desk.getByLabel("Email").fill(email("lab-reviewer"));
    await desk.getByLabel("Password").fill(password);
    await desk.getByRole("button", { name: "Sign in" }).click();
    await desk.waitForURL(
      (url) =>
        url.pathname.startsWith("/admin") && url.pathname !== "/admin/login",
    );
    const demoPlace = places.find(
      (place) => place.slug === "demo-heritage-site-1",
    );
    assert.ok(demoPlace);
    await desk.goto(`${base}/admin/places/${demoPlace.id}`);
    await desk.getByRole("button", { name: "Preview 3D model" }).click();
    await desk
      .locator('section[aria-labelledby="model-title"] button')
      .first()
      .click();
    await desk.waitForFunction(
      () => document.querySelector("model-viewer")?.loaded === true,
    );
    await desk.getByRole("button", { name: "Close model preview" }).click();
    assert.equal(await desk.locator("model-viewer").count(), 0);
    await desk.goto(`${base}/admin/places/${ids[MUSEUM]}`);
    await desk.getByRole("button", { name: "Approve and publish" }).click();
    const confirm = desk
      .getByRole("dialog")
      .getByRole("button", { name: /Approve|Publish/ });
    if (await confirm.count()) await confirm.first().click();
    await desk
      .getByText(/Approved by|Published/)
      .first()
      .waitFor();
    await desk.screenshot({
      path: path.join(shots, "admin-approval-1280.png"),
    });
    await desk.close();
    assert.equal(
      (await fetch(`${base}/api/v1/public/places/${MUSEUM}?lang=en`)).status,
      200,
    );
    assert.deepEqual(await publicPilotStops(), PILOT);

    const qr = await admin.post("/api/v1/admin/qr", {
      place_id: ids[MUSEUM],
      label: "Validation Lab demo",
    });
    assert.equal(qr.status(), 201, await qr.text());
    const code = (await qr.json()).code;

    for (const [width, height, lang] of [
      [1280, 860, "en"],
      [768, 1024, "en"],
      [390, 844, "sq"],
    ]) {
      const en = lang === "en";
      const other = en ? "sq" : "en";
      const context = await browser.newContext({
        viewport: { width, height },
        hasTouch: width < 500,
        isMobile: width < 500,
      });
      await context.route("**/*", (route) =>
        route.request().url().startsWith(base)
          ? route.continue()
          : route.abort(),
      );
      const page = await context.newPage();
      page.setDefaultTimeout(20000);
      page.on("pageerror", (e) => errors.push(`${width}: ${e.message}`));

      // 1–2. Home and language switch.
      await page.goto(`${base}/${other}`);
      await page
        .getByRole("link", { name: en ? "English" : "Shqip" })
        .or(page.getByRole("button", { name: en ? "English" : "Shqip" }))
        .first()
        .click();
      await page.waitForURL(`**/${lang}`);
      await noOverflow(page);
      await page.screenshot({ path: path.join(shots, `home-${width}.png`) });

      // 3. Search for an attraction (Explore).
      await page.goto(`${base}/${lang}/explore?q=${en ? "Hadum" : "Hadum"}`);
      await page
        .getByRole("link", { name: en ? "Hadum Mosque" : "Xhamia e Hadumit" })
        .first()
        .waitFor();
      await noOverflow(page);

      // 4. Standard map, then 5. immersive 3D map.
      await page.goto(`${base}/${lang}/map`);
      await page.locator(".leaflet-container").waitFor();
      await page.locator(".leaflet-overlay-pane canvas").waitFor();
      await page.getByRole("button", { name: "3D" }).click();
      await page.locator(".maplibregl-canvas").waitFor();
      const museumName = en
        ? "Ethnographic Museum of Gjakova"
        : "Muzeu Etnografik i Gjakovës";
      // 6. Select the museum (search keeps it reliable at every width).
      await page
        .locator("#map-search")
        .fill(en ? "Ethnographic" : "Etnografik");
      await page.getByRole("option").first().getByRole("button").click();
      await page.waitForURL(`**place=${MUSEUM}*`);
      await page.getByRole("heading", { name: museumName }).waitFor();
      if (width < 500) {
        const handle = page.locator(".map-sheet button[aria-expanded]");
        const box = await handle.boundingBox();
        const x = box.x + box.width / 2;
        const y = box.y + box.height / 2;
        await page.mouse.move(x, y);
        await page.mouse.down();
        await page.mouse.move(x, y - 65, { steps: 5 });
        await page.mouse.up();
        assert.equal(await handle.getAttribute("aria-expanded"), "true");
        await handle.press("Enter");
        assert.equal(await handle.getAttribute("aria-expanded"), "false");
      }
      await page.waitForTimeout(1000);
      await noOverflow(page);
      await page.screenshot({
        path: path.join(shots, `map-museum-${width}.png`),
      });
      // 7. Cultural information.
      await page
        .getByRole("link", {
          name: en ? "Explore heritage" : "Eksploro trashëgiminë",
        })
        .click();
      await page.waitForURL(`**/places/${MUSEUM}/heritage`);
      await page.getByRole("heading", { level: 1, name: museumName }).waitFor();
      assert.ok((await page.getByRole("tab").count()) >= 4);
      // 8. 3D content: no approved museum model exists, so none is shown (never the placeholder).
      assert.equal(await page.locator("#story-3d").count(), 0);
      await page
        .getByRole("button", {
          name: en ? "Back to the map" : "Kthehu te harta",
        })
        .click();
      await page.waitForURL(
        (url) =>
          url.pathname === `/${lang}/map` &&
          url.searchParams.get("view") === "city" &&
          url.searchParams.get("place") === MUSEUM,
      );
      await page.getByRole("heading", { name: museumName }).waitFor();
      await page
        .getByRole("link", {
          name: en ? "Explore heritage" : "Eksploro trashëgiminë",
        })
        .click();
      await page.waitForURL(`**/places/${MUSEUM}/heritage`);
      // 9. Add to itinerary.
      await page
        .getByRole("button", {
          name: en ? "Add to itinerary" : "Shto në itinerar",
        })
        .first()
        .click();
      await noOverflow(page);
      await page.screenshot({
        path: path.join(shots, `heritage-${width}.png`),
        fullPage: true,
      });
      await page
        .getByRole("button", {
          name: en ? "Back to the map" : "Kthehu te harta",
        })
        .click();
      await page.waitForURL(`**place=${MUSEUM}*`);

      page.on("close", () => {});
      // Guided tour with the real stop order and progress.
      try {
        await page
          .getByRole("button", {
            name: en ? "Discover Historic Gjakova" : "Zbulo Gjakovën historike",
          })
          .first()
          .click();
        // The tour starts at the selected stop: the museum is the 4th and last stop.
        await page.getByText(en ? "Stop 4 of 4" : "Ndalesa 4 nga 4").waitFor();
        assert.ok(
          await page
            .getByRole("button", { name: en ? "Next stop" : "Ndalesa tjetër" })
            .isDisabled(),
        );
        await page
          .getByRole("button", { name: en ? "Previous" : "Mbrapa" })
          .click();
        await page.waitForURL("**place=kulla-e-sahatit*");
        await page.getByText(en ? "Stop 3 of 4" : "Ndalesa 3 nga 4").waitFor();
        assert.equal(
          await page.getByRole("progressbar").getAttribute("aria-valuenow"),
          "3",
        );
        await page
          .getByRole("button", {
            name: en ? "Add all to itinerary" : "Shtoji të gjitha në itinerar",
          })
          .click();
        await page.screenshot({ path: path.join(shots, `tour-${width}.png`) });
      } catch (error) {
        await page.screenshot({
          path: path.join(shots, `fail-tour-${width}.png`),
        });
        console.log("URL at failure:", page.url());
        throw error;
      }

      // 10. Planned visit with the saved stops (demo hours are labelled as such).
      await page.goto(`${base}/${lang}/plan?minutes=180`); // three hours fits all four saved stops
      await page
        .locator("legend", {
          hasText: en ? "Your saved stops (4)" : "Ndalesat e ruajtura (4)",
        })
        .waitFor();
      await page
        .getByRole("button", { name: en ? "Plan my visit" : /Planifiko/ })
        .first()
        .click();
      // Wait for the generated plan itself (not the saved-stops list), then check its stops.
      const planned = page.locator("ol > li").filter({ hasText: museumName });
      await planned.first().waitFor({ timeout: 30000 });
      const stopsText = await page.locator("ol").last().innerText();
      for (const name of en
        ? ["Hadum Mosque", "Clock Tower"]
        : ["Xhamia e Hadumit", "Kulla e Sahatit"])
        assert.ok(stopsText.includes(name), `${name} is in the plan`);
      await noOverflow(page);
      await page.screenshot({
        path: path.join(shots, `plan-${width}.png`),
        fullPage: true,
      });

      // 11. QR code: language-neutral link resolves to the place in the visitor's language.
      await page.goto(`${base}/q/${code}`);
      await page.waitForURL(`**/${lang}/places/${MUSEUM}`);
      await page.getByRole("heading", { level: 1, name: museumName }).waitFor();
      await context.close();
      console.log(`PASS visitor journey ${lang} ${width}px`);
    }
    const fallback = await browser.newPage({
      viewport: { width: 390, height: 844 },
    });
    const externalRequests = [];
    await fallback.route("**/*", (route) => {
      if (
        route
          .request()
          .url()
          .startsWith(base + "/")
      )
        return route.continue();
      externalRequests.push(route.request().url());
      return route.abort();
    });
    await fallback.addInitScript(() => {
      const getContext = HTMLCanvasElement.prototype.getContext;
      HTMLCanvasElement.prototype.getContext = function (type, ...args) {
        return type.startsWith("webgl")
          ? null
          : getContext.call(this, type, ...args);
      };
    });
    await fallback.goto(base + "/en/map?view=city");
    await fallback.waitForURL((url) => !url.searchParams.has("view"));
    await fallback.locator(".leaflet-overlay-pane canvas").waitFor();
    await noOverflow(fallback);
    assert.deepEqual(externalRequests, [], "the 2D fallback must work offline");
    await fallback.close();
    console.log("PASS offline 2D basemap after WebGL fallback");
  } finally {
    await browser.close();
  }
  assert.deepEqual(errors, []);
  console.log(
    `MVP journey passed (run ${run}); screenshots in tmp/mvp-journey`,
  );
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});
