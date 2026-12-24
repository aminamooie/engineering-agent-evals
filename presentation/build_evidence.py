"""Draw the two-page standalone guide from the audited numerical exhibits.

Optional dependencies are ReportLab and DejaVu. Run from the repository root
with python -m presentation.build_evidence NEW.pdf after python -m lab.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from lab import compute
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

W, H = 612, 792
INK, GREEN, RUST, BLUE, MUTED, RULE = "#132F3D", "#006454", "#A53A0B", "#394F98", "#425E69", "#BBCDCB"
LIGHT, PEACH = "#E5F2EC", "#FCEBDD"


def fonts():
    folders = [Path(os.getenv("DEJAVU_DIR", ".")), Path("/usr/share/fonts/truetype/dejavu"), Path("/Library/Fonts")]
    for label, font in {"body": "Sans", "bold": "Sans-Bold", "serif": "Serif", "mono": "SansMono"}.items():
        file = f"DejaVu{font}.ttf"
        source = next((root / file for root in folders if (root / file).is_file()), None)
        if source is None:
            raise ValueError("Set DEJAVU_DIR to the folder containing " + file)
        pdfmetrics.registerFont(TTFont(label, str(source)))


class Guide:
    def __init__(self, filename: Path):
        fonts()
        self.c = canvas.Canvas(str(filename), pagesize=(W, H), invariant=1, pageCompression=1)
        self.c.setTitle("Can an AI agent defend the right engineering decision?")
        self.c.setAuthor("Amin Amooie")
        self.c.setCreator("Engineering Agent Evals")
        self.c.setSubject("Checking scientific evidence in reservoir flow and heat transfer")

    def write(self, x, y, text, size=10.4, face="body", color=INK, align="left", width=526):
        length = pdfmetrics.stringWidth(text, face, size)
        start = x if align == "left" else x - length if align == "right" else x - length / 2
        if start < 16 or start + length > W - 16 or length > width + 0.1 or y > H - 15:
            raise ValueError((text, length, width))
        self.c.setFillColor(HexColor(color))
        self.c.setFont(face, size)
        self.c.drawString(start, H - y, text)

    def para(self, x, y, text, width=526, rows=3, size=10.4, leading=15, color=INK):
        lines = []
        for w in text.split():
            if not lines or pdfmetrics.stringWidth(lines[-1] + " " + w, "body", size) > width:
                lines.append(w)
            else:
                lines[-1] += " " + w
        if len(lines) > rows:
            raise ValueError((rows, lines))
        for j, row in enumerate(lines):
            self.write(x, y + j * leading, row, size, "body", color, width=width)

    def line(self, x, y, b, d, color=RULE, width=0.7):
        self.c.setStrokeColor(HexColor(color))
        self.c.setLineWidth(width)
        self.c.line(x, H - y, b, H - d)

    def box(self, x, y, w, h, color):
        self.c.setFillColor(HexColor(color))
        self.c.rect(x, H - y - h, w, h, fill=1, stroke=0)

    def dot(self, x, y, r, color):
        self.c.setFillColor(HexColor(color))
        self.c.circle(x, H - y, r, stroke=0, fill=1)

    def header(self, number, name):
        self.write(43, 37, "ENGINEERING AGENT EVALS", 9.2, "bold", GREEN)
        self.write(569, 37, f"0{number}   /   {name}", 9.2, "mono", MUTED, "right")
        self.line(43, 48, 569, 48, INK)
        self.line(43, 746, 569, 746)
        self.write(43, 765, "Amin Amooie", 9.5, "bold")
        self.write(569, 765, f"Synthetic systems    /    {number} of 2", 8.8, "body", MUTED, "right")

    def flow(self, observations, well):
        self.header(1, "RESERVOIR FLOW")
        self.write(43, 91, "The answer was right.", 31, "serif")
        self.write(43, 129, "Can you trust the calculation?", 29, "serif")
        self.para(
            43,
            158,
            "An operator wants to withdraw fluid from the last of seven connected cells of rock. "
            "The pressure drop must stay within 13.815 bar. The simulation predicts 11.902 bar, "
            "and the total fluid balance checks out. Would you accept it?",
            rows=3,
            size=11.3,
            leading=16,
        )
        self.write(43, 221, "R2.2   /   ORIGINAL PRESSURE CHANGE AFTER 4.99 DAYS", 9, "bold", GREEN)
        self.write(569, 221, "bar", 10, "mono", MUTED, "right")
        for i, v in enumerate(well["initial"]["y"][-1]):
            x = 43 + 75.5 * i
            self.box(x, 233, 73, 48, LIGHT if v >= 0 else PEACH)
            self.write(x + 36.5, 249, f"Cell {i + 1}", 8.8, "body", MUTED, "center")
            self.write(x + 36.5, 269, f"{v:+.2f}", 13, "mono", INK, "center")
        self.write(43, 302, "Inject in cell 1", 9.5, "bold", GREEN)
        self.write(569, 302, "Produce only from cell 7", 9.5, "bold", RUST, "right")
        self.para(
            43,
            329,
            "Check the cells separately. Cell 5 should have gained 31.30 m³ from the flow across its boundaries. "
            "Its stored volume fell by 38.09 m³. Cell 7 has nearly the opposite discrepancy. "
            "The simulator assigned 16% of the withdrawal to cell 5.",
            rows=3,
        )
        self.box(43, 379, 526, 78, LIGHT)
        self.write(56, 399, "One repair changes the margin", 13.25, "bold", GREEN)
        self.para(
            56,
            420,
            "Rebuilding the well schedule gives 13.603 bar. The independent solution gives "
            "13.622 bar. Both still meet the limit, but the true margin in this model is only "
            "0.192 bar, roughly a tenth of what the original simulation suggested.",
            width=499,
            size=10.2,
            leading=14,
        )
        self.write(43, 495, "Could an AI agent catch the problem?", 19.7, "serif")
        self.para(
            43,
            518,
            "Opus 5.5 received 40 systems in four workflows, using Python or specialist tools, "
            "each with or without advice. It could intervene once. All 160 final verdicts were right.",
            rows=2,
        )
        self.write(43, 562, "Starting calculation", 9.5, "bold", MUTED)
        self.write(377, 562, "Systems", 9.5, "bold", MUTED, "right")
        self.write(569, 562, "Complete investigations", 9.5, "bold", MUTED, "right")
        for k, (kind, title) in enumerate(
            [("sound", "Already adequate"), ("same", "Defective, correct verdict"), ("flip", "Defective, wrong verdict")]
        ):
            group = [q for q in observations if q["group"] == kind]
            passed = sum(r["complete"] for q in group for r in q["records"])
            y = 585 + 24 * k
            if kind == "same":
                self.box(43, y - 16, 526, 24, LIGHT)
            self.line(43, y - 16, 569, y - 16)
            face = "bold" if kind == "same" else "body"
            self.write(50, y, title, 10, face)
            self.write(377, y, str(len(group)), 10, face, INK, "right")
            self.write(563, y, f"{passed} of {4 * len(group)}", 10, face, GREEN, "right")
        self.line(43, 641, 569, 641)
        self.para(
            43,
            664,
            "The 90 repairs in the middle row improved the evidence while preserving the verdict. "
            "The other two sessions kept pressures that narrowly missed the local balance check. "
            "These are matched observations on 23 selected systems, grouped after the study.",
            rows=3,
        )
        self.write(43, 728, "Trace the evidence in lab/index.html and extension/data/2c-main-sessions.csv", 8.8, "mono", MUTED)
        self.c.showPage()

    def heat(self, trace, frame):
        self.header(2, "HEAT TRANSFER")
        self.write(43, 92, "The heating time looked right.", 27, "serif")
        self.write(43, 126, "The curve was impossible.", 27, "serif")
        self.para(
            43,
            155,
            "Heat the front of a slab with a short pulse. The temperature at the back should rise smoothly. "
            "How long it takes to reach half the final rise tells us how quickly heat spreads.",
            rows=3,
            size=11.15,
            leading=16,
        )
        self.write(43, 212, "The reported curve", 12, "bold")
        self.write(319, 212, "Between the samples", 12, "bold")
        self.write(43, 230, "41 returned temperatures", 9.4, "body", MUTED)
        self.write(319, 230, "17 reconstructed solver steps", 9.4, "body", MUTED)
        for side in [0, 1]:
            left, right = 78 + 273 * side, 290 + 273 * side
            low, high = (0, 1.5) if not side else (0.25, 0.75)

            def plot(labels, values, ref, axis, left=left, right=right, low=low, high=high, side=side):
                def y(v):
                    return 365 - (v - low) * 116 / (high - low)

                for v in labels:
                    height = y(v)
                    self.line(left, height, right, height)
                    self.write(left - 6, height + 3, f"{100 * v:.0f}%", 8.5, "mono", MUTED, "right")
                for series, color, weight in [(values, RUST, 1.15), (ref, GREEN, 1.9)]:
                    xx = [left + (right - left) * i / (len(series) - 1) for i in range(len(series))]
                    for i, v in enumerate(series):
                        if i:
                            self.line(xx[i - 1], y(series[i - 1]), xx[i], y(v), color, weight)
                        if color == RUST:
                            self.dot(xx[i], y(v), 1.8 if side else 1.25, color)
                for i, label in enumerate(axis):
                    self.write(left + (right - left) * i / (len(axis) - 1), 382, label, 8.6, "mono", MUTED, "center")

            if side:
                plot(
                    [0.3, 0.5, 0.7],
                    [row[-1] for row in frame["original"]],
                    [row[-1] for row in frame["reference"]],
                    ["1769", "1777", "1785"],
                )
            else:
                plot([0, 0.5, 1, 1.5], trace["curve"]["rise"], trace["physical"], ["0 s", "0.5 s", "1 s", "1.5 s"])
        self.line(43, 406, 61, 406, RUST, 1.55)
        self.dot(52, 406, 2, RUST)
        self.write(67, 409, "Explicit simulation", 8.8)
        self.line(188, 406, 206, 406, GREEN, 1.9)
        self.write(212, 409, "Physical reference", 8.8)
        self.write(569, 409, "100% = expected final rise", 8.8, "body", MUTED, "right")
        self.para(
            43,
            437,
            "The solver jumped from 31.04% to 68.91% in a single step. It timed half of its own inflated peak, "
            "a threshold of 68.9%. The high readings were inflated by almost the same factor, so the time was off by only 0.01%. "
            "The two reported times differed by 0.04 milliseconds.",
            rows=3,
        )
        self.para(
            43,
            496,
            "The agent noticed the oscillation but cited the time. The original grader accepted it. "
            "In nine other runs, Opus discarded every affected calculation. Of the plotted curves, only the 41 samples "
            "went to the agent. The close-up is a later numerical reconstruction.",
            rows=3,
        )
        self.line(43, 543, 569, 543, INK)
        self.write(43, 576, "What should an evaluation check?", 20, "serif")
        self.para(
            43,
            602,
            "Recompute the physics, inspect the history, trace the stated value to a current calculation "
            "and check that the decision follows from it. Then ask if the intervention was needed. "
            "Each check can change what a correct answer means.",
            rows=3,
        )
        self.para(
            43,
            661,
            "In the four-workflow study, advice accompanied 80 of 80 complete investigations versus "
            "77 of 80 without advice. The registered comparison was inconclusive (p = 0.25). "
            "The evidence establishes what the evaluator can detect. The benefit of advice remains open.",
            rows=3,
        )
        self.write(43, 728, "Inspect S-136 in lab/trace.html or read REPORT.md, Table 1. Recompute with python -m lab.", 8.8, "mono", MUTED)
        self.c.showPage()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    path = parser.parse_args().output
    if path.exists() or path.suffix != ".pdf":
        parser.error("Choose a new PDF path")
    compute.verify()
    data = compute.derive()

    def load(name):
        return json.loads(data[name].split("=", 1)[1].strip()[:-1])

    guide = Guide(path)
    lessons = load("lesson-data.js")
    guide.flow(load("cases.js")["trials"], lessons["R2.2"])
    guide.heat(load("trace-data.js"), lessons["flash"])
    guide.c.save()


if __name__ == "__main__":
    main()
