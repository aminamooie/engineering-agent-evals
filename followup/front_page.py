"""The README's front-page figures, each in a light and a dark version, drawn from committed code and data.

The setup diagram takes the tool names, the check names and the rise curve from `engevals`; the two plots read
`citation-totals.csv` and `tool-results.json`. `python -m followup --write` writes the six files and
`python -m followup --check` compares them byte for byte. Colours are the dataviz reference palette's chart chrome
and its first two categorical slots; orange marks only the lab's disruptions, always beside their names.
"""

from __future__ import annotations

import csv
import io
import json
from collections.abc import Sequence
from xml.sax.saxutils import escape

import numpy as np

from engevals import grading, series, tools

from .compare import HERE

SANS = "system-ui, -apple-system, 'Segoe UI', Helvetica, Arial, sans-serif"
MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"
LIGHT = {
    "surface": "#ffffff",
    "plane": "#f9f9f9",
    "ink": "#191919",
    "ink2": "#666666",
    "grid": "#e7e7e7",
    "axis": "#c2c2c2",
    "accent": "#257de0",
    "event": "#f47230",
    "track": "#cce3fd",
}
DARK = {
    "surface": "#191919",
    "plane": "#0b0b0b",
    "ink": "#efefef",
    "ink2": "#9c9c9c",
    "grid": "#303030",
    "axis": "#474747",
    "accent": "#338ced",
    "event": "#e76624",
    "track": "#0e3d7e",
}
WIDTH = 880
WORDS = {8: "eight", 9: "nine"}  # the counts the diagram spells out; another count fails loudly


def _svg(height: float, title: str, desc: str, c: dict[str, str], body: list[str]) -> str:
    head = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{height:g}" viewBox="0 0 {WIDTH} {height:g}" '
        'role="img" aria-labelledby="title desc">',
        f'<title id="title">{escape(title)}</title>',
        f'<desc id="desc">{escape(desc)}</desc>',
        f'<rect x="0.5" y="0.5" width="{WIDTH - 1}" height="{height - 1:g}" rx="14" fill="{c["surface"]}" stroke="{c["grid"]}"/>',
        f'<g font-family="{SANS}" fill="{c["ink"]}">',
    ]
    return "\n".join([*head, *body, "</g></svg>", ""])


def _text(x: float, y: float, s: str, size: float = 13, fill: str = "", weight: str = "", anchor: str = "", mono: bool = False) -> str:
    attrs = [f'x="{x:g}"', f'y="{y:g}"', f'font-size="{size:g}"']
    if fill:
        attrs.append(f'fill="{fill}"')
    if weight:
        attrs.append(f'font-weight="{weight}"')
    if anchor:
        attrs.append(f'text-anchor="{anchor}"')
    if mono:
        attrs.append(f'font-family="{MONO}"')
    return f"<text {' '.join(attrs)}>{escape(s)}</text>"


def _lines(x: float, y: float, rows: Sequence[str], fill: str, size: float = 12, step: float = 15) -> list[str]:
    return [_text(x, y + i * step, s, size=size, fill=fill) for i, s in enumerate(rows)]


def _card(x: float, y: float, w: float, h: float, title: str, subtitle: str, c: dict[str, str]) -> list[str]:
    return [
        f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="10" fill="none" stroke="{c["axis"]}"/>',
        _text(x + 16, y + 28, title, size=16, weight="bold"),
        _text(x + 16, y + 50, subtitle, size=13, fill=c["ink2"]),
    ]


