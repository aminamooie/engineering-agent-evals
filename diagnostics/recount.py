"""Recount each policy's paths without running a numerical solver or a model."""

from __future__ import annotations

import csv
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
Row = dict[str, str]


def yes(field: str) -> bool:
    if field not in ("True", "False"):
        raise ValueError("invalid saved Boolean")
    return field == "True"


def recount(rows: list[Row], policies: tuple[str, ...]) -> dict[str, Any]:
    groups: dict[tuple[str, str], dict[str, Row]] = defaultdict(dict)
    by: dict[str, dict[str, Counter[str]]] = {d: {p: Counter() for p in policies} for d in ("all", "heat", "flow")}
    grids = 0
    for r in rows:
        k = (r["system"], r["condition"])
        policy = r["policy"]
        if r["domain"] not in ("flow", "heat") or policy not in policies or policy in groups[k]:
            raise ValueError("unrecognized or repeated arm")
        groups[k][policy] = r
        possible = set(r["available"].split(" / ")) - {"none"}
        sequence = r["actions"].split(" / ") if r["actions"] else []
        offers = r["offered"].split(" / ") if r["offered"] else []
        changes = len(sequence)
        if len(set(sequence)) != changes or changes > 2 or changes != int(r["changes"]) or offers[:1] != sequence[:1]:
            raise ValueError("incorrect first action or number of changes")
        initial = "keep" in possible
        first = bool(sequence and sequence[0] in possible)
        final = (" + ".join(sorted(sequence)) or "keep") in possible
        derived = dict(
            initial=initial,
            first_restored=not initial and first,
            adequate=final,
            recovered=not initial and final,
            spoiled=initial and not final,
            avoidable=bool(possible) and not final,
        )
        extra = int(initial and changes > 0) + int(first and changes == 2)
        if any(v != yes(r[name]) for name, v in derived.items()) or extra != int(r["extra"]):
            raise ValueError("path is inconsistent with numerical enumeration")
        if policy == policies[0]:
            grids += int(r["grids_checked"])
        for d in ("all", r["domain"]):
            by[d][policy].update(
                dict(
                    n=1,
                    impossible=int(not possible),
                    changes=changes,
                    extra=extra,
                    unchanged=int(r["unchanged"]),
                    **{f: int(v) for f, v in derived.items()},
                )
            )
    for group in groups.values():
        if set(group) != set(policies):
            raise ValueError("incomplete controls")
        for key in ("available", "domain", "initial", "disagreement", "local", "total", "final_rise", "peak", "drop", "grids_checked"):
            if len({r[key] for r in group.values()}) != 1:
                raise ValueError("conditions or observations differ")
        if "order_only" in policies and sorted(group["original"]["offered"].split(" / ")) != sorted(
            group["order_only"]["offered"].split(" / ")
        ):
            raise ValueError("wrong order-only comparison")
    out: dict[str, Any] = dict(cases=len(groups), systems=len({k for k, _ in groups}), grids=grids)
    for domain, results in by.items():
        if any(results.values()):
            out[domain] = {p: dict(c) for p, c in results.items()}
    return out


def validate(name: str, policies: tuple[str, ...], counts: tuple[int, int, int]) -> None:
    with (ROOT / (name + ".csv")).open(encoding="utf-8", newline="") as source:
        result = recount(list(csv.DictReader(source)), policies)
    if result != json.loads((ROOT / (name + ".json")).read_text()) or tuple(result[k] for k in ("cases", "systems", "grids")) != counts:
        raise ValueError("different aggregate or sample")
    print(name, counts, result["all"])


if __name__ == "__main__":
    names = ("original", "order_only", "revised")
    validate("retrospective", names, (36, 36, 576))
    validate("validation", names, (288, 48, 2304))
    trend = ("original", "revised", "trend")
    validate("trend-earlier", trend, (144, 24, 1152))
    validate("trend-fresh", trend, (192, 32, 1536))
