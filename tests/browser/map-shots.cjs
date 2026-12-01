// Screenshot pass for the redesigned map (read-only: no writes). Usage: node tests/browser/map-shots.cjs [base]
const fs = require("node:fs");
const path = require("node:path");
const { chromium } = require("playwright");

const base = process.argv[2] || "http://localhost:5180";
const out = path.join(
  __dirname,
  "..",
  "..",
  "tmp",
  "map-redesign",
  new URL(base).port,
);
fs.mkdirSync(out, { recursive: true });

(async () => {
  const browser = await chromium.launch({
    channel: "msedge",
    args: ["--enable-unsafe-swiftshader"],
  });
  const errors = [];
  for (const [width, height, lang] of [
    [1280, 860, "en"],
    [768, 1024, "en"],
    [390, 844, "sq"],
  ]) {
    const context = await browser.newContext({
      viewport: { width, height },
      hasTouch: width < 500,
      isMobile: width < 500,
    });
    const page = await context.newPage();
    page.on("pageerror", (e) => errors.push(`${width}: ${e.message}`));
    await page.goto(`${base}/${lang}/map?view=city`);
    await page.locator(".maplibregl-canvas").waitFor();
    await page.waitForTimeout(3500);
    await page.screenshot({ path: path.join(out, `city-${width}.png`) });
    // Click a pin that is inside the visible map (some start under the header or off-screen).
    await page.evaluate(() => {
      const stage = document.querySelector(".sn-city").getBoundingClientRect();
      const pin = [...document.querySelectorAll(".sn-pin")].find((b) => {
        const r = b.getBoundingClientRect();
        return (
          r.top > stage.top + 80 &&
          r.bottom < stage.bottom - 60 &&
          r.left > 0 &&
          r.right < innerWidth - 60
        );
      });
      pin?.click();
    });
    await page.waitForTimeout(1500);
    await page.screenshot({
      path: path.join(out, `city-selected-${width}.png`),
    });
    // One panel at a time: opening filters replaces the place card.
    await page
      .locator("button[aria-expanded]")
      .filter({ has: page.locator(".lucide-sliders-horizontal") })
      .click();
    await page.waitForTimeout(400);
    await page.screenshot({ path: path.join(out, `filters-${width}.png`) });
    console.log(
      width,
      "panels open:",
      await page.locator(".map-sheet").count(),
    );
    await page.keyboard.press("Escape");
    // Tours: open the tour (or the compact unavailable notice when no stop is published).
    await page.locator('[role="toolbar"] button').first().click();
    await page.waitForTimeout(1200);
    await page.screenshot({ path: path.join(out, `tour-${width}.png`) });
    await page.goto(`${base}/${lang}/map`);
    await page.waitForTimeout(2000);
    await page.screenshot({ path: path.join(out, `leaflet-${width}.png`) });
    const geometry = await page.evaluate(() => {
      const stage = document
        .querySelector(".leaflet-container")
        ?.getBoundingClientRect();
      return {
        stageHeight: stage?.height,
        viewport: innerHeight,
        overflowX: document.documentElement.scrollWidth - innerWidth,
      };
    });
    console.log(width, JSON.stringify(geometry));
    await context.close();
  }
  await browser.close();
  console.log(errors.length ? errors : "no page errors");
})();
