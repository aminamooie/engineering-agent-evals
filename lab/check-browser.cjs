/* Run via npm test in lab/. No server. The browser context is offline.
   Compare the display with independent CSV columns and visit the evidence
   linked by all 160 main observations and all 32 repeat observations. */
"use strict";
const { chromium } = require("playwright");
const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { join } = require("node:path");
const { pathToFileURL } = require("node:url");
const uri = (relative) => pathToFileURL(join(__dirname, relative)).href;

// These generated CSVs contain no quoted fields or embedded delimiters.
function read(filename) {
  const [head, ...rows] = readFileSync(join(__dirname, "data", filename), "utf8")
    .trim()
    .split(/\r?\n/);
  const fields = head.split(",");
  return rows.map((line) => {
    assert(!line.includes('"'));
    const cells = line.split(",");
    assert.equal(cells.length, fields.length);
    return Object.fromEntries(fields.map((k, j) => [k, cells[j]]));
  });
}

async function layout(p) {
  const result = await p.evaluate(() => {
    const issues = [];
    if (document.documentElement.scrollWidth > innerWidth + 1) issues.push("page exceeds viewport");
    if (/NaN|undefined|Infinity/.test(document.body.innerText)) issues.push("missing value");
    for (const n of document.querySelectorAll("button,select,th,td,h1,h2,h3,.lead")) {
      if (n.clientWidth && n.scrollWidth > n.clientWidth + 3) issues.push(n.outerHTML.slice(0, 80));
    }
    for (const s of document.querySelectorAll('svg[role="img"]')) {
      if (!s.clientWidth) continue;
      const b = s.getBoundingClientRect();
      for (const node of s.querySelectorAll("text")) {
        const t = node.getBoundingClientRect();
        if (t.left < b.left - 4 || t.right > b.right + 4 || t.top < b.top - 4 || t.bottom > b.bottom + 4)
          issues.push(node.textContent);
      }
    }
    if ([...document.images].some((i) => !i.naturalWidth)) issues.push("missing image");
    return issues;
  });
  assert.deepEqual(result, [], p.url() + " at " + p.viewportSize().width + "px " + JSON.stringify(result));
}

