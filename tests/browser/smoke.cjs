const assert = require("node:assert/strict");
const { execFileSync } = require("node:child_process");
const { randomBytes } = require("node:crypto");
const { chromium } = require("playwright");

const isolated = process.env.STACKNOVA_REHEARSAL === "1";
const base = isolated ? "http://localhost:5183" : "http://localhost:5182";
const run = randomBytes(6).toString("hex");
const owner = `owner-${run}@example.invalid`;
const reviewer = `reviewer-${run}@example.invalid`;
const landmark = `Test Landmark ${run}`;
const business = `Test Workshop ${run}`;
const password = `Local-Test-${randomBytes(20).toString("hex")}`;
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

async function waitForProxy() {
  for (let attempt = 0; attempt < 40; attempt++) {
    try {
      const response = await fetch(base + "/api/v1/health/ready");
      if (response.ok && (await response.json()).database === "ok") return;
    } catch {
      // The backend reload supervisor and Vite proxy need a moment after a restart.
    }
    await new Promise((resolve) => setTimeout(resolve, 500));
  }
  throw new Error("The Vite-to-FastAPI proxy did not become ready.");
}

function inGjakova(instant) {
  const parts = Object.fromEntries(
    new Intl.DateTimeFormat("en-GB", {
      timeZone: "Europe/Belgrade",
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
      hourCycle: "h23",
    })
      .formatToParts(instant)
      .map(({ type, value }) => [type, value]),
  );
  return `${parts.year}-${parts.month}-${parts.day}T${parts.hour}:${parts.minute}`;
}

async function checkDropdowns(page) {
  const selects = page.locator("select:visible:enabled");
  await selects
    .first()
    .waitFor()
    .catch((error) => {
      throw new Error(
        `No enabled dropdown appeared at ${new URL(page.url()).pathname}`,
        { cause: error },
      );
    });
  for (const select of await selects.elementHandles()) {
    const height = await select.evaluate(
      (node) => node.getBoundingClientRect().height,
    );
    await select.evaluate((node) => node.scrollIntoView({ block: "center" }));
    await select.click();
    const geometry = await select.evaluate((node, height) => {
      const control = node.getBoundingClientRect();
      const options = [...node.options].map((option) =>
        option.getBoundingClientRect(),
      );
      return {
        open: node.matches(":open"),
        height,
        fits: control.left >= -1 && control.right <= innerWidth + 1,
        optionsFit: options.every(
          (option) => option.left >= -1 && option.right <= innerWidth + 1,
        ),
        hasVisibleOption: options.some(
          (option) => option.bottom > 0 && option.top < innerHeight,
        ),
      };
    }, height);
    assert.ok(
      geometry.open &&
        geometry.height >= 44 &&
        geometry.fits &&
        geometry.optionsFit &&
        geometry.hasVisibleOption,
      `Dropdown layout on ${new URL(page.url()).pathname}: ${JSON.stringify(geometry)}`,
    );
    await page.keyboard.press("Escape");
    assert.equal(await select.evaluate((node) => node.matches(":open")), false);
  }
}

