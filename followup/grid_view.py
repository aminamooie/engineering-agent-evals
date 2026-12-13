"""Render a static comparison for the README and a local drill-down from the same rows."""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from typing import Any

from .compare import HERE

TITLES = {"requested": "Requested", "shape": "Shape", "minimum": "Minimum grid", "agreement": "Agreement"}


def figure(stats: Mapping[str, dict[str, int]]) -> str:
    colors = ("#12715e", "#bd4e27", "#b5b6b1")
    parts = [
        """<svg xmlns="http://www.w3.org/2000/svg" width="840" height="406" viewBox="0 0 840 406" role="img" aria-labelledby="title desc">
<title id="title">What changed when the simulation tool checked the grid?</title>
<desc id="desc">Accuracy, bad returns, refusals and work across 120 synthetic requests. Data are provided in the adjacent table.</desc>
<rect width="840" height="406" rx="16" fill="#fcfaf5"/>
<g fill="#172a2b" font-family="system-ui, sans-serif">
<text x="26" y="43" font-size="26" font-weight="680">A smooth curve can still be wrong</text>
<text x="26" y="73" font-size="17">120 new inputs · 1% error limit at every time step</text>
<g font-size="15" fill="#344f4e">
<text x="26" y="115">Policy</text>
<text x="184" y="115">Within limit</text>
<text x="808" y="115" text-anchor="end">Node updates</text>
</g>"""
    ]
    for i, (key, title) in enumerate(TITLES.items()):
        s = stats[key]
        y = 150 + i * 48
        parts.append(f'<text x="26" y="{y}" font-size="18">{title}</text>')
        parts.append(f'<text x="242" y="{y}" text-anchor="end" font-size="20" font-weight="700">{s["accurate"]}</text>')
        x = 260.0
        for label, fill in zip(("accurate", "inaccurate", "withheld"), colors, strict=True):
            n = s[label]
            if n:
                width = 395 * n / s["inputs"]
                parts.append(f'<rect x="{x:.3f}" y="{y - 19}" width="{width:.3f}" height="24" fill="{fill}"/>')
                if label != "accurate":
                    ink = "#162f30" if label == "withheld" else "#fff"
                    parts.append(f'<text x="{x + width / 2:.3f}" y="{y - 1}" text-anchor="middle" font-size="16" fill="{ink}">{n}</text>')
                x += width
        parts.append(f'<text x="808" y="{y}" font-size="18" text-anchor="end">{s["node_updates"] / 1e6:.1f}M</text>')
    for x, fill, label in zip((26, 223, 472), colors, ("Within limit", "Outside limit", "Withheld"), strict=True):
        parts.append(f'<rect x="{x}" y="326" width="18" height="18" rx="3" fill="{fill}"/>')
        parts.append(f'<text x="{x + 27}" y="341" font-size="16">{label}</text>')
    parts.append("""<text x="26" y="380" font-size="15" fill="#425d59">Insulated slab · Work includes retries · No model was rerun</text>
</g></svg>""")
    return "\n".join(parts) + "\n"


def assets(rows: Sequence[Mapping[str, Any]], stats: dict[str, dict[str, dict[str, int]]]) -> dict[str, str]:
    example = next(r for r in rows if r["case"] == "trial-4-7-08")
    request = {"policy": "minimum", "n_cells": example["cells"]}
    for key in ("alpha_m2_s", "thickness_m", "dt_s", "pulse_s", "t_end_s"):
        request[key] = example[key]
    # Embed plain records for use on file:// without a server, fetch or package manager.
    fields = list(rows[0])
    data = json.dumps({"keys": fields, "rows": [[r[k] for k in fields] for r in rows]}, separators=(",", ":"), allow_nan=False).replace(
        "<", r"\u003c"
    )
    page = (HERE / "grid.template").read_text(encoding="utf-8")
    if page.count("<!--ROWS-->") != 1:
        raise ValueError("missing grid explorer data slot")
    return {
        "resolution.svg": figure(stats["fresh"]),
        "resolution.html": page.replace("<!--ROWS-->", data),
        "coarse.json": json.dumps(request, indent=2) + "\n",
    }
