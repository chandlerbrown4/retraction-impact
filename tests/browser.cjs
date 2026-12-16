// Optional offline smoke test. Requires Playwright and locally installed Chrome.
// node tests/browser.cjs path/to/generated/report.html [--screenshots]
const { chromium } = require("playwright");
const { strict: assert } = require("node:assert");
const { pathToFileURL } = require("node:url");
const path = require("node:path"),
  fs = require("node:fs");
const root = path.resolve(__dirname, "..");
const template = fs.readFileSync(path.join(root, "templates", "report.html"), "utf8");
async function run() {
  const browser = await chromium.launch({
    channel: "chrome",
    headless: true,
    args: ["--disable-background-networking"],
  });
  try {
    const page = await browser.newPage({ viewport: { width: 1440, height: 1080 } });
    const errors = [],
      requests = [];
    page.setDefaultTimeout(4000);
    page.on("pageerror", (error) => errors.push(error.message));
    page.on("console", (m) => {
      if (m.type() === "error") errors.push(m.text());
    });
    await page.route("**/*", (r) => {
      if (r.request().url().startsWith("file:")) return r.continue();
      requests.push(r.request().url());
      return r.abort();
    });
    const preview = async (data) => {
      const html = template.replace("__DATA__", () => JSON.stringify(data).replaceAll("<", "\\u003c"));
      await page.goto("about:blank");
      await page.setContent(html);
    };
    const widths = async () => {
      for (const width of [360, 390, 768, 980, 1280, 1440]) {
        await page.setViewportSize({ width, height: 1080 });
        assert(
          await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
          "Overflow at " + width,
        );
      }
    };
    const fixture = {
      title: "Untrusted <script>throw 0</script>",
      seed: "p0",
      publications: Array.from({ length: 151 }, (_, i) => ({
        id: "p" + i,
        year: 2000 + (i % 20),
        title: "Test publication " + i,
        kind: i % 2 ? "Review" : "Article",
        source: '</script><img src="https://example.org/">',
      })),
      citations: Array.from({ length: 150 }, (_, i) => ({
        from: "p" + (i + 1),
        to: "p0",
        classification: i % 2 ? "Citation only" : "Confirmed inclusion",
      })),
      analyses: [],
    };
    await preview(fixture);
    assert.equal(await page.locator("#matches button").count(), 151);
    assert.equal(await page.locator("img").count(), 0);
    await page.selectOption("#level", "Citation only");
    assert.equal(await page.locator("#matches button").count(), 76);
    await page.selectOption("#kind", "Review");
    assert.equal(await page.locator("#matches button").count(), 0);
    await page.click("#clear");
    await page.fill("#search", "Test publication 111");
    assert.equal(await page.locator("#matches button").count(), 1);
    await page.click("#clear");
    await page.locator("#network .node").first().click();
    assert((await page.locator("#focus h3").innerText()).includes("publication 1"));
    await widths();
    if (process.argv[2]) {
      await page.goto(pathToFileURL(path.resolve(process.argv[2])).href);
      const captures = process.argv.includes("--screenshots");
      if (captures) await page.screenshot({ path: path.join(root, "docs", "report.png") });
      await page.setViewportSize({ width: 390, height: 1000 });
      await page.evaluate(
        () => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(() => resolve()))),
      );
      if (captures)
        await page.screenshot({
          path: path.join(root, "docs", "mobile.png"),
          clip: { x: 0, y: 0, width: 390, height: 896 },
        });
      await widths();
      const views = await page.locator("#outcome option").count();
      assert(views > 0);
      for (let i = 0; i < views; i++) {
        await page.selectOption("#outcome", String(i));
        assert((await page.locator("#impact").innerText()).length);
        if (await page.locator("[data-study]").count()) {
          await page.locator("[data-study]").first().click();
          assert(await page.locator("#exhibit").isVisible());
        }
        if ((await page.locator("#omit option").count()) > 1) await page.selectOption("#omit", "1");
        if ((await page.locator("#impact").innerText()).includes("Refit withheld")) {
          assert.equal(await page.locator("#omit").count(), 0);
          assert.equal(await page.locator(".updated").count(), 0);
        }
        await widths();
      }
      await page.selectOption("#outcome", "0");
      await page.pdf({ format: "A4" });
    }
    assert.deepEqual(requests, []);
    assert.deepEqual(errors, []);
    console.log("Passed offline browser checks");
  } finally {
    await browser.close();
  }
}
run().catch((err) => {
  console.error(err);
  process.exitCode = 1;
});
