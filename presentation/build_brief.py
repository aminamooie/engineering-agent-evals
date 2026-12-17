"""Rebuild the two-page case study with ReportLab and the DejaVu font family."""

import json
import os
import sys
from pathlib import Path

from reportlab.lib.colors import HexColor as color
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

if len(sys.argv) != 3:
    raise SystemExit("Usage: python presentation/build_brief.py <checkout> <output.pdf>")
base = Path(sys.argv[1]).resolve()
lab = base / "recovery"
out = Path(sys.argv[2]).resolve()
fonts = Path(os.getenv("DEJAVU_DIR", "/Library/Fonts" if sys.platform == "darwin" else "/usr/share/fonts/truetype/dejavu"))
for name, target in [("s", "DejaVuSans"), ("b", "DejaVuSans-Bold"), ("t", "DejaVuSerif"), ("m", "DejaVuSansMono")]:
    pdfmetrics.registerFont(TTFont(name, str(fonts / f"{target}.ttf")))
source = (lab / "index.html").read_text().split('<script id="observations" type="application/json">')[1].split("</script>")[0]
data = json.loads(source)
R = data["reservoir"]
actual = R["rows"]["specified"]
wrong = R["rows"]["neighbor"]
a, b = data["heat"]["rows"]
cases = data["schedules"]
scripted = data["development"]["by_domain"]


def num(rule, metric):
    return sum(scripted[d][rule][metric] for d in ("heat", "flow"))


assert (len(data["archive"]), len(data["development"]["advice_only"]), len(data["development"]["advice_wins_that_corrected_decision"])) == (
    160,
    13,
    2,
)
assert (num("routine", "success"), num("advised", "success"), num("advised", "unnecessary")) == (51, 64, 7)
assert (
    cases["neighbor"]["flagged"]["field_total"] == 0
    and cases["neighbor"]["flagged"]["cells_each_step"] == 32
    and cases["neighbor"]["flipped"] == 4
)
assert cases["specified"]["flagged"]["cells_each_step"] == 0
assert R["days"] == 4.51
assert abs(wrong["value"] - 16.63) < 0.005 and abs(actual["value"] - 19.05) < 0.005 and R["limit"] == 18.502
assert abs(a["observed"] - 193.07) < 0.001 and abs(b["observed"] - 196.48) < 0.001
assert sum(int(r["replaced"]) for r in data["archive"]) == 35
assert [data["transfer"][key]["usable"] for key in ["original", "full_rise"]] == [34, 37]
W, H = 612, 792
c = canvas.Canvas(str(out), pagesize=(W, H), invariant=1, pageCompression=1)
c.setAuthor("Amin Amooie, PhD")
c.setTitle("Can an engineering agent tell when the evidence is misleading?")
ink = "#102F35"
dim = "#3D5960"
teal = "#006755"
rust = "#A43E15"
blue = "#285E8A"
pale = "#E6F3EF"
sand = "#FAEEE3"
grid = "#CBDBD9"
bg = "#F5F7F5"


def width(s, n, font="s"):
    return pdfmetrics.stringWidth(s, font, n)


def txt(x, y, s, n=10.3, font="s", col=ink, align="left", bound=None):
    s = str(s)
    w = width(s, n, font)
    xx = x - {"left": 0, "right": w, "center": w / 2}[align]
    if bound is not None:
        assert w <= bound + 0.1, (s, w, bound)
    assert xx >= 26 and xx + w <= 586, (s, xx, w)
    c.setFillColor(color(col))
    c.setFont(font, n)
    c.drawString(xx, H - y, s)


def para(x, y, s, w, n=10.55, leading=15.2, col=dim, font="s", lines=10):
    rows = []
    line = ""
    for word in s.split():
        if width((line + " " + word).strip(), n, font) > w:
            rows.append(line)
            line = word
        else:
            line = (line + " " + word).strip()
    if line:
        rows.append(line)
    assert len(rows) <= lines, (rows, lines)
    for i, t in enumerate(rows):
        txt(x, y + i * leading, t, n, font, col, bound=w)
    return y + (len(rows) - 1) * leading


def line(x, y, u, v, col=grid, lw=0.8, dash=None):
    c.saveState()
    c.setLineWidth(lw)
    c.setStrokeColor(color(col))
    if dash:
        c.setDash(dash)
    c.line(x, H - y, u, H - v)
    c.restoreState()


def box(x, y, w, h, col=bg, r=8):
    c.setFillColor(color(col))
    c.roundRect(x, H - y - h, w, h, r, fill=1, stroke=0)


