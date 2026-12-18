"""Deterministic numerical controls. Deliberately separate from every live runner."""

from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from random import Random

import numpy as np
from environments import independent, physics
from environments.cases import Problem, problems, shadow, supplied

from engrecovery.cases import digest, make
from engrecovery.contracts import Pair, Row
from engrecovery.flow import simulate
from engrecovery.thermal import Thermal, scale_of

from .advice import suggest

NAME = "engineering-advice-validation-v1"
KINDS = {
    "flow": ("clean", "small_omission", "misplaced", "coarse", "coarse_misplaced", "coarse_omitted"),
    "heat": ("clean", "short", "oscillation", "both", "near_warning", "near_tolerance"),
}
POLICIES = ("original", "order_only", "revised")
HERE = Path(__file__).resolve().parent


@dataclass(frozen=True)
class Evaluated:
    valid: bool
    offers: dict[str, tuple[str, ...]]
    key: str
    observations: dict[str, float]
    verified_grids: int


def settings(domain: str) -> list[frozenset[str]]:
    other = "rebuild" if domain == "flow" else "extend"
    return [frozenset(), frozenset(["refine"]), frozenset([other]), frozenset(["refine", other])]


def assess(domain: str, x: Row, data: Row, second: tuple[Row, Row] | None = None, limit: float | None = None) -> Evaluated:
    observed = physics.measure(domain, x, data)
    raw = physics.physical(domain, x)
    old = tuple(physics.advise(domain, raw, observed))
    reorder = suggest(domain, raw, observed, order_only=True)
    revised = suggest(domain, raw, observed)
    if sorted(reorder.actions) != sorted(old):
        raise ValueError("order-only control changed which recommendations were offered")
    choices: dict[str, tuple[str, ...]] = dict(zip(POLICIES, (old, reorder.actions, revised.actions), strict=True))
    a = physics.audit(domain, x, data)
    independent.compare(domain, x, data, a, observed)
    valid = a["passed"]
    if limit is not None:
        valid &= (a["truth"] <= limit) == (observed["primary"] <= limit)
    if second is not None:
        params, other = second
        b = physics.audit(domain, params, other)
        independent.compare(domain, params, other, b)
        valid &= b["passed"]
    key = digest(json.dumps([data, second[1] if second else None], sort_keys=True, allow_nan=False))
    return Evaluated(bool(valid), choices, key, revised.observations, 4 if second else 2)


def historical(p: Problem, applied: frozenset[str]) -> Evaluated:
    return assess(p.domain, p.case().inputs, supplied(p, applied), (shadow(p), supplied(p, applied, hidden=True)), p.case().limit)


def sample_id(domain: str, i: int) -> str:
    if domain not in KINDS or not 0 <= i < 24:
        raise ValueError("unknown validation system")
    return digest(f"{NAME}/{domain}/{i}")[:20]


def new_path(domain: str, i: int, kind: str, applied: frozenset[str]) -> Evaluated:
    seed = sample_id(domain, i)
    if kind not in KINDS[domain] or applied not in settings(domain):
        raise ValueError("invalid sample or repair")
    case = make(seed, domain, "clean")
    x = case.inputs.copy()
    rng = Random(digest(seed + "/parameters"))
    if domain == "flow":
        # Resample the pressure trajectories exactly as in the live task.
        m = (2, 4, 8, 16)[i % 4] if "coarse" in kind else 128
        if "refine" in applied:
            m = 256
        q = np.zeros(7)
        q[0], q[6] = x["injection_m3_day"], -x["withdrawal_m3_day"]
        if "rebuild" not in applied:
            if kind == "small_omission":
                q[6] *= 0.999
            elif kind == "coarse_omitted":
                q[6] *= 0.85
            elif "misplaced" in kind:
                cell = 1 + i % 5
                q[cell] = q[6] * rng.randint(12, 27) / 100
                q[6] -= q[cell]
        traces = (simulate(x, q, m), simulate(x, q, 2 * m))
        pair = Pair(float(-traces[0].pressure[-1, -1]), float(-traces[1].pressure[-1, -1]), {}, len(q) * 3 * m, traces)
    else:
        scale = scale_of(x)
        x["pulse_s"] = round(scale * rng.uniform(0.00001, 0.00015), 10)
        short = rng.uniform(0.295, 0.348)
        end = dict(clean=0.96, short=short, oscillation=0.96, both=short, near_warning=0.552, near_tolerance=rng.uniform(0.475, 0.565))[
            kind
        ]
        ratio = rng.uniform(0.4991, 0.49988) if kind in ("oscillation", "both") else 0.319
        x.update(cells=20, end_s=round(end * scale, 11), diffusion_number=ratio)
        pair = Thermal().solve(case, x, applied)
    return assess(domain, x, physics.sampled(domain, x, pair))


