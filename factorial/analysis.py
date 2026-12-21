"""Matched analysis. No inference from the pilot, scripted controls, incomplete jobs or repeats."""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable
from statistics import mean, median
from typing import Any

import numpy as np

from engevals.prereg import holm
from engrecovery.contracts import Row

from .design import ARMS, STRATA, schedule
from .timing import PARTS

PATHS = ("python", "tools")
METRICS = (
    "complete",
    "supported",
    "correct",
    "answered",
    "physical",
    "extra",
    "first_repair",
    "recovered",
    "exact",
    "consistent",
    "transfer_lost",
    "changed",
    "unsupported_correct",
    "incorrect",
    "initial_ok",
)
PAIRS = (("python_advice", "python"), ("tools_advice", "tools"), ("tools", "python"), ("tools_advice", "python_advice"))


def tail(deltas: Iterable[int]) -> float:
    """Two-sided distribution of a sum when each randomized pair orientation can flip."""
    counts = Counter({0: 1})
    actual = 0
    for value in deltas:
        actual += value
        if value:
            newer: Counter[int] = Counter()
            for total, ways in counts.items():
                newer[total + value] += ways
                newer[total - value] += ways
            counts = newer
    return sum(ways for value, ways in counts.items() if abs(value) >= abs(actual)) / sum(counts.values())


def seconds(row: Row) -> dict[str, float]:
    t = row["timing"]
    if t["resumed"] or t["clock_flag"]:
        return {}
    phases = {k: sum(t["windows"][k]) * 1e-9 for k in PARTS}
    phases.update({k: t[k + "_ns"] * 1e-9 for k in ("decision", "validation", "total")})
    phases["other"] = phases["decision"] - sum(phases[k] for k in PARTS)
    phases["compute"] = sum(phases[k] for k in ("startup", "copy", "run", "cleanup", "specialist"))
    return phases


def timing_summary(rows: list[Row]) -> Row:
    measurements = [s for row in rows if (s := seconds(row))]
    return dict(
        n=len(measurements),
        excluded=len(rows) - len(measurements),
        phases={
            name: dict(mean=float(np.mean(a)), p50=float(np.median(a)), p90=float(np.percentile(a, 90)))
            for name in ("decision", "total", "validation", "other", "compute", *PARTS)
            if (a := [v[name] for v in measurements])
        },
    )


def totals(rows: list[Row]) -> Row:
    return dict(
        n=len(rows),
        **{k: sum(r["grade"][k] for r in rows) for k in METRICS},
        offers=sum(bool(r["offered"]) for r in rows),
        tokens=sum(r["inputs"] + r["outputs"] for r in rows),
        cost_usd=sum(r["cost_nano"] for r in rows) / 1e9,
        messages=sum(r["turns"] for r in rows),
        times=timing_summary(rows),
    )


def contrast(left: list[Row], right: list[Row]) -> Row:
    if not left or [x["case"] for x in left] != [x["case"] for x in right]:
        raise ValueError("incomplete or misaligned comparison")
    rows = list(zip(left, right, strict=True))
    paired = [seconds(a)["decision"] - seconds(b)["decision"] for a, b in rows if seconds(a) and seconds(b)]
    d = [int(a["grade"]["complete"]) - int(b["grade"]["complete"]) for a, b in rows]
    return dict(
        n=len(rows),
        wins=d.count(1),
        losses=d.count(-1),
        ties=d.count(0),
        delta_points=100 * mean(d),
        timing_n=len(paired),
        median_difference_s=median(paired) if paired else None,
        mean_difference_s=mean(paired) if paired else None,
        faster=sum(x < 0 for x in paired),
        mean_delta_usd=mean([a["cost_nano"] - b["cost_nano"] for a, b in rows]) * 1e-9,
    )


