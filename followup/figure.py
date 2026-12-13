"""A compact GitHub figure. Render the min/max envelope of full steps, never a smoothed trace."""

from __future__ import annotations

from collections.abc import Iterable
from itertools import pairwise

import numpy as np

from checked_flash.guard import Reading

from .compare import error


def figure(first: Reading, split: Reading) -> str:
    """A time bin preserves both extremes even when alternating samples alias on a small screen."""
    width, top, height, bins = 434, 110, 178, 217
    end = first.run.fo[-1] / first.scale
    peak = first.output["peak_rise"]

    def x(j: int) -> float:
        return 67 + width * j / bins

    def y(v: float) -> float:
        return top + (1.5 - v) * height / 1.5

    def bounds(r: Reading) -> list[tuple[float, float]]:
        groups = np.searchsorted(r.run.fo, np.linspace(0, r.run.fo[-1], bins + 1))
        groups[-1] = len(r.run.fo)
        return [(float(part.min()), float(part.max())) for part in (r.run.rear[a:b] for a, b in pairwise(groups))]

    raw = bounds(first)
    new = bounds(split)

    def points(data: Iterable[tuple[float, float]]) -> str:
        return " ".join(f"{a:.1f},{b:.1f}" for a, b in data)

    high = [(x(i) + 1, y(v)) for i, (_, v) in enumerate(raw)]
    low = [(x(i) + 1, y(v)) for i, (v, _) in enumerate(raw)]
    solution = [(x(i) + 1, y((a + b) / 2)) for i, (a, b) in enumerate(new)]
    grid = ""
    for value in (0, 0.5, 1, 1.5):
        grid += f'<path d="M67 {y(value):.2f} h434" stroke="#bdcdd0"/>'
        grid += f'<text x="54" y="{y(value) + 6:.2f}" text-anchor="end">{value:g}</text>'
    for j in range(4):
        grid += f'<text x="{67 + width * j / 3:.2f}" y="313" text-anchor="middle">{end * j / 3:g}</text>'
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 540 432" width="540" height="432" role="img" aria-labelledby="t d">
<title id="t">A scalar can pass while the temperature oscillates</title>
<desc id="d">The orange band spans the original minimum and maximum in each time bin.
The teal line connects the midranges after splitting one step. Normalized temperature approaches one.</desc>
<rect width="540" height="432" rx="16" fill="#f4f8f8"/>
<g font-family="Arial, Helvetica, sans-serif" font-size="18" fill="#153648">
<text x="23" y="35" font-size="23" font-weight="bold">One extra step damps the oscillation</text>
<text x="23" y="64" fill="#924013">Original range</text><path d="M165 58 h32" stroke="#c66624" stroke-width="10"/>
<text x="245" y="64" fill="#03635b">Split step</text><path d="M343 58 h35" stroke="#01665e" stroke-width="5"/>
<text x="67" y="91">Rise / final temperature rise</text>
{grid}
<polygon points="{points(high + low[::-1])}" fill="#f5c59e"/>
<polyline points="{points(high)}" fill="none" stroke="#a94309" stroke-width="1.8"/>
<polyline points="{points(low)}" fill="none" stroke="#a94309" stroke-width="1.8"/>
<polyline points="{points(solution)}" fill="none" stroke="#00695f" stroke-width="4"/>
<text x="322" y="157" fill="#82340c">Peak {peak:.3f}</text>
<text x="285" y="339" text-anchor="middle">Time (s)</text>
<path d="M22 353 H518" stroke="#bdcdd0"/>
<text x="23" y="380">Max. error as a fraction of the plateau</text>
<text x="23" y="411" font-size="23" font-weight="bold" fill="#924013">{error(first):.2%}</text>
<text x="135" y="411" font-size="23" font-weight="bold" fill="#00695f">to {error(split):.3%}</text>
<text x="511" y="410" text-anchor="end">{first.steps:,} to {split.steps:,} steps</text>
</g></svg>
"""
