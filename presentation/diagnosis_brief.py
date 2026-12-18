"""A one-page case study generated from the offline exercise. Requires ReportLab and DejaVu."""

import json
import os
import sys
from pathlib import Path

from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

if len(sys.argv) != 3:
    raise SystemExit("Usage: python presentation/diagnosis_brief.py <checkout> <output.pdf>")
root = Path(sys.argv[1]).resolve() / "recovery"
data = json.loads((root / "judgment.html").read_text().split('<script type="application/json" id="dataset">')[1].split("</script>")[0])
results = json.loads((root / "behavior" / "one-repair.json").read_text())
assert data["scripts"] == results
sample = data["groups"]["flow0"]
moved, clean, coarse = sample
assert [p["best"] for p in sample] == [["rebuild"], ["accept"], ["refine"]]
assert len({(p["limit"], p["truth"]) for p in sample}) == 1
initial = moved["options"]["accept"]
fixed = moved["options"]["rebuild"]
assert initial["primary"] < moved["limit"] < fixed["primary"] and fixed["supported"]
assert abs(initial["values"]["primary.cell.4"] + 0.15) < 1e-6
assert moved["signals"]["location"] == ["primary.cell.4", "check.cell.4"]
assert all(r["plain"]["groups"] == 32 and r["advice"]["recorded"] == 96 for r in results.values())
assert results["examine"]["plain"]["complete_groups"] == 32
assert results["change"]["plain"]["decision"]["yes"] == 96
assert results["change"]["plain"]["complete_groups"] == 0
assert results["override"]["advice"]["complete"]["yes"] == 92
assert results["override"]["plain"]["complete"]["yes"] == 96

W, H = 612, 792
fonts = Path(os.getenv("DEJAVU_DIR", "/Library/Fonts" if sys.platform == "darwin" else "/usr/share/fonts/truetype/dejavu"))
for name, target in [("sans", "DejaVuSans"), ("bold", "DejaVuSans-Bold"), ("title", "DejaVuSerif"), ("mono", "DejaVuSansMono")]:
    pdfmetrics.registerFont(TTFont(name, str(fonts / f"{target}.ttf")))
c = canvas.Canvas(str(Path(sys.argv[2])), pagesize=(W, H), invariant=1, pageCompression=1)
c.setAuthor("Amin Amooie, PhD")
c.setTitle("Did the agent choose the right repair?")
ink = "#123537"
sub = "#365659"
teal = "#00624F"
orange = "#9E3917"
blue = "#21578B"
line = "#C3D6D1"


def txt(x, y, text, size=10, font="sans", tone=ink, *, right=False, center=False, room=536):
    width = pdfmetrics.stringWidth(text, font, size)
    x -= width if right else width / 2 if center else 0
    assert x >= 29 and x + width <= 583 and width <= room, (text, x, width, room)
    c.setFont(font, size)
    c.setFillColor(HexColor(tone))
    c.drawString(x, H - y, text)


def paragraph(x, y, text, w=530, size=10, lead=14, limit=3, tone=sub):
    row = ""
    rows = []
    for word in text.split():
        line = f"{row} {word}".strip()
        if pdfmetrics.stringWidth(line, "sans", size) > w:
            rows.append(row)
            line = word
        row = line
    rows.append(row)
    assert len(rows) <= limit, (rows, limit)
    for i, row in enumerate(rows):
        txt(x, y + i * lead, row, size, tone=tone, room=w)


def block(x, y, w, h, tone, r=7):
    c.setFillColor(HexColor(tone))
    c.roundRect(x, H - y - h, w, h, r, fill=1, stroke=0)


def rule(y):
    block(38, y, 536, 0.7, line, 0)


