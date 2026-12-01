// Heritage, festival, guided tour and itinerary journey on the disposable check stack (localhost:5182).
// Run after `.\scripts\dev.ps1 browser-test` has started the check stack (or `up` with the test override).
const assert = require("node:assert/strict");
const { execFileSync } = require("node:child_process");
const { randomBytes } = require("node:crypto");
const fs = require("node:fs");
const path = require("node:path");
const { chromium, request } = require("playwright");

const isolated = process.env.STACKNOVA_REHEARSAL === "1";
const base = isolated ? "http://localhost:5183" : "http://localhost:5182";
const run = randomBytes(6).toString("hex");
const password = `Local-Test-${randomBytes(20).toString("hex")}`;
const editor = `heritage-editor-${run}@example.invalid`;
const reviewer = `heritage-reviewer-${run}@example.invalid`;
const museum = "muzeu-etnografik-gjakove";
const shots = path.join(__dirname, "..", "..", "tmp", "heritage-browser");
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

async function staffApi(email) {
  const api = await request.newContext({ baseURL: base });
  const login = await api.post("/api/v1/admin/auth/login", {
    data: { email, password },
  });
  assert.equal(login.status(), 200, await login.text());
  const csrf = (await login.json()).csrf_token;
  return {
    api,
    post: (url, data) =>
      api.post(url, { data, headers: { "X-CSRF-Token": csrf } }),
  };
}