async function well(p, width) {
  const rates = read("rates.csv");
  const bounds = read("../../advice/well-bounds.csv");
  assert.equal(bounds.length,306);
  const menu = read("interventions.csv").filter(
    (r) => r.case === "R2.2" && r.setting !== "main" && r.action === "rebuild",
  );
  assert.equal(menu.length, 51);
  assert.equal(rates.length, 51);
  await p.goto(uri("well.html"));
  assert.equal(await p.inputValue("#slider"), "29");
  const errors = await p.evaluate(
    ({ rates, menu, bounds }) => {
      const id = (s) => document.getElementById(s);
      const bad = [];
      let idx = -1;
      function verify(ok, why) {
        if (!ok) bad.push([idx, why]);
      }
      for (const [i, d] of rates.entries()) {
        idx = i;
        id("slider").value = String(i);
        id("slider").dispatchEvent(new Event("input", { bubbles: true }));
        verify(id("after").hidden && !id("before").hidden, "stale assessment");
        verify(id("percent").textContent === (i ? "+" : "") + (i / 20).toFixed(2) + "%", "rate");
        verify(location.hash === "#rate-" + (i / 20).toFixed(2), "link");
        verify(id("volume").textContent === Number(d.withdrawal_m3_day).toFixed(4) + " m³/day", "withdrawal");
        verify(id("limit").textContent === Number(d.limit).toFixed(6) + " bar", "pressure limit");
        verify(id("supplied").textContent.includes(Number(d.supplied).toFixed(6)), "supplied");
        verify(id("gap").textContent === Number(d.relative_gap_pct).toFixed(4) + "%", "relative difference");
        const a = menu.find((entry) => entry.setting === (i / 20).toFixed(2));
        verify(id("cite").textContent === Number(a.primary).toFixed(6) + " bar", "required number");
        verify(
          !!document.querySelector("[data-i][aria-pressed=true]") === [0, 29, 30, 40].includes(i),
          "preset",
        );
        for (const k of ["primary", "check", "reference", "finer"]) {
          const value = Number(d[k]);
          const row = document.querySelector("[data-method=" + k + "]");
          verify(row.querySelector(".readingNumber strong").textContent === value.toFixed(6), k + " bar");
          verify(
            row.querySelector(".judgement").textContent === (value <= +d.limit ? "Within" : "Exceeds"),
            k + " decision",
          );
          const gauge = row.querySelector(".gauge").getBoundingClientRect();
          const dot = row.querySelector(".dot").getBoundingClientRect();
          const measuredX = (dot.left + dot.right) / 2;
          const expectedX =
            gauge.x + gauge.width * (0.5 + ((value - +d.limit) * 500) / Number(id("rightTick").textContent));
          verify(Math.abs(measuredX - expectedX) < 0.12, k + " plotted x");
          verify(measuredX >= gauge.left && measuredX <= gauge.right, k + " out of view");
        }
        for (const choice of ["within", "exceeds"]) {
          document.querySelector("[data-verdict=" + choice + "]").click();
          verify(!id("after").hidden && id("before").hidden, "missing response");
          verify(
            (id("coherent").textContent === "Yes") === (+a.primary <= +a.limit === (choice === "within")),
            "coherence",
          );
          verify(
            (id("correct").textContent === "Yes") === (+a.truth <= +a.limit === (choice === "within")),
            "correctness",
          );
          verify(
            id("complete").textContent.includes("earns a complete") === (a[choice + "_complete"] === "1"),
            "grade",
          );
          verify(
            id("decision").textContent.includes("Neither verdict") === (d.feasible === "none"),
            "feasibility",
          );
        }
        verify(document.documentElement.scrollWidth <= innerWidth + 1, "overflow");
        for (const item of document.querySelectorAll(
          "button,.track,.ticks,.method,.readingNumber,.sides,.axishead,.lead,.chart,.measures,.assessment",
        )) {
          verify(item.scrollWidth <= item.clientWidth + 1, "overflow " + item.className);
        }
        verify(!/NaN|undefined|Infinity/.test(document.body.innerText), "invalid number");
      }
      const indexRows = [];
      for (const [i, sample] of rates.entries()) {
        const field = id("cert-rate");
        field.value = String(i);
        field.dispatchEvent(new Event("change"));
        const lines = Array.from(document.querySelectorAll("#bands li"));
        const series = bounds.slice(i*6,i*6+6);
        const left = series.find(e=>e.bounded_verdict!=="withhold");
        idx=i;
        verify(lines.length===6 && id("slider").value===String(i),"matching rate");
        const cap = +sample.limit*1e6;
        const size = Math.ceil(Math.max(...series.map(e=>Math.abs(+e.estimate_microbar-cap)+ +e.radius_microbar))/10000)*10000;
        for(const [k,r] of series.entries()) {
          const row = lines[k], lo=+r.lower_microbar, hi=+r.upper_microbar;
          verify(row.dataset.steps===r.steps && +r.increase_pct===+sample.increase_pct,"grid or rate");
          const choice=hi<=cap?"allow":lo>cap?"reject":"withhold";
          verify(choice===r.bounded_verdict&&row.dataset.decision===choice,"interval decision");
          verify(row.querySelector("strong").textContent===({allow:"Allow",reject:"Reject",withhold:"Open"})[choice],"decision text");
          verify(row.querySelector(".brange").textContent===(lo/1e6).toFixed(6)+" – "+(hi/1e6).toFixed(6),"bounds");
          const track=row.querySelector(".bandtrack").getBoundingClientRect();
          const bar=row.querySelector("i").getBoundingClientRect();
          const at=x=>track.left+track.width*(.5+(x-cap)/(2*size));
          verify(Math.abs(at(lo)-bar.left)<.11 && Math.abs(at(hi)-bar.right)<.11,"interval position");
          verify(bar.left>=track.left-.1 && bar.right<=track.right+.1,"coverage");
          verify(row.scrollWidth<=row.clientWidth+1 && id("bounds-display").scrollWidth<=id("bounds-display").clientWidth+1,"row width");
        }
        const msg = id("cert-summary").innerText;
        verify(left?msg.includes(Number(left.steps).toLocaleString("en-US")+" steps"):msg.includes("withhold"),"first bound");
        indexRows.push([i,left?.steps]);
      }
      for (const index of [28,29,30]){
        const b=document.querySelector('[data-rate-index="'+index+'"]');
        b.click();
        verify(id("slider").value===String(index)&&id("cert-rate").value===String(index)&&b.getAttribute("aria-pressed")==="true","preset sync");
      }
      verify(indexRows.length===51,"all rates");
      return bad;
    },
    { rates, menu, bounds },
  );
  assert.deepEqual(errors.slice(0, 6), [], width + " px. " + JSON.stringify(errors.slice(0, 6)));
  for (const i of [0, 40, 29, 30]) {
    await p.locator('[data-i="' + i + '"]').click();
    assert.equal(await p.inputValue("#slider"), String(i));
    assert.equal(await p.locator('[data-i="' + i + '"]').getAttribute("aria-pressed"), "true");
  }
  await p.locator("#slider").press("ArrowLeft");
  assert.equal(await p.inputValue("#slider"), "29");
  await layout(p);
}

