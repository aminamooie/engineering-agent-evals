"""Generate the repository's diagrams directly from the worked example and solver sweep."""

from __future__ import annotations

import argparse
import json
from html import escape

from engrecovery import run
from engrecovery.cases import worked_example
from engrecovery.policies import routine

from .explorer import HERE, reservoir


def draw(narrow: bool, dark: bool) -> str:
    f = reservoir()
    sweep = json.loads((HERE / "schedules.json").read_text())
    initial = run(worked_example(), "plain", routine)
    fixed = run(worked_example(), "advice", routine)
    if initial.result()["decision_correct"] or not fixed.result()["recovered"]:
        raise ValueError("the schedule no longer produces a decision reversal")
    wrong = f["rows"]["neighbor"]
    original = wrong["value"]
    repaired = f["rows"]["specified"]["value"]
    limit = f["limit"]
    part = int(wrong["worst"])
    width, height = (354, 427) if narrow else (914, 363)
    bg, ink, muted, divider, good, soft, bad, warning = (
        ("#14272d", "#eff5f2", "#bfd0d2", "#355059", "#83e1c6", "#19463e", "#ffb088", "#493226")
        if dark
        else ("#f6f7f3", "#102f35", "#405b60", "#d5e0db", "#006957", "#dcefe6", "#a33d17", "#fce8d9")
    )
    title = "One well schedule, two decisions"
    description = (
        f"The field total balances. Taking {part}% of the volume from cell 6 instead of cell 7 gives "
        f"{original:.2f} bar, below a {limit:.3f} bar limit. Restoring the correct schedule gives {repaired:.2f} bar, over the limit. "
        f"The independent solution gives {f['reference']:.2f} bar. Synthetic solver example."
    )
    pieces = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" '
        'role="img" aria-labelledby="title desc">',
        f'<title id="title">{title}</title><desc id="desc">{description}</desc>',
        '<style>text{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Arial,sans-serif;font-variant-numeric:tabular-nums}</style>',
    ]

    def rect(x: float, y: float, w: float, h: float, color: str, r: int = 5) -> None:
        pieces.append(f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" rx="{r}" fill="{color}"/>')

    def line(x: float, y: float, x2: float, y2: float, color: str, weight: float = 1, dash: str = "none") -> None:
        pieces.append(f'<path d="M{x:.2f} {y:.2f} L{x2:.2f} {y2:.2f}" stroke="{color}" stroke-width="{weight}" stroke-dasharray="{dash}"/>')

    def text(x: float, y: float, s: str, size: int = 15, color: str = ink, weight: int = 500, anchor: str = "start") -> None:
        pieces.append(
            f'<text x="{x:.2f}" y="{y:.2f}" font-size="{size}" fill="{color}" font-weight="{weight}" '
            f'text-anchor="{anchor}">{escape(s)}</text>'
        )

    margin = 17 if narrow else 29
    rect(1, 1, width - 2, height - 2, bg, 12)
    text(margin, 27 if narrow else 33, "RESERVOIR FLOW    /    SYNTHETIC EXAMPLE", 12 if narrow else 14, good, 700)
    if narrow:
        text(margin, 58, "A well in the wrong cell", 23, ink, 670)
    else:
        text(margin, 72, "A well in the wrong cell can reverse the decision", 29, ink, 680)
    w = (width - 2 * margin) if narrow else 384
    origin = 100 if narrow else 142
    for i in range(7):
        x = margin + i * w / 7
        center = x + w / 14 - 1.5
        color = bad if i >= 5 else good if not i else muted
        rect(x, origin, w / 7 - 3, 37 if narrow else 44, warning if i >= 5 else soft if not i else line_color(dark))
        text(center, origin + (24 if narrow else 28), str(i + 1), 15 if narrow else 18, color, 700, "middle")
        if i < 6:
            line(x + w / 7 - 6, origin + 19, x + w / 7 + 3, origin + 19, muted, 1.4)
        if i >= 5 or not i:
            amount = f"{part if i == 5 else 100 - part}%" if i else "In"
            text(center, origin - 21, amount, 13 if narrow else 15, color, 650, "middle")
            line(center, origin - 16, center, origin - 3, color, 1.7)
            top = origin - 16 if i else origin - 3
            for slope in [-1, 1]:
                line(center, top, center + slope * 4, top + (5 if i else -5), color, 1.7)
    text(margin, origin + (57 if narrow else 67), "Injector", 13 if narrow else 15, muted)
    text(margin + w - 3, origin + (57 if narrow else 67), "Production split", 13 if narrow else 15, bad, 600, "end")
    if narrow:
        text(margin, 187, "The field balances. Cells 6 and 7 do not.", 15, ink, 600)
        line(margin, 201, width - margin, 201, divider)
        x0, y0, bar_w = margin, 230, width - 2 * margin
    else:
        text(margin, 253, "The field balances. Cells 6 and 7 do not.", 18, ink, 600)
        text(margin, 280, f"The model takes {part}% from the wrong place.", 16, muted)
        line(443, 100, 443, 286, divider)
        x0, y0, bar_w = 476, 117, 408
    text(x0, y0, "Pressure drop", 15 if narrow else 18, ink, 650)
    text(x0 + bar_w, y0, f"Limit  {limit:.3f} bar", 14 if narrow else 17, muted, 600, "end")
    for index, (name, val, color) in enumerate([("Imported", original, bad), ("Corrected", repaired, good)]):
        base = y0 + (32 if narrow else 40) + index * (52 if narrow else 59)
        text(x0, base, name, 14 if narrow else 16, ink, 600)
        text(x0 + bar_w, base, f"{val:.2f} bar  /  " + ("under" if val < limit else "over"), 14 if narrow else 16, color, 650, "end")
        y = base + 9
        rect(x0, y, bar_w, 10, divider, 3)
        rect(x0, y, bar_w * val / 22, 10, color, 3)
        cut = x0 + bar_w * limit / 22
        line(cut, y - 5, cut, y + 15, ink, 2)
    text(x0, y0 + (121 if narrow else 155), f"Independent solution   {f['reference']:.2f} bar", 14 if narrow else 16, muted)
    a = sweep["neighbor"]
    line(margin, height - (64 if narrow else 56), width - margin, height - (64 if narrow else 56), divider)
    if narrow:
        text(margin, height - 38, f"Checking each cell caught {a['flagged']['cells_each_step']}/{a['n']} errors.", 14, good, 650)
        text(margin, height - 16, f"The pressure decision changed in {a['flipped']} cases.", 14, muted)
    else:
        count = a["flagged"]["cells_each_step"]
        text(margin, height - 22, f"Cell checks caught {count} of {a['n']} misplaced withdrawals.", 17, good, 650)
        text(width - margin, height - 22, f"The decision changed in {a['flipped']} cases.", 17, muted, 550, "end")
    return "\n".join([*pieces, "</svg>", ""])


def line_color(dark: bool) -> str:
    return "#243b42" if dark else "#e5ebe7"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--check", action="store_true")
    options = parser.parse_args()
    for narrow in (False, True):
        for dark in (False, True):
            target = HERE / ("overview" + ("-small" if narrow else "") + ("-dark" if dark else "") + ".svg")
            data = draw(narrow, dark)
            if options.write:
                target.write_text(data)
            elif target.read_text() != data:
                raise ValueError(target.name + " differs from the worked example")
    print("All four repository diagrams match the calculations.")


if __name__ == "__main__":
    main()