async function noHorizontalScroll(page) {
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
    "import runpy; runpy.run_path('/dev-tools/heritage_fixture.py', run_name='__main__')",
  ]);

  // 1. An editor imports the drafts through the real staff endpoint; nothing is public yet.
  const ed = await staffApi(editor);
  const imported = await ed.post("/api/v1/admin/knowledge/heritage-import", {
    scopes: ["museum", "festival"],
    place_slug: museum,
    dry_run: false,
  });
  assert.equal(imported.status(), 200, await imported.text());
  const report = await imported.json();
  assert.equal(report.place_slug, museum);
  const before = await (
    await fetch(`${base}/api/v1/public/places/${museum}/heritage?lang=en`)
  ).json();
  assert.ok(Array.isArray(before.sections));

  const browser = await chromium.launch({
    channel: process.env.STACKNOVA_BROWSER_CHANNEL || "msedge",
    args: ["--enable-unsafe-swiftshader"],
  });
  const errors = [];
  try {
    // 2. A different reviewer approves a section in the admin UI (desktop).
    const admin = await browser.newPage({
      viewport: { width: 1280, height: 900 },
    });
    admin.on("pageerror", (e) => errors.push(e.message));
    await admin.goto(base + "/admin/login");
    await admin.getByLabel("Email").fill(reviewer);
    await admin.getByLabel("Password").fill(password);
    await admin.getByRole("button", { name: "Sign in" }).click();
    await admin.waitForURL(
      (url) =>
        url.pathname.startsWith("/admin") && url.pathname !== "/admin/login",
    );
    await admin.goto(base + "/admin/knowledge");
    await admin.getByRole("button", { name: "Heritage", exact: true }).click();
    await admin.getByRole("button", { name: /^Museum history/ }).click();
    if (report.created.length) {
      // Fresh database: the reviewer approves the editor's draft in the UI.
      await admin.getByRole("button", { name: "Approve", exact: true }).click();
      await admin.getByText("Approved", { exact: true }).first().waitFor();
    } else {
      // Re-run on the same database: the import was idempotent (nothing duplicated or overwritten).
      assert.equal(report.unchanged.length, 16);
    }
    await admin.screenshot({
      path: path.join(shots, "admin-knowledge-1280.png"),
    });
    // Approve the remaining drafts through the same workflow API as the reviewer.
    const rv = await staffApi(reviewer);
    const docs = await (
      await rv.api.get("/api/v1/admin/knowledge/documents")
    ).json();
    for (const doc of docs.filter(
      (d) => d.import_key && d.status === "draft",
    )) {
      const approved = await rv.post(
        `/api/v1/admin/knowledge/documents/${doc.id}/workflow`,
        { action: "approve" },
      );
      assert.equal(approved.status(), 200, await approved.text());
    }
    // Editors cannot approve their own drafts.
    const own = await ed.post(
      `/api/v1/admin/knowledge/documents/${docs[0].id}/workflow`,
      { action: "approve" },
    );
    assert.equal(own.status(), 403);

    // 3. Visitor journeys at desktop, tablet and phone widths.
    for (const [width, lang] of [
      [1280, "en"],
      [768, "en"],
      [390, "sq"],
    ]) {
      const context = await browser.newContext({
        viewport: { width, height: 860 },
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
      const en = lang === "en";

      await page.goto(`${base}/${lang}/map?view=city`);
      const museumMarker = page.getByRole("button", {
        name: en
          ? "Test fixture: Ethnographic Museum"
          : "Pajisje prove: Muzeu Etnografik",
        exact: true,
      });
      await museumMarker.waitFor();
      if (width < 500) {
        // Phones start close in; the overview brings the central sites and event venues into view.
        await page
          .getByRole("button", { name: "Kthehu te pamja e qytetit" })
          .click();
        await page.waitForTimeout(900);
      }
      // Event markers are distinct and limited to attendable events (no past event).
      await page
        .getByRole("button", {
          name: en
            ? /^Event: Test (upcoming|ongoing) concert/
            : /^Ngjarje: Koncert prove (upcoming|ongoing)/,
        })
        .first()
        .waitFor();
      assert.equal(await page.getByRole("button", { name: /past/ }).count(), 0);
      assert.ok(
        (await page
          .locator('button[aria-label^="Event"], button[aria-label^="Ngjarje"]')
          .count()) <= 12,
      );
      await museumMarker.click();
      await page.waitForURL(`**place=${museum}*`);
      const explore = page.getByRole("link", {
        name: en ? "Explore heritage" : "Eksploro trashëgiminë",
      });
      await explore.waitFor();
      await page.waitForTimeout(900); // camera ease to the selected landmark
      await page.screenshot({
        path: path.join(shots, `map-museum-${width}.png`),
      });
      const camera = await page.evaluate(
        () => document.querySelector(".maplibregl-canvas") !== null,
      );
      assert.ok(camera);
      await explore.click();
      await page.waitForURL(`**/places/${museum}/heritage`);
      await page.getByRole("heading", { level: 1 }).waitFor();
      await page.getByRole("tab").first().waitFor();
      assert.ok((await page.getByRole("tab").count()) >= 4);
      await page
        .getByRole("button", { name: en ? "Next object" : "Objekti tjetër" })
        .first()
        .click();
      await page.getByText(en ? "Object 2 of" : "Objekti 2 nga").waitFor();
      assert.equal(await page.locator("#story-3d").count(), 0); // no placeholder model as the museum
      await page
        .getByRole("button", {
          name: en ? "Add to itinerary" : "Shto në itinerar",
        })
        .first()
        .click();
      await page
        .getByRole("button", {
          name: en ? "In your itinerary" : "Në itinerarin tuaj",
        })
        .first()
        .waitFor();
      await noHorizontalScroll(page);
      await page.screenshot({
        path: path.join(shots, `heritage-${width}.png`),
        fullPage: true,
      });
      await page.goBack();
      await page.waitForURL(`**place=${museum}*`);
      await explore.waitFor(); // the information panel is restored with the same selection
      if (width < 500) {
        await page
          .getByRole("button", { name: "Kthehu te pamja e qytetit" })
          .click();
        await page.waitForTimeout(900);
      }

      // Guided tour: select the second stop from the list.
      await page
        .getByRole("button", {
          name: en ? "Discover Historic Gjakova" : "Zbulo Gjakovën historike",
        })
        .first()
        .click();
      await page
        .getByRole("heading", {
          name: en ? "Discover Historic Gjakova" : "Zbulo Gjakovën historike",
        })
        .waitFor();
      await page
        .getByRole("button", {
          name: en ? /Test fixture: Mosque/ : /Pajisje prove: Xhamia/,
        })
        .last()
        .click();
      await page.waitForURL("**place=xhamia-e-hadumit*");
      await page.screenshot({ path: path.join(shots, `tour-${width}.png`) });
      // The tour lives in the single panel; closing it gives the whole map back.
      await page
        .locator(".map-sheet")
        .getByRole("button", { name: en ? "Close" : "Mbyll", exact: true })
        .click();
      assert.equal(await page.locator(".map-sheet").count(), 0);
      if (width < 500) {
        await page
          .getByRole("button", { name: "Kthehu te pamja e qytetit" })
          .click();
        await page.waitForTimeout(1100);
      }

      // Event marker → event panel → event page → festival page.
      await page
        .getByRole("button", {
          name: en
            ? /^Event: Test (upcoming|ongoing) concert/
            : /^Ngjarje: Koncert prove (upcoming|ongoing)/,
        })
        .first()
        .click();
      await page.waitForURL("**event=fixture-festival-*");
      await page
        .getByRole("link", { name: en ? "View event" : "Shiko ngjarjen" })
        .click();
      await page
        .getByRole("link", {
          name: en ? "Festival page" : "Faqja e festivalit",
        })
        .click();
      await page.waitForURL("**/festivals/ditet-e-nentorit");
      await page.getByRole("heading", { level: 1 }).waitFor();
      const text = await page.locator("main").innerText();
      assert.match(text, en ? /Upcoming/ : /Të ardhshme/);
      assert.match(text, en ? /Past/ : /Të kaluara/);
      assert.match(text, en ? /Palace of Culture/ : /Pallati i Kulturës/);
      await noHorizontalScroll(page);
      await page.screenshot({
        path: path.join(shots, `festival-${width}.png`),
        fullPage: true,
      });

      // Saved stops feed the existing planner.
      await page.goto(`${base}/${lang}/plan`);
      await page
        .locator("legend", {
          hasText: en ? "Your saved stops" : "Ndalesat e ruajtura",
        })
        .waitFor();
      await page
        .getByRole("button", { name: en ? "Plan my visit" : /Planifiko/ })
        .first()
        .click();
      await page
        .getByText(
          en
            ? "Test fixture: Ethnographic Museum"
            : "Pajisje prove: Muzeu Etnografik",
        )
        .last()
        .waitFor();
      await page.screenshot({ path: path.join(shots, `plan-${width}.png`) });
      await context.close();
    }
  } finally {
    await browser.close();
  }
  assert.deepEqual(errors, []);
  console.log(
    `Heritage browser journey passed (run ${run}); screenshots in tmp/heritage-browser`,
  );
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});