async function simulations(p) {
  const click = (s) => p.locator(s).click();
  const see = (s) => p.locator(s).innerText();
  const labels = ["reservoir", "heat", "zigzag", "judgment"];
  await p.goto(uri("simulations.html"));
  await p.waitForSelector("#reservoir:not([hidden])");
  await layout(p);
  assert.match(await see("#r-diff"), /1\.912 bar.*0\.212 bar.*0\.192 bar/);
  assert.match(await see("#rock-note"), /cell 5/);
  await click('[data-schedule="last"]');
  assert.match(await see("#rock-note"), /All of the withdrawal/);
  await p.locator("#day").press("Home");
  assert.match(await see("#read-day"), /^0\.00/);
  await p.locator("#day").press("End");
  assert.match(await see("#read-day"), /^4\.99/);
  await click('[data-well="R2.1"]');
  await layout(p);
  assert.match(await see("#r-diff"), /yes to no/);
  assert.match(await see("#read-day"), /^3\.25/);
  for (const name of labels.slice(1)) {
    await click('.chapters a[href="#' + name + '"]');
    await p.waitForSelector("#" + name + ":not([hidden])");
    assert.equal(await p.locator('.chapters a[aria-current="page"]').getAttribute("href"), "#" + name);
    await layout(p);
    if (name === "heat") {
      for (const [ms, level] of [
        [15, "3.26%"],
        [42, "49.98%"],
        [85, "87.49%"],
        [165, "99.08%"],
      ]) {
        await click('[data-ms="' + ms + '"]');
        assert.ok((await see("#h-results")).includes(level));
        await layout(p);
      }
      assert.match(await see("#window-results"), /40\.47 ms/);
      await click('[data-heat="H2.2"]');
      assert.match(await see("#window-results"), /159\.50 ms/);
      assert.match(await see("#window-effect"), /missed/);
      await layout(p);
    } else if (name === "zigzag") {
      assert.match(await see("#z-results"), /31\.04%/);
      assert.match(await see("#z-results"), /68\.91%/);
      await click("#advance");
      assert.equal(await p.inputValue("#zstep"), "1777");
      await p.locator("#zstep").press("Home");
      assert(await p.locator("#back").isDisabled());
      await p.locator("#zstep").press("End");
      assert(await p.locator("#advance").isDisabled());
      await click("#contact");
      assert.equal(await p.inputValue("#zstep"), "1776");
      await click('[data-kind="split"]');
      await layout(p);
      assert.doesNotMatch(await see("#z-results"), /68\.91%/);
      await click('[data-kind="original"]');
      assert.equal(await p.locator("#space circle").count(), 13);
      for (let step = 1769; step <= 1785; step++) {
        const pair = await p.evaluate((k) => {
          const z = document.getElementById("zstep");
          z.value = k;
          z.dispatchEvent(new Event("input"));
          return [
            document.querySelector("#z-results").innerText,
            window.simulationLessons.flash.original[k - 1769][80],
          ];
        }, step);
        assert.ok(pair[0].includes((pair[1] * 100).toFixed(2) + "%"));
      }
    } else {
      let n = 0;
      for (const [round, action] of ["accept", "extend", "refine"].entries()) {
        await click('[data-round="' + round + '"]');
        for (const selection of ["accept", "extend", "refine"]) {
          await click('[data-choice="' + action + '"]');
          assert.match(await see("#judgment-note"), /adviser suggested/);
          await click('[data-choice="' + selection + '"]');
          await layout(p);
          assert.equal((await see("#j-question")).includes("fits"), action === selection);
          assert.match(await see("#judgment-note"), /Opus chose/);
          await click("#again");
          assert.match(await see("#phase"), /before advice/i);
          n++;
        }
      }
      assert.equal(n, 9);
      await click('[data-choice="extend"]');
      await click('[data-choice="refine"]');
      await click("#another");
      assert.equal(await p.locator('[data-round="0"]').getAttribute("aria-pressed"), "true");
      await p.goBack();
      await p.waitForSelector("#zigzag:not([hidden])");
    }
  }
}

