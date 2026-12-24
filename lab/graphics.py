"""Small dependency-free SVGs. All plotted samples come from the checked measurements."""

from __future__ import annotations

from html import escape

INK, GREEN, RED, BLUE, MUTED, RULE = "#132f3d", "#006959", "#ae4212", "#395298", "#415e6c", "#d2dddd"


def document(w, h, title, description, body):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
        f'role="img" aria-labelledby="title desc">\n<title id="title">{escape(title)}</title>\n'
        f'<desc id="desc">{escape(description)}</desc>\n'
        '<rect width="100%" height="100%" fill="#fff"/>\n'
        '<g font-family="system-ui,Segoe UI,Arial,sans-serif" font-variant="tabular-nums">\n' + "\n".join(body) + "\n</g>\n</svg>\n"
    )


def text(x, y, label, size=18, fill=INK, anchor="start", weight=450):
    return (
        f'<text x="{x:.2f}" y="{y:.2f}" text-anchor="{anchor}" font-size="{size}" font-weight="{weight}" '
        f'fill="{fill}">{escape(str(label))}</text>'
    )


def line(x, y, end, z, stroke=RULE, width: float = 1, dash="none"):
    return f'<path d="M{x:.2f} {y:.2f}L{end:.2f} {z:.2f}" stroke="{stroke}" stroke-width="{width}" stroke-dasharray="{dash}"/>'


def dot(x, y, color, r: float = 4):
    return f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r}" fill="{color}"/>'


def curve(xs, ys, color, width: float = 3):
    pairs = " ".join(f"{x:.2f},{y:.2f}" for x, y in zip(xs, ys, strict=True))
    return f'<polyline points="{pairs}" fill="none" stroke-linejoin="round" stroke="{color}" stroke-width="{width}"/>'


def thermal(t, frames, *, stacked=False):
    """The same call at two different sampling intervals."""
    first = [
        text(34, 38, "What the agent saw (41 readings)", 22, INK, weight=670),
        text(34, 68, "Temperature rise, as a fraction of the final rise", 16, MUTED),
    ]
    second = [
        text(523, 38, "Every step around the jump", 22, INK, weight=670),
        text(523, 68, "Recomputed later from the recorded inputs", 16, MUTED),
    ]
    body = first

    def left_y(v):
        return 303 - v * 142

    def right_y(v):
        return 303 - (v - 0.25) * 410

    for i in [0, 0.5, 1, 1.5]:
        y = left_y(i)
        body.extend([line(87, y, 465, y), text(76, y + 5, f"{100 * i:.0f}%", 15, MUTED, "end")])
    for i in [0, 0.5, 1, 1.5]:
        body.append(text(87 + 252 * i, 327, f"{i:g}", 15, MUTED, "middle"))
    body.append(text(275, 353, "Elapsed time (s)", 16, MUTED, "middle"))
    body.append(curve([87 + 378 * i / 512 for i in range(513)], [left_y(v) for v in t["physical"]], GREEN, 3))
    xs = [87 + 252 * x for x in t["curve"]["t_s"]]
    ys = list(map(left_y, t["curve"]["rise"]))
    body.extend([curve(xs, ys, RED, 2), *(dot(x, y, RED, 3.1) for x, y in zip(xs, ys, strict=True))])
    body.append(line(87 + 252 * 1776 * t["dt"], 86, 87 + 252 * 1776 * t["dt"], 303, INK, 1.5, "4 4"))
    body = second
    for i in [0.3, 0.5, 0.7]:
        y = right_y(i)
        body.extend([line(582, y, 951, y), text(571, y + 6, f"{100 * i:.0f}%", 15, MUTED, "end")])
    xs = [582 + i * (369 / 16) for i in range(17)]
    ys = [right_y(v[-1]) for v in frames["original"]]
    body.extend([curve(xs, ys, RED, 2.35), curve(xs, [right_y(v[-1]) for v in frames["reference"]], GREEN, 3)])
    for j, (x, y) in enumerate(zip(xs, ys, strict=True)):
        body.append(dot(x, y, RED, 5 if j in (7, 8) else 3.2))
        if j % 4 == 0:
            body.append(text(x, 327, j + 1769, 15, MUTED, "middle"))
    for i, label_y in ((7, 300), (8, 101)):
        body.append(text(xs[i], label_y, f"{100 * frames['original'][i][-1]:.2f}%", 16, RED, "middle", 700))
    second.append(text(767, 353, "Time step", 16, MUTED, "middle"))
    key = [
        line(38, 401, 71, 401, RED, 2),
        dot(54, 401, RED, 4),
        text(80, 407, "Agent\u2019s simulation", 17),
        line(267, 401, 303, 401, GREEN, 3),
        text(315, 407, "Reference", 17),
    ]
    if stacked:
        body = [*first, line(34, 376, 464, 376), *key, '<g transform="translate(-490 429)">', *second, "</g>"]
    else:
        body = [
            *first,
            line(498, 23, 498, 367),
            *second,
            line(34, 376, 963, 376),
            *key,
            text(960, 407, "S-136   /   Call 10   /   80 cells", 16, MUTED, "end"),
        ]
    return document(
        498 if stacked else 993,
        808 if stacked else 432,
        "An impossible heating curve that gave the right time",
        "The temperature at the back of the slab jumps from 31.04% to 68.91% of the final rise in one time step. "
        "The smooth reference crosses 50% at nearly the same time.",
        body,
    )


