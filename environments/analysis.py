"""Two prespecified paired contrasts, with multiplicity correction only after physical and code replay."""

from __future__ import annotations

from collections import Counter

from investigations.ledger import UNIT
from scipy.stats import binomtest

from engrecovery.contracts import Row

from .cases import ARMS, problems, schedule

PAIRS = (("tools", "python"), ("advice", "tools"))
METRICS = (
    "answered",
    "incorrect",
    "decision",
    "exact",
    "supported",
    "verified",
    "success",
    "unsupported_correct",
    "initial_ok",
    "interventions",
    "unnecessary",
    "recovered",
    "spoiled",
    "failed_computations",
    "first_repair",
    "transfer_lost",
)


def check_sequence(stage: str, records: list[Row]) -> None:
    jobs = schedule(stage)
    if len(records) > len(jobs):
        raise ValueError("too many records")
    for r, j in zip(records, jobs[: len(records)], strict=True):
        p = j.problem
        if (r["key"], r["arm"], r["domain"], r["condition"]) != (p.key, j.arm, p.domain, p.condition):
            raise ValueError("mismatched or out-of-order environment")
    for i in range(0, len(records), 3):
        group = records[i : i + 3]
        if len({g["attempts"][0]["paths_sha256"] for g in group}) != 1 or len({g["grade"]["initial_ok"] for g in group}) != 1:
            raise ValueError("different starting evidence in matched environments")


def totals(rows: list[Row]) -> Row:
    counts: Row = {k: sum(int(r["grade"][k]) for r in rows) for k in METRICS}
    counts.update(
        sessions=len(rows),
        missing=len(rows) - counts["answered"],
        faults=len(rows) - counts["initial_ok"],
        extra_sessions=sum(r["grade"]["unnecessary"] > 0 for r in rows),
        messages=sum(r["turns"] for r in rows),
        input_tokens=sum(r["input_tokens"] for r in rows),
        output_tokens=sum(r["output_tokens"] for r in rows),
        usd=sum(r["cost_nano"] for r in rows) / UNIT,
    )
    return counts


def contrast(pairs: list[dict[str, Row]], a: str, b: str) -> Row:
    def value(row: Row, k: str) -> int:
        return int(row["grade"][k])

    diff = {k: sum(value(p[a], k) - value(p[b], k) for p in pairs) for k in METRICS}
    scores = Counter(value(p[a], "success") - value(p[b], "success") for p in pairs)
    return dict(
        first=a,
        second=b,
        n=len(pairs),
        first_only=scores[1],
        second_only=scores[-1],
        ties=scores[0],
        cost_usd=sum(p[a]["cost_nano"] - p[b]["cost_nano"] for p in pairs) / UNIT,
        success_change=diff["success"] / len(pairs) if pairs else None,
        change=diff,
    )


def summarize(stage: str, records: list[Row], eligible: bool) -> Row:
    check_sequence(stage, records)
    groups = [{r["arm"]: r for r in records[i : i + 3]} for i in range(0, len(records) - 2, 3)]
    complete = len(groups) == len(problems(stage))
    status = "awaiting independent Python replay" if eligible and complete and stage == "main" else "descriptive"
    return dict(
        arms={a: totals([r for r in records if r["arm"] == a]) for a in ARMS},
        by_discipline={d: {a: totals([r for r in records if r["arm"] == a and r["domain"] == d]) for a in ARMS} for d in ("heat", "flow")},
        pairs=[contrast(groups, a, b) for a, b in PAIRS],
        complete_triples=len(groups),
        status=status,
        inference=None,
    )


def family(contrasts: list[Row]) -> list[Row]:
    if [(p["first"], p["second"]) for p in contrasts] != list(PAIRS):
        raise ValueError("unknown family")
    rows = []
    n = len(problems("main"))
    for c in contrasts:
        wins, losses = c["first_only"], c["second_only"]
        if c["n"] != n or wins + losses + c["ties"] != n or min(wins, losses, c["ties"]) < 0:
            raise ValueError("incomplete contrasts")
        trial = binomtest(wins, wins + losses) if wins + losses else None
        interval = trial.proportion_ci(0.95, method="exact") if trial else None
        rows.append(
            c
            | dict(
                p=float(trial.pvalue) if trial else 1.0,
                conditional_win_95=[float(interval.low), float(interval.high)] if interval else None,
            )
        )
    bound = 0.0
    for rank, row in enumerate(sorted(rows, key=lambda x: x["p"])):
        bound = max(bound, min(1.0, (len(rows) - rank) * row["p"]))
        row.update(holm_p=bound, significant=bound <= 0.05)
    return rows