async function trace(p) {
  await p.goto(uri("trace.html"));
  const click = (s) => p.locator(s).click();
  assert.equal(await p.inputValue("#cursor"), "1776");
  for (const n of [1776, 1777]) {
    const reading = await p.locator("#original").innerText();
    const near = await p.evaluate((i) => window.simulationLessons.flash.original[i - 1769].at(-1), n);
    assert.equal(reading, (near * 100).toFixed(3) + "%");
    assert.equal(Math.round(100 * parseFloat(reading)), n === 1776 ? 3104 : 6891);
    await click("#next");
  }
  await click('[data-scale="sample"]');
  assert.equal(await p.locator("#plot circle").count(), 41);
  assert(await p.locator("#position").isHidden());
  await layout(p);
  await click('[data-scale="all"]');
  const cursor = p.locator("#cursor");
  const reference = await cursor.evaluate((slider) => {
    slider.value = 586;
    slider.dispatchEvent(new Event("input"));
    return [
      document.getElementById("physical").textContent,
      document.querySelectorAll("#plot .marker").length,
    ];
  });
  assert.deepEqual(reference, ["2.228%", 2]);
  assert.equal(await p.locator(".recovery picture img").count(), 1);
  await cursor.press("End");
  assert.equal(await cursor.inputValue(), "11766");
  assert(await p.locator("#next").isDisabled());
  await cursor.press("Home");
  assert(await p.locator("#prev").isDisabled());
  await layout(p);
  await click('[data-scale="detail"]');
  assert.equal(await cursor.inputValue(), "1776");
  await layout(p);
}