async function checkEvents(browser, reviewerPage) {
  const context = await browser.newContext({
    viewport: { width: 390, height: 844 },
    hasTouch: true,
  });
  try {
    await context.route("**/*", (route) =>
      route.request().url().startsWith(base) ? route.continue() : route.abort(),
    );
    const page = await context.newPage();
    await page.goto(base + "/en/events");
    await page.getByRole("heading", { name: "Events", exact: true }).waitFor();
    await checkDropdowns(page);
    const category = page.locator("select");
    await category.tap();
    await page.locator('option[value="festival"]').tap();
    assert.equal(await category.inputValue(), "festival");
    await page.goto(base + "/sq/events");
    await checkDropdowns(page);
    await page.goto(base + "/en/events");
    await page.locator("html[lang=en]").waitFor();
    await page.goto(base + "/admin/login");
    await page
      .locator("input[type=email]")
      .fill(`editor-${run}@example.invalid`);
    await page.locator("input[type=password]").fill(password);
    await page.locator("form button[type=submit]").click();
    await page.waitForURL(
      (url) =>
        url.pathname.startsWith("/admin") && url.pathname !== "/admin/login",
    );
    await page.goto(base + "/admin/staff");
    await page.waitForURL("**/admin/forbidden");
    await page.goto(base + "/admin/places/new");
    await checkDropdowns(page);
    await page.goto(base + "/admin/knowledge");
    await page.getByRole("button", { name: "New document" }).click();
    await checkDropdowns(page);
    await page.goto(base + "/admin/events");
    await checkDropdowns(page);
    await page.goto(base + "/admin/events/new");
    await checkDropdowns(page);
    await page.getByLabel("Start date and time").fill("2027-10-31T02:30");
    await page
      .getByText("First occurrence", { exact: true })
      .waitFor({ state: "attached" });
    await checkDropdowns(page);
    const title = `Test festival ${run}`;
    const titleSq = `Festival prove ${run}`;
    const start = new Date(Date.now() + 86400000);
    start.setUTCHours(10, 30, 0, 0);
    const scheduled = await context.request.get(
      base + "/api/v1/public/events?category=festival&size=100",
    );
    assert.equal(scheduled.status(), 200);
    const festivalDates = new Set(
      (await scheduled.json()).map((event) => event.start_at.slice(0, 10)),
    );
    while (festivalDates.has(start.toISOString().slice(0, 10)))
      start.setUTCDate(start.getUTCDate() + 1);
    const end = new Date(start.getTime() + 3600000);
    await page.getByLabel("Start date and time").fill(inGjakova(start));
    await page.getByLabel("End date and time").fill(inGjakova(end));
    await page.getByLabel("Venue", { exact: true }).fill("Test venue");
    await page.getByText("Enter coordinates manually", { exact: true }).click();
    await page.getByLabel("Latitude").fill("42.38");
    await page.getByLabel("Longitude").fill("20.43");
    await page.getByLabel("Organizer", { exact: true }).fill("Test organizer");
    await page
      .getByLabel("Verification source (staff only)")
      .fill("Synthetic fixture");
    await page.getByLabel("Demo event").check();
    for (const [language, eventTitle] of [
      ["Albanian", titleSq],
      ["English", title],
    ]) {
      const group = page.getByRole("group", { name: language, exact: true });
      await group.getByLabel("Title", { exact: true }).fill(eventTitle);
      await group
        .getByLabel("Summary", { exact: true })
        .fill("Synthetic summary");
      await group
        .getByLabel("Description", { exact: true })
        .fill("Synthetic description");
    }
    await page.getByRole("button", { name: "Save draft" }).click();
    await page.waitForURL((url) =>
      /^\/admin\/events\/[a-f0-9-]{36}$/.test(url.pathname),
    );
    const adminUrl = page.url();
    await page.getByRole("button", { name: "Submit for review" }).click();
    await page.getByText("Submitted", { exact: true }).waitFor();
    await reviewerPage.goto(adminUrl);
    await reviewerPage.getByRole("button", { name: "Begin review" }).click();
    await reviewerPage
      .getByRole("button", { name: "Approve and publish" })
      .click();
    await reviewerPage.getByText("Published", { exact: true }).waitFor();
    await reviewerPage
      .getByText("Event published successfully.", { exact: true })
      .waitFor();
    await page.goto(base + "/sq/events");
    await page.getByRole("button", { name: "Shfaq hartën" }).click();
    await page
      .locator('.leaflet-marker-icon[aria-label="' + titleSq + '"]')
      .dispatchEvent("click");
    await page.getByRole("link", { name: titleSq, exact: true }).click();
    await page.waitForURL((url) => /^\/sq\/events\/[^/]+$/.test(url.pathname));
    await page.getByRole("heading", { name: titleSq, exact: true }).waitFor();
    const publicPath = new URL(page.url()).pathname.replace("/sq/", "/en/");
    await page.goto(base + publicPath);
    await page.getByRole("heading", { name: title, exact: true }).waitFor();
    const visitStart = new Date(start.getTime() - 30 * 60_000);
    await page.goto(base + "/en/plan");
    await page.locator("input[type=radio][value=place]").check();
    await page.locator("input[type=radio][value=later]").check();
    await page.locator("input[type=datetime-local]").fill("2027-10-31T02:30");
    await page
      .getByText("First occurrence", { exact: true })
      .waitFor({ state: "attached" });
    await checkDropdowns(page);
    await page.locator("input[type=radio][value=centre]").check();
    await page.getByLabel("Include local events").check();
    await page
      .getByRole("group", { name: "Event categories" })
      .locator("label")
      .filter({
        has: page.locator('input[value="festival"]'),
      })
      .click();
    await page.locator("input[type=radio][value=later]").check();
    await page
      .locator("input[type=datetime-local]")
      .fill(inGjakova(visitStart));
    async function submitPlan() {
      const planReply = page.waitForResponse(
        (response) =>
          response.url().includes("/api/v1/public/plan?") &&
          response.request().method() === "POST",
      );
      await page.locator("form button[type=submit]").click();
      const response = await planReply;
      assert.equal(response.status(), 200);
      return response.json();
    }
    const plan = await submitPlan();
    const eventStop = plan.stops.find(
      (stop) => stop.type === "event" && stop.event.title === title,
    );
    assert.ok(eventStop, "A feasible approved event appears in the itinerary");
    assert.equal(
      new Date(eventStop.visit_start_at).toISOString(),
      start.toISOString(),
    );
    assert.equal(
      new Date(eventStop.depart_at).toISOString(),
      end.toISOString(),
    );
    assert.equal(eventStop.visit_minutes, 60);
    assert.ok(plan.used_minutes <= plan.budget_minutes);
    const eventLink = page
      .locator("ol")
      .getByRole("link", { name: title, exact: true });
    await eventLink.waitFor();
    assert.equal(await eventLink.getAttribute("href"), publicPath);
    const displayTime = (date) =>
      new Intl.DateTimeFormat("en-GB", {
        timeZone: "Europe/Belgrade",
        hour: "2-digit",
        minute: "2-digit",
        hourCycle: "h23",
      }).format(date);
    await page
      .getByText(displayTime(start) + "–" + displayTime(end), { exact: false })
      .first()
      .waitFor();
    await page
      .locator("label")
      .filter({ has: page.locator('input[name=minutes][value="60"]') })
      .click();
    const shortPlan = await submitPlan();
    assert.ok(!shortPlan.stops.some((stop) => stop.id === eventStop.id));
    assert.equal(
      shortPlan.excluded.find((stop) => stop.id === eventStop.id)?.reason,
      "not_enough_time",
    );
    await page
      .getByText("The required attendance does not fit in your visit.")
      .first()
      .waitFor();
    console.log(
      "PASS event-aware itinerary opt-in, fixed attendance, detail link, and short-budget exclusion",
    );
    await page.goto(base + publicPath);
    await reviewerPage.getByLabel("Review note").fill("Synthetic event ended");
    await reviewerPage.getByRole("button", { name: "Cancel event" }).click();
    await reviewerPage
      .getByRole("dialog")
      .getByRole("button", { name: "Go back" })
      .waitFor();
    await reviewerPage.keyboard.press("Escape");
    await reviewerPage.getByRole("dialog").waitFor({ state: "hidden" });
    await reviewerPage.getByText("Published", { exact: true }).waitFor();
    await reviewerPage.getByRole("button", { name: "Cancel event" }).click();
    await reviewerPage
      .getByRole("dialog")
      .getByRole("button", { name: "Cancel event" })
      .click();
    await reviewerPage.getByText("Cancelled", { exact: true }).waitFor();
    await page.reload();
    await page.getByText("This event is unavailable.").waitFor();
    console.log(
      "PASS municipal event draft, separate review, Albanian mobile map, English detail and cancellation",
    );
  } finally {
    await context.close();
  }
}