def _chips(x: float, y: float, w: float, labels: Sequence[str], step: float, c: dict[str, str]) -> list[str]:
    """Labels in monospace boxes, two to a row; an odd last label takes the whole row."""
    half = (w - 8) / 2
    out = []
    for i, label in enumerate(labels):
        wide = i == len(labels) - 1 and len(labels) % 2 == 1
        cx, cy, cw = x + (i % 2) * (half + 8), y + (i // 2) * step, w if wide else half
        out.append(f'<rect x="{cx:g}" y="{cy:g}" width="{cw:g}" height="24" rx="5" fill="{c["plane"]}" stroke="{c["grid"]}"/>')
        out.append(_text(cx + 8, cy + 16.5, label, size=12, mono=True))
    return out


def _arrow(x0: float, x1: float, y: float, c: dict[str, str], both: bool = False) -> list[str]:
    head = 6
    out = [f'<path d="M{x0 + (head if both else 0):g} {y:g} H{x1 - head:g}" stroke="{c["accent"]}" stroke-width="2"/>']
    out.append(f'<path d="M{x1 - head:g} {y - 5:g} L{x1:g} {y:g} L{x1 - head:g} {y + 5:g} Z" fill="{c["accent"]}"/>')
    if both:
        out.append(f'<path d="M{x0 + head:g} {y - 5:g} L{x0:g} {y:g} L{x0 + head:g} {y + 5:g} Z" fill="{c["accent"]}"/>')
    return out


def _rise(x: float, y: float, w: float, h: float, c: dict[str, str]) -> list[str]:
    """The back face's rise after an instantaneous pulse (Parker's series), with its half-rise time marked."""
    fo_end = 0.6
    fo = np.linspace(0.0, fo_end, 121)
    v = series.rear_face(fo)

    def px(f: float) -> float:
        return x + w * f / fo_end

    def py(value: float) -> float:
        return y + h - h * value / 1.1

    half = series.half_rise_fo()
    points = " ".join(f"{px(float(f)):.1f},{py(float(value)):.1f}" for f, value in zip(fo, v, strict=True))
    return [
        f'<path d="M{x:g} {py(0):.1f} H{x + w:g}" stroke="{c["axis"]}"/>',
        f'<path d="M{x:g} {py(1):.1f} H{x + w:g}" stroke="{c["grid"]}"/>',
        _text(x + w, py(1) - 5, "final rise", size=11, fill=c["ink2"], anchor="end"),
        f'<path d="M{px(half):.1f} {py(0.5):.1f} V{py(0):.1f}" stroke="{c["ink2"]}" stroke-width="1.5" stroke-dasharray="4 3"/>',
        f'<polyline points="{points}" fill="none" stroke="{c["accent"]}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>',
        f'<circle cx="{px(half):.1f}" cy="{py(0.5):.1f}" r="4.5" fill="{c["accent"]}" stroke="{c["surface"]}" stroke-width="2"/>',
        _text(px(half) + 9, py(0.5) + 4, "half-rise time", size=11, fill=c["ink2"]),
        _text(x, py(0) + 14, "pulse", size=11, fill=c["ink2"]),
        _text(x + w, py(0) + 14, "time", size=11, fill=c["ink2"], anchor="end"),
    ]


def setup_diagram(dark: bool = False) -> str:
    """The lab and its two disruptions, the agent and its eight tools, and the code grader and its checks."""
    c = DARK if dark else LIGHT
    top, card_h = 24, 304
    (lab_x, lab_w), (agent_x, agent_w), (grader_x, grader_w) = (24, 232), (280, 326), (630, 226)
    names, checks = list(tools.SCHEMAS), list(grading.CHECKS)
    n_tools, n_checks = WORDS[len(names)], WORDS[len(checks)]
    body = _card(lab_x, top, lab_w, card_h, "Simulated lab", "40 synthetic records of a", c)
    ix = lab_x + 16
    body.append(_text(ix, top + 66, "laser-flash test", size=13, fill=c["ink2"]))
    body += _rise(ix, top + 86, lab_w - 32, 56, c)
    body.append(_text(ix, top + 184, "Two disruptions", size=13, weight="bold"))
    disruptions = (
        ("Correction mid-task", ["The first fit's reply corrects the", "recorded thickness or pulse."]),
        ("One-time outage", ["The first fit or simulation", "fails once (HTTP 503)."]),
    )
    for k, (label, rows) in enumerate(disruptions):
        y = top + 208 + 52 * k
        body.append(f'<circle cx="{ix + 5:g}" cy="{y - 4:g}" r="5" fill="{c["event"]}"/>')
        body.append(_text(ix + 16, y, label, size=12.5, weight="600"))
        body += _lines(ix + 16, y + 16, rows, c["ink2"])
    ix = agent_x + 16
    body += _card(agent_x, top, agent_w, card_h, "Agent", "Claude Opus 5.5, medium effort", c)
    body.append(_text(ix, top + 80, f"{n_tools.capitalize()} tools", size=13, weight="bold"))
    body += _chips(ix, top + 92, agent_w - 32, names, 32, c)
    body += _lines(ix, top + 238, ["The report it files cites the fit and", "the two simulations its answer rests on."], c["ink2"])
    body += _lines(ix, top + 276, ["Each tool comes in two versions: plain,", "or self-reporting with added diagnostics."], c["ink2"])
    ix = grader_x + 16
    body += _card(grader_x, top, grader_w, card_h, "Code grader", "No model is the judge", c)
    body += _lines(ix, top + 76, ["Checks the tool log and report", "against the physics:"], c["ink2"])
    body += _chips(ix, top + 104, grader_w - 32, checks, 30, c)
    body += _lines(ix, top + 272, ["A run passes when every check", "that applies passes."], c["ink2"])
    mid = top + card_h / 2
    body += _arrow(lab_x + lab_w + 4, agent_x - 4, mid, c, both=True)
    body += _arrow(agent_x + agent_w + 4, grader_x - 4, mid, c)
    return _svg(
        top + card_h + 24,
        f"How a run works: a simulated lab, an agent with {n_tools} tools, and a grader written in code",
        "A simulated lab gives the agent a synthetic laser-flash record. In some runs the first fit's reply corrects the "
        f"recorded thickness or pulse, or the first fit or simulation fails once. The agent works through {n_tools} tools: "
        f"{', '.join(names)}. A code grader reads the tool log and the final report and applies {n_checks} checks against the "
        f"physics: {', '.join(checks)}. No model is the judge.",
        c,
        body,
    )


Row = tuple[str, int, int]


def _meters(
    title: str, subtitle: str, groups: Sequence[tuple[str, Sequence[Row]]], note: tuple[int, str], source: str, c: dict[str, str]
) -> tuple[list[str], float]:
    """A meter list: per row a name, a bar of the count against its own whole, and the count; `note` goes under
    the row it indexes (counting rows across groups). Returns the body and the height it needs."""
    body = [_text(24, 40, title, size=16, weight="bold"), _text(24, 64, subtitle, size=13, fill=c["ink2"])]
    x_bar, w_bar, y, row = 232, 520, 104, 0
    for heading, rows in groups:
        body.append(_text(24, y, heading, size=13, weight="bold"))
        y += 26
        for label, count, whole in rows:
            body.append(_text(40, y + 4, label, size=13))
            body.append(f'<rect x="{x_bar}" y="{y - 8:g}" width="{w_bar}" height="14" rx="4" fill="{c["track"]}"/>')
            if count:
                filled = w_bar * count / whole
                body.append(f'<rect x="{x_bar}" y="{y - 8:g}" width="{filled:.1f}" height="14" rx="4" fill="{c["accent"]}"/>')
            body.append(_text(x_bar + w_bar + 14, y + 4, f"{count} of {whole}", size=13))
            if note[0] == row:
                body.append(_text(x_bar, y + 25, note[1], size=12, fill=c["ink2"]))
                y += 18
            y += 30
            row += 1
        y += 10
    body.append(_text(24, y + 8, source, size=11.5, fill=c["ink2"]))
    return body, y + 30


def altered_copies(dark: bool = False) -> str:
    """The original reports and their altered copies: what the value check alone passed and what the full grader passed."""
    c = DARK if dark else LIGHT
    rows = list(csv.DictReader(io.StringIO((HERE / "citation-totals.csv").read_text())))

    def total(citation: str, column: str) -> int:
        return sum(int(r[column]) for r in rows if r["citation"] == citation)

    events = {r["event"]: int(r["reports"]) for r in rows if r["citation"] == "control"}
    n, value, full = total("control", "reports"), total("control", "value_pass"), total("control", "pass_all")
    title = f"The value check alone passed all {value} altered copies; the full grader rejected all {n - full}"
    subtitle = f"Reports that passed, out of {n}: {events['correction']} after a lab correction and {events['outage']} after a tool outage"
    groups = (
        (
            "The original reports",
            (("Value check alone", total("original", "value_pass"), n), ("Full grader, all checks", total("original", "pass_all"), n)),
        ),
        (
            "Altered copies: one citation points at the stale fit or the failed call",
            (("Value check alone", value, n), ("Full grader, all checks", full, n)),
        ),
    )
    source = "Data: followup/citation-totals.csv. The copies were made after the study; the model wrote none of them."
    body, height = _meters(title, subtitle, groups, (-1, ""), source, c)
    desc = (
        f"{subtitle}. The original reports: the value check alone passed {total('original', 'value_pass')} and the full "
        f"grader {total('original', 'pass_all')}. Copies with one citation pointed at the stale fit or the failed call: "
        f"the value check alone passed {value} and the full grader {full}."
    )
    return _svg(height, title, desc, c, body)


def checked_solver(dark: bool = False) -> str:
    """The separate checked tool against the original solver, on recorded requests and on new stress cases."""
    c = DARK if dark else LIGHT
    results = json.loads((HERE / "tool-results.json").read_text())
    saved, new = results["saved"], results["new_grid"]
    other = new["inputs"] - new["tool_usable"]
    title = "The checked tool brought every recorded request within 1%, but not every stress case"
    subtitle = "Requests whose curve stayed within 1% of the final rise at every time step. The agent never used this tool."
    groups = (
        (
            f"{saved['inputs']} explicit-solver requests from the recorded runs",
            (("Original solver", saved["original_usable"], saved["inputs"]), ("Checked tool", saved["tool_usable"], saved["inputs"])),
        ),
        (
            f"{new['inputs']} new stress cases",
            (("Original solver", new["original_usable"], new["inputs"]), ("Checked tool", new["tool_usable"], new["inputs"])),
        ),
    )
    note = f"The other {other}: {new['withheld']} withheld, {new['out_of_tolerance_returned']} returned outside 1%"
    body, height = _meters(title, subtitle, groups, (3, note), "Data: followup/tool-results.json, sets saved and new_grid.", c)
    desc = (
        f"{subtitle} {saved['inputs']} explicit-solver requests from the recorded runs: {saved['original_usable']} from "
        f"the original solver, {saved['tool_usable']} from the checked tool, which withheld {saved['withheld']}. "
        f"{new['inputs']} new stress cases: {new['original_usable']} from the original solver, {new['tool_usable']} from "
        f"the checked tool, which withheld {new['withheld']} and returned {new['out_of_tolerance_returned']} outside 1%."
    )
    return _svg(height, title, desc, c, body)


def front_page_figures() -> dict[str, str]:
    """File name to SVG text, light and dark, for the three figures."""
    files = {}
    for name, draw in (("setup", setup_diagram), ("altered-copies", altered_copies), ("checked-solver", checked_solver)):
        files[f"{name}.svg"] = draw(False)
        files[f"{name}-dark.svg"] = draw(True)
    return files
