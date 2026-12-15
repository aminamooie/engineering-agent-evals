"""The README's front-page figures, drawn from committed code and data. Each of the three comes in four files: full
width and small (for screens up to 600 px wide), each in a light and a dark version.

The setup diagram takes the record count, the tool names, the check names and the rise curve from `engevals`; the
two plots read `citation-totals.csv`, `tool-results.json` and the report's `runs.csv`. `python -m followup --write`
writes the twelve files and `python -m followup --check` compares them byte for byte. Colours are the dataviz
reference palette's chart chrome and its first two categorical slots; orange marks only the lab's disruptions,
always beside their names. A meter's unfilled track is a thin line in the fill's own ramp, so an empty bar reads as
empty.
"""

from __future__ import annotations

import csv
import io
import json
import textwrap
from collections.abc import Sequence
from xml.sax.saxutils import escape

import numpy as np

from engevals import grading, harness, series, tools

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
WIDE, SMALL = 880, 400
TRACK = 4  # the height of a meter's unfilled track; the fill is 14 or 12 high
WORDS = {8: "eight", 9: "nine"}  # the counts the diagram spells out; another count fails loudly
# The check "model" judges whether the cited fit includes the physics the data show. Under "No AI model is the
# judge" its code name would read as a contradiction, so the diagram names it by what it judges; the code, the data
# and the rest of the documentation keep the code name.
CHECK_LABELS = {"model": "model choice"}
RUNS = HERE.parent / "report" / "data" / "runs.csv"
# Each disruption, as src/engevals/instances.py makes it: its name, then its description for the full-width and the
# small diagram.
DISRUPTIONS = (
    (
        "Correction mid-task",
        ("The first successful fit's reply", "corrects the sample's thickness", "or the laser pulse's duration."),
        ("The first successful fit's reply", "corrects the sample's thickness or the", "laser pulse's duration."),
    ),
    (
        "One-time outage",
        ("The first fit or simulation", "fails once (HTTP 503)."),
        ("The first fit or simulation fails once", "(HTTP 503)."),
    ),
)
AGENT_NOTES = (  # full width, then small
    (
        ("The report it files cites the fit and", "the two simulations its answer rests on."),
        ("Each tool comes in two versions: plain,", "or self-reporting with added diagnostics."),
    ),
    (
        ("The report it files cites the fit and the", "two simulations its answer rests on."),
        ("Each tool comes in two versions: plain, or", "self-reporting with added diagnostics."),
    ),
)
GRADER_NOTES = (  # full width, then small
    (("Checks the tool log and report", "against the physics:"), ("A run passes when every check", "that applies passes.")),
    (("Checks the tool log and report against", "the physics:"), ("A run passes when every check that", "applies passes.")),
)

Row = tuple[str, int, int]
Group = tuple[str, Sequence[Row]]


def _svg(width: int, height: float, title: str, desc: str, c: dict[str, str], body: list[str]) -> str:
    head = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height:g}" viewBox="0 0 {width} {height:g}" '
        'role="img" aria-labelledby="title desc">',
        f'<title id="title">{escape(title)}</title>',
        f'<desc id="desc">{escape(desc)}</desc>',
        f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1:g}" rx="14" fill="{c["surface"]}" stroke="{c["grid"]}"/>',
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


def _card(x: float, y: float, w: float, h: float, title: str, subtitle: str, c: dict[str, str], small: bool = False) -> list[str]:
    size, sub, dy, gap = (18, 15, 32, 24) if small else (16, 13, 28, 22)
    return [
        f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="10" fill="none" stroke="{c["axis"]}"/>',
        _text(x + 16, y + dy, title, size=size, weight="bold"),
        _text(x + 16, y + dy + gap, subtitle, size=sub, fill=c["ink2"]),
    ]


