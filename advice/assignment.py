"""Public assignment records for the randomization exercise. Never alter an observation."""

from __future__ import annotations

import csv
from collections import Counter
from pathlib import Path

from extension.curves import Row, require
from extension.effects import exact_tail
from extension.models import TRIAL
from lab.compare import STRATA

HERE = Path(__file__).resolve().parent
FILES = {
    "2C": HERE.parent / "extension/data/2c-main-sessions.csv",
    "2D": HERE / "data/main-sessions.csv",
    "2E": HERE / "data/allowance/main-sessions.csv",
    "2G": HERE / "data/confirmation/main-sessions.csv",
}


def assignments(code: str, rows: list[TRIAL]) -> Row:
    """Recover each independent orientation and its contribution from the recorded slot order."""
    require(code in FILES, "unknown experiment")
    n = 40 if code in ("2C", "2E") else 120
    primary = [r for r in rows if r["repeat"] == "0"]
    index = {(r["stratum"], int(r["index"]), r["arm"]): r for r in primary}
    require(len(index) == len(primary) == 4 * n, "initial sample")
    numbers = {s: f"{j:03d}" for j, s in enumerate(dict.fromkeys(r["system"] for r in primary), 1)}
    require(len(numbers) == n, "unmatched system")
    comparisons = [("python", "python_advice"), ("tools", "tools_advice")]
    if code == "2G":
        comparisons = comparisons[:1]
    if code == "2E":
        comparisons = [("python", "python_long"), ("python_advice", "python_long_advice")]
    groups = []
    for s, i in sorted({(s, i) for s, i, _ in index if i % 2 == 0}):
        for low, high in comparisons:
            a, b, c, d = [index[s, j, k] for j in (i, i + 1) for k in (low, high)]
            require(a["slot"] == d["slot"] != b["slot"] == c["slot"], "allocation")
            require(a["system"] == b["system"] != c["system"] == d["system"], "unmatched keys")
            require(all(r["complete"] in ("0", "1") for r in (a, b, c, d)), "binary grade")
            labels = [STRATA[s] + "." + str(j + 1) for j in (i, i + 1)] if code == "2C" else [numbers[r["system"]] for r in (a, c)]
            scores = [int(r["complete"]) for r in (a, b, c, d)]
            groups.append(dict(labels=labels, arms=[low, high], slots=[int(a["slot"]), int(b["slot"])], scores=scores, stratum=s))
    require(len(groups) * 2 == n * len(comparisons), "group count")
    values = [b - a + d - c for a, b, c, d in (g["scores"] for g in groups)]
    # Count in integers and send exact multiplicities to JavaScript as decimal strings.
    mass = Counter({0: 1})
    for change in values:
        if change:
            mass = Counter({x + change: v for x, v in mass.items()}) + Counter({x - change: v for x, v in mass.items()})
    total = sum(mass.values())
    tails = sum(amount for x, amount in mass.items() if abs(x) >= abs(sum(values)))
    require(tails / total == exact_tail(values), "tail check")
    return dict(
        groups=groups,
        delta=sum(values),
        nonzero=sum(x != 0 for x in values),
        p=tails / total,
        tail=str(tails),
        total=str(total),
        mass=[[x, str(amount)] for x, amount in sorted(mass.items())],
    )


def read(code: str) -> Row:
    with FILES[code].open(encoding="utf-8", newline="") as f:
        return assignments(code, list(csv.DictReader(f)))
