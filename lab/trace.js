"use strict";
(() => {
  const trace = window.heatTrace,
    frames = window.simulationLessons.flash;
  const el = (k) => document.getElementById(k),
    field = (k, t) => {
      el(k).textContent = t;
    };
  const slider = el("cursor"),
    chart = el("plot"),
    buttons = [...document.querySelectorAll("[data-scale]")];
  let scale = "detail",
    ix = 1776;
  const stop = trace.end;
  const time = (i) => Math.min(stop, i * trace.dt);
  const pct = (v) => (100 * v).toFixed(3) + "%";
  const element = (type, attrs, text = "") => {
    const obj = document.createElementNS("http://www.w3.org/2000/svg", type);
    for (const [key, v] of Object.entries(attrs)) obj.setAttribute(key, String(v));
    obj.textContent = text;
    chart.append(obj);
  };
  let rendered = "";
  function draw() {
    const close = scale === "detail",
      sample = scale === "sample";
    const w = chart.clientWidth,
      h = chart.clientHeight;
    if (!w || !h) return;
    const key = [scale, w, h].join("-");
    if (key !== rendered) {
      chart.replaceChildren();
      chart.setAttribute("viewBox", "0 0 " + w + " " + h);
    }
    const a = 48,
      b = w - 22,
      c = 17,
      d = h - 48,
      accent = "#ac4113",
      ref = "#394f98",
      ink = "#132f3d",
      green = "#006454";
    const from = close ? frames.first : 0,
      to = close ? frames.last : trace.steps;
    const x = (v) => a + ((b - a) * (v - from)) / (to - from);
    const y = (v) => c + (d - c) * (close ? (0.76 - v) / 0.52 : (1.5 - v) / 1.5);
    const label = (px, py, msg, where = "middle") =>
      element(
        "text",
        { x: px, y: py, "text-anchor": where, fill: "#405965", "font-size": w < 440 ? 11 : 13 },
        msg,
      );
    const path = (points, color, width, dash = "none") =>
      element("polyline", {
        points: points.map(([i, v]) => x(i).toFixed(2) + "," + y(v).toFixed(2)).join(" "),
        stroke: color,
        fill: "none",
        "stroke-width": width,
        "stroke-dasharray": dash,
        "stroke-linejoin": "round",
      });
    // Keep the time histories in place as the cursor moves.
    if (key !== rendered) {
      for (const k of close ? [0.3, 0.5, 0.7] : [0, 0.5, 1, 1.5]) {
        element("line", { x1: a, x2: b, y1: y(k), y2: y(k), stroke: "#d5dddf" });
        label(a - 7, y(k) + 4, Math.round(100 * k) + "%", "end");
      }
      for (const i of close ? (w < 465 ? [1769, 1777, 1785] : [1769, 1773, 1777, 1781, 1785]) : [0, 1, 2, 3]) {
        label(close ? x(i) : x((i * to) / 3), d + 19, close ? i : i * 0.5);
      }
      label((a + b) / 2, h - 4, close ? "Solver step" : "Elapsed time (s)");
      let raw = [],
        other = [],
        physical = [];
      if (sample) {
        raw = trace.curve.rise.map((value, i) => [(to * i) / 40, value]);
      } else {
        for (let i = from; i <= to; i++) {
          const position = close ? i : (time(i) / stop) * to;
          raw.push([position, trace.original[i]]);
          other.push([position, trace.split[i]]);
        }
      }
      physical = close
        ? frames.reference.map((profile, i) => [frames.first + i, profile.at(-1)])
        : trace.reference.map((v, i) => [(to * time(i)) / stop, v]);
      path(raw, accent, scale === "all" ? 0.7 : 2);
      if (other.length) path(other, green, 3.7);
      path(physical, ref, 2, "5 4");
      if (scale !== "all")
        for (const [i, v] of raw) element("circle", { cx: x(i), cy: y(v), r: close ? 3.4 : 2.6, fill: accent });
      rendered = key;
    }
    for (const marker of chart.querySelectorAll(".marker")) marker.remove();
    const location = close ? ix : (to * time(ix)) / stop;
    if (!sample) {
      element("line", {
        class: "marker",
        x1: x(location),
        x2: x(location),
        y1: c,
        y2: d,
        "stroke-dasharray": "3 3",
        stroke: ink,
      });
      element("circle", {
        class: "marker",
        cx: x(location),
        cy: y(trace.original[ix]),
        r: 5.5,
        fill: accent,
        stroke: "white",
        "stroke-width": 1.5,
      });
    }
    el("position").hidden = sample;
    document.querySelector(".numbers").hidden = sample;
    document.querySelector(".legend span:last-child").hidden = sample;
    field("step", ix);
    field("time", (time(ix) * 1000).toFixed(4) + " ms");
    field("original", pct(trace.original[ix]));
    field("split", pct(trace.split[ix]));
    const reference = trace.reference[ix];
    field("physical", pct(reference));
    field(
      "description",
      {
        detail:
          "At these 17 steps the physical curve and the split-step calculation almost coincide. The original calculation alternates between two temperatures. The broken line marks the reference.",
        all: "All 11,766 steps are plotted. Rapid alternation produces the wide orange band. The slider reads individual steps. The reference is calculated at every step, including the final partial step.",
        sample:
          "Orange points show the 41 observations returned to Opus. The smooth physical reference was added for comparison. All rises are fractions of the expected final rise.",
      }[scale],
    );
    slider.min = from;
    slider.max = to;
    slider.value = ix;
    slider.setAttribute(
      "aria-valuetext",
      "Step " + ix + ", original " + pct(trace.original[ix]) + ", reference " + pct(reference),
    );
    el("prev").disabled = ix === from;
    el("next").disabled = ix === to;
  }
  for (const b of buttons)
    b.onclick = () => {
      scale = b.dataset.scale;
      if (scale === "detail" && (ix < frames.first || ix > frames.last)) ix = 1776;
      for (const n of buttons) n.setAttribute("aria-pressed", String(n === b));
      draw();
    };
  slider.oninput = () => {
    ix = Number(slider.value);
    draw();
  };
  el("prev").onclick = () => {
    ix--;
    draw();
  };
  el("next").onclick = () => {
    ix++;
    draw();
  };
  el("center").onclick = () => {
    ix = 1776;
    draw();
  };
  let frame;
  window.addEventListener("resize", () => {
    cancelAnimationFrame(frame);
    frame = requestAnimationFrame(draw);
  });
  buttons[2].click();
})();