def follow(paths: dict[frozenset[str], Evaluated], policy: str) -> Row:
    current = frozenset[str]()
    first = paths[current]
    actions = []
    extra = unchanged = 0
    good_first = False
    for _ in range(2):
        before = paths[current]
        pick = next((a for a in before.offers[policy] if a not in current), None)
        if not pick:
            break
        extra += int(before.valid)
        current = current | {pick}
        actions.append(pick)
        unchanged += int(paths[current].key == before.key)
        if len(actions) == 1:
            good_first = not first.valid and paths[current].valid
    finish = paths[current].valid
    return dict(
        policy=policy,
        initial=first.valid,
        offered=" / ".join(first.offers[policy]),
        actions=" / ".join(actions),
        changes=len(actions),
        unchanged=unchanged,
        extra=extra,
        first_restored=good_first,
        adequate=finish,
        recovered=finish and not first.valid,
        spoiled=first.valid and not finish,
        avoidable=not finish and any(x.valid for x in paths.values()),
    )


def rows_for(key: str, domain: str, kind: str, paths: dict[frozenset[str], Evaluated]) -> list[Row]:
    choices = sorted(" + ".join(sorted(k)) or "keep" for k, p in paths.items() if p.valid)
    first = paths[frozenset()]
    base = dict(
        system=key,
        domain=domain,
        condition=kind,
        available=" / ".join(choices) or "none",
        single_change_possible=any(len(k) == 1 and o.valid for k, o in paths.items()),
        grids_checked=sum(p.verified_grids for p in paths.values()),
        **{
            k: round(first.observations[k], 11) if k in first.observations else ""
            for k in ("disagreement", "local", "total", "final_rise", "drop", "peak")
        },
    )
    return [base | follow(paths, policy) for policy in POLICIES]


def collect(source: str) -> list[Row]:
    rows = []
    if source == "retrospective":
        for p in problems("main"):
            paths = {action: historical(p, action) for action in settings(p.domain)}
            rows.extend(rows_for(p.key, p.domain, p.condition, paths))
    elif source == "validation":
        for domain, kinds in KINDS.items():
            for i in range(24):
                for kind in kinds:
                    paths = {action: new_path(domain, i, kind, action) for action in settings(domain)}
                    rows.extend(rows_for(sample_id(domain, i), domain, kind, paths))
    else:
        raise ValueError("unknown collection")
    return rows


def summary(rows: list[Row]) -> Row:
    if not rows or len(rows) % 3:
        raise ValueError("incomplete policy set")
    total = Counter((r["system"], r["condition"]) for r in rows)
    seen = {(r["system"], r["condition"], r["policy"]) for r in rows}
    if len(seen) != len(rows) or {r["policy"] for r in rows} != set(POLICIES) or any(v != 3 for v in total.values()):
        raise ValueError("unmatched policy set")
    out: Row = dict(
        cases=len(total), systems=len({k for k, _ in total}), grids=sum(r["grids_checked"] for r in rows if r["policy"] == "original")
    )
    for d in ("all", "heat", "flow"):
        out[d] = {}
        for name in POLICIES:
            subset = [r for r in rows if (d == "all" or r["domain"] == d) and r["policy"] == name]
            fields = ("initial", "first_restored", "changes", "unchanged", "extra", "adequate", "recovered", "spoiled", "avoidable")
            out[d][name] = dict(
                n=len(subset),
                impossible=sum(r["available"] == "none" for r in subset),
                **{k: sum(int(r[k]) for r in subset) for k in fields},
            )
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("source", choices=("retrospective", "validation"))
    ap.add_argument("--export", type=Path, help="Optional new directory for the tables.")
    args = ap.parse_args()
    rows = collect(args.source)
    report = json.dumps(summary(rows), sort_keys=True, indent=2, allow_nan=False) + "\n"
    if args.export:
        args.export.mkdir(exist_ok=True, parents=True)
        with (args.export / (args.source + ".csv")).open("x", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=rows[0].keys(), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        with (args.export / (args.source + ".json")).open("x", encoding="utf-8") as f:
            f.write(report)
    print(report, end="")


if __name__ == "__main__":
    main()
