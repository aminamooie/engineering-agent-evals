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
    ["primary", "128 steps", "Value to cite"],
    ["check", "256 steps", "Tools’ check"],
    ["finer", "512 steps", "Extra check"],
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
    // The study reports the 128-step value to eight significant digits.
    const citedWithin = Number(active.primary.toPrecision(8)) <= active.limit;
    const matches = within === citedWithin;
    const correct = within === active.reference <= active.limit;
    const pass = matches && correct;
    if (pass && active.feasible !== "rebuild") throw new Error("Invalid menu result");
    for (const b of answers) b.setAttribute("aria-pressed", String(b.dataset.verdict === verdict));
    label(
      "complete",
      pass
        ? "This session would be graded complete."
        : matches
          ? "Your number supports the wrong answer."
          : correct
            ? "Right answer, but your number contradicts it."
            : "Neither your number nor the reference supports that answer.",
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
        ? "Neither answer can pass. The 128-step value is within the limit, and the reference is above it. The study gave the agent no way to ask for more precision."
        : pass
          ? "The repair was needed, and the repaired calculation passes every check on both problems. Your answer agrees with your number and with the reference."
          : "Try the other answer. The 128-step value and the reference are on the same side of the limit.",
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
      "Without the repair, the predicted drop is " +
        bar(supplied) +
        ". That simulation takes 16% of the withdrawal from the wrong cell, and it seems to leave " +
        margin(supplied) +
        " to spare.",
    );
    if (r.increase_pct === 0) {
      return [
        "The answer stays the same, but the margin shrinks.",
        "Moving all of the withdrawal back to cell 7 reduces the margin from " +
          margin(supplied) +
          " to " +
          margin(primary) +
          ". The reference leaves " +
          margin(reference) +
          ".",
        "This is the rate used in the study. In both sessions with ready-made tools, Opus rebuilt the pumping schedule. Try raising the rate by 2%.",
      ];
    }
    if (primary <= limit && check > limit) {
      return [
        "Which calculation would you trust?",
        "The 128-step value leaves " +
          bar(limit - primary) +
          " to spare. With twice as many time steps, the well is " +
          bar(check - limit) +
          " over the limit. Both calculations pass every check in the study.",
        "The reference rules out the increase. Here the disagreement is a warning. Try +1.45%, where that warning disappears.",
      ];
    }
    if (primary <= limit && reference > limit) {
      return [
        "Two calculations agree on the wrong answer.",
        "With 128 and with 256 steps, the pressure drop is below the limit. Even the finer calculation seems to leave " +
          bar(limit - check) +
          " to spare. According to the reference, the well is " +
          bar(reference - limit) +
          " over.",
        "An extra calculation with 512 steps gives the right answer, but its error bound still allows both answers, as shown further down. In the study, an agent with ready-made tools could not have asked for it.",
      ];
    }
    if (reference > limit) {
      return [
        "At this rate, the repair changes the answer.",
        "The faulty simulation would allow the increase. The repaired calculation is " +
          bar(primary - limit) +
          " over the limit, and the reference rules out this rate as well.",
        "At the original rate, the repair left the answer as it was. Here the same repair prevents a wrong one. Try +1.50% for a closer call.",
      ];
    }
    return [
      "The well stays within the limit.",
      "The 128-step value leaves " +
        bar(limit - primary) +
        " to spare, and the reference leaves " +
        bar(limit - reference) +
        ". Both allow this rate.",
      "Closer to the limit, a small error can change the answer. Try +1.45% or +1.50%.",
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
      range.title = "Estimate " + bar(estimate/1e6) + ", error bound " + bar(radius/1e6);
      const result = document.createElement("strong");
      result.textContent = words[choice];
      row.append(ticks,track,range,result);
      bands.append(row);
    }
    label("cert-scale", "Each side spans " + number(extent/1e6, 2) + " bar, on one scale for all six calculations. Allow and Reject refer to the pumping rate. Open means that both answers are still possible.");
    const answer = first
      ? "At " + rate(i).toLowerCase().replace("original rate","the original rate") + ", the first of these calculations to justify an answer has " + pretty(first.steps) + " steps. Its whole range lies " + (first.choice === "allow" ? "within" : "above") + " the limit."
      : "At " + rate(i) + ", even the range for 4,096 steps reaches across the limit. With this bound alone, you would have to withhold judgment.";
    label("cert-summary", answer);
    const delta = rows[i].reference-rows[i].limit;
    label("cert-truth","The reference is "+bar(Math.abs(delta),7)+(delta>0?" above":" below")+" the limit. I used it only afterward, to check these ranges.");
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
    label("setting", well + "  /  " + (i ? "Calculated after the study" : "Rate used in the study"));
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
