/** Read-only checks of the Stage 1 foundation against the running development stack. */
const assert = require("node:assert/strict");
const { mkdir } = require("node:fs/promises");
const path = require("node:path");
const { chromium } = require("playwright");

const base = "http://localhost:5180";
const widths = [320, 375, 390, 430, 768, 1024, 1280, 1440];
const output = path.resolve(__dirname, "../../tmp/stacknova-ui-stage1");
const routes = [
  { name: "home", path: "/en", image: true },
  { name: "events", path: "/en/events", image: true },
  { name: "events-sq", path: "/sq/events", image: true },
  { name: "explore", path: "/sq/explore" },
  { name: "planner", path: "/en/plan" },
  { name: "owner-sign-in", path: "/sq/business/login" },
  { name: "staff-sign-in", path: "/admin/login" },
];

async function run() {
  await mkdir(output, { recursive: true });
  const browser = await chromium.launch({
    channel: process.env.STACKNOVA_BROWSER_CHANNEL || "msedge",
  });
  try {
    const context = await browser.newContext({
      reducedMotion: "reduce",
      deviceScaleFactor: 1,
    });
    await context.route("**/*", (route) =>
      route.request().url().startsWith(base) ? route.continue() : route.abort(),
    );
    const page = await context.newPage();
    page.setDefaultTimeout(12_000);
    const errors = [];
    page.on("pageerror", (error) => errors.push(error.message));
    page.on("response", (response) => {
      if (response.url().startsWith(base) && response.status() >= 500) {
        errors.push(`${response.status()} ${new URL(response.url()).pathname}`);
      }
    });
    for (const width of widths) {
      await page.setViewportSize({ width, height: width < 768 ? 844 : 1000 });
      for (const screen of routes) {
        const response = await page.goto(base + screen.path);
        assert.equal(response.status(), 200, screen.path);
        await page.getByRole("heading", { level: 1 }).waitFor();
        await page.evaluate(() => document.fonts.ready);
        if (screen.image) {
          const selected = await page
            .locator(".editorial-header img")
            .evaluate(async (image) => {
              await image.decode();
              return new URL(image.currentSrc).pathname;
            });
          assert.match(
            selected,
            /\/editorial\/gjakova-bazaar-(720|1280)\.webp$/,
          );
          if (width === 390) assert.match(selected, /-720\.webp$/);
          if (width === 1440) assert.match(selected, /-1280\.webp$/);
        }
        const scrollWidth = await page.evaluate(
          () => document.documentElement.scrollWidth,
        );
        assert.ok(
          scrollWidth <= width,
          `${screen.path} overflows at ${width}px (${scrollWidth}px)`,
        );
        if (
          [390, 1440].includes(width) &&
          ["home", "events", "staff-sign-in"].includes(screen.name)
        ) {
          await page.screenshot({
            path: path.join(output, `${screen.name}-${width}.png`),
            fullPage: true,
          });
        }
        if (screen.path.startsWith("/sq/"))
          assert.equal(await page.locator("html").getAttribute("lang"), "sq");
      }
    }
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto(base + "/en/events");
    const skip = page.locator('a[href="#main"]');
    await skip.press("Enter");
    assert.equal(await page.evaluate(() => document.activeElement.id), "main");
    await page.getByRole("button", { name: "Show map", exact: true }).click();
    await page
      .getByRole("button", { name: "Show list", exact: true })
      .waitFor();
    await page.getByRole("button", { name: "Show list", exact: true }).click();
    await page.goto(base + "/admin/events");
    await page.waitForURL((url) => url.pathname === "/admin/login");
    assert.deepEqual(errors, [], "Unhandled browser errors or server failures");
    console.log(
      `PASS ${widths.length * routes.length} responsive route checks, picture sources, keyboard skip, map controls and staff sign-in guard`,
    );
    console.log(`Screenshots: ${output}`);
  } finally {
    await browser.close();
  }
}

run().catch((error) => {
  console.error(error.message);
  process.exitCode = 1;
});