def effects(data: dict[str, list[Row]]) -> Row:
    """Keep all four arms together. Condition tests on the blocked position allocation."""
    cells: dict[str, dict[tuple[str, int], int]] = {}
    for path in PATHS:
        cells[path] = defaultdict(int)
        for a, b in zip(data[path + "_advice"], data[path], strict=True):
            if a["case"] != b["case"]:
                raise ValueError("case alignment")
            cells[path][a["stratum"], a["index"] // 2] += int(a["grade"]["complete"]) - int(b["grade"]["complete"])
    primary = [v for path in PATHS for v in cells[path].values()]
    raw = {k: tail(d.values()) for k, d in cells.items()}
    adjusted = holm(raw)
    n = len(data["python"])
    p = tail(primary)
    # Descriptive interval for sensitivity to the selected system pairs, never a substitute for the randomization test.
    rng = np.random.default_rng(730019)
    samples = np.zeros((20_000, 2))
    for s in STRATA:
        keys = sorted(k for k in cells["python"] if k[0] == s)
        block = np.array([[cells[k][idx] for k in PATHS] for idx in keys])
        samples += block[rng.integers(0, len(keys), size=(len(samples), len(keys)))].sum(axis=1)
    samples *= 100 / n

    def interval(vals: Any) -> list[float]:
        return [float(v) for v in np.percentile(vals, [2.5, 97.5])]

    return dict(
        systems=n,
        advice_difference_points=100 * sum(primary) / (2 * n),
        delta_range_points=interval(samples.mean(axis=1)),
        two_sided_p=p,
        nonzero_orientations=sum(v != 0 for v in primary),
        interaction_tools_minus_python_points=100 * (sum(cells["tools"].values()) - sum(cells["python"].values())) / n,
        interaction_range=interval(samples[:, 1] - samples[:, 0]),
        by_workflow={
            k: dict(
                raw_p=raw[k], holm_p=adjusted[k], passes_gate=p <= 0.05 and adjusted[k] <= 0.05, delta_range_points=interval(samples[:, i])
            )
            for i, k in enumerate(PATHS)
        },
    )


def summarize(stage: str, records: list[Row], live: bool) -> Row:
    plan = schedule(stage)
    if [j.key for j in plan[: len(records)]] != [r["session"] for r in records]:
        raise ValueError("unmatched or duplicate sessions")
    complete = len(plan) == len(records)
    main = [r for r in records if not r["repeat"]]
    repeat = [r for r in records if r["repeat"]]
    by_arm = {a: [r for r in main if r["arm"] == a] for a in ARMS}
    out: Row = dict(
        complete=complete,
        sessions=len(records),
        planned=len(plan),
        original=len(main),
        repeats=len(repeat),
        arms={a: totals(rows) for a, rows in by_arm.items()},
        inference=None,
    )
    if complete:
        for d in ("heat", "flow", "combined"):
            subset = {a: [r for r in rows if d == "combined" or r["domain"] == d] for a, rows in by_arm.items()}
            out[d] = dict(
                arms={a: totals(r) for a, r in subset.items()},
                contrasts={a + " minus " + b: contrast(subset[a], subset[b]) for a, b in PAIRS},
            )
        if repeat:
            earlier = {(r["case"], r["arm"]): r for r in main}

            def old(r: Row) -> Row:
                return earlier[r["case"], r["arm"]]

            def act(r: Row) -> str:
                return r["first"].get("change", r["choice"])

            out["stability"] = dict(
                n=len(repeat),
                same_action=sum(act(old(r)) == act(r) for r in repeat),
                same_grade=sum(old(r)["grade"]["complete"] == r["grade"]["complete"] for r in repeat),
                same_verdict=sum(old(r)["final"].get("within_limit") == r["final"].get("within_limit") for r in repeat),
                by_arm={a: contrast([r for r in repeat if r["arm"] == a], [old(r) for r in repeat if r["arm"] == a]) for a in ARMS},
            )
        if stage == "main" and live:
            out["inference"] = effects(by_arm)
    return out
