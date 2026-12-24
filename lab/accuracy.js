/* Exploratory thresholds on the numbers each solver already returned. */
"use strict";
(() => {
  const { pairs, thresholds } = window.studyPairs;
  const byId = (id) => document.getElementById(id);
  const inputs = byId("sample"),
    output = byId("record");
  const repairs = pairs.filter((q) => q.advice && !q.adequate && !q.repeat);
  const names = {
    steady: "Sound heat calculation",
    short: "Recording far too short",
    near: "Recording slightly too short",
    oscillation: "A temperature that swings up and down",
    adequate: "Sound flow calculation",
    misallocated: "Fluid taken from the wrong cell",
    large_gap: "Time steps too long, results differ",
    small_gap: "Time steps too long, results agree",
  };
  function elem(type, text, cls = "") {
    const e = document.createElement(type);
    e.textContent = text;
    e.className = cls;
    return e;
  }
  const fmt = (q, x) => (q.domain === "flow" ? x.toFixed(6) + " bar" : (1000 * x).toFixed(6) + " ms");
  const pct = (v) => (v === 0 ? "0%" : v < 0.00001 ? "< 0.00001%" : v.toFixed(5) + "%");
  const time = (v) => (v === null ? "—" : v.toFixed(2) + " s");
  const uid = (q) => [q.case, q.advice, q.repeat].join("-");
  const log = (q, side) =>
    "../extension/index.html#inspect/" +
    [q.case, side + (q.advice ? "_advice" : ""), q.repeat, "visible", "last"].join("/");

  function select(q, changeHash = false) {
    byId("mode").textContent =
      q.case + "  /  " + (q.advice ? "With advice" : "No advice") + (q.repeat ? "  /  Repeat" : "");
    byId("subject").textContent = names[q.stratum];
    byId("target").textContent =
      "The reference is " +
      fmt(q, q.reference) +
      ". The limit is " +
      fmt(q, q.limit) +
      ".";
    const x = q.python_worst_pct,
      y = q.tools_worst_pct;
    const missing = q.python_seconds === null || q.tools_seconds === null;
    byId("reading").textContent =
      (x === y
        ? "Both had the same largest error. "
        : (x < y ? "Python" : "Tools") + " had the smaller error. ") +
      (missing
        ? "The time of one session was lost, but its cost was recorded."
        : (q.python_seconds > q.tools_seconds ? "Tools" : "Python") +
          " finished " +
          Math.abs(q.python_seconds - q.tools_seconds).toFixed(2) +
          " seconds sooner.");
    const add = (label, k, f) => {
      const r = elem("tr", ""),
        h = elem("th", label);
      h.scope = "row";
      r.append(h);
      for (const s of ["python", "tools"]) r.append(elem("td", f(q[s + "_" + k])));
      return r;
    };
    byId("scores").replaceChildren(
      add("Cited value", "value", (v) => fmt(q, v)),
      add("Error of the cited value", "visible_pct", pct),
      add("Largest error, this problem", "visible_both_pct", pct),
      add("Largest error, second problem", "hidden_both_pct", pct),
      add("Largest error, both", "worst_pct", pct),
      add("Time to answer", "seconds", time),
      add("Cost", "usd", (v) => "$" + v.toFixed(6)),
      add("Complete", "passed", (v) => (v ? "Yes" : "No")),
    );
    byId("open-py").href = log(q, "python");
    byId("open-tools").href = log(q, "tools");
    output.value = uid(q);
    if (changeHash) {
      const hash = "#pair-" + uid(q);
      try {
        history.replaceState(null, "", hash);
      } catch {
        location.hash = hash;
      }
    }
  }
  function list(chosen) {
    const available =
      inputs.value === "faults"
        ? repairs
        : pairs.filter((q) => q.repeat === (inputs.value === "repeat" ? 1 : 0));
    output.replaceChildren(
      ...available.map((q) => {
        const opt = elem("option", q.case + (q.advice ? ", with advice" : ", no advice"));
        opt.value = uid(q);
        return opt;
      }),
    );
    select(chosen || available[0], !chosen);
  }
  function show(q) {
    inputs.value = q.repeat ? "repeat" : repairs.includes(q) ? "faults" : "main";
    list(q);
    select(q, true);
    byId("pair").scrollIntoView({ block: "start" });
    byId("pair-title").focus({ preventScroll: true });
  }
  function limit(cut) {
    for (const b of document.querySelectorAll("[data-cut]"))
      b.setAttribute("aria-pressed", String(Number(b.dataset.cut) === cut));
    byId("threshold").textContent = cut + "%";
    const result = byId("passing");
    result.replaceChildren();
    const counts = [];
    for (const agent of ["python", "tools"]) {
      const name = agent === "python" ? "Python" : "Tools";
      const line = elem("div", "", "line"),
        cells = elem("div", "", "squares " + agent);
      let total = 0;
      for (const q of repairs) {
        const err = q[agent + "_worst_pct"],
          pass = err <= cut;
        if (pass) total++;
        const b = elem("button", pass ? "" : "×", pass ? "pass" : "miss");
        b.type = "button";
        b.dataset.case = q.case;
        b.title =
          name + " · " + q.case + " · " + pct(err) + " · " + (pass ? "within" : "above") + " " + cut + "%";
        b.setAttribute("aria-label", b.title);
        b.onclick = () => show(q);
        cells.append(b);
      }
      counts.push(total);
      line.append(elem("strong", name), elem("b", total + " / 32"));
      result.append(line, cells);
    }
    const difference = counts[0] - counts[1];
    byId("explain").textContent =
      difference === 0
        ? "All 32 repairs of each kind are within this error."
        : "At this limit, " +
          difference +
          " more repairs pass with Python than with tools. A cross marks a repair with a larger error.";
  }
  for (const [cut] of thresholds) {
    const btn = elem("button", cut + "%");
    btn.type = "button";
    btn.dataset.cut = cut;
    btn.onclick = () => limit(cut);
    byId("limits").append(btn);
  }
  inputs.onchange = () => list();
  output.onchange = () =>
    select(
      pairs.find((q) => uid(q) === output.value),
      true,
    );
  byId("pair-title").tabIndex = -1;
  function restore() {
    const q = pairs.find((q) => location.hash === "#pair-" + uid(q));
    if (q) show(q);
    else {
      inputs.value = "faults";
      list(repairs.find((v) => v.case === "R2.2"));
    }
  }
  limit(0.1);
  restore();
  addEventListener("hashchange", restore);
})();
