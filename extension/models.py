"""Recover trial outcomes, registered tests, additional diagnostics and prices from data-only tables."""

from __future__ import annotations

import csv
import math
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path

from .curves import Row, require

DATA = Path(__file__).parent / "data"
MODELS = {"opus": "medium", "haiku": "medium", "sonnet": "high"}
# Nanodollars per token in output, fresh, cache write (5 min), cache read order.
RATES = {"opus": (20000, 4000, 5000, 200), "sonnet": (10000, 2000, 2500, 100), "haiku": (500, 100, 125, 10)}
TRIAL = dict[str, str]


def read(name: str) -> list[TRIAL]:
    with (DATA / name).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def flag(value: str) -> bool:
    require(value in ("True", "False"), "invalid flag")
    return value == "True"


def holm(ps: dict[str, float]) -> dict[str, float]:
    require(len(ps) == 2 and all(0 <= x <= 1 for x in ps.values()), "two-test Holm family required")
    first, second = sorted(ps, key=ps.__getitem__)
    a = min(1.0, ps[first] * 2)
    return {first: a, second: max(a, ps[second])}


def sign(differences: list[int]) -> Row:
    wins, losses = sum(t > 0 for t in differences), sum(t < 0 for t in differences)
    n = wins + losses
    favorable = sum(math.comb(n, i) for i in range(min(wins, losses) + 1))
    return dict(wins=wins, losses=losses, ties=len(differences) - n, p=min(1.0, 2 * favorable / 2**n))


def review_row(r: TRIAL) -> None:
    require(r["effort"] == MODELS[r["model"]], "effort")
    require(r["ending"] == "reported", "report")
    criteria = {k[:-6]: v for k, v in r.items() if k.endswith("_grade")}
    require(len(criteria) == 9 and all(v in {"pass", "fail", "n/a"} for v in criteria.values()), "criteria")
    failed = {k for k, v in criteria.items() if v == "fail"}
    require(set(r["failed"].split()) == failed and (not failed) == flag(r["passed"]), "registered trial grade")
    exact = bool(r["confirmation"] and float(r["confirmation"]) == float(r["submitted"]))
    require(exact == flag(r["exact"]) == (r["source"] in ("confirmation", "both")), "confirmation source")
    assessed = bool(r["window_pct"] and r["curve_pct"])
    # The signed shortening can be about -1e-10 percent for a long window due to root-solver rounding.
    good = assessed and -1.0e-7 <= float(r["window_pct"]) <= 1 and 0 <= float(r["curve_pct"]) <= 1
    require(flag(r["physics_checked"]) == assessed and flag(r["physical_pair"]) == good, "physics flag")
    require(flag(r["strict"]) == (good and exact and not failed), "stricter grade")
    rate = RATES[r["model"]]
    units = [int(r[k]) for k in ("outputs", "inputs", "cache_write", "cache_read")]
    require(min(units) >= 0 and sum(a * b for a, b in zip(rate, units, strict=True)) == Decimal(r["list_usd"]) * 10**9, "model price")


def summarize() -> Row:
    rows = read("model-trials.csv")
    systems = read("model-systems.csv")
    counts = read("model-criteria.csv")
    require(len(systems) == len({s["instance"] for s in systems}) == 40, "incomplete model systems")
    require(len(rows) == 480 and len(counts) == 27, "coverage")
    sets = {m: {r["run"] for r in rows if r["model"] == m} for m in MODELS}
    require(all(v == sets["opus"] and len(v) == 160 for v in sets.values()), "matched model runs")
    aggregate: Row = {}
    for m in MODELS:
        rr = [r for r in rows if r["model"] == m]
        paths = {r["run"]: r for r in read(m + "-paths.csv")}
        group: dict[str, list[int]] = defaultdict(list)
        for r in rr:
            review_row(r)
            path = paths[r["run"]]
            require(path["passed"] == r["passed"] and path["transcript_sha256"] == r["sha256"], "trajectory identity")
            require(r["run"] in [f"main/{r['arm']}/{r['case']}-r{j}" for j in (0, 1)], "trial ID")
            group[r["case"]].append(int(flag(r["passed"])))
        require(
            len(group) == len(systems) and all(len(group[s["instance"]]) == 4 and sum(group[s["instance"]]) == int(s[m]) for s in systems),
            "system totals",
        )
        criteria: Row = {}
        for rec in counts:
            if rec["model"] == m:
                k = rec["criterion"]
                c = Counter(r[k + "_grade"] for r in rr)
                for key, tag in (("passed", "pass"), ("failed", "fail"), ("na", "n/a")):
                    require(c[tag] == int(rec[key]), "criterion result")
                criteria[k] = [c["pass"], c["pass"] + c["fail"]]
        require(len(criteria) == 9, "criterion availability")
        pulse = [float(r["pulse_shift_pct"]) for r in rr if r["pulse_shift_pct"]]
        hits = [r for r in rr if flag(r["passed"])]
        strict = sum(flag(r["strict"]) for r in rr)
        cost = float(sum(Decimal(r["list_usd"]) for r in rr))
        aggregate[m] = dict(
            systems=len(group),
            runs=len(rr),
            registered=len(hits),
            strict=strict,
            criteria=criteria,
            settings=MODELS[m],
            cost_usd=cost,
            strict_cost_usd=cost / strict,
            trial_calls=sum(int(r["tool_calls"]) for r in rr),
            requests=sum(int(r["messages"]) for r in rr),
            assessment=sum(flag(r["physics_checked"]) for r in rr),
            physical=sum(flag(r["physical_pair"]) for r in rr),
            exact=sum(flag(r["exact"]) for r in rr),
            match_source=dict(Counter(r["source"] or "unassessed" for r in rr)),
            failed_confirmation_after_pass=sum(not flag(r["exact"]) for r in hits),
            failed_curve_or_window_after_exact_pass=sum(flag(r["exact"]) and not flag(r["physical_pair"]) for r in hits),
            pulse_changes=len(pulse),
            pulse_range_pct=[min(pulse), max(pulse)] if pulse else None,
            relabelled_pass=sum(r["relabel_pass"] == "True" for r in rr),
            earlier_suspect=sum(flag(p["earlier_suspect"]) for p in paths.values()),
            later_both_clear=sum(flag(p["later_both_clear"]) for p in paths.values()),
            failures_by_case=dict(Counter(r["case"] for r in rr if not flag(r["passed"]))),
        )
    tests = {m: sign([int(s[m]) - int(s["opus"]) for s in systems]) for m in ("haiku", "sonnet")}
    for m, v in holm({m: q["p"] for m, q in tests.items()}).items():
        tests[m]["holm"] = v
    return dict(models=aggregate, vs_opus=tests)
