// Immersive city map on the seeded development stack (localhost:5180, read-only): keyboard and mesh selection,
// the single landmark card, the GLB viewer and camera preservation, the phone sheet, search, recentre, and the
// Leaflet fallback when WebGL is unavailable.
const assert = require("node:assert/strict");
const { chromium } = require("playwright");
const base = process.argv[2] || "http://localhost:5180";

async function run() {
  const browser = await chromium.launch({
    channel: process.env.STACKNOVA_BROWSER_CHANNEL || "msedge",
    args: ["--enable-unsafe-swiftshader"],
  });
  try {
    for (const [width, height, lang] of [
      [1280, 860, "en"],
      [768, 1024, "en"],
      [390, 844, "sq"],
    ]) {
      const en = lang === "en";
      const page = await browser.newPage({
        viewport: { width, height },
        hasTouch: width < 500,
        isMobile: width < 500,
      });
      page.setDefaultTimeout(20000);
      const errors = [];
      page.on("pageerror", (e) => errors.push(e.message));
      await page.goto(`${base}/${lang}/map?view=city`);
      const canvas = page.locator(".maplibregl-canvas");
      await canvas.waitFor();
      const originalCanvas = await canvas.elementHandle();
      const stage = await canvas.boundingBox();
      assert.ok(
        stage.height >= height - 160,
        `map fills the screen (${stage.height}px of ${height})`,
      );
      assert.equal(await page.locator(".map-sheet").count(), 0); // nothing covers the map initially
      if (width === 1280) {
        const compass = page.locator(
          ".maplibregl-ctrl-compass .maplibregl-ctrl-icon",
        );
        const transform = await compass.evaluate(
          (icon) => icon.style.transform,
        );
        const bearing = transform.match(/rotateZ\([^)]+\)$/)?.[0];
        const pitch = transform.match(/rotateX\([^)]+\)/)?.[0];
        assert.ok(bearing && pitch);
        await canvas.press("Shift+ArrowRight");
        await page.waitForFunction(
          (initial) =>
            document
              .querySelector(".maplibregl-ctrl-compass .maplibregl-ctrl-icon")
              .style.transform.match(/rotateZ\([^)]+\)$/)?.[0] !== initial,
          bearing,
        );
        await canvas.press("Shift+ArrowDown");
        await page.waitForFunction(
          (initial) =>
            !document
              .querySelector(".maplibregl-ctrl-compass .maplibregl-ctrl-icon")
              .style.transform.includes(initial),
          pitch,
        );
      }

      // Keyboard: the landmark has a focusable pin; Enter selects it and opens the single card.
      const pin = page.getByRole("button", {
        name: en ? "[DEMO] Sample place 1" : "[DEMO] Vend shembull 1",
        exact: true,
      });
      await pin.focus();
      await page.keyboard.press("Enter");
      await page.waitForURL("**place=demo-heritage-site-1*");
      assert.equal(await page.locator(".map-sheet").count(), 1);

      // The placeholder is offered only as a labelled demo model, and opens in the detailed viewer.
      const demo = page.getByRole("button", {
        name: en ? "Demo model" : "Model demonstrues",
      });
      await demo.waitFor();
      await demo.click();
      await page
        .locator('section[aria-labelledby="model-title"] button')
        .first()
        .click(); // load on request
      await page.waitForFunction(
        () => document.querySelector("model-viewer")?.loaded === true,
      );
      await page
        .getByRole("button", {
          name: en ? "Back to city map" : "Kthehu te harta",
        })
        .click();
      assert.ok(await canvas.isVisible());
      assert.ok(
        await originalCanvas.evaluate(
          (node) => node === document.querySelector(".maplibregl-canvas"),
        ),
      );

      // Phone sheet: the handle button expands and collapses it.
      if (width < 500) {
        await page.getByRole("button", { name: "Shfaq më shumë" }).tap();
        await page.getByRole("button", { name: "Shfaq më pak" }).tap();
      }

      // Mesh picking: close the card, then click the model just below its pin.
      await page
        .locator(".map-sheet")
        .getByRole("button", { name: en ? "Close" : "Mbyll", exact: true })
        .click();
      await page.waitForURL((url) => !url.searchParams.has("place"));
      await page.waitForTimeout(400);
      const box = await pin.boundingBox();
      await page.mouse.click(box.x + box.width / 2 + 2, box.y + box.height + 6);
      await page.waitForURL("**place=demo-heritage-site-1*");

      // Recentre and search.
      await page
        .getByRole("button", {
          name: en ? "Back to the city overview" : "Kthehu te pamja e qytetit",
        })
        .click();
      const search = page.locator("#map-search");
      await search.fill("xxxxx");
      await page
        .getByText(en ? "No matching places" : "Asnjë vend nuk përputhet")
        .waitFor();
      await search.press("Escape");
      assert.equal(await search.inputValue(), "");
      assert.deepEqual(errors, []);
      await page.close();
      console.log(
        "PASS keyboard and mesh selection, demo model viewer, camera, sheet, search",
        lang,
        width,
      );
    }
    const fallback = await browser.newPage();
    await fallback.addInitScript(() => {
      const original = HTMLCanvasElement.prototype.getContext;
      HTMLCanvasElement.prototype.getContext = function (type, ...args) {
        return type.startsWith("webgl")
          ? null
          : original.call(this, type, ...args);
      };
    });
    await fallback.goto(base + "/en/map?view=city");
    await fallback.waitForURL((url) => !url.searchParams.has("view"));
    await fallback.locator(".leaflet-container").waitFor();
    console.log("PASS WebGL fallback");
  } finally {
    await browser.close();
  }
}
run().catch((error) => {
  console.error(error.message);
  process.exitCode = 1;
});
