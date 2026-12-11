// Capture the Portfolio review tab (deterministic: news and AI off) for Figure 5e.
// Needs the API on :8000 and the built dashboard on :3000. Run from the repository root:
//   node paper/draft/experiments/capture_review.cjs
const path = require("path");
const { chromium } = require(path.resolve(__dirname, "../../../gui/node_modules/@playwright/test"));

const BASE = "http://localhost:3000";
const OUT = path.resolve(__dirname, "../figures");

(async () => {
  const browser = await chromium.launch();
  const context = await browser.newContext({ viewport: { width: 1440, height: 1100 }, deviceScaleFactor: 2,
                                             colorScheme: "light" });
  const page = await context.newPage();
  await page.goto(BASE + "/explainer", { waitUntil: "networkidle" });
  await page.getByLabel("Question (optional)").fill("Which is less volatile, Conservative or Growth?");
  await page.getByRole("button", { name: "Run review" }).click();
  await page.getByText("Question answered").waitFor({ timeout: 60000 });
  await page.getByRole("region", { name: "Why this portfolio" }).scrollIntoViewIfNeeded();
  await page.waitForTimeout(1500);
  await page.screenshot({ path: path.join(OUT, "fig5e_review.png"), fullPage: false });
  console.log("saved fig5e_review.png");
  await browser.close();
})().catch((e) => { console.error(e.message); process.exit(1); });
