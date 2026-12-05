// Capture dashboard screenshots for Figure 5.
// Needs the API on :8000 and the built dashboard on :3000 (see gui/README.md).
// Run from the repository root:  node paper/experiments/capture_dashboard.cjs
const path = require("path");
const { chromium } = require(path.resolve(__dirname, "../../gui/node_modules/@playwright/test"));

const BASE = "http://localhost:3000";
const OUT = path.resolve(__dirname, "../figures");

(async () => {
  const browser = await chromium.launch();
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 2,
                                             colorScheme: "light" });
  const page = await context.newPage();

  async function shot(route, name, waitText) {
    await page.goto(BASE + route, { waitUntil: "networkidle" });
    if (waitText) await page.getByText(waitText).first().waitFor({ timeout: 30000 });
    await page.waitForTimeout(1500);
    await page.screenshot({ path: path.join(OUT, name), fullPage: false });
    console.log("saved", name);
  }

  await shot("/", "fig5a_overview.png", "Portfolio value");
  await shot("/optimizer", "fig5b_optimizer.png", "Recommended for your emphasis");
  await shot("/allocation", "fig5c_allocation.png", "₹10,00,000.00");

  // AI Explainer: turn on AI mode and ask one question through the API.
  await page.goto(BASE + "/explainer", { waitUntil: "networkidle" });
  const aiSwitch = page.getByRole("switch", { name: /AI mode/ });
  if ((await aiSwitch.getAttribute("aria-checked")) !== "true") await aiSwitch.click();
  await page.locator("#question").fill("Why is the high profile more volatile than the balanced one?");
  await page.getByRole("button", { name: "Ask" }).click();
  await page.waitForResponse((r) => r.url().includes("/api/explain"), { timeout: 90000 });
  await page.waitForTimeout(2500);
  await page.screenshot({ path: path.join(OUT, "fig5d_explainer.png"), fullPage: false });
  console.log("saved fig5d_explainer.png");
  await browser.close();
})().catch((e) => { console.error(e.message); process.exit(1); });
