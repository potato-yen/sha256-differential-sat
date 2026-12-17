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
    .getByRole("heading", { name: "Follow-up Trials", level: 1, exact: true })
    .waitFor();
  await followOverview
    .getByRole("heading", {
      name: "Exploratory measurements · All 4 batches",
      level: 2,
      exact: true,
    })
    .waitFor();
  await followOverview
    .getByRole("heading", {
      name: "Exploratory batches",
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
      .filter((r) => r.includes("/data/followups/"))
      .map((r) => r.split("/").at(-1))
      .sort(),
    ["index.json"],
  );
  assert.deepEqual(
    await followOverview.locator(".followup-tabs a").allTextContents(),
    ["Overview", "W5 Holdout", "B Decomposition", "C Context", "C Random"],
  );
  assert.equal(
    await followOverview
      .locator(".followup-tabs a[aria-current=page]")
      .textContent(),
    "Overview",
  );
  const overviewPanel = followOverview
    .locator("article.followups section")
    .first();
  assert.deepEqual(
    await overviewPanel.locator(".stats strong").allTextContents(),
    ["7,100", "6,038", "1,062", "64"],
  );
  const expectedBatches = [
    {
      plan: "w5-holdout",
      title: "W5 Holdout",
      variants: "1 variant",
      stats: ["100", "100", "0", "0"],
      href: "#followups?plan=w5-holdout",
    },
    {
      plan: "b-decomposition",
      title: "B Decomposition",
      variants: "10 variants",
      stats: ["1,000", "995", "5", "12"],
      href: "#followups?plan=b-decomposition",
    },
    {
      plan: "c-context",
      title: "C Context",
      variants: "32 variants",
      stats: ["3,200", "2,749", "451", "28"],
      href: "#followups?plan=c-context&bg=none",
    },
    {
      plan: "c-random",
      title: "C Random",
      variants: "28 variants",
      stats: ["2,800", "2,194", "606", "24"],
      href: "#followups?plan=c-random&bg=none",
    },
  ];
  assert.equal(await followOverview.locator(".followup-card").count(), 4);
  for (const [i, item] of expectedBatches.entries()) {
    const card = followOverview.locator(".followup-card").nth(i);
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
  await follow.getByRole("heading", { name: "Follow-up Trials" }).waitFor();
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
        name: "Exploratory measurements · All 4 batches",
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
      name: "Exploratory measurements · All 4 batches",
      level: 2,
      exact: true,
    })
    .waitFor();

  const legacy = "#differential?phase=pilot&config=010&seed=3";
  await follow.goto(url + legacy);
  await follow.getByRole("link", { name: "Exploratory", exact: true }).click();
  await follow.waitForURL(/#followups$/);
  await follow.goBack();
  assert(follow.url().endsWith(legacy));
  await follow.getByRole("link", { name: "Exploratory", exact: true }).click();
  await follow.waitForURL(/#followups$/);
  await follow
    .locator(".followup-card")
    .filter({
      has: follow.getByRole("heading", { name: "W5 Holdout", exact: true }),
    })
    .click();
  await follow.waitForURL(/#followups\?plan=w5-holdout$/);
  await follow.goBack();
  await follow.waitForURL(/#followups$/);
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
      for (const [name, hash, enTitle, zhTitle] of [
        ["overview", "#followups", "Exploratory batches", "探索批次"],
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
          const cards = followupArticle.locator(".followup-card");
          assert.equal(await cards.count(), 4);
          const boxes = await cards.evaluateAll((nodes) =>
            nodes.map((node) => {
              const rect = node.getBoundingClientRect();
              return { top: rect.top, left: rect.left, right: rect.right };
            }),
          );
          if (width === 1440) {
            assert(
              boxes.every((box) => Math.abs(box.top - boxes[0].top) <= 2),
              "Overview cards should align in 4 columns at 1440 px",
            );
            assert(
              boxes.every((box, i) => i === 0 || box.left > boxes[i - 1].right),
              "Overview cards should not overlap horizontally at 1440 px",
            );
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