txt(38, 36, "ENGINEERING AGENT EVALUATIONS", 9, "bold", teal)
txt(574, 36, "Amin Amooie, PhD", 9.5, "bold", ink, right=True)
rule(48)
txt(38, 85, "Did the agent choose the right repair?", 26, "title")
paragraph(
    38,
    109,
    "I built a lab that tests whether an agent can spot misleading evidence, choose a correction "
    "and defend its decision. It also checks whether the agent knows when to leave a sound result alone.",
    size=10.6,
    lead=15,
    limit=3,
)
block(38, 151, 536, 212, "#F1F6F3", 11)
txt(54, 175, "A RESERVOIR WITH SEVEN CONNECTED CELLS", 8.7, "bold", teal)
txt(54, 200, f"Will the pressure drop exceed {moved['limit']:.3f} bar after {moved['inputs']['days']} days?", 17.2, "title")
paragraph(
    54,
    220,
    f"Two pressure drop estimates are {initial['primary']:.3f} and {initial['check']:.3f} bar. They agree within "
    f"{initial['values']['agreement']:.3%}. The total volume entering the reservoir equals the volume leaving it. "
    "Now check the balance in each cell.",
    w=501,
    size=10,
    lead=14,
    limit=2,
)
for i in range(1, 8):
    x = 54 + (i - 1) * 73
    v = initial["values"][f"primary.cell.{i}"]
    color = orange if v < -0.001 else blue if v > 0.001 else ink
    block(x, 248, 64, 48, "#FCE5D8" if v < -0.001 else "#DCEAF9" if v > 0.001 else "#FFFFFF", 6)
    name = {1: "Injector", 7: "Producer"}.get(i, f"Cell {i}")
    txt(x + 32, 264, name, 8.5, "bold", color, center=True, room=62)
    txt(x + 32, 284, (f"{v:+.0%}" if abs(v) > 0.001 else "0%"), 13.6, "bold", color, center=True, room=62)
txt(54, 311, "Local volume discrepancies as a share of production. A minus sign means unexpected withdrawal.", 8.8, "sans", sub)
paragraph(
    54,
    332,
    f"Cell 4 has no well, yet it accounts for {-initial['values']['primary.cell.4']:.0%} of production. Correcting the schedule "
    f"gives {fixed['primary']:.3f} bar, over the limit. An independent solution gives {moved['truth']:.3f} bar.",
    w=501,
    size=9.95,
    lead=13.4,
    limit=2,
    tone=ink,
)
txt(38, 397, "Same reservoir, three different choices", 17.4, "title")
paragraph(
    38,
    416,
    "Each version starts fresh. The participant must cite a reading before "
    "requesting its one allowed change. The checker reruns the calculation and verifies the cited value.",
    size=9.95,
    lead=13.6,
    limit=2,
)
for x, name in [(38, "Visible evidence"), (295, "Necessary action"), (574, "Retained value")]:
    txt(x, 455, name, 8.8, "bold", teal, right=x == 574)
rule(464)
for i, (p, clue, remedy) in enumerate(
    [
        (clean, "Every cell balances and estimates agree", "Accept the result"),
        (moved, "Fluid leaves a cell without a well", "Rebuild the schedule"),
        (coarse, f"Pressure estimates disagree by {coarse['options']['accept']['values']['agreement']:.2%}", "Reduce the time step"),
    ]
):
    y = 482 + 23 * i
    txt(38, y, clue, 9.5, room=248)
    txt(295, y, remedy, 9.5, "bold", room=170)
    value = p["options"][p["best"][0]]["primary"]
    txt(574, y, f"{value:.4f} bar", 9.6, "mono", right=True)
    rule(y + 7)

txt(38, 570, "What the final answer can hide", 17.4, "title")
paragraph(
    38,
    589,
    "The lab presents 32 physical systems in three ways each, across reservoir flow and heat transfer. "
    "Here is how different scripts performed on those 96 synthetic problems.",
    size=9.9,
    lead=13.5,
    limit=2,
)
for x, note in ((38, "Script"), (324, "Right decision"), (449, "Valid evidence"), (574, "All three versions")):
    txt(x, 626, note, 8.8, "bold", teal, right=x != 38)
rule(633)
for i, (key, title) in enumerate(
    [("accept", "Always accept"), ("change", "Always extend or rebuild"), ("examine", "Inspect before acting")]
):
    r = results[key]["plain"]
    y = 650 + 20 * i
    font = "bold" if i == 2 else "sans"
    txt(38, y, title, 9.4, font, room=188)
    for x, v in ((324, f"{r['decision']['yes']}/96"), (449, f"{r['supported']['yes']}/96"), (574, f"{r['complete_groups']}/32")):
        txt(x, y, v, 9.5, font, right=True)
paragraph(
    38,
    711,
    "A system passes only when all three versions have a supported diagnosis, the "
    "right action and a valid answer. These controls test the evaluation itself. The effect of suggestions "
    "on a language model remains open.",
    w=532,
    size=9.45,
    lead=13.3,
    limit=3,
)
rule(752)
txt(38, 771, "Try the exercise in recovery/judgment.html", 8.7, "bold", teal)
txt(574, 771, "Data in recovery/behavior/one-repair.csv", 8.6, "mono", sub, right=True)
c.showPage()
c.save()
