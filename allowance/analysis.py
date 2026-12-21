"""One cap comparison. The advice-specific results describe the same matched sample."""

from __future__ import annotations

from collections import defaultdict

from factorial.analysis import tail, totals

from engrecovery.contracts import Row

from .design import ARMS, schedule


def effects(rows: list[Row]) -> Row:
    if len(rows) != 160 or len({(r["case"], r["arm"]) for r in rows}) != 160:
        raise ValueError("complete fresh main sample required")
    cells: dict[tuple[str, int, bool], int] = defaultdict(int)
    for r in rows:
        k = (r["stratum"], r["index"] // 2, r["arm"].endswith("_advice"))
        cells[k] += (1 if "_long" in r["arm"] else -1) * int(r["grade"]["complete"])
    if len(cells) != 40 or max(map(abs, cells.values())) > 2:
        raise ValueError("unexpected allocation")
    return dict(
        systems=40,
        additional_completions=sum(cells.values()),
        delta_points=100 * sum(cells.values()) / 80,
        nonzero=sum(v != 0 for v in cells.values()),
        two_sided_p=tail(cells.values()),
    )


def summarize(stage: str, rows: list[Row], live: bool) -> Row:
    plan = schedule(stage)
    if [j.key for j in plan[: len(rows)]] != [r["session"] for r in rows]:
        raise ValueError("order")
    complete = len(plan) == len(rows)
    return dict(
        complete=complete,
        sessions=len(rows),
        planned=len(plan),
        inference=effects(rows) if complete and stage == "main" and live else None,
        arms={a: totals([r for r in rows if r["arm"] == a]) for a in ARMS},
    )