def _chips(
    x: float, y: float, w: float, labels: Sequence[str], step: float, c: dict[str, str], size: float = 12, height: float = 24
) -> list[str]:
    """Labels in monospace boxes, two to a row; an odd last label takes the whole row."""
    half = (w - 8) / 2
    out = []
    for i, label in enumerate(labels):
        wide = i == len(labels) - 1 and len(labels) % 2 == 1
        cx, cy, cw = x + (i % 2) * (half + 8), y + (i // 2) * step, w if wide else half
        out.append(f'<rect x="{cx:g}" y="{cy:g}" width="{cw:g}" height="{height:g}" rx="5" fill="{c["plane"]}" stroke="{c["grid"]}"/>')
        out.append(_text(cx + 8, cy + height / 2 + size * 0.375, label, size=size, mono=True))
    return out


def _chip_rows(labels: Sequence[str]) -> int:
    return (len(labels) + 1) // 2


def _arrow(x0: float, x1: float, y: float, c: dict[str, str], both: bool = False) -> list[str]:
    head = 6
    out = [f'<path d="M{x0 + (head if both else 0):g} {y:g} H{x1 - head:g}" stroke="{c["accent"]}" stroke-width="2"/>']
    out.append(f'<path d="M{x1 - head:g} {y - 5:g} L{x1:g} {y:g} L{x1 - head:g} {y + 5:g} Z" fill="{c["accent"]}"/>')
    if both:
        out.append(f'<path d="M{x0 + head:g} {y - 5:g} L{x0:g} {y:g} L{x0 + head:g} {y + 5:g} Z" fill="{c["accent"]}"/>')
    return out


def _arrow_down(x: float, y0: float, y1: float, c: dict[str, str], both: bool = False) -> list[str]:
    head = 6
    out = [f'<path d="M{x:g} {y0 + (head if both else 0):g} V{y1 - head:g}" stroke="{c["accent"]}" stroke-width="2"/>']
    out.append(f'<path d="M{x - 5:g} {y1 - head:g} L{x:g} {y1:g} L{x + 5:g} {y1 - head:g} Z" fill="{c["accent"]}"/>')
    if both:
        out.append(f'<path d="M{x - 5:g} {y0 + head:g} L{x:g} {y0:g} L{x + 5:g} {y0 + head:g} Z" fill="{c["accent"]}"/>')
    return out


def _rise(x: float, y: float, w: float, h: float, c: dict[str, str], size: float = 11, below: bool = False) -> list[str]:
    """The back face's rise after an instantaneous pulse (Parker's series), with its half-rise time marked; `below`
    puts that label under the curve, where a wider plot's flatter rise would cross it."""
    fo_end = 0.6
    fo = np.linspace(0.0, fo_end, 121)
    v = series.rear_face(fo)

    def px(f: float) -> float:
        return x + w * f / fo_end

    def py(value: float) -> float:
        return y + h - h * value / 1.1

    half = series.half_rise_fo()
    points = " ".join(f"{px(float(f)):.1f},{py(float(value)):.1f}" for f, value in zip(fo, v, strict=True))
    ink2 = c["ink2"]
    return [
        f'<path d="M{x:g} {py(0):.1f} H{x + w:g}" stroke="{c["axis"]}"/>',
        f'<path d="M{x:g} {py(1):.1f} H{x + w:g}" stroke="{c["grid"]}"/>',
        _text(x + w, py(1) - 5, "final rise", size=size, fill=ink2, anchor="end"),
        f'<path d="M{px(half):.1f} {py(0.5):.1f} V{py(0):.1f}" stroke="{ink2}" stroke-width="1.5" stroke-dasharray="4 3"/>',
        f'<polyline points="{points}" fill="none" stroke="{c["accent"]}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>',
        f'<circle cx="{px(half):.1f}" cy="{py(0.5):.1f}" r="4.5" fill="{c["accent"]}" stroke="{c["surface"]}" stroke-width="2"/>',
        _text(px(half) + 10, py(0.5) + size + 6, "half-rise time", size=size, fill=ink2)
        if below
        else _text(px(half) + 9, py(0.5) + 4, "half-rise time", size=size, fill=ink2),
        _text(x, py(0) + size + 3, "pulse", size=size, fill=ink2),
        _text(x + w, py(0) + size + 3, "time", size=size, fill=ink2, anchor="end"),
    ]


def _event(x: float, y: float, label: str, rows: Sequence[str], c: dict[str, str], small: bool) -> list[str]:
    """One disruption: an orange dot beside its name, and what happens below it."""
    size, row_size, step, dot = (15, 14, 19, 5) if small else (12.5, 12, 15, 4)
    return [
        f'<circle cx="{x + 5:g}" cy="{y - dot:g}" r="5" fill="{c["event"]}"/>',
        _text(x + 16, y, label, size=size, weight="600"),
        *_lines(x + 16, y + step + 1, rows, c["ink2"], size=row_size, step=step),
    ]


def _setup_wide(c: dict[str, str], n_cases: int, names: Sequence[str], checks: Sequence[str], n_tools: str) -> tuple[float, list[str]]:
    """Three cards side by side."""
    top, card_h = 24, 316
    (lab_x, lab_w), (agent_x, agent_w), (grader_x, grader_w) = (24, 224), (272, 318), (614, 242)
    ix = lab_x + 16
    body = _card(lab_x, top, lab_w, card_h, "Simulated lab", f"{n_cases} synthetic records of a", c)
    body.append(_text(ix, top + 66, "laser-flash test", size=13, fill=c["ink2"]))
    body += _rise(ix, top + 82, lab_w - 32, 52, c)
    body.append(_text(ix, top + 174, "Two disruptions", size=13, weight="bold"))
    y = top + 198
    for label, rows, _ in DISRUPTIONS:
        body += _event(ix, y, label, rows, c, small=False)
        y += 27 + 15 * len(rows)
    ix = agent_x + 16
    (report_note, variant_note), _ = AGENT_NOTES
    body += _card(agent_x, top, agent_w, card_h, "Agent", "Claude Opus 5.5, medium effort", c)
    body.append(_text(ix, top + 80, f"{n_tools.capitalize()} tools", size=13, weight="bold"))
    body += _chips(ix, top + 92, agent_w - 32, names, 32, c)
    body += _lines(ix, top + 244, report_note, c["ink2"])
    body += _lines(ix, top + 282, variant_note, c["ink2"])
    ix = grader_x + 16
    (log_note, pass_note), _ = GRADER_NOTES
    body += _card(grader_x, top, grader_w, card_h, "Code grader", "No AI model is the judge", c)
    body += _lines(ix, top + 76, log_note, c["ink2"])
    body += _chips(ix, top + 104, grader_w - 32, checks, 30, c)
    body += _lines(ix, top + 278, pass_note, c["ink2"])
    mid = top + card_h / 2
    body += _arrow(lab_x + lab_w + 4, agent_x - 4, mid, c, both=True)
    body += _arrow(agent_x + agent_w + 4, grader_x - 4, mid, c)
    return top + card_h + 24, body


def _setup_small(c: dict[str, str], n_cases: int, names: Sequence[str], checks: Sequence[str], n_tools: str) -> tuple[float, list[str]]:
    """The same three cards stacked, with text sized for a phone."""
    x, w, gap, step, chip_step, chip_h = 12, SMALL - 24, 34, 19, 34, 26
    ix, iw, ink2 = x + 16, w - 32, c["ink2"]
    body: list[str] = []

    top = 12
    inner = _rise(ix, top + 80, iw, 60, c, size=13, below=True)
    y = top + 186
    inner.append(_text(ix, y, "Two disruptions", size=15, weight="bold"))
    for label, _, rows in DISRUPTIONS:
        y += 30
        inner += _event(ix, y, label, rows, c, small=True)
        y += 1 + step * len(rows)
    lab_h = y - top + 20
    body += _card(x, top, w, lab_h, "Simulated lab", f"{n_cases} synthetic records of a laser-flash test", c, small=True)
    body += inner

    agent_top = top + lab_h + gap
    _, (report_note, variant_note) = AGENT_NOTES
    chips_end = agent_top + 102 + chip_step * (_chip_rows(names) - 1) + chip_h
    agent_h = chips_end + 30 + step * (len(report_note) - 1) + 28 + step * (len(variant_note) - 1) + 20 - agent_top
    body += _card(x, agent_top, w, agent_h, "Agent", "Claude Opus 5.5, medium effort", c, small=True)
    body.append(_text(ix, agent_top + 90, f"{n_tools.capitalize()} tools", size=15, weight="bold"))
    body += _chips(ix, agent_top + 102, iw, names, chip_step, c, size=13, height=chip_h)
    body += _lines(ix, chips_end + 30, report_note, ink2, size=14, step=step)
    body += _lines(ix, chips_end + 58 + step * (len(report_note) - 1), variant_note, ink2, size=14, step=step)

    grader_top = agent_top + agent_h + gap
    _, (log_note, pass_note) = GRADER_NOTES
    chips_top = grader_top + 88 + step * (len(log_note) - 1) + 16
    chips_end = chips_top + chip_step * (_chip_rows(checks) - 1) + chip_h
    grader_h = chips_end + 30 + step * (len(pass_note) - 1) + 20 - grader_top
    body += _card(x, grader_top, w, grader_h, "Code grader", "No AI model is the judge", c, small=True)
    body += _lines(ix, grader_top + 88, log_note, ink2, size=14, step=step)
    body += _chips(ix, chips_top, iw, checks, chip_step, c, size=13, height=chip_h)
    body += _lines(ix, chips_end + 30, pass_note, ink2, size=14, step=step)

    mid = SMALL / 2
    body += _arrow_down(mid, top + lab_h + 4, agent_top - 4, c, both=True)
    body += _arrow_down(mid, agent_top + agent_h + 4, grader_top - 4, c)
    return grader_top + grader_h + 12, body


def setup_diagram(dark: bool = False, small: bool = False) -> str:
    """The lab and its two disruptions, the agent and its eight tools, and the code grader and its checks."""
    c = DARK if dark else LIGHT
    n_cases, names = len(harness.load_cases()), list(tools.SCHEMAS)
    checks = [CHECK_LABELS.get(name, name) for name in grading.CHECKS]
    n_tools, n_checks = WORDS[len(names)], WORDS[len(checks)]
    height, body = (_setup_small if small else _setup_wide)(c, n_cases, names, checks, n_tools)
    return _svg(
        SMALL if small else WIDE,
        height,
        f"How a run works: a simulated lab, an agent with {n_tools} tools, and a grader written in code",
        f"A simulated lab gives the agent one of {n_cases} synthetic laser-flash records. In some runs the first successful "
        "fit's reply corrects the sample's thickness or the laser pulse's duration, or the first fit or simulation fails "
        f"once. The agent works through {n_tools} tools: {', '.join(names)}. A code grader reads the tool log and the final "
        f"report and applies {n_checks} checks against the physics: {', '.join(checks)}. No AI model is the judge.",
        c,
        body,
    )


def _bar(x: float, y: float, w: float, h: float, count: int, whole: int, c: dict[str, str]) -> list[str]:
    """A meter: the count's share of the whole as a fill over a thin track of the same ramp; an empty bar is only
    the track."""
    out = [f'<rect x="{x:g}" y="{y + (h - TRACK) / 2:g}" width="{w:g}" height="{TRACK}" rx="{TRACK / 2:g}" fill="{c["track"]}"/>']
    if count:
        out.append(f'<rect x="{x:g}" y="{y:g}" width="{w * count / whole:.1f}" height="{h:g}" rx="4" fill="{c["accent"]}"/>')
    return out


def _meters_wide(
    title: str, subtitle: Sequence[str], groups: Sequence[Group], note: tuple[int, str], source: str, c: dict[str, str]
) -> tuple[float, list[str]]:
    """A meter list: per row a name, a bar of the count against its own whole, and the count; `note` goes under
    the row it indexes (counting rows across groups). Returns the height it needs and the body."""
    body = [_text(24, 40, title, size=16, weight="bold"), *_lines(24, 64, subtitle, c["ink2"], size=13, step=18)]
    x_bar, w_bar, y, row = 232, 520, 104 + 18 * (len(subtitle) - 1), 0
    for heading, rows in groups:
        body.append(_text(24, y, heading, size=13, weight="bold"))
        y += 26
        for label, count, whole in rows:
            body.append(_text(40, y + 4, label, size=13))
            body += _bar(x_bar, y - 8, w_bar, 14, count, whole, c)
            body.append(_text(x_bar + w_bar + 14, y + 4, f"{count} of {whole}", size=13))
            if note[0] == row:
                body.append(_text(x_bar, y + 25, note[1], size=12, fill=c["ink2"]))
                y += 18
            y += 30
            row += 1
        y += 10
    body.append(_text(24, y + 8, source, size=11.5, fill=c["ink2"]))
    return y + 30, body


def _meters_small(
    title: str, subtitle: Sequence[str], groups: Sequence[Group], note: tuple[int, str], source: str, c: dict[str, str]
) -> tuple[float, list[str]]:
    """The same meter list for a phone: wrapped text, and each bar under its name and count."""
    x, w, ink2 = 20, SMALL - 40, c["ink2"]
    body: list[str] = []
    y = 36
    for line in textwrap.wrap(title, 36):
        body.append(_text(x, y, line, size=18, weight="bold"))
        y += 23
    for line in textwrap.wrap(" ".join(subtitle), 50):
        body.append(_text(x, y + 4, line, size=14, fill=ink2))
        y += 19
    y += 30
    row = 0
    for heading, rows in groups:
        for line in textwrap.wrap(heading, 44):
            body.append(_text(x, y, line, size=15, weight="bold"))
            y += 20
        y += 8
        for label, count, whole in rows:
            body.append(_text(x, y, label, size=15))
            body.append(_text(x + w, y, f"{count} of {whole}", size=15, anchor="end"))
            body += _bar(x, y + 9, w, 12, count, whole, c)
            y += 21
            if note[0] == row:
                y += 19
                body.append(_text(x, y, note[1], size=13, fill=ink2))
            y += 30
            row += 1
        y += 6
    for line in textwrap.wrap(source, 58):
        body.append(_text(x, y, line, size=12.5, fill=ink2))
        y += 17
    return y + 8, body


def _model_runs() -> int:
    """How many runs the model made, refused if any failed the evidence or the recovery check: the altered-copies
    figure says the model made no such error."""
    runs = list(csv.DictReader(io.StringIO(RUNS.read_text())))
    if any(grading.FAIL in (r["check_evidence"], r["check_recovery"]) for r in runs):
        raise ValueError("a model run failed the evidence or recovery check")
    return len(runs)


def altered_copies(dark: bool = False, small: bool = False) -> str:
    """The original reports and their altered copies: what the value check alone passed and what the full grader passed."""
    c = DARK if dark else LIGHT
    rows = list(csv.DictReader(io.StringIO((HERE / "citation-totals.csv").read_text())))

    def total(citation: str, column: str) -> int:
        return sum(int(r[column]) for r in rows if r["citation"] == citation)

    def pair(citation: str) -> tuple[Row, Row]:
        return ("Value check alone", total(citation, "value_pass"), n), ("Full grader, all checks", total(citation, "pass_all"), n)

    events = {r["event"]: int(r["reports"]) for r in rows if r["citation"] == "control"}
    n, value, full = total("control", "reports"), total("control", "value_pass"), total("control", "pass_all")
    title = f"The value check alone passed all {value} altered copies; the full grader rejected all {n - full}"
    subtitle = [
        f"Reports that passed, out of {n}: {events['correction']} after a lab correction and {events['outage']} after a tool outage"
    ]
    groups = (
        ("The original reports", pair("original")),
        ("Altered copies: one citation points at the stale fit or the failed call", pair("control")),
    )
    runs = _model_runs()
    source = (
        f"Data: followup/citation-totals.csv. A script made the copies after the study; the model made no such error in its {runs} runs."
    )
    height, body = (_meters_small if small else _meters_wide)(title, subtitle, groups, (-1, ""), source, c)
    desc = (
        f"{subtitle[0]}. The original reports: the value check alone passed {total('original', 'value_pass')} and the full "
        f"grader {total('original', 'pass_all')}. Copies that a script altered so that one citation points at the stale fit "
        f"or the failed call: the value check alone passed {value} and the full grader {full}. The model made no such error "
        f"in its {runs} runs."
    )
    return _svg(SMALL if small else WIDE, height, title, desc, c, body)


def checked_solver(dark: bool = False, small: bool = False) -> str:
    """The checked solver against the original explicit simulator, on the recorded calls and on new, harder cases."""
    c = DARK if dark else LIGHT
    results = json.loads((HERE / "tool-results.json").read_text())
    saved, new = results["saved"], results["new_grid"]
    other = new["inputs"] - new["tool_usable"]
    title = "The checked solver kept every recorded curve within 1%, but not every harder case"
    subtitle = [
        "Each bar counts the curves whose error stayed within 1% of the full temperature rise at every time step.",
        "The checked solver was built after the study; the agent never used it.",
    ]

    def pair(block: dict[str, int]) -> tuple[Row, Row]:
        return ("Original simulator", block["original_usable"], block["inputs"]), ("Checked solver", block["tool_usable"], block["inputs"])

    recorded = f"{saved['inputs']} recorded calls for an insulated sample"
    harder = f"{new['inputs']} new, harder cases"
    groups = ((recorded, pair(saved)), (harder, pair(new)))
    note = f"The other {other}: {new['withheld']} withheld, {new['out_of_tolerance_returned']} returned outside 1%"
    height, body = (_meters_small if small else _meters_wide)(title, subtitle, groups, (3, note), "Data: followup/tool-results.json.", c)
    desc = (
        f"{' '.join(subtitle)} {recorded}: {saved['original_usable']} from the original explicit simulator and "
        f"{saved['tool_usable']} from the checked solver, which withheld {saved['withheld']}. {harder}: "
        f"{new['original_usable']} from the original simulator and {new['tool_usable']} from the checked solver, which "
        f"withheld {new['withheld']} and returned {new['out_of_tolerance_returned']} outside 1%."
    )
    return _svg(SMALL if small else WIDE, height, title, desc, c, body)


def front_page_figures() -> dict[str, str]:
    """File name to SVG text for the three figures: full width and small, each light and dark."""
    files = {}
    for name, draw in (("setup", setup_diagram), ("altered-copies", altered_copies), ("checked-solver", checked_solver)):
        for small in (False, True):
            for dark in (False, True):
                files[f"{name}{'-small' if small else ''}{'-dark' if dark else ''}.svg"] = draw(dark, small)
    return files
