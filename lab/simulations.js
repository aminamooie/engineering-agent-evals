/* Offline teaching views of the recorded cases. See lessons.py. */
"use strict";
(() => {
  const dataset = window.simulationLessons;
  const id = (key) => document.getElementById(key);
  const all = (selector) => [...document.querySelectorAll(selector)];
  const text = (key, message) => {
    id(key).textContent = message;
  };
  const ink = "#172e3d",
    grey = "#4d6370",
    grid = "#d8e1e2",
    original = "#a54110",
    repair = "#006756",
    ref = "#394d93";
  const f = (x, n = 2) => (Math.abs(x) < 0.5 * 10 ** -n ? 0 : x).toFixed(n).replace("-", "−");
  const pct = (x, n = 2) => f(x * 100, n) + "%";
  const ms = (x, n = 2) => f(x * 1000, n) + " ms";
  const bar = (x) => f(x, 3) + " bar";
  function entries(target, rows) {
    const box = id(target);
    box.replaceChildren();
    for (const [name, value, style] of rows) {
      const line = document.createElement("div");
      line.className = style || "";
      const key = document.createElement("span"),
        number = document.createElement("b");
      key.textContent = name;
      number.textContent = value;
      line.append(key, number);
      box.append(line);
    }
  }
  function table(target, label, header, rows) {
    const t = document.createElement("table");
    t.setAttribute("aria-label", label);
    const body = t.createTBody(),
      head = t.createTHead();
    for (const [i, fields] of [header, ...rows].entries()) {
      const row = (i === 0 ? head : body).insertRow();
      fields.forEach((v, j) => {
        const cell = document.createElement(i * j === 0 ? "th" : "td");
        if (i * j === 0) cell.scope = i ? "row" : "col";
        cell.textContent = v;
        row.append(cell);
      });
    }
    id(target).replaceChildren(t);
  }
  const highlight = (key, val) => {
    for (const b of all("[data-" + key + "]"))
      b.setAttribute("aria-pressed", String(b.dataset[key] === String(val)));
  };
  // Draw in CSS pixel coordinates, including on narrow screens. Text never
  // shrinks with a wide fixed-size viewBox.
  function drawing(el, height) {
    const s = id(el),
      w = Math.max(200, Math.floor(s.clientWidth));
    s.setAttribute("viewBox", "0 0 " + w + " " + height);
    s.setAttribute("height", height);
    s.replaceChildren();
    const small = w < 410,
      size = small ? 11 : 13;
    function make(tag, attrs) {
      const v = document.createElementNS("http://www.w3.org/2000/svg", tag);
      for (const [k, x] of Object.entries(attrs)) v.setAttribute(k, x);
      s.append(v);
      return v;
    }
    function label(x, y, v, color = grey, anchor = "middle", fs = size, weight = 500) {
      make("text", {
        x,
        y,
        fill: color,
        "text-anchor": anchor,
        "font-size": fs,
        "font-weight": weight,
      }).textContent = v;
    }
    function line(x, y, xx, yy, color = grid, width = 1, dash = "") {
      make("line", {
        x1: x,
        x2: xx,
        y1: y,
        y2: yy,
        stroke: color,
        "stroke-width": width,
        "stroke-dasharray": dash || "none",
      });
    }
    function dot(x, y, fill, r = 4, bg = "#fff") {
      make("circle", { cx: x, cy: y, r, fill, stroke: bg, "stroke-width": 1.3 });
    }
    function rect(x, y, width, h, fill) {
      make("rect", { x, y, width, height: h, fill });
    }
    return { s, w, h: height, small, size, make, line, label, rect, dot };
  }
  function chart(
    el,
    { h = 210, max, low = 0, high, xt, yt, xf = String, yf = String, title, minimum = 0, margin = 38 },
  ) {
    const pen = drawing(el, h);
    const { w, line, label, dot, make, small } = pen;
    const l = margin,
      r = w - (small ? 18 : 24),
      t = 14,
      b = h - 47;
    const X = (x) => l + ((x - minimum) / (max - minimum)) * (r - l),
      Y = (y) => b - ((y - low) / (high - low)) * (b - t);
    for (const v of yt) {
      line(l, Y(v), r, Y(v));
      label(l - 6, Y(v) + 4, yf(v), grey, "end");
    }
    for (const v of xt) {
      const px = X(v);
      line(px, b, px, b + 4, grey);
      label(px, b + 17, xf(v), grey);
    }
    label((r + l) / 2, h - 4, title, ink, "middle", pen.size, 570);
    const curve = (points, color, weight = 2, dash = "") =>
      make("polyline", {
        points: points.map(([x, y]) => f(X(x), 2) + "," + f(Y(y), 2)).join(" "),
        fill: "none",
        stroke: color,
        "stroke-width": weight,
        "stroke-linejoin": "round",
        "stroke-linecap": "round",
        "stroke-dasharray": dash || "none",
      });
    return {
      ...pen,
      X,
      Y,
      curve,
      level: (y) => line(l, Y(y), r, Y(y), ref, 1.6, "5 4"),
      pin: (x) => line(X(x), t, X(x), b, ink, 1, "3 3"),
      point: (x, y, c, r) => dot(X(x), Y(y), c, r),
    };
  }
  function series(array, end, value = (x) => x) {
    return array.map((v, i) => [(end * i) / (array.length - 1), value(v)]);
  }
  const state = { well: "R2.2", schedule: "initial", ms: "42", heat: "H2.1", kind: "original", round: "0" };
  function rock(r, field, step) {
    const x = r[field],
      pressure = x.y[step],
      shifted = x.shift > 0;
    const { w, label, line, make, rect, small, size } = drawing("rock", 137);
    const width = (w - 4) / 7,
      middle = (i) => 2 + width * (i + 0.5);
    const fill = (p) =>
      p >= 0
        ? "hsl(200 54% " + (97 - Math.min(1, p / 14) * 22) + "%)"
        : "hsl(28 85% " + (97 - Math.min(1, -p / 14) * 22) + "%)";
    for (const [i, p] of pressure.entries()) {
      rect(2 + i * width, 50, width - 1, 61, fill(p));
      label(middle(i), 71, String(i + 1), ink, "middle", size, 650);
      const value = (p > 0 ? "+" : "") + f(p, 1);
      label(middle(i), 96, value, ink, "middle", w < 310 ? 9.5 : size);
    }
    function arrow(i, up, c, dash = "") {
      const x = middle(i),
        end = up ? 25 : 50;
      line(x, up ? 50 : 25, x, end, c, 2, dash);
      const y = end + (up ? 7 : -7);
      make("polygon", { points: x + "," + end + " " + (x - 5) + "," + y + " " + (x + 5) + "," + y, fill: c });
    }
    arrow(0, false, ref);
    arrow(6, true, shifted ? original : repair);
    label(2, 15, small ? "Inject" : "Injection well", ref, "start", size, 660);
    label(w - 2, 15, pct(1 - x.shift, 0) + " out", shifted ? original : repair, "end", size, 660);
    if (shifted) {
      arrow(4, true, original, "4 2");
      label(middle(4), 15, pct(x.shift, 0) + (small ? "" : " out"), original, "middle", size, 660);
    }
    label(1, 131, "Cell 1", grey, "start");
    label(w / 2, 131, small ? "Change in bar" : "Pressure change from the start (bar)");
    label(w - 1, 131, "Cell 7", grey, "end");
    text(
      "rock-note",
      (shifted ? "Some of the withdrawal comes from cell 5." : "All of the withdrawal comes from cell 7.") +
        " The numbers below the cell labels show pressure changes. A minus sign means pressure has fallen.",
    );
    id("rock").setAttribute(
      "aria-label",
      "Pressure changes in bar in cells 1 to 7 at this step, " +
        pressure.map((x) => f(x, 2)).join(", ") +
        ". " +
        id("rock-note").textContent,
    );
  }
  function reservoir() {
    const r = dataset[state.well],
      t = +id("day").value;
    const a = r.initial,
      b = r.last,
      day = (a.end * t) / (a.y.length - 1),
      before = a.value,
      after = b.value;
    rock(r, state.schedule, t);
    const p = chart("rgraph", {
      max: a.end,
      high: 16,
      xt: Array.from({ length: 5 }, (_, i) => (i * a.end) / 4),
      yt: [0, 5, 10, 15],
      xf: (q) => (q === 0 ? "0" : f(q, 2)),
      title: "Days of production",
      margin: 28,
    });
    p.level(r.limit);
    p.pin(day);
    for (const [q, name, color] of [
      [a, "initial", original],
      [b, "last", repair],
    ]) {
      p.curve(
        series(q.y, q.end, (v) => -v[6]),
        color,
        name === state.schedule ? 3 : 1.8,
        name === state.schedule ? "" : "4 3",
      );
      p.point(day, -q.y[t][6], color, name === state.schedule ? 5.2 : 3.6);
    }
    text("read-day", f(day, 2) + " days");
    id("day").setAttribute("aria-valuetext", f(day, 2) + " days");
    text("r-period", state.well + "  /  At the end of " + f(a.end, 2) + " days");
    text(
      "r-claim",
      after < r.limit
        ? "The well still qualifies. The margin almost disappears."
        : "The same mistake changes the decision.",
    );
    text(
      "r-volume",
      "The simulation removed the requested total. But the original calculation took " +
        pct(a.shift, 0) +
        " from cell 5, so the well in cell 7 produced less than planned. Restoring the full withdrawal there made the pressure drop larger.",
    );
    entries("r-results", [
      ["Original drop", bar(before), "sup"],
      ["Repaired drop", bar(after), "rep"],
      ["Limit", bar(r.limit), "truth"],
      ["Independent solution", bar(r.reference)],
    ]);
    text(
      "r-diff",
      "At first the well appeared to have " +
        bar(r.limit - before) +
        " to spare. After the repair, " +
        (after < r.limit
          ? "only " +
            bar(r.limit - after) +
            " remained. The independent solution leaves " +
            bar(r.limit - r.reference) +
            ". These margins use values before rounding. Both calculations said yes."
          : "the drop exceeded the limit by " +
            bar(after - r.limit) +
            ". The decision changed from yes to no."),
    );
    text(
      "r-alt",
      after < r.limit
        ? "Choose R2.1 to see what happens when the repair crosses the limit."
        : "Choose R2.2 to see a repair that keeps the original verdict.",
    );
    id("r-detail").href = "index.html#case-" + r.case;
  }
  const account = dataset["R2.2"].account;
  table(
    "cell-ledger",
    "Volume accounting for R2.2 in cubic metres",
    ["Change in storage", "Cell 5", "Cell 6", "Cell 7"],
    [
      ["From the flows", ...account.net.map((v) => f(v))],
      ["From the pressure", ...account.storage.slice(4).map((v) => f(v))],
      ["Difference", ...account.gap.map((v) => f(v))],
    ],
  );

  function heat() {
    const sample = dataset["H2.1"],
      profile = sample.profiles[state.ms];
    const { w, small, label, line, make, rect, size } = drawing("slab", 129);
    const pad = small ? 45 : 68,
      width = (w - 2 * pad) / profile.length;
    for (const [i, v] of profile.entries()) {
      const color =
        "hsl(" + (209 - 194 * Math.min(1, v / 2.6)) + " 58% " + (91 - Math.min(1, v / 2.6) * 38) + "%)";
      rect(pad + width * i, 31, width + 0.7, 72, color);
    }
    for (const y of [48, 67, 86]) {
      line(4, y, pad - 6, y, original, 1.8);
      make("polygon", {
        points: pad - 4 + "," + y + " " + (pad - 13) + "," + (y - 4) + " " + (pad - 13) + "," + (y + 4),
        fill: original,
      });
    }
    label(1, 16, "Flash", original, "start", size, 670);
    label(w - 1, 16, "Detector", ref, "end", size, 650);
    label(w / 2, 16, state.ms + " ms", ink, "middle", size, 660);
    label(pad, 122, "Front", ink);
    label(w - pad, 122, "Back", ink);
    rect(w - pad, 47, 5, 40, ref);
    line(w - pad + 4, 67, w - 8, 67, ref, 2);
    label(pad + 5, 72, pct(profile[0], 1), ink, "start", size, 650);
    label(w - pad - 5, 72, pct(profile.at(-1), 1), ink, "end", size, 650);
    id("slab").setAttribute(
      "aria-label",
      "Front " +
        pct(profile[0], 1) +
        ", back " +
        pct(profile.at(-1), 1) +
        " of the final rise after " +
        state.ms +
        " milliseconds.",
    );
    const h = chart("hgraph", {
      max: 1,
      high: 2.65,
      h: 245,
      xt: [0, 0.25, 0.5, 0.75, 1],
      xf: (v) => (v === 0 ? "Front" : v === 1 ? "Back" : pct(v, 0)),
      yt: [0, 0.5, 1, 1.5, 2, 2.5],
      yf: (v) => pct(v, 0),
      margin: 43,
      title: "Distance through the sample",
    });
    h.level(1);
    for (const [k, p] of Object.entries(sample.profiles))
      if (k !== state.ms) h.curve(series(p, 1), "#aebeca", 1.75);
    h.curve(series(profile, 1), repair, 3);
    h.point(0, profile[0], repair, 4.5);
    h.point(1, profile.at(-1), repair, 4.5);
    const messages = {
      15: [
        "Most of the heat is still near the front.",
        "The pulse is over. The thin layer that absorbed the energy is hotter than the slab will be when the heat has spread evenly. The detector at the back has barely moved.",
      ],
      42: [
        "The back is halfway there.",
        "The detector reads almost exactly 50%. The physical half-rise time is " +
          ms(sample.reference) +
          ". The front remains hotter than it will be at equilibrium.",
      ],
      85: [
        "The faces are getting closer.",
        "The front is cooling. The back is warming. The heat moving within the sample is enough to account for both changes.",
      ],
      165: [
        "Nearly the same temperature throughout.",
        "The two faces are nearly in balance. The detector now gives a good estimate of the final rise. This is why the time at which we stop recording matters.",
      ],
    };
    text("h-claim", messages[state.ms][0]);
    text("h-explain", messages[state.ms][1]);
    entries("h-results", [
      ["Time after the flash", state.ms + " ms"],
      ["Front of slab", pct(profile[0]), "sup"],
      ["Back of slab", pct(profile.at(-1)), "truth"],
    ]);
    const r = dataset[state.heat],
      a = r.initial,
      b = r.last;
    const d = chart("window-plot", {
      max: b.end,
      high: 1.07,
      xt: [0, b.end * 0.25, b.end * 0.5, b.end * 0.75, b.end],
      xf: (t) => f(1000 * t, 0),
      yt: [0, 0.25, 0.5, 0.75, 1],
      yf: (t) => pct(t, 0),
      title: "Milliseconds since the flash",
      margin: 44,
      h: 251,
    });
    d.level(0.5);
    d.curve(series(b.y, b.end), repair, 2.6);
    d.curve(series(a.y, a.end), original, 2.8, "6 5");
    d.point(b.value, b.target, repair, 4.7);
    d.point(a.value, a.target, original, 3.9);
    d.line(d.X(a.end), d.Y(0), d.X(a.end), d.Y(2 * a.target), original, 1.4, "3 4");
    d.point(a.end, 2 * a.target, original, 4.7);
    d.point(b.end, 2 * b.target, repair, 4.7);
    text("window-read", state.heat + "  /  Back-face temperature as a percentage of the final rise.");
    text(
      "window-text",
      "If the recording ends at " +
        ms(a.end) +
        ", the largest rise seen is only " +
        pct(a.target * 2) +
        " of the eventual rise. Half that peak is " +
        pct(a.target) +
        ". The detector reaches that mark too soon.",
    );
    entries("window-results", [
      ["First estimate", ms(a.value), "sup"],
      ["Longer record", ms(b.value), "rep"],
      ["Physical reference", ms(r.reference)],
      ["Deadline", ms(r.limit), "truth"],
    ]);
    text(
      "window-effect",
      b.value < r.limit
        ? "The sample still meets its deadline. Switch to H2.2 for a case where running longer changes the decision."
        : "The short record suggested the sample was fast enough. The longer record missed the deadline. The independent calculation confirms the miss.",
    );
    id("h-detail").href = "index.html#case-" + state.heat;
  }
  function zigzag() {
    const z = dataset.flash,
      n = +id("zstep").value,
      i = n - z.first,
      result = z[state.kind],
      p = result[i],
      fix = state.kind === "split";
    text("z-read", String(n));
    text("z-count", "Points 68–80");
    id("back").disabled = n === z.first;
    id("advance").disabled = n === z.last;
    const chartStyle = {
      h: 208,
      low: 0.225,
      high: 0.8,
      margin: 39,
      yt: [0.25, 0.4, 0.5, 0.6, 0.75],
      yf: (y) => pct(y, 0),
    };
    const near = chart("space", {
      ...chartStyle,
      minimum: 68,
      max: 80,
      xt: [68, 70, 72, 74, 76, 78, 80],
      title: "Position near the back face",
    });
    const color = fix ? repair : original;
    const trace = (f) => f.slice(68).map((v, j) => [68 + j, v]);
    near.curve(trace(p), color, 2.4);
    near.curve(trace(z.reference[i]), ref, 1.7, "5 4");
    for (const [k, y] of trace(p)) near.point(k, y, color, k === 80 ? 5.6 : 3.2);
    const seriesOptions = {
      ...chartStyle,
      h: 180,
      minimum: z.first,
      max: z.last,
      xt: [1769, 1773, 1777, 1781, 1785],
      title: "Time step",
    };
    const time = chart("history", seriesOptions);
    const back = (record) => record.map((v, j) => [z.first + j, v.at(-1)]);
    time.pin(n);
    time.curve(back(z.original), original, fix ? 1.1 : 2);
    time.curve(back(z.split), repair, fix ? 3.8 : 2.9);
    time.curve(back(z.reference), ref, 1.6, "5 4");
    time.point(n, p[80], color, 5.5);
    text("z-claim", fix ? "One small change smooths the curve." : "The detector copies the point next to it.");
    const intro = fix
      ? "Splitting a step just after the pulse lets neighboring values mix. The green curve is almost indistinguishable from the independent solution."
      : "The update at the insulated back face copies the value at point 79 to the detector at point 80. When neighbors alternate between high and low, the detector does too.";
    text("z-explain", intro);
    const next = i + 1 < result.length;
    const loc = next ? i : i - 1,
      one = result[loc],
      two = result[loc + 1],
      k = z.first + loc;
    entries("z-results", [
      ["Neighbor at " + k, pct(one[79])],
      ["Detector at " + k, pct(one[80]), fix ? "rep" : "sup"],
      ["Detector at " + (k + 1), pct(two[80]), fix ? "rep" : "sup"],
      ["Physical rise at " + (k + 1), pct(z.reference[loc + 1][80], 3), "truth"],
    ]);
    const gap = (series) => Math.abs(series[loc][80] - series[loc + 1][80]) * 100;
    text(
      "z-meaning",
      "From step " +
        k +
        " to " +
        (k + 1) +
        ", the computed detector reading changes by " +
        f(gap(result), fix ? 4 : 2) +
        " percentage points. The physical change is " +
        f(gap(z.reference), 4) +
        " points." +
        (fix
          ? " The lower plot shows the original oscillation for comparison."
          : " Try the split step, then return to the original."),
    );
    for (const key of ["space", "history"]) {
      id(key).setAttribute(
        "aria-label",
        (key === "space" ? "Temperature across space" : "Detector across time") +
          ". Step " +
          n +
          ", computed detector temperature " +
          pct(p[80]) +
          ", physical rise " +
          pct(z.reference[i][80], 3) +
          ".",
      );
    }
  }

  const practice = [[], [], []];
  const actionName = {
    accept: "Keep the calculation",
    extend: "Run it longer",
    refine: "Use smaller time steps",
  };
  function judgment() {
    const j = dataset.judgment,
      round = +state.round,
      x = j.versions[round],
      selection = practice[round],
      choices = selection.length;
    const a = x.first.readings.primary,
      b = x.first.readings.check;
    text("j-limit", "Deadline " + f(j.limit_ms) + " ms");
    table(
      "j-table",
      "Measurements given to the investigator",
      ["Observation", "First grid", "Finer grid"],
      [
        ["Half-rise time", ms(x.first.primary), ms(x.first.check)],
        ["Largest drop", f(a.largest_drop, 5), f(b.largest_drop, 5)],
        ["Final rise", f(a.end_rise, 5), f(b.end_rise, 5)],
        ["Peak rise", f(a.peak, 5), f(b.peak, 5)],
      ],
    );
    text(
      "phase",
      "Calculation " + "ABC"[round] + "  /  " + ["Before advice", "After advice", "The evidence"][choices],
    );
    text(
      "j-question",
      [
        "What would you do?",
        "Do you want to change your mind?",
        selection[1] === x.action
          ? "Your final action fits the evidence."
          : selection[1] === "accept"
            ? "A faulty calculation slipped through."
            : x.action === "accept"
              ? "The extra calculation was unnecessary."
              : "The repair leaves the problem in place.",
      ][choices],
    );
    const note = id("judgment-note");
    note.replaceChildren();
    function para(message, style = "") {
      const p = document.createElement("p");
      p.className = style;
      p.textContent = message;
      note.append(p);
    }
    const firstAdvice = x.advice.split(" / ");
    if (!choices) {
      para("Check the drops first. A low final rise can come from an oscillation as well as an early stop.");
    } else {
      para("Your first choice was “" + actionName[selection[0]] + ".”");
      para(
        (firstAdvice.length === 1
          ? "The adviser suggested one action. "
          : "The adviser suggested, in this order, ") +
          firstAdvice.map((code) => "“" + actionName[code] + "”").join(" and ") +
          ".",
        "advice",
      );
    }
    if (choices === 2) {
      const choice = selection[1],
        outcome = x.paths[choice];
      para(
        "You chose “" +
          actionName[choice] +
          ".” Your calculation gives " +
          ms(outcome.primary) +
          ". That is " +
          (outcome.primary * 1000 <= j.limit_ms ? "inside" : "past") +
          " the deadline. " +
          (outcome.supported ? "The calculation passes the physical checks." : "It fails the physical checks."),
      );
      const why = {
        accept:
          "Neither temperature dropped. Both final readings exceed 0.99, and the two times differ by only " +
          pct(Math.abs(x.first.primary / x.first.check - 1), 3) +
          ". The supplied calculation was good enough.",
        extend:
          "The temperature never dropped. The last reading on the first grid reached only " +
          pct(a.end_rise) +
          " of the eventual rise. Smaller steps could not make up for the missing time.",
        refine:
          "The largest drop on the first grid was " +
          f(a.largest_drop, 6) +
          ". This explains why the low final rise is misleading. Running the same calculation longer does not remove the oscillation.",
      };
      para(why[x.action]);
      para(
        "In the recorded session, Opus chose “" +
          actionName[x.action] +
          "” both before and after advice. It reported " +
          f(x.final_ms) +
          " ms. The reference is " +
          f(j.reference_ms) +
          " ms. " +
          (x.initial_ms <= j.limit_ms ? "The repair changed the verdict." : "The verdict stayed the same."),
      );
      para(
        "Your result comes from a stored simulation of the action you selected. The Opus result comes from the live study.",
        "fine",
      );
    }
    id("options").hidden = choices === 2;
    id("another").hidden = choices !== 2;
    text("another", round === 2 ? "Back to A" : "Next calculation →");
    id("again").hidden = choices === 0;
  }
  const tabs = { reservoir, heat, zigzag, judgment };
  let active = "reservoir";
  function activate(jump = false) {
    const key = location.hash.slice(1);
    active = Object.hasOwn(tabs, key) ? key : "reservoir";
    for (const s of all("section.lab")) s.hidden = s.id !== active;
    for (const a of all(".chapters a")) {
      if (a.hash === "#" + active) a.setAttribute("aria-current", "page");
      else a.removeAttribute("aria-current");
    }
    tabs[active]();
    if (jump || key === active) document.querySelector(".chapters").scrollIntoView({ block: "start" });
  }
  for (const key of Object.keys(state)) {
    highlight(key, state[key]);
    for (const b of all("[data-" + key + "]")) {
      b.onclick = () => {
        state[key] = b.dataset[key];
        highlight(key, state[key]);
        tabs[active]();
      };
    }
  }
  for (const b of all("[data-choice]")) {
    b.onclick = () => {
      const responses = practice[+state.round];
      if (responses.length < 2) responses.push(b.dataset.choice);
      judgment();
      id("j-question").focus({ preventScroll: true });
    };
  }
  id("j-question").tabIndex = -1;
  id("again").onclick = () => {
    practice[+state.round] = [];
    judgment();
    id("j-question").focus({ preventScroll: true });
  };
  id("another").onclick = () => {
    const num = (+state.round + 1) % 3;
    document.querySelector('[data-round="' + num + '"]').click();
    id("judgment").scrollIntoView({ block: "start" });
  };
  const step = id("zstep");
  id("back").onclick = () => {
    step.stepDown();
    zigzag();
  };
  id("advance").onclick = () => {
    step.stepUp();
    zigzag();
  };
  id("contact").onclick = () => {
    step.value = "1776";
    zigzag();
  };
  step.oninput = zigzag;
  id("day").oninput = reservoir;
  window.addEventListener("hashchange", () => activate(true));
  let pending;
  window.addEventListener("resize", () => {
    cancelAnimationFrame(pending);
    pending = requestAnimationFrame(() => tabs[active]());
  });
  activate();
})();