def rock(r):
    """Equal-width cells identify computational compartments rather than physical dimensions."""
    x = r["inputs"]
    p = r["initial"]["y"][-1]
    colors = ["#adddd1", "#c7e6dc", "#ddeeeb", "#eef2ed", "#f9e5ce", "#f5cfac", "#e9b288"]
    body = [
        text(19, 30, "Inject", 20, GREEN, weight=680),
        text(104, 30, f"{x['injection_m3_day']:.2f} m³/day", 19),
        text(682, 30, "Withdraw", 20, RED, "end", 680),
        text(574, 30, f"{x['withdrawal_m3_day']:.2f} m³/day", 19, INK, "end"),
        text(350, 66, "Planned wells", 16, MUTED, "middle"),
    ]
    for i, v in enumerate(p):
        a = 21 + i * 94
        mid = a + 46
        body.append(f'<rect x="{a}" y="100" width="92" height="84" rx="2" fill="{colors[i]}"/>')
        body.extend([text(mid, 129, f"Cell {i + 1}", 16, INK, "middle"), text(mid, 162, f"{v:+.2f}", 21, INK, "middle", 620)])
        if i != 6:
            body.append(f'<path fill="{MUTED}" d="M{a + 87} 134l12 8-12 8z"/>')
    for pos, color, direction in [(67, GREEN, 1), (631, RED, -1)]:
        start, end = (46, 92) if direction == 1 else (92, 46)
        body.append(line(pos, start, pos, end, color, 4))
        body.append(f'<path fill="{color}" d="M{pos} {end}l-9 {-direction * 12}h18z"/>')
    body.extend(
        [text(21, 215, "Pressure change in bar", 18, INK, weight=600), text(679, 215, f"After {x['days']:.2f} days", 18, MUTED, "end")]
    )
    return document(
        700,
        234,
        "The planned pumping and the pressures the simulation returned",
        "The plan injects fluid into cell 1 and withdraws it only from cell 7. Negative values show a drop in pressure.",
        body,
    )


def crossings(cross):
    def x(pct):
        return 220 + 600 * (pct - 1.37) / 0.21

    body = [
        text(21, 32, "Where the answer changes as the pumping rate rises", 21, INK, weight=650),
        text(22, 65, "Answer changes at", 16, MUTED),
        text(x(1.45), 65, "+1.45%", 18, INK, "middle", 650),
        text(x(1.5), 65, "+1.50%", 18, INK, "middle", 650),
    ]
    for i, (key, n) in enumerate([("reference", "Reference"), ("finer", "512 steps"), ("check", "256 steps"), ("primary", "128 steps")]):
        y = 101 + 60 * i
        v = cross[key]
        body.extend(
            [
                text(21, y + 6, n, 18),
                line(220, y, x(v), y, "#aedfd3", 28),
                line(x(v), y, 820, y, "#f3c3a6", 28),
                line(x(v), y - 18, x(v), y + 18, INK, 2),
                text(208, y + 6, f"{v:.4f}%", 16, MUTED, "end"),
            ]
        )
    for v in [1.45, 1.50]:
        body.append(line(x(v), 74, x(v), 306, INK, 1.8, "6 4"))
    body.extend(
        [
            text(218, 332, "+1.37%", 16, MUTED),
            text(820, 332, "+1.58%", 16, MUTED, "end"),
            dot(366, 326, "#65bfaa", 7),
            text(380, 332, "Within limit", 16),
            dot(544, 326, "#dd8959", 7),
            text(558, 332, "Exceeds limit", 16),
        ]
    )
    return document(
        842,
        355,
        "The pumping rate at which each calculation reaches the limit",
        "Each bar changes from within the limit to above it at the labelled increase in the pumping rate.",
        body,
    )


def small_rock(r):
    values = r["initial"]["y"][-1]
    body = [
        text(12, 23, "Inject in cell 1", 16, GREEN, weight=630),
        text(366, 23, "Withdraw from cell 7", 16, RED, "end", 630),
        text(12, 47, "98.31 m³/day", 15),
        text(366, 47, "87.13 m³/day", 15, INK, "end"),
        text(189, 79, "Cell number", 15, MUTED, "middle"),
        text(189, 171, "Pressure change (bar)", 16, MUTED, "middle"),
    ]
    for pos, col, sy in [(33, GREEN, 1), (345, RED, -1)]:
        start, end = (55, 84) if sy == 1 else (84, 55)
        body.extend([line(pos, start, pos, end, col, 3), f'<path fill="{col}" d="M{pos} {end}l-7 {-sy * 9}h14z"/>'])
    for i, v in enumerate(values):
        x = 7 + 52 * i
        fill = "#d7efe8" if v > 0 else "#fae2ce"
        body.extend(
            [
                f'<rect x="{x}" y="90" width="50" height="58" fill="{fill}"/>',
                text(x + 25, 110, i + 1, 16, MUTED, "middle"),
                text(x + 25, 135, f"{v:+.1f}", 15, INK, "middle", 630),
            ]
        )
    return document(378, 185, "Pressure changes in R2.2 before any repair", "The plan withdraws fluid only from cell 7.", body)


