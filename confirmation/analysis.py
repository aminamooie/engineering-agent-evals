"""A single fixed contrast. Keep the new sample separate from the motivating observations."""

from __future__ import annotations

from collections import defaultdict

import numpy as np
from factorial.analysis import tail, totals

from engrecovery.contracts import Row

from .design import ARMS, STRATA, schedule


def effects(rows: list[Row]) -> Row:
    """Condition on Python slots and keep the two complementary assignments together."""
    plan = [j for j in schedule("main") if not j.repeat and j.arm.startswith("python")]
    if len(plan) != 240 or len(rows) != 240:
        raise ValueError("complete primary sample required")
    pairs: dict[tuple[str, int], int] = defaultdict(int)
    for r, j in zip(rows, plan, strict=True):
        if r["session"] != j.key or r["arm"] != j.arm or r["case"] != j.system.key or r["repeat"] != 0:
            raise ValueError("unmatched primary session")
        y = r["grade"]["complete"]
        if type(y) is not bool:
            raise ValueError("grade must be binary")
        sign = 1 if j.arm == "python_advice" else -1
        pairs[j.system.stratum, j.system.index // 2] += sign * int(y)
    if len(pairs) != 60 or max(map(abs, pairs.values())) > 2:
        raise ValueError("unexpected pair sizes")
    rng = np.random.default_rng(790012)
    draws = np.zeros(20_000, dtype=np.int64)
    for s in STRATA:
        values = [pairs[key] for key in sorted(pairs) if key[0] == s]
        draws += rng.choice(values, size=(len(draws), len(values))).sum(axis=1)
    return dict(
        systems=120,
        contrast="python_advice minus python",
        additional_completions=sum(pairs.values()),
        delta_points=100 * sum(pairs.values()) / 120,
        nonzero=sum(v != 0 for v in pairs.values()),
        two_sided_p=tail(pairs.values()),
        descriptive_range_points=np.quantile(100 * draws / 120, [0.025, 0.975]).tolist(),
    )


def summarize(stage: str, rows: list[Row], live: bool) -> Row:
    jobs = schedule(stage)
    if len(rows) > len(jobs) or any(
        r["session"] != j.key or r["arm"] != j.arm or r["case"] != j.system.key or r["repeat"] != j.repeat
        for r, j in zip(rows, jobs[: len(rows)], strict=True)
    ):
        raise ValueError("record differs from schedule")
    complete = len(rows) == len(jobs)
    primary = [r for r in rows if not r["repeat"]]
    repeats = [r for r in rows if r["repeat"]]
    python = [r for r in primary if r["arm"].startswith("python")]
    return dict(
        complete=complete,
        sessions=len(rows),
        planned=len(jobs),
        inference=effects(python) if stage == "main" and complete and live else None,
        arms={a: totals([r for r in primary if r["arm"] == a]) for a in ARMS},
        repeated_sessions=len(repeats),
    )
