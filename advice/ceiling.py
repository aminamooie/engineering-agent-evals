"""Reconstruct the separate output-ceiling experiment from saved Python investigations."""

from __future__ import annotations

from collections import Counter

import numpy as np
from extension.audit import STRATA
from extension.curves import Row, require
from extension.effects import aggregate, exact_tail, paired
from extension.models import TRIAL

from .analysis import details
from .audit import E_ARMS


def estimates(rows: list[TRIAL]) -> Row:
    require(len(rows) == 160, "complete main sample only")
    index = {(r["stratum"], int(r["index"]), r["arm"]): r for r in rows}
    require(len(index) == 160, "duplicate trial")
    all_deltas = []
    rng = np.random.default_rng(770012)
    sums = np.zeros(20_000, dtype=int)
    for label, n in STRATA.items():
        pairs = []
        for i in range(0, n, 2):
            total = 0
            for suffix in ("", "_advice"):
                a, b, c, d = [index[label, j, arm + suffix] for j in (i, i + 1) for arm in ("python", "python_long")]
                require(a["slot"] == d["slot"] and b["slot"] == c["slot"] and a["expected"] != c["expected"], "pair orientation")
                delta = int(b["complete"]) + int(d["complete"]) - int(a["complete"]) - int(c["complete"])
                total += delta
                all_deltas.append(delta)
            pairs.append(total)
        sums += rng.choice(pairs, size=(20_000, len(pairs))).sum(axis=1)
    return dict(
        systems=40,
        additional_completions=sum(all_deltas),
        delta_points=100 * sum(all_deltas) / 80,
        nonzero=sum(x != 0 for x in all_deltas),
        two_sided_p=exact_tail(all_deltas),
        descriptive_range_points=np.quantile(sums * 1.25, [0.025, 0.975]).tolist(),
    )


def analyze(stage: str, rows: list[TRIAL]) -> Row:
    n = {"pilot": 4, "main": 40}[stage]
    require(Counter(r["arm"] for r in rows) == dict.fromkeys(E_ARMS, n) and all(r["repeat"] == "0" for r in rows), "trial size")
    arms = {a: [r for r in rows if r["arm"] == a] for a in E_ARMS}
    return dict(
        sessions=len(rows),
        original=len(rows),
        repeats=0,
        billed=aggregate(rows),
        arms={a: details(v) for a, v in arms.items()},
        inference=estimates(rows) if stage == "main" else None,
        comparisons={a: paired(arms[a.replace("python", "python_long")], arms[a]) for a in ("python", "python_advice")},
    )
