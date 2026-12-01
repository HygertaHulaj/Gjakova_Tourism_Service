const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { chromium } = require("playwright");

const base = "http://localhost:5184";
const directory = path.resolve(
  __dirname,
  "../../tmp/stacknova-concept-preview",
);
const assets = {
  "muzeu-etnografik-gjakove": "ethnographic_museum",
  "xhamia-e-hadumit": "hadum_mosque",
  "kulla-e-sahatit": "clock_tower",
  "carshia-e-madhe": "bazaar_shop",
};

async function run() {
  const browser = await chromium.launch({
    channel: process.env.STACKNOVA_BROWSER_CHANNEL || "msedge",
    args: ["--enable-unsafe-swiftshader"],
  });
  try {
    const page = await browser.newPage({
      viewport: { width: 1280, height: 900 },
      reducedMotion: "reduce",
    });
    await page.goto(base + "/en");
    await page.goto(base + "/admin/login");
    await page.getByLabel("Email").fill("concept-editor@stacknova.test");
    await page
      .getByLabel("Password")
      .fill(
        fs.readFileSync(path.join(directory, "password.txt"), "utf8").trim(),
      );
    await page.getByRole("button", { name: "Sign in", exact: true }).click();
    await page.waitForURL("**/admin");
    const listing = await page.request.get(
      base + "/api/v1/admin/places?size=100",
    );
    assert.equal(listing.status(), 200);
    const { items } = await listing.json();
    assert.equal(items.length, 4);

    for (const [slug, asset] of Object.entries(assets)) {
      const places = items.filter((place) => place.slug === slug);
      assert.equal(places.length, 1);
      const place = places[0];
      assert.equal(place.status, "draft");
      assert.equal(
        (await fetch(`${base}/api/v1/public/places/${slug}`)).status,
        404,
      );
      await page.goto(`${base}/admin/places/${place.id}`);
      const section = page.locator(
        'section[aria-labelledby="model-editor-title"]',
      );
      await section.waitFor();
      const file = section.locator('input[type="file"]');
      if (await file.count()) {
        if (asset === "clock_tower") {
          await file.setInputFiles({
            name: "invalid.glb",
            mimeType: "model/gltf-binary",
            buffer: Buffer.from("not a GLB"),
          });
          const rejected = page.waitForResponse(
            (response) =>
              response.url().endsWith("/model") &&
              response.request().method() === "POST",
          );
          await section
            .getByRole("button", { name: "Upload 3D model" })
            .click();
          assert.equal((await rejected).status(), 422);
        }
        await file.setInputFiles(
          path.join(directory, "assets", asset + "_CONCEPT_NOT_AUTHENTIC.glb"),
        );
        const captionSq =
          "Gjeometri ilustruese konceptuale. Nuk paraqet ndërtesën reale.";
        const captionEn =
          "Illustrative concept geometry. This does not depict the actual building.";
        await section
          .getByLabel("Description for screen readers (Albanian)")
          .fill(captionSq);
        await section
          .getByLabel("Description for screen readers (English)")
          .fill(captionEn);
        await section.getByLabel("Caption (Albanian)").fill(captionSq);
        await section.getByLabel("Caption (English)").fill(captionEn);
        await section
          .getByLabel("Photographer or source", { exact: true })
          .fill("StackNova concept geometry");
        await section
          .getByLabel("Licence", { exact: true })
          .fill("CC0 original geometry. Local concept preview only.");
        const uploaded = page.waitForResponse(
          (response) =>
            response.url().endsWith("/model") &&
            response.request().method() === "POST",
        );
        await section.getByRole("button", { name: "Upload 3D model" }).click();
        assert.equal((await uploaded).status(), 201);
      }
      assert.equal(
        await section
          .getByRole("checkbox", { name: /right to publish/ })
          .isChecked(),
        false,
      );
      const url = await section
        .getByRole("link", { name: "Open file" })
        .getAttribute("href");
      assert.match(url, /^\/api\/concept-media\//);
      assert.equal((await fetch(new URL(url, base))).status, 401);
      const rawUrl = url.replace(/^\/api\/concept-media\//, "/media/");
      assert.equal((await fetch(new URL(rawUrl, base))).status, 401);
      assert.equal(
        (await page.request.get(new URL(url, base).href)).status(),
        200,
      );

      await page.setViewportSize({ width: 390, height: 844 });
      await section.getByRole("button", { name: "Preview 3D model" }).click();
      const viewer = section.locator('section[aria-labelledby="model-title"]');
      await viewer
        .getByText(
          "Illustrative concept geometry. This does not depict the actual building.",
        )
        .waitFor();
      const start = Date.now();
      await viewer.getByRole("button", { name: /View in 3D/i }).click();
      const mesh = viewer.locator("model-viewer");
      await page.waitForFunction(
        () => document.querySelector("model-viewer")?.loaded === true,
      );
      const loadMs = Date.now() - start;
      const heading = await mesh.evaluate(
        (element) => element.getCameraOrbit().theta,
      );
      await mesh.scrollIntoViewIfNeeded();
      const box = await mesh.boundingBox();
      await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
      await page.mouse.down();
      await page.mouse.move(
        box.x + box.width / 2 + 45,
        box.y + box.height / 2,
        { steps: 6 },
      );
      await page.mouse.up();
      await page.waitForFunction(
        (theta) =>
          Math.abs(
            document.querySelector("model-viewer").getCameraOrbit().theta -
              theta,
          ) > 0.05,
        heading,
      );
      assert.ok(
        await page.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth + 1,
        ),
      );
      await section
        .getByRole("button", { name: "Close model preview" })
        .click();
      assert.equal(await mesh.count(), 0);
      await page.setViewportSize({ width: 1280, height: 900 });
      console.log(
        `PASS ${slug} | staff-only upload, preview, rotation | 390 px load ${loadMs} ms`,
      );
    }
    assert.deepEqual(
      await (await fetch(base + "/api/v1/public/map")).json(),
      [],
    );
  } finally {
    await browser.close();
  }
}

run().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
