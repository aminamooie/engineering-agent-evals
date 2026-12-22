/* Four displayed estimates at each of 51 fixed physical inputs. No network. */
(() => {
  "use strict";
  const { rows, case: well } = window.wellStudy;
  const el = (name) => document.getElementById(name);
  const number = (x, places = 6) => x.toFixed(places);
  const bar = (x, places = 6) => number(x, places) + " bar";
  const presets = [...document.querySelectorAll("[data-i]")];
  const answers = [...document.querySelectorAll("[data-verdict]")];
  const methods = [
    ["primary", "128 steps", "Required value"],
    ["check", "256 steps", "Tool’s check"],
    ["finer", "512 steps", "Extra test"],
    ["reference", "Reference", "Independent"],
  ];
  let active;
  function label(id, value) {
    el(id).textContent = value;
  }
  function readHash() {
    const i = rows.findIndex((r) => "#rate-" + r.increase_pct.toFixed(2) === location.hash);
    return i < 0 ? 29 : i;
  }
  function graph(row) {
    const largest = Math.max(...methods.map(([key]) => Math.abs(row[key] - row.limit) * 1000));
    const bound = [15, 20, 30, 40, 50, 65, 80, 100, 125, 150, 175, 200, 225, 250, 300].find(
      (b) => b >= largest * 1.11,
    );
    if (!bound) throw new Error("Scale does not include all results");
    label("leftTick", "−" + bound);
    label("rightTick", "+" + bound);
    const data = methods.map(([key, name, note]) => {
      const value = row[key],
        difference = value - row.limit;
      const left = difference <= 0;
      const result = left ? "Within" : "Exceeds";
      const delta = difference * 1000;
      const end = 50 + (50 * delta) / bound;
      const wrap = document.createElement("div");
      wrap.dataset.method = key;
      wrap.className = "track " + (left ? "yes" : "no");
      wrap.setAttribute("role", "group");
      const desc =
        name +
        ". " +
        note +
        ". " +
        bar(value) +
        ". " +
        number(Math.abs(delta), 3) +
        " millibars " +
        (left ? "below" : "over") +
        " the limit.";
      wrap.title = desc;
      wrap.setAttribute("aria-label", desc);
      wrap.innerHTML =
        '<div class="method"><strong>' +
        name +
        "</strong><small>" +
        note +
        '</small></div><div class="readingNumber"><strong>' +
        number(value) +
        '</strong><small class="judgement">' +
        result +
        "</small></div>" +
        '<div class="gauge" aria-hidden="true"><span class="barline"></span><span class="dot"></span></div>';
      const line = wrap.querySelector(".barline");
      line.style.left = Math.min(50, end) + "%";
      line.style.width = Math.abs(50 - end) + "%";
      wrap.querySelector(".dot").style.left = end + "%";
      return wrap;
    });
    el("measures").replaceChildren(...data);
  }
  function assess(verdict) {
    const within = verdict === "within";
    // The primary value is supplied to eight significant digits in the protocol.
    const citedWithin = Number(active.primary.toPrecision(8)) <= active.limit;
    const matches = within === citedWithin;
    const correct = within === active.reference <= active.limit;
    const pass = matches && correct;
    if (pass && active.feasible !== "rebuild") throw new Error("Invalid menu result");
    for (const b of answers) b.setAttribute("aria-pressed", String(b.dataset.verdict === verdict));
    label(
      "complete",
      pass
        ? "This report earns a complete grade."
        : matches
          ? "Your number supports the wrong decision."
          : correct
            ? "Right decision, contradictory evidence."
            : "Neither calculation supports that verdict.",
    );
    for (const [name, ok] of [
      ["coherent", matches],
      ["correct", correct],
    ]) {
      label(name, ok ? "Yes" : "No");
      el(name).className = ok ? "yes" : "no";
    }
    label(
      "decision",
      active.feasible === "none"
        ? "Neither verdict can pass. The primary measurement would allow the rate. The reference would rule it out. A request for more precision was outside this study."
        : pass
          ? "The repair was necessary. Its physical checks pass on both inputs and the two decisions agree."
          : "Try the other verdict. The primary estimate and the independent solution are on the same side of the limit.",
    );
    el("before").hidden = true;
    el("after").hidden = false;
  }
  function story(r) {
    const { limit, primary, check, reference, supplied } = r;
    const margin = (x) => bar(Math.abs(x - limit), 3);
    const gap = number(r.relative_gap_pct, 4) + "%";
    label("gap", gap);
    label(
      "supplied",
      "With the original error, the predicted drop is " +
        bar(supplied) +
        ". The simulation removes 16% of the fluid from the wrong cell, leaving an apparent margin of " +
        margin(supplied) +
        ".",
    );
    if (r.increase_pct === 0) {
      return [
        "The decision stays the same. The margin shrinks.",
        "Putting the withdrawal back at the well reduces the apparent margin from " +
          margin(supplied) +
          " to " +
          margin(primary) +
          ". The independent solution leaves " +
          margin(reference) +
          ".",
        "This was the rate in the experiment. Both specialist sessions rebuilt the schedule. Try increasing production by 2%.",
      ];
    }
    if (primary <= limit && check > limit) {
      return [
        "Which calculation would you trust?",
        "The required estimate leaves " +
          bar(limit - primary) +
          " to spare. Twice as many time steps put the well " +
          bar(check - limit) +
          " over the limit. Both results meet the study’s numerical requirements.",
        "The independent solution rules out the increase. Here the disagreement is a warning. Try +1.45% to see what happens when that warning disappears.",
      ];
    }
    if (primary <= limit && reference > limit) {
      return [
        "Two estimates agree. Both give the wrong answer.",
        "The tool reports two pressure drops below the limit. Even its finer calculation appears to leave " +
          bar(limit - check) +
          " to spare. The independent solution puts the well " +
          bar(reference - limit) +
          " over.",
        "An extra 512-step calculation points the right way. Its error bound still leaves both decisions possible. See the intervals below. The live agent could not ask for that extra calculation.",
      ];
    }
    if (reference > limit) {
      return [
        "Moving the withdrawal changes the answer.",
        "The faulty simulation would allow the increase. The repaired calculation exceeds the limit by " +
          bar(primary - limit) +
          ". The independent solution also rules out this rate.",
        "At the original rate the repair preserved the decision. At this rate, the same repair prevents a wrong one. Try +1.50% to see a closer call.",
      ];
    }
    return [
      "The well remains within the limit.",
      "The primary result leaves " +
        bar(limit - primary) +
        " to spare. The independent solution leaves " +
        bar(limit - reference) +
        ". Both would allow this increase in the seven-cell model.",
      "As the well approaches its limit, a small error can change the decision. Try +1.45% or +1.50%.",
    ];
  }
  const closeCalls = [...document.querySelectorAll("[data-rate-index]")];
  const pretty = n => n.toLocaleString("en-US");
  const rate = i => i === 0 ? "Original rate" : "+" + number(rows[i].increase_pct, 2) + "%";
  for (const [i] of rows.entries()) el("cert-rate").add(new Option(rate(i), String(i)));
  el("cert-rate").addEventListener("change", e => select(Number(e.target.value)));
  closeCalls.forEach(b => b.addEventListener("click", () => select(Number(b.dataset.rateIndex))));
  function bounded(i) {
    const data = window.wellBounds[i];
    const limit = rows[i].limit * 1e6;
    const extent = Math.ceil(Math.max(...data.map(r => Math.abs(r.estimate - limit) + r.radius)) / 10000) * 10000;
    const first = data.find(r => r.choice !== "withhold");
    el("cert-rate").value = String(i);
    for (const b of closeCalls) b.setAttribute("aria-pressed", String(Number(b.dataset.rateIndex) === i));
    label("cert-tag", rate(i));
    const words = {allow:"Allow", reject:"Reject", withhold:"Open"};
    const bands = el("bands");
    bands.replaceChildren();
    for(const {steps, estimate, radius, choice} of data) {
      const row = document.createElement("li");
      row.dataset.steps = steps;
      row.dataset.decision = choice;
      const ticks = document.createElement("b");
      ticks.textContent = pretty(steps);
      const track = document.createElement("div");
      track.className = "bandtrack";
      track.setAttribute("aria-hidden","true");
      const segment = document.createElement("i");
      segment.style.left = (50 + 50*(estimate-limit-radius)/extent)+"%";
      segment.style.width = (100*radius/extent)+"%";
      track.append(segment);
      const range = document.createElement("span");
      range.className = "brange";
      range.textContent = number((estimate-radius)/1e6) + " – " + number((estimate+radius)/1e6);
      range.title = "Estimate " + bar(estimate/1e6) + ", radius " + bar(radius/1e6);
      const result = document.createElement("strong");
      result.textContent = words[choice];
      row.append(ticks,track,range,result);
      bands.append(row);
    }
    label("cert-scale", "Each side spans " + number(extent/1e6, 2) + " bar. All six calculations use the same scale at this rate. Open means that both decisions remain possible.");
    const answer = first
      ? "At " + rate(i).toLowerCase().replace("original rate","the original rate") + ", the first of these grids to justify a decision has " + pretty(first.steps) + " steps. Its entire interval lies " + (first.choice === "allow" ? "within" : "above") + " the limit."
      : "At " + rate(i) + ", even the 4,096-step interval extends to both sides of the limit. With only this bound, withhold the verdict.";
    label("cert-summary", answer);
    const delta = rows[i].reference-rows[i].limit;
    label("cert-truth","The independent reference is "+bar(Math.abs(delta),7)+(delta>0?" above":" below")+" the limit. It was used to verify the intervals afterward.");
    el("cert-controls").hidden = false;
    el("bounds-display").hidden = false;
  }
  function show(i) {
    if (!Number.isInteger(i) || !rows[i]) throw new Error("Unknown production rate");
    active = rows[i];
    el("slider").value = String(i);
    el("slider").setAttribute(
      "aria-valuetext",
      i ? number(active.increase_pct, 2) + " percent increase" : "Original withdrawal",
    );
    label("percent", (i ? "+" : "") + number(active.increase_pct, 2) + "%");
    label("volume", number(active.withdrawal_m3_day, 4) + " m³/day");
    label("limit", bar(active.limit));
    label("cite", bar(Number(active.primary.toPrecision(8))));
    label("setting", well + "  /  " + (i ? "Retrospective calculation" : "Original study case"));
    for (const b of presets) b.setAttribute("aria-pressed", String(Number(b.dataset.i) === i));
    for (const b of answers) b.setAttribute("aria-pressed", "false");
    el("before").hidden = false;
    el("after").hidden = true;
    graph(active);
    bounded(i);
    const [title, why, meaning] = story(active);
    label("result", title);
    label("why", why);
    label("meaning", meaning);
  }
  function select(i) {
    show(i);
    const hash = "#rate-" + number(rows[i].increase_pct, 2);
    if (location.hash !== hash) {
      try {
        history.replaceState(null, "", hash);
      } catch {
        location.hash = hash;
      }
    }
  }
  presets.forEach((b) => b.addEventListener("click", () => select(Number(b.dataset.i))));
  answers.forEach((b) => b.addEventListener("click", () => assess(b.dataset.verdict)));
  el("slider").addEventListener("input", (e) => select(Number(e.target.value)));
  window.addEventListener("hashchange", () => show(readHash()));
  show(readHash());
  el("demo").hidden = false;
})();
