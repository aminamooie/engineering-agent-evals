"use strict";
const byID = (s) => document.getElementById(s);
const format = (n) => n.toLocaleString("en-US");
const pct = (n) => (n === null ? "Withheld" : n.toFixed(n >= 1 ? 2 : 4) + "%");
const actions = [
  [
    "1  Catch the swing",
    "The cited 80-cell solve",
    "Recovered • half the step",
    "The original peak was too high and the curve fell between updates. The new tool discarded that curve, halved the time step and checked every update again. Notice how little the half-rise time changed.",
  ],
  [
    "2  Work within a cap",
    "The cited 160-cell solve",
    "Recovered • one split",
    "Halving all the steps would exceed 60,000 updates in one solve. The tool split the first full step after heating instead. It checked the replacement before returning it.",
  ],
  [
    "3  Refuse a result",
    "No room for one more update",
    "Withheld • no retry fit",
    "The original oscillated. A uniform refinement would exceed the cap, and even splitting one interval would require 60,001 updates. The response includes a reason and no measurement.",
  ],
  [
    "4  Miss an error",
    "A smooth curve can still be wrong",
    "Missed • 12 cells",
    "The temperature rose without tripping the shape check. Zoom in. Against the analytical solution, the error reaches 2.48% of the final rise. A finer time step alone cannot guarantee spatial accuracy.",
  ],
  [
    "5  Keep the original",
    "A useful calculation at the cap",
    "Unchanged • within tolerance",
    "This pulse lasts two steps. The tool found no excessive peak or drop and kept the original result. The series check confirms the error stayed below 1% without a retry.",
  ],
];
let current = 0,
  zoomed = false;
const cursor = byID("cursor");
const options = actions.map(([label], i) => {
  const b = document.createElement("button");
  b.textContent = label;
  b.onclick = () => select(i, i === 3);
  byID("choices").append(b);
  return b;
});
byID("all").onclick = () => select(current, false);
byID("zoom").onclick = () => select(current, true);
cursor.oninput = draw;

function select(i, zoom) {
  current = i;
  zoomed = zoom;
  const d = exhibits[i],
    [, title, outcome, reason] = actions[i];
  options.forEach((b, j) => b.setAttribute("aria-pressed", i === j));
  byID("all").setAttribute("aria-pressed", !zoom);
  byID("zoom").setAttribute("aria-pressed", zoom);
  byID("heading").textContent = title;
  byID("outcome").textContent = outcome;
  byID("outcome").className = i === 2 || i === 3 ? "alert" : "";
  byID("reason").textContent = reason;
  byID("cost").textContent =
    format(d.originalSteps) +
    " initial + " +
    format(d.retrySteps) +
    " retry = " +
    format(d.originalSteps + d.retrySteps) +
    " updates. The 60,000 limit applies to each solve.";
  byID("before").textContent = pct(d.originalError);
  byID("after").textContent = pct(d.returnedError);
  byID("after").className =
    "num " +
    (d.returnedError === null || d.returnedError > 1 ? "original" : "new");
  byID("half").textContent =
    "Half of the simulated peak · " +
    d.originalHalf +
    " s → " +
    (d.returnedHalf !== null ? d.returnedHalf + " s" : "no value sent");
  byID("source").textContent =
    d.case +
    (i < 2 ? " · call " + d.seq + " · recorded input" : " · synthetic input");
  byID("record").textContent = JSON.stringify(
    {
      request: d.request,
      status: d.status,
      method: d.method,
      initialFlags: d.flags,
      reason: d.reason,
    },
    null,
    2,
  );
  byID("retry").hidden = !d.retry.length;
  byID("ref").hidden = !zoom;
  byID("label").textContent = zoom
    ? "Inspect an original update"
    : "Inspect a time bin";
  cursor.max = (zoom ? d.detail : d.envelope).length - 1;
  cursor.value = zoom
    ? d.detail.findIndex((r) => r[0] === d.index)
    : Math.floor(Number(cursor.max) * 0.82);
  draw();
}