async function runBrowser() {
  await waitForProxy();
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
    "import runpy; runpy.run_path('/dev-tools/browser_fixture.py', run_name='__main__')",
  ]);
  const browser = await chromium.launch({
    channel: process.env.STACKNOVA_BROWSER_CHANNEL || "msedge",
  });
  try {
    const context = await browser.newContext({
      viewport: { width: 1280, height: 860 },
    });
    await context.route("**/*", (route) =>
      route.request().url().startsWith(base) ? route.continue() : route.abort(),
    );
    const page = await context.newPage();
    page.setDefaultTimeout(15000);

    await page.goto(base + "/sq");
    await page.locator("main h1").waitFor();
    assert.equal(await page.locator("html").getAttribute("lang"), "sq");
    await page.locator("button[lang=en]:visible").first().click();
    await page.waitForURL("**/en");
    assert.equal(await page.locator("html").getAttribute("lang"), "en");
    await page.goto(base + "/en/map");
    const landmarkMarker = page.locator(
      '.leaflet-marker-icon[aria-label="' + landmark + '"]',
    );
    await landmarkMarker.press("Enter");
    await page.getByRole("link", { name: "View details" }).waitFor();
    await page.goto(
      base + "/q/" + run.replaceAll("0", "g").replaceAll("1", "h"),
    );
    await page.waitForURL("**/en/places/browser-landmark-" + run);
    await page.getByRole("heading", { name: landmark }).waitFor();
    console.log("PASS QR navigation to the public location");
    console.log("PASS visitor homepage, language switch and Leaflet marker");

    await page.goto(base + "/en/business/register");
    await page.getByLabel("Full name").fill("Browser Test Owner");
    await page.getByLabel("Account email").fill(owner);
    await page.getByLabel("Password", { exact: true }).fill(password);
    await page.getByRole("button", { name: "Create account" }).click();
    await page
      .getByText("check your email for a link", { exact: false })
      .waitFor();
    const fragment = docker([
      "exec",
      "-T",
      "-e",
      "STACKNOVA_BROWSER_RUN",
      "backend",
      "python",
      "/dev-tools/browser_outbox.py",
    ]);
    await page.goto(base + "/en/business/verify-email#token=" + fragment);
    await page.getByRole("button", { name: "Confirm email" }).click();
    await page.getByText("Your email is verified.", { exact: false }).waitFor();
    await page.getByRole("link", { name: "Sign in", exact: true }).click();
    await page.getByLabel("Account email").fill(owner);
    await page.getByLabel("Password", { exact: true }).fill(password);
    await page.getByRole("button", { name: "Sign in", exact: true }).click();
    await page.getByRole("heading", { name: "My businesses" }).waitFor();
    await page.getByRole("link", { name: "New business listing" }).click();
    await page.getByRole("button", { name: "Create draft" }).click();
    await page.getByLabel("Business name", { exact: true }).fill(business);
    await page.setViewportSize({ width: 320, height: 700 });
    await page
      .locator("select")
      .filter({ has: page.locator("option[value=regular]") })
      .selectOption("regular");
    await page.getByRole("button", { name: "Add time slot" }).click();
    await checkDropdowns(page);
    await page.setViewportSize({ width: 1280, height: 860 });
    await page
      .getByRole("link", { name: "My businesses", exact: true })
      .click();
    await page
      .getByRole("dialog")
      .getByRole("heading", { name: "Unsaved changes" })
      .waitFor();
    await page.keyboard.press("Escape");
    await page.getByRole("dialog").waitFor({ state: "hidden" });
    assert.equal(
      await page.getByLabel("Business name", { exact: true }).inputValue(),
      business,
    );
    await page
      .getByLabel("Category", { exact: true })
      .selectOption({ label: "Test crafts " + run });
    await page
      .getByLabel("Address", { exact: true })
      .fill("Synthetic test address");
    await page.getByLabel("Phone number", { exact: true }).fill("555-0100");
    await page
      .getByLabel("Public email", { exact: true })
      .fill("public@example.invalid");
    for (const language of ["sq", "en"]) {
      const fields = page.locator('textarea[lang="' + language + '"]');
      await fields.nth(0).fill("Workshop " + language);
      await fields
        .nth(1)
        .fill("Synthetic workshop for the local browser check.");
      await fields.nth(3).fill("Synthetic custom woodwork");
    }
    await page
      .locator("select")
      .filter({ has: page.locator("option[value=always_open]") })
      .selectOption("always_open");
    await page.getByRole("button", { name: "Choose on map" }).click();
    const picker = page.getByRole("region", { name: "Business location" });
    await picker.click({ position: { x: 200, y: 120 } });
    await picker.locator(".leaflet-marker-icon").waitFor();
    await page.getByText("Enter coordinates manually", { exact: true }).click();
    assert(
      Number(await page.getByLabel("Latitude", { exact: true }).inputValue()) >
        42,
    );
    const png = await page.evaluate(() => {
      const canvas = document.createElement("canvas");
      canvas.width = canvas.height = 400;
      const ctx = canvas.getContext("2d");
      ctx.fillStyle = "#2e6f5b";
      ctx.fillRect(0, 0, 400, 400);
      return canvas.toDataURL("image/png").split(",")[1];
    });
    await page.locator("input[type=file]").setInputFiles({
      name: "fixture.png",
      mimeType: "image/png",
      buffer: Buffer.from(png, "base64"),
    });
    await page.getByRole("button", { name: "Upload photo" }).click();
    await page.getByText("Photo added to your draft.").waitFor();
    await page.getByLabel("Photo credit").fill("Synthetic test image");
    await page.getByLabel("I have permission to publish this photo.").check();
    await page
      .getByLabel(
        "I declare that the information in this proposal is accurate.",
      )
      .check();
    await page.getByRole("button", { name: "Send for review" }).click();
    await page
      .getByText("Your proposal was sent for municipal review.")
      .waitFor();
    console.log(
      "PASS owner registration, local verification email, sign-in, map selection, photo and submission",
    );

    await page.goto(base + "/admin/login");
    await page.locator("input[type=email]").fill(reviewer);
    await page.locator("input[type=password]").fill(password);
    await page.locator("form button[type=submit]").click();
    await page
      .getByRole("link", { name: "Business Requests", exact: true })
      .click();
    await page.setViewportSize({ width: 320, height: 700 });
    const row = page.getByRole("listitem").filter({ hasText: business });
    await row.waitFor();
    await checkDropdowns(page);
    await row.getByRole("link", { name: "View details" }).click();
    await page
      .getByRole("combobox", { name: "Decision", exact: true })
      .waitFor();
    await checkDropdowns(page);
    await page.setViewportSize({ width: 1280, height: 860 });
    await page
      .getByLabel("Decision", { exact: true })
      .selectOption("begin-review");
    await page
      .getByLabel("I confirm that I have no conflict of interest.")
      .check();
    await page.getByRole("button", { name: "Record decision" }).click();
    await page.getByText("Decision recorded.").waitFor();
    await page.getByLabel("Decision", { exact: true }).selectOption("approve");
    await page
      .getByLabel("Private verification reference", { exact: true })
      .fill("Synthetic fixture reference");
    await page.getByLabel("Verified visit duration (minutes)").fill("20");
    await page
      .getByLabel("I confirm that I have no conflict of interest.")
      .check();
    await page.getByRole("button", { name: "Record decision" }).click();
    await page.getByRole("link", { name: "Manage listing" }).waitFor();

    await page.goto(base + "/en/explore?kind=business");
    await page.getByRole("link", { name: business, exact: true }).click();
    await page.getByText("Synthetic custom woodwork").waitFor();
    const slug = new URL(page.url()).pathname.split("/").at(-1);
    const detail = await (
      await context.request.get(base + "/api/v1/public/places/" + slug)
    ).json();
    const asset = base + detail.images[0].urls.md;
    const before = await context.request.get(asset);
    assert.equal(before.status(), 200);
    await page.goto(base + "/en/map?kind=business");
    await page
      .locator('.leaflet-marker-icon[aria-label="' + business + '"]')
      .dispatchEvent("click");
    await page.getByRole("link", { name: "View details" }).waitFor();
    console.log(
      "PASS municipal login, review, approval and public Explore/Map discovery",
    );

    docker(["restart", "backend"]);
    await waitForProxy();
    const after = await context.request.get(asset);
    assert.equal(after.status(), 200);
    assert.deepEqual(await after.body(), await before.body());
    await page.goto(base + "/en/places/" + slug);
    await page.getByRole("heading", { name: business }).waitFor();
    console.log(
      "PASS approved business and uploaded photograph survive backend container restart",
    );
    await checkEvents(browser, page);
    const staff = await browser.newPage({
      viewport: { width: 820, height: 900 },
    });
    await staff.route("**/*", (route) =>
      route.request().url().startsWith(base) ? route.continue() : route.abort(),
    );
    await staff.goto(base + "/en");
    await staff.goto(base + "/admin/login");
    await staff
      .locator("input[type=email]")
      .fill(`administrator-${run}@example.invalid`);
    await staff.locator("input[type=password]").fill(password);
    await staff.locator("form button[type=submit]").click();
    await staff.waitForURL("**/admin");
    const drawer = staff.locator('button[aria-controls="admin-sidebar"]');
    const sidebar = staff.locator("#admin-sidebar");
    await drawer.click();
    await sidebar
      .getByRole("link", { name: "Staff accounts", exact: true })
      .waitFor();
    assert.equal(
      await staff.evaluate(
        () => !!document.activeElement?.closest("#admin-sidebar nav"),
      ),
      true,
    );
    await staff.keyboard.press("Escape");
    await sidebar.waitFor({ state: "hidden" });
    assert.equal(
      await drawer.evaluate((button) => document.activeElement === button),
      true,
    );
    await drawer.click();
    await sidebar
      .getByRole("link", { name: "Staff accounts", exact: true })
      .click();
    await staff
      .getByRole("heading", { name: "Staff accounts", exact: true })
      .waitFor();
    await staff.getByRole("button", { name: "Add staff account" }).click();
    const staffForm = staff.locator("form");
    await staffForm.getByLabel("Full name").fill(`New reviewer ${run}`);
    await staffForm
      .locator("input[type=email]")
      .fill(`new-reviewer-${run}@example.invalid`);
    await staffForm.getByLabel("Approver").check();
    await staffForm.locator("input[type=password]").fill(password);
    await staffForm.locator("button[type=submit]").click();
    await staff.getByText("Staff account updated.", { exact: true }).waitFor();
    await staff.getByRole("heading", { name: `New reviewer ${run}` }).waitFor();
    await staff.goto(base + "/admin/activity");
    await staff
      .getByText("Created staff account", { exact: true })
      .first()
      .waitFor();
    assert.ok(
      await staff.evaluate(
        () => document.documentElement.scrollWidth <= window.innerWidth,
      ),
    );
    console.log(
      "PASS tablet staff account creation, role choice, and friendly activity history",
    );

    await staff.setViewportSize({ width: 320, height: 700 });
    await checkDropdowns(staff);
    await staff.goto(base + "/admin/qr");
    await checkDropdowns(staff);
    console.log(
      "PASS mobile dropdown layout, touch selection, and Escape dismissal",
    );
  } finally {
    await browser.close();
  }
}

runBrowser().catch((error) => {
  console.error(
    String(error.message)
      .replace(/#token=[A-Za-z0-9_-]+/g, "#token=[redacted]")
      .replaceAll(password, "[redacted]"),
  );
  process.exitCode = 1;
});
