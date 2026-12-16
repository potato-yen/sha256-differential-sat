import { chromium } from "playwright";
import assert from "node:assert/strict";
import { mkdir, readFile } from "node:fs/promises";
const browser = await chromium.launch({
  channel: process.env.BROWSER_CHANNEL || "chrome",
});
const url =
  process.env.BASE_URL || "http://127.0.0.1:5177/sha256-differential-sat/";
const pages = [
  "overview",
  "performance",
  "factorial",
  "differential",
  "solver",
  "data",
];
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
  const follow = await browser.newPage();
  follow.setDefaultTimeout(7000);
  follow.on("pageerror", (e) => errors.push(e.message));
  follow.on("console", (m) => {
    if (m.type() === "error" && !m.text().includes("Failed to load resource"))
      errors.push(m.text());
  });
  const requests = [];
  follow.on("request", (request) => requests.push(request.url()));
  const plan = (name) => follow.getByRole("link", { name, exact: true });
  const background = (name) =>
    follow.getByRole("button", { name, exact: true });
  const pair = (name) => follow.getByRole("button", { name, exact: true });
  await follow.goto(url + "#followups?plan=c-context&bg=A%2BB");
  await follow.getByRole("heading", { name: "Follow-up Trials" }).waitFor();
  await follow.getByRole("heading", { name: "C Context · A+B" }).waitFor();
  await follow.getByRole("heading", { name: "Paired contrasts" }).waitFor();
  assert.equal(await background("A+B").getAttribute("aria-pressed"), "true");
  assert(!requests.some((request) => /\/data\/(pilot|formal)\//.test(request)));
  assert.deepEqual(
    requests
      .filter((r) => r.includes("/data/followups/"))
      .map((r) => r.split("/").at(-1))
      .sort(),
    ["c-context.json", "index.json"],
  );
  await follow.goto(url + "#followups?plan=c-context&bg=A+B");
  await follow.waitForURL(/bg=A%2BB$/);
  await follow.getByRole("heading", { name: "C Context · A+B" }).waitFor();
  await follow.goto(url + "#followups?plan=c-context&bg=bad");
  await follow.waitForURL(/plan=w5-holdout$/);
  await follow.goto(url + "#followups?plan=unknown&bg=B");
  await follow.waitForURL(/plan=w5-holdout$/);
  const full = follow.getByRole("row", {
    name: "Full Table 1 34 34 18",
    exact: true,
  });
  const copies = follow.getByRole("row", {
    name: "Only Δe4 and copies deviate 66 0 0",
    exact: true,
  });
  await full.waitFor();
  await copies.waitFor();

  await follow.route(
    "**/followups/b-decomposition.json",
    async (route) => {
      await new Promise((resolve) => setTimeout(resolve, 350));
      await route.fulfill({ status: 503 });
    },
    { times: 1 },
  );
  await plan("B Decomposition").click();
  await follow.getByRole("status").waitFor();
  await follow.getByRole("alert").waitFor();
  await follow.getByRole("button", { name: "Retry", exact: true }).click();
  await follow
    .getByRole("heading", { name: "Splitting Group B", exact: true })
    .waitFor();
  await follow
    .getByRole("heading", {
      name: "Adding one schedule difference",
      exact: true,
    })
    .waitFor();
  await follow
    .getByRole("button", { name: "Median conflicts", exact: true })
    .click();
  assert.equal(
    await follow
      .getByRole("button", { name: "Median conflicts", exact: true })
      .getAttribute("aria-pressed"),
    "true",
  );
  await pair("B → B+W6").focus();
  await follow.keyboard.press("Enter");
  await follow
    .getByRole("heading", { name: "By seed · B → B+W6", exact: true })
    .waitFor();

  await follow.getByRole("button", { name: "繁中", exact: true }).click();
  await follow
    .getByRole("heading", { name: "逐種子 · B → B+W6", exact: true })
    .waitFor();
  assert.equal(await pair("B → B+W6").getAttribute("aria-expanded"), "true");
  await follow.getByRole("button", { name: "EN", exact: true }).click();

  await plan("C Context").click();
  await background("A").click();
  await follow.getByRole("heading", { name: "C Context · A" }).waitFor();
  const cs4 = follow.getByRole("row").filter({
    has: follow.getByRole("rowheader", { name: "A+Cs4", exact: true }),
  });
  await cs4.getByRole("cell", { name: "22/99", exact: true }).first().waitFor();
  await background("B").click();
  await follow
    .getByRole("heading", { name: "W4–W8 deviations", exact: true })
    .waitFor();
  const deviations = follow.locator("section").filter({
    has: follow.getByRole("heading", { name: "W4–W8 deviations", exact: true }),
  });
  for (const [variant, column] of [
    ["B+Cs4", 0],
    ["B+Cs5", 1],
    ["B+Cs7", 3],
  ]) {
    const row = deviations.getByRole("row").filter({
      has: follow.getByRole("rowheader", { name: variant, exact: true }),
    });
    assert.equal(
      await row.getByRole("cell").nth(column).textContent(),
      "0/100",
    );
  }

  await plan("C Random").click();
  await follow.getByText(/All six variants timed out/).waitFor();
  await follow.getByText(/five matched controls/i).waitFor();
  await follow
    .getByText(/known literature collisions/i)
    .first()
    .waitFor();
  await follow.getByText(/rank is descriptive/i).waitFor();
  await pair("none → C").click();
  const bothTimeout = follow.getByRole("row", { name: /^300 / });
  await bothTimeout.getByRole("cell", { name: "0.000", exact: true }).waitFor();
  assert.equal(
    await bothTimeout
      .getByRole("cell", { name: "TIMEOUT · penalty", exact: true })
      .count(),
    2,
  );
  await background("A+B").click();
  await follow.getByRole("heading", { name: "C Random · A+B" }).waitFor();
  const crossZero = follow
    .getByRole("row")
    .filter({ has: pair("A+B → A+B+R2") });
  await crossZero
    .getByRole("cell", { name: /\[−[\d.]+, \+[\d.]+\]/ })
    .waitFor();

  const legacy = "#differential?phase=pilot&config=010&seed=3";
  await follow.goto(url + legacy);
  await follow.getByRole("link", { name: "Exploratory", exact: true }).click();
  await follow.waitForURL(/#followups\?plan=w5-holdout$/);
  await follow.goBack();
  assert(follow.url().endsWith(legacy));
  await follow.getByRole("link", { name: "Exploratory", exact: true }).click();
  await follow
    .getByRole("link", { name: "Differential Explorer", exact: true })
    .click();
  await follow.waitForURL((value) => value.hash === legacy);
  await follow.goto(url + "#followups?plan=c-random&bg=A%2BB");
  const followupArticle = follow.locator("article.followups");
  await followupArticle
    .getByRole("heading", { name: "C Random · A+B", level: 2, exact: true })
    .waitFor();
  const forest = followupArticle.locator("section").filter({
    has: follow.getByRole("heading", {
      name: "Paired ΔPAR2 and 95% intervals",
      exact: true,
    }),
  });
  const followupExport = forest.getByLabel(
    "Export Paired ΔPAR2 and 95% intervals",
    { exact: true },
  );
  for (const format of ["svg", "png", "json"]) {
    const pending = follow.waitForEvent("download");
    await followupExport.selectOption(format);
    const file = await pending;
    assert(file.suggestedFilename().startsWith("followup-c-random-"));
    assert(file.suggestedFilename().endsWith("." + format));
    if (format === "json") {
      const payload = JSON.parse(await readFile(await file.path(), "utf8"));
      assert.equal(payload.scope, "followup");
      assert.equal(payload.plan, "c-random");
      assert.equal(payload.background, "A+B");
      assert.deepEqual(
        payload.seeds,
        Array.from({ length: 100 }, (_, i) => 201 + i),
      );
      assert(!Object.hasOwn(payload, "phase"));
    }
  }

  for (const width of [1440, 390]) {
    await follow.setViewportSize({ width, height: 920 });
    for (const [theme, lang, heading] of [
      ["dark", "en", "Follow-up Trials"],
      ["light", "zh-Hant", "附加探索實驗"],
    ]) {
      for (const [name, bg, enTitle, zhTitle] of [
        ["w5-holdout", "", "W5 Holdout", "W5 保留驗證"],
        ["b-decomposition", "", "B Decomposition", "B 拆解"],
        ["c-context", "&bg=A%2BB", "C Context · A+B", "C 背景比較 · A+B"],
        ["c-random", "&bg=A%2BB", "C Random · A+B", "C 隨機對照 · A+B"],
      ]) {
        await follow.goto(url + "#followups?plan=" + name + bg);
        const html = follow.locator("html");
        if ((await html.getAttribute("lang")) !== lang)
          await follow
            .getByRole("button", {
              name: lang === "en" ? "EN" : "繁中",
              exact: true,
            })
            .click();
        if ((await html.getAttribute("data-theme")) !== theme)
          await follow.getByRole("button", { name: /^(Theme|主題)$/ }).click();
        await followupArticle
          .getByRole("heading", { name: heading, level: 1, exact: true })
          .waitFor();
        await followupArticle
          .getByRole("heading", {
            name: lang === "en" ? enTitle : zhTitle,
            level: 2,
            exact: true,
          })
          .waitFor();
        await followupArticle.locator("[role=img] svg").first().waitFor();
        const currentTab = follow.locator(
          ".followup-tabs a[aria-current=page]",
        );
        await currentTab.focus();
        await follow.keyboard.press("Tab");
        await follow.keyboard.press("Shift+Tab");
        assert.equal(
          await currentTab.evaluate(
            (link) => getComputedStyle(link).outlineStyle,
          ),
          "solid",
        );
        assert(
          await follow.evaluate(
            () => document.documentElement.scrollWidth <= innerWidth,
          ),
          name + " " + width,
        );
        if (name === "w5-holdout" && width === 390 && lang === "en") {
          const plot = follow.getByRole("img", { name: /Frozen W5 rule/ });
          const fits = await plot.evaluate((element) => {
            const bounds = element.parentElement.getBoundingClientRect();
            const text = [...element.querySelectorAll("svg text")];
            const box = (label) =>
              text
                .find((node) => node.textContent === label)
                .getBoundingClientRect();
            const categories = ["Full path", "Δe4 only", "Other"].map(box);
            return (
              categories.every(
                (rect, i) =>
                  rect.left >= bounds.left &&
                  rect.right <= (categories[i + 1]?.left ?? bounds.right),
              ) && box("Pass 9").right <= bounds.right
            );
          });
          assert(fits, "W5 chart labels fit at 390 px");
        }
        await follow.screenshot({
          path:
            "screenshots/followup-" + name + "-" + theme + "-" + width + ".png",
          fullPage: true,
        });
      }
    }
  }

  await follow.close();

  for (const mobile of [false, true]) {
    await p.setViewportSize(
      mobile ? { width: 390, height: 844 } : { width: 1440, height: 920 },
    );
    for (const theme of ["dark", "light"]) {
      for (const id of pages) {
        await visit(id);
        if (id === "performance" || id === "factorial") {
          const axes = p.locator(
            '[role="img"][aria-label$="· seed"], .runtime [role="img"]',
          );
          await axes
            .last()
            .locator('text[text-anchor="middle"]')
            .filter({ hasText: /^200$/ })
            .waitFor();
          assert.equal(await axes.count(), id === "performance" ? 3 : 2);
          for (const chart of await axes.all()) {
            await chart
              .locator('text[text-anchor="middle"]')
              .filter({ hasText: /^200$/ })
              .first()
              .waitFor();
          }
        }
        if ((await p.locator("html").getAttribute("data-theme")) !== theme)
          await p.locator("header button[aria-label]").last().click();
        if (
          ((await p.locator("html").getAttribute("lang")) === "en") ===
          (theme === "light")
        )
          await button(theme === "light" ? "繁中" : "EN").click();
        if (id === "differential")
          await p.locator("details summary").first().click();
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
  const checkPicks = async () => {
    const selected = p.locator('.picks button[aria-pressed="true"] .tag');
    assert.equal(await selected.count(), 8);
    await button("All").click();
    await p.getByText("Select a configuration", { exact: true }).waitFor();
    assert.equal(await selected.count(), 0);
    await button("000").click();
    assert.equal(await selected.count(), 1);
    await button("All").click();
    assert.equal(await selected.count(), 8);
  };
  await checkPicks();
  await button("Log₁₀").click();
  await p.locator(".runtime .scroll").scrollIntoViewIfNeeded();
  const rect = await p.locator(".runtime .scroll").boundingBox();
  await p.mouse.move(rect.x + 490, rect.y + 95);
  await p.waitForTimeout(300);
  await p
    .getByText(/seed \d+ · (SAT|TIMEOUT) ·/)
    .last()
    .waitFor();
  await p.screenshot({ path: "screenshots/runtime-tooltip.png" });
  await p.locator("input[type=range]").press("Home");
  await p.getByText("0.1 s", { exact: true }).waitFor();
  await button("000").click();
  await p.getByLabel("From", { exact: true }).selectOption("100");
  await p.getByLabel("To", { exact: true }).selectOption("110");
  await p.getByText(/100\/100 seeds unchanged/).waitFor();
  assert.equal(await p.locator(".differences [role=img]").count(), 1);
  await visit("factorial");
  await button("A −").click();
  await p.waitForURL(/config=100/);
  assert.equal(await p.locator('select[aria-label="From"]').count(), 0);
  for (const factor of ["A", "C", "B"]) {
    await button(factor).click();
    assert.equal(await p.locator(".simple-effect").count(), 4);
  }
  await button("A=0, C=0").click();
  await p.getByText("B · A=0, C=0 · 000 → 010").waitFor();
  assert.equal(await p.locator(".differences [role=img]").count(), 2);
  await button("A=1, C=0").click();
  await p.getByText("B · A=1, C=0 · 100 → 110").waitFor();
  await p.getByText(/100\/100 seeds unchanged/).waitFor();
  assert.equal(await p.locator(".differences [role=img]").count(), 1);
  await p.evaluate(() => window.scrollTo(0, document.body.scrollHeight));
  await p.waitForTimeout(300);
  await p.screenshot({ path: "screenshots/simple-effect.png" });
  await visit("differential");
  await button("Reference path").click();
  await button("Hamming weight").click();
  await p.locator(".heat g[role]").nth(36).click();
  for (const format of ["svg", "png"]) {
    const pending = p.waitForEvent("download");
    await p.locator(".export").first().selectOption(format);
    assert((await pending).suggestedFilename().endsWith(format));
  }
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
  await visit("solver");
  await checkPicks();
  await button("propagations / decision").click();
  await button("Log₁₀").click();
  const point = p
    .locator("[role=img] svg path[fill]")
    .filter({ visible: true });
  assert((await point.count()) >= 1600);
  const xy = await point.nth(8).boundingBox();
  await p.mouse.move(xy.x + xy.width / 2, xy.y + xy.height / 2);
  await p.waitForTimeout(250);
  await p.screenshot({ path: "screenshots/tooltip.png" });
  assert(
    await p
      .locator(".chart-frame")
      .first()
      .evaluate((el) => {
        const tip = el.querySelector("[role=img] > div:last-child");
        const bounds = el.getBoundingClientRect(),
          box = tip.getBoundingClientRect();
        return (
          getComputedStyle(el).overflowX === "clip" &&
          box.left >= bounds.left - 1 &&
          box.right <= bounds.right + 1
        );
      }),
  );
  await p.mouse.click(xy.x + xy.width / 2, xy.y + xy.height / 2);
  await p.locator("dialog").waitFor();
  await p.keyboard.press("Escape");
  await visit("data");
  await button("→").click();
  await button("←").click();
  await p.locator("input").first().fill("999");
  await p.getByText("No matching records").waitFor();
  await p.screenshot({ path: "screenshots/empty.png" });
  await button("Reset").click();
  await p.locator("article select").first().selectOption("010");
  await p.locator("article select").nth(2).selectOption("no");
  await p.getByText("100 / 800 runs").waitFor();
  for (const format of ["CSV", "JSON"]) {
    const pending = p.waitForEvent("download");
    await button(format).click();
    assert((await pending).suggestedFilename().endsWith(format.toLowerCase()));
  }
  await p.locator("tbody button").first().click();
  await button("Inspect collision →").click();
  await p.waitForURL(/differential.*config=010/);
  await p.locator(".heat").first().waitFor();
  await p.route(
    "**/formal/summary.json",
    async (route) => {
      await new Promise((r) => setTimeout(r, 500));
      await route.fulfill({ status: 503 });
    },
    { times: 1 },
  );
  await p.reload({ waitUntil: "domcontentloaded" });
  await p.getByRole("status").waitFor();
  await p.screenshot({ path: "screenshots/loading.png" });
  await p.getByRole("alert").waitFor();
  await p.screenshot({ path: "screenshots/retry.png" });
  await button("Retry").click();
  await p.locator(".heat").first().waitFor();
  assert.deepEqual(errors, []);
  console.log("Browser checks passed");
} finally {
  await browser.close();
}
