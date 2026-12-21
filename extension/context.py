"""Descriptive checks after collection. No model calls, new hypotheses or recoding of the primary result."""

from __future__ import annotations

import json
from collections import Counter
from statistics import mean, median

from . import audit, effects
from .curves import Row, require
from .inspect_data import breakdown_by_system, describe, identity
from .models import TRIAL, read


def sign_distribution(rows: list[TRIAL]) -> Row:
    """Count assignments relative to the observed primary statistic. No bootstrap assumptions."""
    stats = effects.estimates(rows)
    cases = {(r["stratum"], int(r["index"]), r["arm"]): int(r["complete"]) for r in rows}
    counts = Counter({0: 1})
    values = []
    for s, n in audit.STRATA.items():
        for i in range(0, n, 2):
            for a in effects.PATHS:
                change = sum(cases[s, j, a + "_advice"] - cases[s, j, a] for j in [i, i + 1])
                if change == 0:
                    continue
                values.append(change)
                new: Counter[int] = Counter()
                for j, mass in counts.items():
                    new[j + change] += mass
                    new[j - change] += mass
                counts = new
    n_choices = sum(counts.values())
    tail = sum(freq for k, freq in counts.items() if abs(k) >= abs(sum(values)))
    require(tail / n_choices == stats["two_sided_p"], "null distribution")
    require(len(values) == stats["nonzero_orientations"] and n_choices == 2 ** len(values), "orientation count")
    return dict(
        total=n_choices,
        as_extreme=tail,
        minimum_two_sided=min(1, 2 / n_choices),
        outcomes=[dict(points=k * 1.25, count=v) for k, v in sorted(counts.items())],
    )


def split_exposure(rows: list[TRIAL], messages: list[TRIAL], repeats: list[TRIAL]) -> Row:
    keys = {m["session"]: m["request_sha256"] for m in messages if m["turn"] == "1"}
    systems = breakdown_by_system(rows)
    groups: dict[str, list[Row]] = {"offered": [], "silent": []}
    for name, item in systems.items():
        for p in effects.PATHS:
            a, b = item[p + "_advice"], item[p]
            silent = not a["offered"]
            require((keys[a["session"]] == keys[b["session"]]) == silent, "identical initial request iff silent")
            groups["silent" if silent else "offered"].append(
                {
                    "case": name,
                    "workflow": p,
                    "delta": int(a["complete"]) - int(b["complete"]),
                    "control": int(b["complete"]),
                    "advised": int(a["complete"]),
                    "same_verdict": b["within_limit"] == a["within_limit"],
                }
            )
    out = {}
    repeat_ids = {identity(r) for r in repeats}
    for k, group in groups.items():
        changes = [r for r in group if r["delta"]]
        out[k] = dict(
            comparisons=len(group),
            control=sum(r["control"] for r in group),
            advised=sum(r["advised"] for r in group),
            verdict_matches=sum(r["same_verdict"] for r in group),
            changes=changes,
            changed_cases_repeated=sorted({r["case"] for r in changes} & repeat_ids),
        )
    return out


def paired_workflows(rows: list[TRIAL]) -> Row:
    """Each system is one unit. Pool only for descriptive counts or means of both comparisons."""
    systems = breakdown_by_system(rows)
    times, paired = [], []
    for item in systems.values():
        both = []
        for suffix in ("", "_advice"):
            program, tool = (audit.seconds(item[path + suffix]) for path in effects.PATHS)
            if not program or not tool:
                continue
            d = program["decision"] - tool["decision"]
            times.append(d)
            both.append(d)
        if len(both) == 2:
            paired.append(mean(both))
    result = {}
    for group, units in (("timed_pairs", times), ("complete_quartets", paired)):
        result[group] = dict(n=len(units), faster_tools=sum(t > 0 for t in units), mean_saved_s=mean(units), median_saved_s=median(units))
    for key in ("cost_nano", "inputs", "outputs"):
        total = [sum(int(r[key]) for r in rows if r["arm"].startswith(p)) for p in effects.PATHS]
        result[key] = dict(python=total[0], tools=total[1], reduction_percent=100 * (1 - total[1] / total[0]))
    return result


def supplemental(rows: list[TRIAL], messages: list[TRIAL]) -> Row:
    first = [r for r in rows if r["repeat"] == "0"]
    repeats = [r for r in rows if r["repeat"] == "1"]
    require(len(first) == 160 and len(repeats) == 32, "full comparison required")
    specialist = [r for r in first if r["arm"] == "tools_advice" and r["offered"]]
    return {
        "exposure": split_exposure(first, messages, repeats),
        "primary_distribution": sign_distribution(first),
        "specialist_first_listed": sum(r["first"] == r["offered"].split()[0] for r in specialist),
        "specialist_nonempty": len(specialist),
        "specialist_multiple": sum(len(r["offered"].split()) > 1 for r in specialist),
        "time_cost": paired_workflows(first),
        "repeated_time_cost": paired_workflows(repeats),
    }


if __name__ == "__main__":
    full = audit.verify("main")
    controls = [r for r in full if r["repeat"] == "0"]
    result = supplemental(full, read("2c-main-messages.csv"))
    result["descriptive"] = describe(controls)
    print(json.dumps(result, indent=2, allow_nan=False))