async function investigations(p) {
  await p.goto(uri("index.html"));
  await layout(p);
  for (const [action, value] of [
    ["keep", "11.902"],
    ["refine", "11.911"],
    ["rebuild", "13.603"],
  ]) {
    await p.locator('[data-action="' + action + '"]').click();
    assert.equal(await p.locator("#outcome").getAttribute("data-correct"), String(action === "rebuild"));
    assert.equal(await p.locator("#yours").innerText(), value);
    assert(await p.locator(".residual").first().isVisible());
    await layout(p);
    await p.locator("#again").click();
    assert(await p.locator("#outcome").isHidden());
  }
  const groups = JSON.parse(readFileSync(join(__dirname, "data", "repair-map.json"), "utf8"));
  const labeled = [];
  for (const [group, count] of [
    ["same", 23],
    ["flip", 9],
    ["sound", 8],
  ]) {
    await p.locator('[data-group="' + group + '"]').click();
    await layout(p);
    const cases = await p.evaluate(() => [...document.querySelectorAll(".mrow")].map((b) => b.dataset.case));
    assert.equal(cases.length, count);
    assert.deepEqual([...cases].sort(), Object.keys(groups[group]).sort());
    for (const id of cases) {
      const links = await p.evaluate((id) => {
        document.querySelector('.mrow[data-case="' + id + '"]').click();
        if (document.getElementById("case-id").textContent !== id) throw Error(id);
        return [...document.querySelectorAll("#inspector a")].map((el) => [
          el.href,
          el.className,
          el.innerText,
        ]);
      }, id);
      assert.equal(links.length, 4);
      for (const [i, [href, cls, txt]] of links.entries()) {
        const arm = ["python", "python_advice", "tools", "tools_advice"][i];
        assert.equal(href, uri("../extension/index.html") + "#inspect/" + id + "/" + arm + "/0/visible/last");
        assert(!/undefined|NaN/.test(txt));
        if (cls) labeled.push([id, arm, cls].join(" "));
      }
    }
  }
  assert.deepEqual(labeled.sort(), ["H1.3 python extra", "R4.4 python negative", "R4.8 tools negative"]);
}

async function precision(p) {
  await p.goto(uri("accuracy.html"));
  const expected = [
    [1, 32, 32],
    [0.5, 32, 32],
    [0.25, 32, 23],
    [0.1, 31, 16],
    [0.05, 28, 0],
    [0.01, 21, 0],
  ];
  for (const [cut, python, tools] of expected) {
    await p.locator('[data-cut="' + cut + '"]').click();
    for (const [kind, total] of [
      ["python", python],
      ["tools", tools],
    ]) {
      assert.equal(await p.locator("." + kind + " button.pass").count(), total);
      assert.equal(await p.locator("." + kind + " button.miss").count(), 32 - total);
    }
    await layout(p);
  }
  await p.locator(".tools button.miss").first().click();
  assert.equal(await p.inputValue("#sample"), "faults");
  const pairs = read("paired-precision.csv");
  const links = [];
  for (const [selection, repeat, n] of [
    ["main", 0, 80],
    ["repeat", 1, 16],
  ]) {
    await p.selectOption("#sample", selection);
    const rows = await p.evaluate(() =>
      [...document.querySelectorAll("#record option")].map((o) => {
        o.selected = true;
        o.parentElement.dispatchEvent(new Event("change"));
        return [
          o.value,
          document.getElementById("open-py").href,
          document.getElementById("open-tools").href,
          [...document.querySelectorAll("#scores tr")].map((r) =>
            [...r.querySelectorAll("td")].map((e) => e.textContent),
          ),
        ];
      }),
    );
    assert.equal(rows.length, n);
    for (const [key, py, tools, scores] of rows) {
      const q = pairs.find((v) => [v.case, v.advice, v.repeat].join("-") === key);
      assert(q, key);
      assert.equal(Number(q.repeat), repeat);
      for (const [i, arm] of ["python", "tools"].entries()) {
        const route = [q.case, arm + (q.advice === "1" ? "_advice" : ""), repeat, "visible", "last"].join(
          "/",
        );
        const href = [py, tools][i];
        assert.equal(href, uri("../extension/index.html") + "#inspect/" + route);
        const val = Number(q[arm + "_value"]);
        assert.equal(
          scores[0][i],
          q.domain === "flow" ? val.toFixed(6) + " bar" : (val * 1000).toFixed(6) + " ms",
        );
        for (const [j, column] of [
          "visible_pct",
          "visible_both_pct",
          "hidden_both_pct",
          "worst_pct",
        ].entries()) {
          const amount = Number(q[arm + "_" + column]);
          const expected = amount === 0 ? "0%" : amount < 1e-5 ? "< 0.00001%" : amount.toFixed(5) + "%";
          assert.equal(scores[j + 1][i], expected, key + " " + arm + " " + column);
        }
        const sec = q[arm + "_seconds"];
        assert.equal(scores[5][i], sec === "" ? "—" : Number(sec).toFixed(2) + " s");
        assert.equal(scores[6][i], "$" + Number(q[arm + "_usd"]).toFixed(6));
        assert.equal(scores[7][i], q[arm + "_passed"] === "1" ? "Yes" : "No");
        links.push(href);
      }
    }
    await layout(p);
  }
  await p.locator('a[href="#pair-H2.1-1-0"]').click();
  await p.waitForFunction(() => document.querySelector("#record").value === "H2.1-1-0");
  const values = await p.locator("#scores td").allTextContents();
  assert.deepEqual(values.slice(2, 10), [
    "0.23680%",
    "0.25094%",
    "0.24670%",
    "0.25094%",
    "0.24672%",
    "0.24464%",
    "0.24672%",
    "0.25094%",
  ]);
  assert.equal(new Set(links).size, 192);
  return links;
}

