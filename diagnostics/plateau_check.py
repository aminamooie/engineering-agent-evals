"""Compare two fixed duration warnings without changing a model request or a score."""

from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path
from random import Random

import numpy as np
from environments import physics

from engrecovery.cases import digest, make
from engrecovery.contracts import Row
from engrecovery.thermal import Thermal, scale_of

from . import plateau, validation

LABEL = "two-measured-crossings-01"
HERE = Path(__file__).resolve().parent
KINDS = validation.KINDS["heat"]
STAGES = {"earlier": 24, "fresh": 32}
POLICIES = ("revised", "measured")


def identity(stage: str, i: int) -> str:
    if stage not in STAGES or not 0 <= i < STAGES[stage]:
        raise ValueError("unknown slab")
    return validation.sample_id("heat", i) if stage == "earlier" else digest(f"{LABEL}/heat/{i}")[:20]


def physical(stage: str, i: int, kind: str) -> Row:
    seed = identity(stage, i)
    if kind not in KINDS:
        raise ValueError("unknown challenge")
    x = make(seed, "heat", "clean").inputs.copy()
    scale = scale_of(x)
    rng = Random(digest(seed + "/parameters"))
    x["pulse_s"] = round(scale * rng.uniform(0.00001, 0.00015), 10)
    old = stage == "earlier"
    short = rng.uniform(0.295, 0.348) if old else rng.uniform(0.27, 0.36)
    boundary = rng.uniform(0.475, 0.565) if old else rng.uniform(0.493, 0.537)
    end = dict(clean=0.96, short=short, oscillation=0.96, both=short, near_warning=0.552, near_tolerance=boundary)[kind]
    n = 20 if old else (16, 20, 24, 28)[i % 4]
    stable = 0.319 if old else rng.uniform(0.245, 0.36)
    ratio = rng.uniform(0.4991, 0.49988) if kind in ("oscillation", "both") else stable
    return x | dict(cells=n, end_s=round(end * scale, 11), diffusion_number=ratio)


def samples(stage: str, i: int, kind: str, changes: frozenset[str]) -> tuple[Row, Row, int]:
    case = make(identity(stage, i), "heat", "clean")
    x = physical(stage, i, kind)
    pair = Thermal().solve(case, x, changes)
    return x, physics.sampled("heat", x, pair), sum(len(t.fo) - 1 for t in pair.traces)


def inspect(stage: str, i: int, kind: str) -> Row:
    paths = {}
    work = {}
    missing = {}
    scale_error = None
    for changes in validation.settings("heat"):
        x, packet, work[changes] = samples(stage, i, kind, changes)
        # Only numerical samples and their clocks are passed to either warning.
        revised = plateau.review(packet)
        summary = plateau.measure(packet)
        for key, (end, values) in zip(("primary", "check"), packet["grids"], strict=True):
            t = summary["readings"][key]["half_plateau"]
            # Separate interpolation via first index on the running envelope.
            y = np.maximum.accumulate(values)
            if (y[-1] < 0.5) != (t is None):
                raise ValueError("missing fixed crossing")
            if t is not None:
                k = int(y.searchsorted(0.5))
                q = np.interp(0.5, values[k - 1 : k + 1], np.array([k - 1, k]) * end / (len(values) - 1))
                if not math.isclose(t, q, rel_tol=1e-7):
                    raise ValueError("crossing disagrees with independent interpolation")
        # This calls both the modal and reflected-source audits.
        result = validation.assess("heat", x, packet)
        visible = physics.measure("heat", x, packet)
        if any(summary[key] != visible[key] for key in ("primary", "check")):
            raise ValueError("two implementations of reported time disagree")
        offers = result.offers["revised"]
        if revised.actions != offers and (offers != ("extend",) or revised.actions):
            raise ValueError("other actions changed")
        missing[changes] = bool(not revised.actions and offers and not result.valid)
        if not changes:
            scale_error = revised.observations.get("observed_shift")
        paths[changes] = validation.Evaluated(
            result.valid, dict(revised=offers, measured=revised.actions), result.key, result.observations, 2
        )
    start = paths[frozenset()]
    out: Row = dict(
        system=identity(stage, i),
        condition=kind,
        initial=start.valid,
        final_rise=start.observations["final_rise"],
        measured_shift=scale_error,
        withheld_on_invalid_grid_pairs=sum(missing.values()),
        attainable=any(p.valid for p in paths.values()),
    )
    for policy in POLICIES:
        run = validation.follow(paths, policy)
        current = frozenset[str]()
        cost = work[current]
        for a in run["actions"].split(" / ") if run["actions"] else []:
            current = current | {a}
            cost += work[current]
        out.update({f"{policy}_{k}": run[k] for k in ("actions", "changes", "extra", "adequate", "avoidable", "first_restored")})
        out[policy + "_steps"] = cost
    return out


def collect(stage: str) -> list[Row]:
    ids = {identity(mode, i) for mode, n in STAGES.items() for i in range(n)}
    if len(ids) != sum(STAGES.values()):
        raise ValueError("overlap across sets")
    rows = [inspect(stage, i, kind) for i in range(STAGES[stage]) for kind in KINDS]
    if stage == "earlier":
        with (HERE / "validation.csv").open() as f:
            previous = {
                (row["system"], row["condition"]): row
                for row in csv.DictReader(f)
                if row["policy"] == "revised" and row["domain"] == "heat"
            }
        for v in rows:
            other = previous.pop((v["system"], v["condition"]))
            if any(
                str(v["revised_" + key]) != other[key] for key in ("actions", "changes", "extra", "adequate", "avoidable", "first_restored")
            ):
                raise ValueError("different earlier policy")
        if previous:
            raise ValueError("incomplete earlier set")
    return rows


def counts(rows: list[Row]) -> Row:
    matched = {(r["system"], r["condition"]) for r in rows}
    if not rows or len(matched) != len(rows) or matched != {(r["system"], k) for r in rows for k in KINDS}:
        raise ValueError("incomplete thermal groups")
    return dict(
        cases=len(rows),
        grids=8 * len(rows),
        initially_valid=sum(r["initial"] for r in rows),
        changed_to_failure=sum(r["revised_adequate"] and not r["measured_adequate"] for r in rows),
        withheld_on_invalid_grid_pairs=sum(r["withheld_on_invalid_grid_pairs"] for r in rows),
        policies={
            policy: {
                name: sum(int(v[policy + "_" + name]) for v in rows)
                for name in ("changes", "extra", "adequate", "avoidable", "first_restored", "steps")
            }
            for policy in POLICIES
        },
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=tuple(STAGES))
    parser.add_argument("--export", type=Path, help="Create a new CSV instead of reproducing the archived rows.")
    parser.add_argument("--example", type=int, help="Print the normalized curves from one boundary case for diagnostics.plateau.")
    args = parser.parse_args()
    if args.example is not None:
        print(json.dumps(samples(args.stage, args.example, "near_tolerance", frozenset())[1], allow_nan=False))
        return
    rows = collect(args.stage)
    tally = counts(rows)
    if args.export:
        with args.export.open("x", newline="") as f:
            writer = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    else:
        with (HERE / f"plateau-{args.stage}.csv").open() as f:
            saved = list(csv.DictReader(f))
        for actual, expected in zip(rows, saved, strict=True):
            if any(("" if x is None else str(x)) != expected[k] for k, x in actual.items()):
                raise ValueError("could not reproduce the saved measurements")
    print(json.dumps(tally, sort_keys=True))


if __name__ == "__main__":
    main()