def dot(x, y, r, col):
    c.setFillColor(color(col))
    c.circle(x, H - y, r, fill=1, stroke=0)


def heading(i, category):
    for d in (0, 4, 8):
        line(42, 30 + d, 50, 34 + d, teal, 1.5)
        line(50, 34 + d, 58, 30 + d, teal, 1.5)
    txt(66, 40, "AMIN AMOOIE, PhD", 10.2, "b")
    txt(570, 40, category, 9.4, "m", teal, "right")
    line(42, 54, 570, 54)
    line(42, 740, 570, 740)
    target = "github.com/aminamooie/engineering-agent-evals"
    txt(42, 760, target, 9.0, "m", teal)
    c.linkURL("https://" + target, (42, H - 765, 42 + width(target, 9, "m"), H - 748), relative=0)
    txt(570, 760, f"ENGINEERING AGENT EVALUATIONS     {i} / 2", 8.5, "m", dim, "right")


def title(y, s, size=26.5):
    txt(42, y, s, size, "t", ink, bound=528)


def label(x, y, s, col=teal):
    txt(x, y, s, 9.2, "m", col)


def section(y, s):
    txt(42, y, s, 14, "b", ink, bound=528)


def stroke(pts, col, lw=1.9, dash=None):
    c.saveState()
    c.setLineJoin(1)
    c.setLineWidth(lw)
    c.setStrokeColor(color(col))
    if dash:
        c.setDash(dash)
    p = c.beginPath()
    p.moveTo(pts[0][0], H - pts[0][1])
    for x, y in pts[1:]:
        p.lineTo(x, H - y)
    c.drawPath(p)
    c.restoreState()


heading(1, "01   /   RESERVOIR FLOW     •     SYNTHETIC TEST")
title(96, "When the right total hides an error", 26.8)
para(
    42,
    121,
    (
        "I built a Python benchmark to test how AI agents respond when a simulation gives a "
        "plausible but misleading answer. It records their choices, reruns the calculations they "
        "cite and checks the evidence against an independent solution."
    ),
    528,
    10.9,
    15.1,
    lines=3,
)
section(187, "Could the well stay within its pressure limit?")
para(
    42,
    207,
    (
        "A reservoir model has seven connected cells. Fluid enters the first cell and leaves at "
        "the last. After 4.51 days, the pressure drop at the well must be at most 18.502 bar."
    ),
    528,
    10.3,
    14.3,
    lines=2,
)
box(42, 238, 528, 103)
label(56, 257, "IMPORTED WELL SCHEDULE")
txt(554, 257, "20% assigned to the wrong cell", 9.6, "b", rust, "right")
for i in range(7):
    x = 56 + i * 72.0
    col = pale if not i else sand if i in (5, 6) else "#DFE7E5"
    if i:
        line(x - 8, 290, x, 290, dim, 1.2)
    box(x, 273, 64, 32, col, 3)
    txt(x + 32, 294, str(i + 1), 11.5, "b", teal if not i else rust if i in (5, 6) else dim, "center")
for x, s, co in [(88, "Inflow", teal), (448, "20% out", rust), (520, "80% out", rust)]:
    txt(x, 324, s, 9.6, "b", co, "center")
label(42, 367, "PREDICTED PRESSURE DROP   /   BAR")
X, Y, xw, yh = 62, 389, 303, 130


def xy(day, drop):
    return X + xw * day / R["days"], Y + yh * (1 - drop / 20)


for drop in (0, 5, 10, 15, 20):
    y = xy(0, drop)[1]
    txt(53, y + 3, str(drop), 8.4, "s", dim, "right")
    line(X, y, X + xw, y, grid, 0.55)
for day in (0, 1, 2, 3, R["days"]):
    x = xy(day, 0)[0]
    txt(x, Y + yh + 14, f"{day:g}", 8.4, "s", dim, "center")
txt(215, 548, "Days since production began", 8.5, "s", dim, "center")
lim = xy(0, R["limit"])[1]
line(X, lim, X + xw, lim, dim, 1, [2, 3])
for key, col, dash in [(wrong, rust, None), (actual, teal, [5, 2.5])]:
    pts = [xy(i * R["days"] / (len(key["drop"]) - 1), value) for i, value in enumerate(key["drop"])]
    stroke(pts, col, 2, dash)
    dot(*pts[-1], 2.6, col)
for y, num1, co, label1, dash in [
    (389, wrong["value"], rust, "Imported schedule", None),
    (439, actual["value"], teal, "Corrected schedule", [5, 2.5]),
]:
    line(389, y - 3, 412, y - 3, co, 2, dash)
    txt(419, y, label1, 9.1, "b", co)
    txt(389, y + 24, f"{num1:.2f} bar", 18, "t", co)
