"""Independent, blocked tests and paired descriptive summaries for Experiment 2C."""

from __future__ import annotations

from collections import Counter
from math import comb
from statistics import mean, median

import numpy as np

from .audit import GRADES, STRATA, TOOLS, seconds
from .curves import Row, require
from .models import TRIAL, holm

PATHS = ("python", "tools")
CONTRASTS = (("python_advice", "python"), ("tools_advice", "tools"), ("tools", "python"), ("tools_advice", "python_advice"))


def exact_tail(values: list[int]) -> float:
    """Sum binomial multiplicities by magnitude instead of iterating sign flips.

    There are at most 20 pairs per workflow. Within each pair, the sum of
    the two signed binary differences is zero, one or two in absolute value.
    All assignments to zeros have identical contributions and cancel.
    """
    require(all(abs(t) in (0, 1, 2) for t in values), "unexpected block magnitude")
    a, b = (sum(abs(t) == n for t in values) for n in (1, 2))
    score = abs(sum(values))
    favorable = sum(comb(a, i) * comb(b, j) for i in range(a + 1) for j in range(b + 1) if abs((2 * i - a) + 2 * (2 * j - b)) >= score)
    return favorable / 2 ** (a + b)


def estimates(rows: list[TRIAL]) -> Row:
    require(len(rows) == 160 and {r["repeat"] for r in rows} == {"0"}, "use all primary sessions exactly once")
    by_case = {(r["stratum"], int(r["index"]), r["arm"]): int(r["complete"]) for r in rows}
    require(len(by_case) == 160, "duplicate primary endpoint")
    blocks: dict[str, list[list[int]]] = {}
    for s, n in STRATA.items():
        blocks[s] = [
            [sum(by_case[s, k, path + "_advice"] - by_case[s, k, path] for k in (i, i + 1)) for path in PATHS] for i in range(0, n, 2)
        ]
    z = np.array([p for stratum in blocks.values() for p in stratum], dtype=int)
    raw = {path: exact_tail(z[:, i].tolist()) for i, path in enumerate(PATHS)}
    corrected = holm(raw)
    p = exact_tail(z.flatten().tolist())
    rng = np.random.default_rng(730019)
    samples = np.zeros((20000, 2), dtype=int)
    for pairs in blocks.values():
        n = len(pairs)
        which = rng.integers(n, size=(20000, n))
        for k, pair in enumerate(pairs):
            samples += np.count_nonzero(which == k, axis=1)[:, None] * np.array(pair)
    points = samples * (100 / 40)

    def span(x: np.ndarray) -> list[float]:
        return np.quantile(x, [0.025, 0.975]).tolist()

    return dict(
        systems=40,
        advice_difference_points=float(z.sum() * 1.25),
        delta_range_points=span(points.mean(axis=1)),
        two_sided_p=p,
        nonzero_orientations=int(np.count_nonzero(z)),
        interaction_tools_minus_python_points=float((z[:, 1] - z[:, 0]).sum() * 2.5),
        interaction_range=span(points[:, 1] - points[:, 0]),
        by_workflow={
            path: dict(
                raw_p=raw[path],
                holm_p=corrected[path],
                passes_gate=p <= 0.05 and corrected[path] <= 0.05,
                delta_range_points=span(points[:, i]),
            )
            for i, path in enumerate(PATHS)
        },
    )


def aggregate(rows: list[TRIAL]) -> Row:
    times = [v for r in rows if (v := seconds(r))]
    phases = {}
    for name in times[0] if times else []:
        values = [g[name] for g in times]
        phases[name] = dict(mean=mean(values), p50=median(values), p90=float(np.quantile(values, 0.9)))
    return dict(
        n=len(rows),
        **{k: sum(int(r[k]) for r in rows) for k in GRADES},
        offers=sum(bool(r["offered"]) for r in rows),
        tokens=sum(int(r["inputs"]) + int(r["outputs"]) for r in rows),
        messages=sum(int(r["turns"]) for r in rows),
        cost_usd=sum(int(r["cost_nano"]) for r in rows) / 1e9,
        times=dict(n=len(times), excluded=len(rows) - len(times), phases=phases),
    )


def paired(left: list[TRIAL], right: list[TRIAL]) -> Row:
    """Left minus right. Match by system, including for nonconsecutive repeats."""
    old = {r["system"]: r for r in right}
    require(len(old) == len(right) and set(old) == {r["system"] for r in left} and len(left) == len(right), "pair mismatch")
    differences: Counter[int] = Counter()
    cost, latency = [], []
    for a in left:
        b = old[a["system"]]
        differences[int(a["complete"]) - int(b["complete"])] += 1
        cost.append(int(a["cost_nano"]) - int(b["cost_nano"]))
        if a["elapsed_ok"] == b["elapsed_ok"] == "1":
            latency.append((int(a["decision_ns"]) - int(b["decision_ns"])) / 1e9)
    return dict(
        n=len(left),
        wins=differences[1],
        losses=differences[-1],
        ties=differences[0],
        delta_points=(differences[1] - differences[-1]) * 100 / len(left),
        timing_n=len(latency),
        median_difference_s=median(latency) if latency else None,
        mean_difference_s=mean(latency) if latency else None,
        faster=sum(v < 0 for v in latency),
        mean_delta_usd=mean(cost) / 1e9,
    )


def breakdown(rows: list[TRIAL]) -> Row:
    arms = {a: [r for r in rows if r["arm"] == a] for a in TOOLS}
    return dict(
        arms={a: aggregate(rr) for a, rr in arms.items()}, contrasts={f"{a} minus {b}": paired(arms[a], arms[b]) for a, b in CONTRASTS}
    )


def repeatability(main: list[TRIAL], repeats: list[TRIAL]) -> Row:
    initial = {(r["system"], r["arm"]): r for r in main}
    first = [initial[r["system"], r["arm"]] for r in repeats]

    def matches(key: str) -> int:
        return sum(a[key] == b[key] for a, b in zip(first, repeats, strict=True))

    return dict(
        n=len(repeats),
        same_action=matches("first"),
        same_grade=matches("complete"),
        same_verdict=matches("within_limit"),
        by_arm={arm: paired([r for r in repeats if r["arm"] == arm], [r for r in first if r["arm"] == arm]) for arm in TOOLS},
    )


def summary(rows: list[TRIAL], main: bool) -> Row:
    original = [r for r in rows if r["repeat"] == "0"]
    repeat = [r for r in rows if r["repeat"] == "1"]
    require((len(original), len(repeat)) == ((160, 32) if main else (16, 0)), "no estimates from a partial stage")
    result: Row = dict(sessions=len(rows), original=len(original), repeats=len(repeat), inference=None)
    for domain in ("combined", "heat", "flow"):
        result[domain] = breakdown([r for r in original if domain == "combined" or r["domain"] == domain])
    if main:
        result["stability"] = repeatability(original, repeat)
        result["inference"] = estimates(original)
    return result