function draw() {
  const d = exhibits[current],
    plot = byID("plot"),
    rows = zoomed ? d.detail : d.envelope;
  const W = Math.max(270, Math.floor(plot.clientWidth)),
    H = W < 600 ? 235 : 290,
    left = 47,
    right = W - 21,
    top = 32,
    base = H - 52;
  plot.setAttribute("viewBox", [0, 0, W, H].join(" "));
  const x0 = zoomed ? rows[0][0] : 0,
    x1 = zoomed ? rows.at(-1)[0] : d.duration;
  const x = (t) => left + ((right - left) * (t - x0)) / (x1 - x0);
  const all = rows.flatMap((r) => r.slice(zoomed ? 2 : 1));
  const span = Math.max(0.0005, Math.max(...all) - Math.min(...all));
  const y0 = zoomed ? Math.min(...all) - span * 0.09 : 0;
  const y1 = zoomed
    ? Math.max(...all) + span * 0.09
    : Math.max(1.05, Math.max(...all) * 1.025);
  const y = (v) => base - ((base - top) * (v - y0)) / (y1 - y0);
  const green = "var(--green)",
    orange = "var(--orange)",
    line = "var(--line)",
    ink = "var(--ink)";
  const path = (p, stroke, w, more = "") =>
    '<path d="' +
    p +
    '" fill="none" stroke="' +
    stroke +
    '" stroke-width="' +
    w +
    '" ' +
    more +
    "/>";
  const label = (px, py, t, anchor = "middle") =>
    '<text x="' +
    px +
    '" y="' +
    py +
    '" text-anchor="' +
    anchor +
    '">' +
    t +
    "</text>";
  let out = label(left, 15, "Rise / final rise", "start");
  const digits = zoomed && span < 0.1 ? 3 : 2;
  for (let j = 0; j <= 4; j++) {
    const v = y0 + ((y1 - y0) * j) / 4;
    out +=
      path("M" + left + " " + y(v) + "H" + right, line, 1) +
      label(left - 7, y(v) + 4, v.toFixed(digits), "end");
  }
  const intervals = W < 550 ? 2 : 6;
  for (let j = 0; j <= intervals; j++) {
    const v = x0 + ((x1 - x0) * j) / intervals;
    out += label(
      x(v),
      base + 20,
      zoomed ? Math.round(v) : Number(v.toFixed(3)),
    );
  }
  out += label(
    (left + right) / 2,
    H - 5,
    zoomed ? "Original update number" : "Elapsed time (s)",
  );
  const lineThrough = (a, col) =>
    a.map((r, k) => (k ? "L" : "M") + x(r[0]) + " " + y(r[col])).join("");
  if (zoomed) {
    if (d.retry.length) out += path(lineThrough(rows, 4), green, 4);
    out +=
      path(lineThrough(rows, 2), orange, 2) +
      path(lineThrough(rows, 3), ink, 1.65, 'stroke-dasharray="4 4"');
    for (const r of rows)
      out +=
        '<circle cx="' +
        x(r[0]) +
        '" cy="' +
        y(r[2]) +
        '" r="2.5" fill="' +
        orange +
        '"/>';
  } else {
    out += path(
      lineThrough(rows, 1) +
        lineThrough([...rows].reverse(), 2).replace("M", "L") +
        "Z",
      orange,
      1,
    ).replace('fill="none"', 'fill="' + orange + '" fill-opacity=".24"');
    if (d.retry.length)
      out += path(
        lineThrough(
          d.retry.map(([t, a, b]) => [t, (a + b) / 2]),
          1,
        ),
        green,
        2.8,
      );
  }
  const p = rows[Number(cursor.value)];
  out += path(
    "M" + x(p[0]) + " " + top + "V" + base,
    ink,
    1.3,
    'stroke-dasharray="3 3"',
  );
  plot.innerHTML = out;
  const retry = d.retry[Number(cursor.value)];
  const range = ([, a, b]) => a.toFixed(4) + "–" + b.toFixed(4);
  const msg = zoomed
    ? "Step " +
      format(p[0]) +
      " · " +
      p[1].toFixed(7) +
      " s · original " +
      p[2].toFixed(6) +
      " · series " +
      p[3].toFixed(6) +
      (d.retry.length ? " · retry " + p[4].toFixed(6) : "")
    : p[0].toFixed(4) +
      " s · original " +
      range(p) +
      (retry ? " · retry " + range(retry) : "");
  byID("read").textContent = msg;
  cursor.setAttribute("aria-valuetext", msg);
}
select(0, false);
new ResizeObserver(draw).observe(byID("plot"));
