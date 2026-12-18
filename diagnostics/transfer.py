"""Disjoint, prespecified numerical check of the reservoir balance recommendation."""

from __future__ import annotations

import argparse
import csv
import json
from dataclasses import replace
from pathlib import Path
from random import Random

import numpy as np
from environments import physics

from engrecovery.cases import digest, make
from engrecovery.contracts import Pair, Row
from engrecovery.flow import simulate

from .convergence import diagnose
from .recount import recount
from .validation import KINDS, Evaluated, assess, follow, rows_for, sample_id, settings

NAME = "balance-convergence-validation-v1"
POLICIES = ("original", "revised", "trend")
STEPS = (2, 4, 8, 12, 16, 20, 24, 32)


def key_for(i: int, prior: bool) -> str:
    if prior:
        return sample_id("flow", i)
    if not 0 <= i < 32:
        raise ValueError("unknown reservoir")
    return digest(f"{NAME}/flow/{i}")[:20]


def run(i: int, variant: str, actions: frozenset[str], prior: bool) -> Evaluated:
    key = key_for(i, prior)
    if variant not in KINDS["flow"] or actions not in settings("flow"):
        raise ValueError("unknown variant or replacement")
    x = make(key, "flow", "clean").inputs.copy()
    rng = Random(digest(key + "/parameters"))
    if prior:
        n = (2, 4, 8, 16)[i % 4]
    else:
        n = STEPS[i % len(STEPS)]
        x["withdrawal_m3_day"] = round(x["withdrawal_m3_day"] * rng.uniform(0.85, 1.15), 4)
    steps = 256 if "refine" in actions else n if "coarse" in variant else 128
    q = np.zeros(7)
    q[0], q[-1] = x["injection_m3_day"], -x["withdrawal_m3_day"]
    if "rebuild" not in actions:
        if variant == "small_omission":
            q[-1] *= 0.999
        elif variant == "coarse_omitted":
            q[-1] *= 0.85
        elif "misplaced" in variant:
            cell = 1 + i % 5
            q[cell] = q[-1] * rng.randint(12, 27) / 100
            q[-1] -= q[cell]
    first, check = (simulate(x, q, step) for step in (steps, 2 * steps))
    pair = Pair(float(-first.pressure[-1, -1]), float(-check.pressure[-1, -1]), {}, len(q) * 3 * steps, (first, check))
    data = physics.sampled("flow", x, pair)
    visible = physics.measure("flow", x, data)
    advice = diagnose(physics.physical("flow", x), visible)
    grade = assess("flow", x, data)
    return replace(grade, offers=grade.offers | dict(trend=advice.actions), observations=advice.observations)


def collect(prior: bool) -> list[Row]:
    rows = []
    for i in range(24 if prior else 32):
        for variant in KINDS["flow"]:
            key = key_for(i, prior)
            paths = {a: run(i, variant, a, prior) for a in settings("flow")}
            base = rows_for(key, "flow", variant, paths)[0]
            obs = paths[frozenset()].observations
            for name in POLICIES:
                item = base | follow(paths, name)
                item.update(numerical_estimate=round(obs["change"], 11), persistent_estimate=round(obs["persistent"], 11))
                rows.append(item)
    return rows


def match_old(rows: list[Row]) -> None:
    with Path(__file__).with_name("validation.csv").open(newline="", encoding="utf-8") as f:
        old = {
            (r["system"], r["condition"], r["policy"]): r for r in csv.DictReader(f) if r["domain"] == "flow" and r["policy"] in POLICIES
        }
    for r in rows:
        if r["policy"] == "trend":
            continue
        previous = old.pop((r["system"], r["condition"], r["policy"]))
        if any(str(r[k]) != v for k, v in previous.items()):
            raise ValueError("earlier inputs or baseline outcomes changed")
    if old:
        raise ValueError("some earlier cases were omitted")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sample", choices=("earlier", "fresh"))
    parser.add_argument("--export", type=Path, help="Write an additional copy of the checked results.")
    args = parser.parse_args()
    prior = args.sample == "earlier"
    rows = collect(prior)
    if prior:
        match_old(rows)
    report = recount([{k: str(v) for k, v in r.items()} for r in rows], POLICIES)
    text = json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n"
    if args.export:
        args.export.mkdir(parents=True, exist_ok=True)
        path = args.export / ("trend-" + args.sample)
        with path.with_suffix(".csv").open("x", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=rows[0].keys(), lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
        with path.with_suffix(".json").open("x", encoding="utf-8") as f:
            f.write(text)
    print(text, end="")


if __name__ == "__main__":
    main()
