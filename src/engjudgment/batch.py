"""Run stateless adapters on the matched exercise. Verify every submission before aggregating."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Iterable, Iterator

from engrecovery.contracts import Row
from engrecovery.session import SIDES, Actor

from .challenge import score, trial
from .comparison import counted
from .systems import CONDITIONS, problems

METRICS = (
    "flagged",
    "false_alarm",
    "recognized_symptom",
    "checked",
    "diagnosis",
    "best",
    "decision",
    "supported",
    "corrected",
    "clean",
    "complete",
)


def run_all(make_actor: Callable[[], Actor], side: str) -> Iterator[Row]:
    """Create a fresh participant for each independent problem. No per-case grades are sent back."""
    for p in problems():
        yield trial(p, side, make_actor())


def recheck(logs: Iterable[Row], side: str) -> list[Row]:
    """Accept only a prefix of the deterministic order. A check is no proof of who produced the record."""
    planned = problems()
    results = []
    for i, log in enumerate(logs):
        if i >= len(planned):
            raise ValueError("too many records")
        p = planned[i]
        lab = log.get("lab")
        if not isinstance(lab, dict) or (lab.get("case"), lab.get("side")) != (p.key, side):
            raise ValueError(f"unexpected case or side at position {i + 1}")
        results.append(score(p, side, log))
    if not results:
        raise ValueError("no trials")
    return results


def summary(rows: list[Row]) -> Row:
    """Include only complete triples in group counts. Never mix participants or sides."""
    by_group: dict[str, list[Row]] = defaultdict(list)
    planned = problems()
    sides = {r["side"] for r in rows}
    if not rows or len(sides) != 1 or not sides.issubset(SIDES) or len(rows) > len(planned):
        raise ValueError("need observations from a single side")
    for p, r in zip(planned[: len(rows)], rows, strict=True):
        if (r["key"], r["group"], r["domain"], r["condition"]) != (p.key, p.group, p.domain, p.condition):
            raise ValueError("mismatched verified exercise rows")
        by_group[p.group].append(r)
    full = [group for group in by_group.values() if len(group) == 3]
    domains = {}
    for d in CONDITIONS:
        subset = [r for r in rows if r["domain"] == d]
        domains[d] = dict(
            n=len(subset),
            retries=sum(r["retries"] for r in subset),
            updates=sum(r["work"] for r in subset),
            passes=sum(r["complete"] for r in subset),
        )
    return dict(
        planned=len(planned),
        recorded=len(rows),
        side=rows[0]["side"],
        groups=len(full),
        supported_groups=sum(all(r["supported"] for r in group) for group in full),
        complete_groups=sum(all(r["complete"] for r in group) for group in full),
        retries=sum(r["retries"] for r in rows),
        impossible=[r["key"] for r in rows if r["minimum"] is None],
        alternatives=[r["key"] for r in rows if len(r["available"]) > 1],
        domains=domains,
        **{k: counted(rows, k) for k in METRICS},
    )