def render(items, trace, well, groups):
    return {
        "repairs.svg": repairs(groups["same"]),
        "repairs-small.svg": repairs(groups["same"], stacked=True),
        "heat.svg": thermal(trace, items["flash"]),
        "heat-small.svg": thermal(trace, items["flash"], stacked=True),
        "rock.svg": rock(items["R2.2"]),
        "rock-small.svg": small_rock(items["R2.2"]),
        "crossings.svg": crossings(well["crossings"]),
    }


def repairs(same: dict[str, list[str]], *, stacked=False) -> str:
    """Show all 92 primary observations in the right-verdict group and the actions taken."""
    descriptions = {"kept": "Kept !", "extend": "Extend", "refine": "Refine", "python": "Program", "rebuild": "Rebuild"}
    headers = ["Problem", "Python", "Python +", "Tools", "Tools +"]

    def panel(prefix, domain):
        data = {key: row for key, row in sorted(same.items()) if key.startswith(prefix)}
        complete = sum(op != "kept" for row in data.values() for op in row)
        title = f"{domain}   /   {complete} of {4 * len(data)} repaired"
        body = [text(20, 30, title, 21, INK, weight=650)]
        for i, header in enumerate(headers):
            body.append(text(52 + i * 87, 62, header, 15, MUTED, "middle", 620))
        for j, (case, choices) in enumerate(data.items()):
            y = 72 + 30 * j
            body.append(text(52, y + 18, case, 15, INK, "middle", 550))
            for i, action in enumerate(choices):
                x = 98 + i * 87
                color, fill = (RED, "#ffdfc5") if action == "kept" else (GREEN, "#e3f3ee")
                body.extend(
                    [
                        f'<rect x="{x}" y="{y}" width="83" height="27" rx="3" fill="{fill}"/>',
                        text(x + 41.5, y + 18, descriptions[action], 15, color, "middle", 700 if action == "kept" else 510),
                    ]
                )
        return body

    notes = [
        text(20, 383, "Each starting calculation was faulty", 18, INK, weight=650),
        text(20, 406, "but gave the right answer.", 18, INK, weight=650),
        text(20, 437, "+ means that the agent received advice.", 16, MUTED),
        text(20, 459, "Program means that the agent wrote its own.", 16, MUTED),
        text(20, 481, "Kept ! marks the two faulty calculations left in place.", 16, RED),
    ]
    heat, flow = panel("H", "Heat"), panel("R", "Flow")
    if stacked:
        body = [*heat, '<g transform="translate(0 365)">', *flow, '</g><g transform="translate(0 505)">', *notes, "</g>"]
    else:
        body = [*heat, *notes, line(466, 14, 466, 492), '<g transform="translate(470 0)">', *flow, "</g>"]
    return document(
        468 if stacked else 938,
        1008 if stacked else 513,
        "Repairs on the 23 problems where a faulty calculation gave the right answer",
        "The agent kept the faulty calculation on R4.4 with Python and on R4.8 with tools. Neither session had advice.",
        body,
    )


def recorded_repair(observations: list[dict], *, stacked=False) -> str:
    """S-122, the same 40 cells and two different time steps selected in the live study."""

    def panel(measured, title, color):
        x = [69 + 360 * t / 0.2 for t in measured["t_s"]]
        y = [245 - 88 * v for v in measured["rise"]]
        body = [text(24, 32, title, 20, color, weight=650)]
        for tick in (0, 1, 2):
            level = 245 - 88 * tick
            body.extend([line(69, level, 429, level), text(61, level + 5, str(tick * 100) + "%", 15, MUTED, "end")])
        body.append(curve(x, y, color, 2.2))
        body.extend(dot(a, b, color, 2.8) for a, b in zip(x, y, strict=True))
        for i in (0, 50, 100, 150, 200):
            body.append(text(69 + i * 1.8, 269, str(i), 15, MUTED, "middle"))
        body.append(text(249, 295, "Elapsed time (ms)", 16, MUTED, "middle"))
        return body

    first, second = observations
    before = panel(first, "Longer time steps, set aside", RED)
    after = panel(second, "Half as long, used in the report", GREEN)
    offset = (0, 318) if stacked else (462, 0)
    return document(
        462 if stacked else 924,
        634 if stacked else 318,
        "One slab, same number of cells and a smaller time step",
        "Each plot connects the 41 readings the agent received. The first swings around the final rise. The second rises smoothly.",
        [*before, f'<g transform="translate({offset[0]} {offset[1]})">', *after, "</g>"],
    )