line(389, 487, 412, 487, dim, 1.2, [2, 3])
txt(419, 490, "Limit   18.502 bar", 9.2, "b", dim)
para(389, 513, "A second method predicts 19.08 bar, also over the limit.", 181, 9.55, 13.8, lines=3)
section(581, "Why the usual check missed it")
para(
    42,
    602,
    (
        "Total withdrawal was correct. One cell supplied too much and another too little. "
        "Comparing the change in storage in each cell with the scheduled flow and the fluid "
        "crossing its boundaries exposed both errors."
    ),
    528,
    10.3,
    14.5,
    lines=3,
)
box(42, 650, 528, 74, pale)
txt(56, 670, "32 missed by field totals     /     32 caught locally     /     4 decisions reversed", 11, "b", teal, bound=500)
para(
    56,
    690,
    (
        "I tested 32 synthetic reservoirs with a misplaced withdrawal. The local check raised no "
        "alarms on the 32 correct schedules. I selected this example after the sweep. This was a "
        "solver test."
    ),
    499,
    9.5,
    13.1,
    ink,
    lines=3,
)
c.showPage()
heading(2, "02   /   HEAT TRANSFER     •     SAVED MODEL RUNS")
title(96, "Two passing reports, one early stop.", 25.9)
para(
    42,
    121,
    (
        "A heat pulse warms the front of a sample. The time it takes the back to reach half its "
        "eventual temperature rise helps check a material property. If the simulation stops "
        "early, half the rise observed so far is too low."
    ),
    528,
    10.9,
    15.1,
    lines=3,
)
section(187, "The same sample, two investigations")
label(42, 209, "SAMPLE S-117     /     TIME TO HALF THE FINAL TEMPERATURE RISE")
rows = [
    ("Stopped at 0.6 seconds", a["observed"], rust, "1.705% early"),
    ("Ran to 2.5 seconds", b["observed"], teal, "0.031% late"),
    ("Independent solution", a["reference"], blue, "Reference"),
]
for i, (name, val, col, note) in enumerate(rows):
    y = 239 + i * 31
    box(42, y - 18, 528, 26, [sand, pale, bg][i], 3)
    txt(54, y, name, 10.3, "b", col)
    txt(342, y, f"{val:.3f} ms" if i == 2 else f"{val:.2f} ms", 11.1, "b", col, "right")
    txt(555, y, note, 10, "s", col, "right")
para(
    42,
    332,
    (
        "Both runs found the same thermal diffusivity. One extended its simulation. The other "
        "kept the short result. I replayed the short calculation, changing only the duration to "
        "1.4787 seconds. The timing error fell to 0.031%. The material estimate stayed the same."
    ),
    528,
    10.3,
    14.5,
    lines=3,
)
section(406, "What the agent actually did")
para(
    42,
    427,
    (
        "I ran two tool configurations on 40 synthetic records, twice each. Opus 5.5 passed all "
        "160 investigations under the original rules. It repeated work after 20 input "
        "corrections and recovered from 20 tool outages. In altered copies, the grader rejected "
        "all 40 stale or invalid citations even though the numerical answers still passed."
    ),
    528,
    10.2,
    14.3,
    lines=4,
)
para(
    42,
    498,
    (
        "A later check found one short simulation and two separate reports with inaccurate "
        "temperature curves. I kept the original grades and built a second test that asks "
        "whether the evidence supports the engineering decision."
    ),
    528,
    10.2,
    14.3,
    lines=3,
)
section(567, "When is a warning worth the extra work?")
para(
    42,
    588,
    (
        "On 64 development cases across heat transfer and reservoir flow, the same script "
        "succeeded 51 times with raw readings and 64 times with suggestions. Two wrong decisions "
        "changed. Eleven correct decisions gained reliable evidence. Seven retries repeated "
        "adequate work."
    ),
    528,
    10.2,
    14.3,
    lines=3,
)
box(42, 650, 528, 74, pale)
txt(56, 670, "The open question is how a model uses those warnings.", 11, "b", teal, bound=500)
para(
    56,
    690,
    (
        "A registered experiment gives the same model identical readings and retry limits, "
        "adding only suggestions. The scripted exercise demonstrates the machinery. A live "
        "comparison is still needed to measure the effect on the model."
    ),
    499,
    9.5,
    13.1,
    ink,
    lines=3,
)
c.showPage()
c.save()
print(out)
