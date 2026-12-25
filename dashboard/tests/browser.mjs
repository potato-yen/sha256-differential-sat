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
  const followOverview = await browser.newPage();
  followOverview.setDefaultTimeout(7000);
  followOverview.on("pageerror", (e) => errors.push(e.message));
  followOverview.on("console", (m) => {
    if (m.type() === "error" && !m.text().includes("Failed to load resource"))
      errors.push(m.text());
  });
  const overviewRequests = [];
  followOverview.on("request", (request) =>
    overviewRequests.push(request.url()),
  );
  await followOverview.goto(url + "#followups");
  await followOverview
    .getByRole("heading", { name: "Follow-up Studies", level: 1, exact: true })
    .waitFor();
  await followOverview
    .getByRole("heading", {
      name: "Follow-up measurements",
      level: 2,
      exact: true,
    })
    .waitFor();
  await followOverview
    .getByRole("heading", {
      name: "Follow-up studies",
      level: 2,
      exact: true,
    })
    .waitFor();
  assert(
    !overviewRequests.some((request) =>
      /\/data\/(pilot|formal)\//.test(request),
    ),
  );
  assert.deepEqual(
    overviewRequests
      .filter((r) => r.includes("/data/followups/") || r.includes("/data/round2/"))
      .map((r) => r.split("/data/")[1])
      .sort(),
    ["followups/index.json", "round2/index.json"],
  );
  assert.deepEqual(
    await followOverview.locator(".followup-tabs a").allTextContents(),
    [
      "Overview",
      "W5 Holdout",
      "B Decomposition",
      "C Context",
      "C Random",
      "Constraint Ablation",
      "Propagation Mechanism",
    ],
  );
  assert.equal(
    await followOverview
      .locator(".followup-tabs a[aria-current=page]")
      .textContent(),
    "Overview",
  );
  const overviewPanel = followOverview
    .locator("article.followups section")
    .filter({
      has: followOverview.getByRole("heading", {
        name: "Follow-up measurements",
        level: 2,
        exact: true,
      }),
    });
  assert.deepEqual(
    await overviewPanel.locator(".stats").first().locator("strong").allTextContents(),
    ["7,100", "6,038", "1,062", "64"],
  );
  assert.deepEqual(
    await overviewPanel.locator(".stats").nth(1).locator("strong").allTextContents(),
    ["1,200", "1,200", "4 / 4", "80"],
  );
  const expectedBatches = [
    {
      title: "W5 Holdout",
      variants: "1 variant · R1",
      stats: ["100", "100", "0", "0"],
      href: "#followups?plan=w5-holdout",
    },
    {
      title: "B Decomposition",
      variants: "10 variants · R1",
      stats: ["1,000", "995", "5", "12"],
      href: "#followups?plan=b-decomposition",
    },
    {
      title: "C Context",
      variants: "32 variants · R1",
      stats: ["3,200", "2,749", "451", "28"],
      href: "#followups?plan=c-context&bg=none",
    },
    {
      title: "C Random",
      variants: "28 variants · R1",
      stats: ["2,800", "2,194", "606", "24"],
      href: "#followups?plan=c-random&bg=none",
    },
    {
      title: "Constraint Ablation",
      variants: "12 variants · R2",
      stats: ["1,200", "1,200", "800 / 400", "301–400"],
      href: "#followups?plan=ablation",
    },
    {
      title: "Propagation Mechanism",
      variants: "9 variants · Probe",
      stats: ["3", "4 / 4", "9", "80"],
      href: "#followups?plan=propagation",
    },
  ];
  assert.equal(await followOverview.locator(".followup-cards .followup-card").count(), 6);
  for (const [i, item] of expectedBatches.entries()) {
    const card = followOverview.locator(".followup-cards .followup-card").nth(i);
    assert.equal(await card.getAttribute("href"), item.href);
    assert.equal(await card.locator("h3").textContent(), item.title);
    assert.equal(
      await card.locator(".followup-card-variants").textContent(),
      item.variants,
    );
    assert.deepEqual(
      await card.locator(".followup-card-stats strong").allTextContents(),
      item.stats,
    );
  }
  await followOverview.close();

  const follow = await browser.newPage();
  follow.setDefaultTimeout(7000);
  follow.on("pageerror", (e) => errors.push(e.message));
  follow.on("console", (m) => {
    if (m.type() === "error" && !m.text().includes("Failed to load resource"))
      errors.push(m.text());
  });
  const requests = [];
  follow.on("request", (request) => requests.push(request.url()));
  const plan = (name) =>
    follow.locator(".followup-tabs").getByRole("link", { name, exact: true });
  const background = (name) =>
    follow.getByRole("button", { name, exact: true });
  const pair = (name) => follow.getByRole("button", { name, exact: true });
  const assertBatchStats = async (title, expectedStats, variantText) => {
    const panel = follow.locator("article.followups section").filter({
      has: follow.getByRole("heading", {
        name: "Batch measurements · " + title,
        level: 2,
        exact: true,
      }),
    });
    await panel.waitFor();
    assert.deepEqual(
      await panel.locator(".stats strong").allTextContents(),
      expectedStats,
    );
    const panelText = await panel.textContent();
    assert(panelText.includes(variantText), title + " variant scope");
    assert(
      !panelText.includes("7,100"),
      title + " should not show all-batch total",
    );
  };
  await follow.goto(url + "#followups?plan=c-context&bg=A%2BB");
  await follow.getByRole("heading", { name: "Follow-up Studies" }).waitFor();
  await follow.getByRole("heading", { name: "C Context · A+B" }).waitFor();
  await follow.getByRole("heading", { name: "Paired contrasts" }).waitFor();
  await assertBatchStats(
    "C Context",
    ["3,200", "2,749", "451", "28"],
    "32 variants",
  );
  assert.equal(await background("A+B").getAttribute("aria-pressed"), "true");
  const conformity = follow.locator("section").filter({
    has: follow.getByRole("heading", {
      name: "Conformity by Table 2 step",
      exact: true,
    }),
  });
  assert.deepEqual(
    await conformity
      .getByRole("row")
      .filter({
        has: follow.getByRole("rowheader", { name: "A+B", exact: true }),
      })
      .getByRole("cell")
      .allTextContents(),
    [
      "100",
      "100/100",
      "40/100",
      "100/100",
      "100/100",
      "10/100",
      "100/100",
      "100/100",
    ],
  );
  await follow
    .getByRole("heading", { name: "Group C conformity", exact: true })
    .waitFor();
  await follow
    .getByRole("heading", { name: "Conflicts and solving time", exact: true })
    .waitFor();
  await follow
    .getByRole("heading", { name: "Cumulative success", exact: true })
    .waitFor();
  await follow.getByLabel("Variant", { exact: true }).selectOption("A+B+C");
  await follow
    .getByRole("heading", { name: "Table 1 deviations · A+B+C", exact: true })
    .waitFor();
  // The three time-scaled charts are fixed on log axes and each says so.
  for (const heading of [
    "Runtime of verified collisions",
    "Cumulative success",
    "Conflicts and solving time",
  ]) {
    const section = follow.locator("section").filter({
      has: follow.getByRole("heading", { name: heading, exact: true }),
    });
    assert(/log₁₀/i.test(await section.textContent()), heading);
  }
  assert.equal(
    await follow.getByRole("button", { name: "Linear", exact: true }).count(),
    0,
  );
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
  for (const invalidHash of [
    "#followups?plan=c-context&bg=bad",
    "#followups?plan=unknown&bg=B",
    "#followups?foo=bar",
  ]) {
    await follow.goto(url + invalidHash);
    await follow.waitForURL(/#followups$/);
    await follow
      .getByRole("heading", {
        name: "Follow-up measurements",
        level: 2,
        exact: true,
      })
      .waitFor();
  }
  const w5Card = follow.locator(".followup-card").filter({
    has: follow.getByRole("heading", { name: "W5 Holdout", exact: true }),
  });
  await w5Card.focus();
  await follow.keyboard.press("Enter");
  await follow.waitForURL(/#followups\?plan=w5-holdout$/);
  await assertBatchStats("W5 Holdout", ["100", "100", "0", "0"], "1 variant");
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
  await assertBatchStats(
    "B Decomposition",
    ["1,000", "995", "5", "12"],
    "10 variants",
  );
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
  await assertBatchStats(
    "C Context",
    ["3,200", "2,749", "451", "28"],
    "32 variants",
  );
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
  await assertBatchStats(
    "C Random",
    ["2,800", "2,194", "606", "24"],
    "28 variants",
  );
  await follow.getByText(/All six variants timed out/).waitFor();
  // A variant with nothing to draw keeps its picker, so the next one stays reachable.
  const variantPicker = follow.getByLabel("Variant", { exact: true });
  await variantPicker.selectOption("C");
  await follow
    .getByRole("heading", { name: "Table 1 deviations · C", exact: true })
    .waitFor();
  await follow
    .getByText("No verified collisions (0). Every run timed out.", {
      exact: true,
    })
    .waitFor();
  await variantPicker.selectOption("none");
  await follow
    .getByRole("heading", { name: "Table 1 deviations · none", exact: true })
    .waitFor();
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

  await plan("Overview").click();
  await follow.waitForURL(/#followups$/);
  await follow
    .getByRole("heading", {
      name: "Follow-up measurements",
      level: 2,
      exact: true,
    })
    .waitFor();

  const legacy = "#differential?phase=pilot&config=010&seed=3";
  await follow.goto(url + legacy);
  await follow.getByRole("link", { name: "Follow-up Studies", exact: true }).click();
  await follow.waitForURL(/#followups$/);
  await follow.goBack();
  assert(follow.url().endsWith(legacy));
  await follow.getByRole("link", { name: "Follow-up Studies", exact: true }).click();
  await follow.waitForURL(/#followups$/);
  await follow
    .locator(".followup-cards .followup-card")
    .filter({
      has: follow.getByRole("heading", { name: "W5 Holdout", exact: true }),
    })
    .click();
  await follow.waitForURL(/#followups\?plan=w5-holdout$/);
  await follow.goBack();
  await follow.waitForURL(/#followups$/);
  await follow.goBack();
  assert(follow.url().endsWith(legacy));
  await follow.getByRole("link", { name: "Follow-up Studies", exact: true }).click();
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
      ["dark", "en", "Follow-up Studies"],
      ["light", "zh-Hant", "補充延伸研究"],
    ]) {
      for (const [name, hash, enTitle, zhTitle] of [
        ["overview", "#followups", "Follow-up studies", "補充研究項目"],
        [
          "w5-holdout",
          "#followups?plan=w5-holdout",
          "W5 Holdout",
          "W5 保留驗證",
        ],
        [
          "b-decomposition",
          "#followups?plan=b-decomposition",
          "B Decomposition",
          "B 拆解",
        ],
        [
          "c-context",
          "#followups?plan=c-context&bg=A%2BB",
          "C Context · A+B",
          "C 背景比較 · A+B",
        ],
        [
          "c-random",
          "#followups?plan=c-random&bg=A%2BB",
          "C Random · A+B",
          "C 隨機對照 · A+B",
        ],
      ]) {
        await follow.goto(url + hash);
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
        if (name === "overview") {
          const cards = followupArticle.locator(".followup-cards .followup-card");
          assert.equal(await cards.count(), 6);
          const boxes = await cards.evaluateAll((nodes) =>
            nodes.map((node) => {
              const rect = node.getBoundingClientRect();
              return { top: rect.top, left: rect.left, right: rect.right };
            }),
          );
          if (width === 1440) {
            // 3 columns × 2 rows at 1440 px
            for (const row of [boxes.slice(0, 3), boxes.slice(3, 6)]) {
              assert(
                row.every((box) => Math.abs(box.top - row[0].top) <= 2),
                "Overview cards should align in 3 columns per row at 1440 px",
              );
              assert(
                row.every((box, i) => i === 0 || box.left > row[i - 1].right),
                "Overview cards should not overlap horizontally at 1440 px",
              );
            }
          } else {
            assert(
              boxes.every(
                (box, i) => i === 0 || box.top > boxes[i - 1].top + 20,
              ),
              "Overview cards should stack naturally at 390 px",
            );
          }
          await cards.first().focus();
          await follow.keyboard.press("Tab");
          await follow.keyboard.press("Shift+Tab");
          assert.equal(
            await cards
              .first()
              .evaluate((link) => getComputedStyle(link).outlineStyle),
            "solid",
          );
        } else {
          await followupArticle.locator("[role=img] svg").first().waitFor();
        }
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
        if (width === 390)
          assert.deepEqual(
            await follow.evaluate(() =>
              [...document.querySelectorAll("article [role=img]")]
                .filter((e) => e.scrollWidth > e.parentElement.clientWidth + 1)
                .map((e) => e.getAttribute("aria-label")),
            ),
            [],
            name + " charts fit a 390 px phone",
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

  // Round 2: P1 Cross-Solver Analysis, P2 Constraint Ablation, P3 Propagation Mechanism
  const r2 = await browser.newPage();
  r2.setDefaultTimeout(7000);
  r2.on("pageerror", (e) => errors.push(e.message));
  r2.on("console", (m) => {
    if (m.type() === "error" && !m.text().includes("Failed to load resource"))
      errors.push(m.text());
  });
  const r2Requests = [];
  r2.on("request", (req) => r2Requests.push(req.url()));

  // P1 Cross-Solver Formal & Pilot (lazy load + interactive checks)
  await r2.goto(url + "#cross-solver");
  await r2
    .getByRole("heading", { name: "Cross-Solver Analysis", level: 1, exact: true })
    .waitFor();
  await r2.getByText(/Decision D5/).first().waitFor();
  await r2.getByText("783 / 900").waitFor();
  await r2.getByText("200 / 200", { exact: true }).waitFor();
  assert(
    !r2Requests.some((req) => /\/data\/(pilot|formal|followups)\//.test(req)),
    "cross-solver should not fetch formal, pilot or round1 data",
  );
  assert.deepEqual(
    r2Requests
      .filter((req) => req.includes("/data/round2/"))
      .map((req) => req.split("/data/")[1]),
    ["round2/cross_solver.json"],
  );
  // Default scales are Linear on both 3.1 and 3.4, and ECDF follows the 3.1 toggle.
  assert.equal(
    await r2
      .locator('button[aria-pressed="true"]', { hasText: "Linear" })
      .count(),
    2,
    "cross-solver 3.1 and 3.4 default to Linear",
  );
  const ecdfSection = r2.locator("section").filter({
    has: r2.getByRole("heading", { name: /Cumulative success curves/ }),
  });
  const ecdfLinearTicks = await ecdfSection.locator("svg text").allTextContents();
  assert(
    ecdfLinearTicks.includes("150"),
    "ECDF uses linear axis ticks by default",
  );
  await r2.getByRole("button", { name: "Log₁₀", exact: true }).first().click();
  const ecdfLogTicks = await ecdfSection.locator("svg text").allTextContents();
  assert(
    ecdfLogTicks.includes("0.1") && !ecdfLogTicks.some((t) => /\d\.\d{4,}/.test(t)),
    "ECDF switches to clean log10 axis ticks",
  );
  await r2.getByRole("button", { name: "Linear", exact: true }).first().click();
  // Chart scroll wrappers clip vertical overflow and inner chart containers clip tooltips.
  assert(
    await r2.locator(".chart-scroll").first().evaluate((el) => {
      const inner = el.querySelector("[role=img]");
      return (
        getComputedStyle(el).overflowY === "clip" &&
        getComputedStyle(inner).overflow === "clip"
      );
    }),
    "chart scroll frame clips tooltip overflow to prevent hover jitter",
  );
  await r2.getByRole("button", { name: "RMST / Capped (300 s)", exact: true }).click();
  await r2.getByRole("button", { name: "Scale-free ratio (sensitivity)", exact: true }).click();
  await r2.getByRole("button", { name: "decisions", exact: true }).click();
  const csExport = r2.locator("article .export").first();
  for (const format of ["svg", "json"]) {
    const pending = r2.waitForEvent("download");
    await csExport.selectOption(format);
    const file = await pending;
    assert(file.suggestedFilename().startsWith("round2-cross-solver-formal-"));
    assert(file.suggestedFilename().endsWith("." + format));
  }
  const successRateExport = r2.getByLabel(
    "Export Success rate & timeouts · Base 8",
    { exact: true },
  );
  const srDownload = r2.waitForEvent("download");
  await successRateExport.selectOption("json");
  const srFile = await srDownload;
  assert(srFile.suggestedFilename().startsWith("round2-cross-solver-formal-success-rate-"));
  const srPayload = JSON.parse(await readFile(await srFile.path(), "utf8"));
  assert.deepEqual(
    srPayload.data.map((series) => series.data),
    [
      [92, 0, 100, 100, 100, 100, 100, 100],
      [83, 0, 100, 100, 100, 100, 100, 100],
    ],
  );
  await r2.getByRole("button", { name: "Pilot (1–5)", exact: true }).click();
  await r2.waitForURL(/#cross-solver\?phase=pilot$/);
  await r2.getByText(/strictly separated from Formal/i).waitFor();
  await r2.getByText("32 / 45").waitFor();

  // P2 Constraint Ablation (B-background & A-background)
  r2Requests.length = 0;
  await r2.goto(url + "#followups?plan=ablation");
  await r2.getByText(/4\.1 B-background Ablation/).waitFor();
  await r2.getByText("PASSED", { exact: true }).waitFor();
  await r2.getByText("B+C\\Cs9+Cs10").first().waitFor();
  await r2.getByText("B+Cs4+Cs5+Cs6+Cs7+Cs8").first().waitFor();
  // ablation-bc variant chart and contrast forest plot stack vertically on desktop.
  await r2.setViewportSize({ width: 1440, height: 920 });
  const bcBarBox = await r2
    .locator("section")
    .filter({
      has: r2.getByRole("heading", {
        name: "Mean PAR2 across all 8 ablation-bc variants",
        exact: true,
      }),
    })
    .boundingBox();
  const bcForestBox = await r2
    .locator("section")
    .filter({
      has: r2.getByRole("heading", {
        name: "Pre-specified ablation contrasts (paired Δ & 95% CI)",
        exact: true,
      }),
    })
    .boundingBox();
  assert(
    bcForestBox.y >= bcBarBox.y + bcBarBox.height - 1,
    "ablation-bc forest plot sits below the variant bar chart",
  );
  assert.deepEqual(
    r2Requests
      .filter((req) => req.includes("/data/"))
      .map((req) => req.split("/data/")[1]),
    ["round2/ablation.json"],
  );
  await r2.getByRole("button", { name: "A-background (ablation-ac)", exact: true }).click();
  await r2.waitForURL(/#followups\?plan=ablation&sub=ac$/);
  await r2.getByText(/4\.2 A-background Ablation/).waitFor();
  await r2.getByText("400 / 400", { exact: true }).waitFor();
  await r2.getByText("+75.0 pp", { exact: true }).waitFor();
  await r2.getByText("A+C\\Cs5").first().waitFor();

  // P3 Propagation Mechanism
  r2Requests.length = 0;
  await r2.goto(url + "#followups?plan=propagation");
  await r2.getByText(/5\.1 Level-0 Propagation Overview/).waitFor();
  await r2.getByText("4 / 4", { exact: true }).waitFor();
  await r2.getByText("Non-default diagnostic", { exact: true }).waitFor();
  assert(
    await r2
      .locator("tr.row-highlight th")
      .first()
      .evaluate((th) => {
        const strong = th.querySelector("strong").getBoundingClientRect();
        const badge = th.querySelector(".badge").getBoundingClientRect();
        return badge.top >= strong.bottom - 1;
      }),
    "Non-default diagnostic badge sits on its own line below the stage title",
  );
  await r2.getByText("repr 6140 → fixed true").first().waitFor();
  assert.equal(await r2.getByText("(repr 0)").count(), 0);
  await r2.getByRole("button", { name: "M2.e8[31]", exact: true }).click();
  assert.deepEqual(
    r2Requests
      .filter((req) => req.includes("/data/"))
      .map((req) => req.split("/data/")[1]),
    ["round2/propagation.json"],
  );

  // Round 2 responsive, bilingual & theme screenshots + overflow checks
  for (const width of [1440, 390]) {
    await r2.setViewportSize({ width, height: 920 });
    for (const [theme, lang] of [
      ["dark", "en"],
      ["light", "zh-Hant"],
    ]) {
      for (const [slug, hash] of [
        ["cross-solver", "#cross-solver"],
        ["cross-solver-pilot", "#cross-solver?phase=pilot"],
        ["ablation-bc", "#followups?plan=ablation"],
        ["ablation-ac", "#followups?plan=ablation&sub=ac"],
        ["propagation", "#followups?plan=propagation"],
      ]) {
        await r2.goto(url + hash);
        const html = r2.locator("html");
        if ((await html.getAttribute("lang")) !== lang)
          await r2
            .getByRole("button", {
              name: lang === "en" ? "EN" : "繁中",
              exact: true,
            })
            .click();
        if ((await html.getAttribute("data-theme")) !== theme)
          await r2.getByRole("button", { name: /^(Theme|主題)$/ }).click();
        await r2.locator("article [role=img] svg").first().waitFor();
        await r2.waitForTimeout(150);
        assert(
          await r2.evaluate(
            () => document.documentElement.scrollWidth <= innerWidth,
          ),
          `round2 ${slug} horizontal overflow at ${width}px (${theme})`,
        );
        if (width === 390)
          assert.deepEqual(
            await r2.evaluate(() =>
              [...document.querySelectorAll("article [role=img]")]
                .filter((e) => e.scrollWidth > e.parentElement.clientWidth + 1)
                .map((e) => e.getAttribute("aria-label")),
            ),
            [],
            `round2 ${slug} charts fit a 390 px phone`,
          );
        await r2.screenshot({
          path: `screenshots/round2-${slug}-${theme}-${width}.png`,
          fullPage: true,
        });
      }
    }
  }
  await r2.close();

  // Desktop windows whose two-column cards are narrow (about 1150-1260 px)
  // must keep the desktop chart layout.
  await p.setViewportSize({ width: 1200, height: 900 });
  for (const id of ["overview", "performance", "factorial", "solver"]) {
    await visit(id);
    // Wait until every chart has been resized to its card before checking.
    await p.waitForFunction(() =>
      [...document.querySelectorAll("article [role=img]")].every(
        (e) =>
          Math.abs(
            (e.querySelector("svg")?.getBoundingClientRect().width ?? 0) -
              e.getBoundingClientRect().width,
          ) < 1,
      ),
    );
    assert((await p.locator("article [role=img]").count()) > 0, id);
    assert.equal(
      await p.locator("[data-compact]").count(),
      0,
      id + " uses the phone chart layout at 1200 px",
    );
  }

  // Mobile sidebar opens via Menu button and closes when tapping the backdrop.
  await p.setViewportSize({ width: 390, height: 844 });
  await visit("overview");
  await p.getByRole("button", { name: "Menu", exact: true }).click();
  await p.locator("aside.open").waitFor();
  await p.locator(".backdrop").waitFor();
  await p.mouse.click(350, 400);
  await p.waitForFunction(() => !document.querySelector("aside.open"));

  // SVG and PNG exports taken on a phone use the desktop layout.
  await p.setViewportSize({ width: 390, height: 844 });
  await visit("overview");
  await p.locator("[data-compact]").first().waitFor();
  for (const format of ["svg", "png"]) {
    const pending = p.waitForEvent("download");
    await p.locator(".export").first().selectOption(format);
    const file = await pending;
    assert(file.suggestedFilename().endsWith("." + format));
    if (format === "svg") {
      const svg = await readFile(await file.path(), "utf8");
      const width = Number(/<svg[^>]*\swidth="(\d+)"/.exec(svg)?.[1]);
      assert(width >= 720, "phone SVG export width " + width);
      assert(!/font-size:10px/.test(svg), "phone SVG export uses phone labels");
      assert(!/ecmeta_/.test(svg), "phone SVG export has SSR metadata");
    } else {
      // PNG width from the IHDR chunk; exports are drawn at 2x.
      const png = await readFile(await file.path());
      assert(png.readUInt32BE(16) >= 1440, "phone PNG export width");
    }
  }

  // Resizing one page across the breakpoint switches the chart layout, even
  // where a phone frame and a two-column desktop frame are equally wide.
  const compactCharts = () => p.locator("[data-compact]").count();
  await p.setViewportSize({ width: 590, height: 844 });
  await visit("overview");
  await p.locator("[data-compact]").first().waitFor();
  await p.setViewportSize({ width: 1440, height: 920 });
  await p.waitForFunction(() => !document.querySelector("[data-compact]"));
  assert.equal(await compactCharts(), 0, "1440 px after 590 px");
  await p.setViewportSize({ width: 590, height: 844 });
  await p.locator("[data-compact]").first().waitFor();
  assert(
    (await compactCharts()) === (await p.locator("article [role=img]").count()),
    "590 px after 1440 px",
  );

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
        if (mobile)
          assert.deepEqual(
            await p.evaluate(() =>
              [...document.querySelectorAll("article [role=img]")]
                .filter(
                  (e) =>
                    !e.closest(".runtime") &&
                    e.scrollWidth > e.parentElement.clientWidth + 1,
                )
                .map((e) => e.getAttribute("aria-label")),
            ),
            [],
            id + " charts fit a 390 px phone",
          );
        if (mobile && id === "performance")
          await p.locator(".runtime .scroll-hint").waitFor();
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
  assert.deepEqual(
    await p.locator(".entry-links .entry-link strong").allTextContents(),
    [
      "Round 1 · Exploratory Trials",
      "Round 2 · Cross-Solver Analysis (P1)",
      "Round 2 · Constraint Ablation (P2)",
      "Round 2 · Propagation Mechanism (P3)",
    ],
    "Overview extended studies are ordered Round 1 then Round 2 P1-P3",
  );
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
