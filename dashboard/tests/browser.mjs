import { chromium } from "playwright";
import assert from "node:assert/strict";
import { mkdir } from "node:fs/promises";
const browser = await chromium.launch({
  channel: process.env.BROWSER_CHANNEL || "chrome",
});
const url =
  process.env.BASE_URL || "http://127.0.0.1:5177/sha256-differential-sat/";
const pages = ["overview", "performance", "factorial", "differential"];
const errors = [];
await mkdir("screenshots", { recursive: true });
try {
  const p = await browser.newPage();
  p.setDefaultTimeout(7000);
  p.on("pageerror", (e) => errors.push(e.message));
  p.on("console", (m) => {
    if (m.type() === "error" && !m.text().includes("Failed to load resource"))
      errors.push(m.text());
  });
  const button = (name) => p.getByRole("button", { name, exact: true }).first();
  const visit = async (id) => {
    await p.goto(url + "#" + id);
    await p.waitForSelector("article table");
    await p.waitForTimeout(250);
  };
  for (const mobile of [false, true]) {
    await p.setViewportSize(
      mobile ? { width: 390, height: 844 } : { width: 1440, height: 920 },
    );
    for (const theme of ["dark", "light"]) {
      for (const id of pages) {
        await visit(id);
        if ((await p.locator("html").getAttribute("data-theme")) !== theme)
          await p.locator("header button[aria-label]").last().click();
        if (
          ((await p.locator("html").getAttribute("lang")) === "en") ===
          (theme === "light")
        )
          await button(theme === "light" ? "繁中" : "EN").click();
        await p.waitForTimeout(200);
        assert(
          await p.evaluate(
            () => document.documentElement.scrollWidth <= innerWidth,
          ),
          id,
        );
        await p.screenshot({
          path:
            "screenshots/" +
            id +
            "-" +
            theme +
            (mobile ? "-mobile" : "") +
            ".png",
          fullPage: true,
        });
      }
    }
  }
  await p.setViewportSize({ width: 1440, height: 920 });
  await button("EN").click();
  await visit("overview");
  await button("Pilot").click();
  await p.getByText("29", { exact: true }).first().waitFor();
  await button("Formal").click();
  await p.getByText("692", { exact: true }).waitFor();
  for (const format of ["svg", "png", "json"]) {
    const download = p.waitForEvent("download");
    await p.locator(".export").first().selectOption(format);
    assert((await download).suggestedFilename().endsWith("." + format));
  }
  await visit("performance");
  await button("Log₁₀").click();
  await p.locator("input[type=range]").press("Home");
  await p.getByText("0.1 s", { exact: true }).waitFor();
  await button("000").click();
  await visit("factorial");
  await button("A −").click();
  await p.waitForURL(/config=100/);
  await visit("differential");
  await button("Reference path").click();
  await button("Hamming weight").click();
  await p.locator(".heat g[role]").nth(36).click();
  await button("Individual collision").click();
  await p.locator('[aria-label="ABC"]').selectOption("001");
  await p.getByText(/No verified/).waitFor();
  await p.locator('[aria-label="Sample"]').selectOption("3");
  await p
    .getByText(/162\/162/)
    .first()
    .waitFor();
  await p.locator('[aria-label="ABC"]').selectOption("010");
  await button("Aggregate").click();
  await button("158/162 × 5").click();
  assert.equal(await p.locator(".seeds button").count(), 5);
  await p.screenshot({ path: "screenshots/aggregate.png" });
  await p.locator(".seeds button").first().click();
  await p
    .getByText(/158\/162/)
    .first()
    .waitFor();
  assert.deepEqual(errors, []);
  console.log("Browser checks passed");
} finally {
  await browser.close();
}