async function follow(p, links) {
  // Use the same tab. These links are fragments, so each fragment must
  // change the actual selection even when the explorer is already open.
  await p.goto(links[0]);
  const mismatches = await p.evaluate(async (links) => {
    const bad = [];
    for (const url of links) {
      if (location.href !== url) {
        await new Promise((resolve) => {
          addEventListener("hashchange", resolve, { once: true });
          location.href = url;
        });
      }
      const selected = (selector) =>
        document.querySelector(selector)?.getAttribute("aria-pressed") === "true";
      const [, id, arm, repeat] = new URL(url).hash.split("/");
      if (
        document.querySelector("#inspect").hidden ||
        document.querySelector("#which").value !== id ||
        !selected('#tiles [data-arm="' + arm + '"]') ||
        !selected(repeat === "0" ? "#firstPass" : "#repeatPass") ||
        !selected("#retained") ||
        !selected("#shownSide") ||
        !document.querySelector("#plot svg") ||
        /NaN|undefined/.test(document.querySelector("#inspection").innerText)
      )
        bad.push(url);
    }
    return bad;
  }, links);
  assert.deepEqual(mismatches, []);
}

(async () => {
  const browser = await chromium.launch({
    channel: process.env.LAB_BROWSER || "chrome",
    headless: true,
    args: ["--disable-background-networking", "--disable-sync"],
  });
  try {
    const ctx = await browser.newContext({ offline: true, reducedMotion: "reduce" });
    const p = await ctx.newPage(),
      problems = [];
    p.setDefaultTimeout(12000);
    p.on("pageerror", (e) => problems.push(e.message));
    p.on("requestfailed", (r) => problems.push(r.url() + " " + r.failure().errorText));
    ctx.on("request", (r) => {
      if (!/^(file|data|blob):/.test(r.url())) problems.push(r.url());
    });
    for (const width of [1320, 390, 320, 768, 1024]) {
      await p.setViewportSize({ width, height: 920 });
      await investigations(p);
      await simulations(p);
      await trace(p);
      await well(p, width);
      const links = await precision(p);
      if (width === 1320) await follow(p, links);
      console.log(
        "Passed at",
        width,
        "px. Three choices, 40 cases, four lessons, heat trace, 102 well verdicts, 306 bounded decisions and 96 workflow pairs.",
      );
    }
    assert.deepEqual(problems, []);
    console.log(
      "192 recorded sessions opened with the requested case, workflow and repetition. No external requests or page errors.",
    );
  } finally {
    await browser.close();
  }
})().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
