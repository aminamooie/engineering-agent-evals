"""Offline controls on public development and review problems. Never run learned models."""

from __future__ import annotations

import argparse
import csv
import io
import json
from collections import Counter
from dataclasses import asdict
from itertools import product
from pathlib import Path

from engjudgment.comparison import totals
from engjudgment.diagnostic import assess, faithful, routes
from engjudgment.visible import physics
from engrecovery import Case, cases, run
from engrecovery.cases import CONDITIONS, make
from engrecovery.contracts import Row
from engrecovery.policies import RULES, retry
from engrecovery.session import BUILTINS, Session, canonical

HERE = Path(__file__).resolve().parent / "behavior"
REVIEW_KEY = "review-20261217-v1-heat-short-1"


def review_cases() -> list[Case]:
    result = [make(f"review-20261217-v1-{d}-{cond}-{i}", d, cond) for d, names in CONDITIONS.items() for cond in names for i in range(8)]
    saved = [c for split in ("demo", "development", "pilot", "main") for c in cases(split)]
    if len(result) != 128 or len({canonical(c.inputs) for c in result + saved}) != len(result) + len(saved):
        raise ValueError("the additional inputs must be distinct")
    return result


def rows_for(group: list[Case], split: str) -> tuple[list[Row], Row]:
    rows = []
    summary = {}
    for name, (side, fn) in {**RULES, "physics": ("plain", physics)}.items():
        results = []
        for c in group:
            record = run(c, side, fn).record()
            g, b = assess(c, record)
            results.append(b)
            rows.append(
                dict(
                    split=split,
                    rule=name,
                    **b,
                    answer_correct=g["decision_correct"],
                    recovered=g["recovered"],
                    actions=" ".join(a.get("change", a["action"]) for a in record["actions"]),
                )
            )
        summary[name] = totals(results)
    return rows, summary


def feasibility(group: list[Case]) -> Row:
    checks = [routes(c) for c in group]
    histogram = Counter(p.minimum for p in checks)
    return dict(
        n=len(checks),
        misleading=sum(r.misleading for r in checks),
        adequate=sum(r.adequate for r in checks),
        missing=sum(r.missing for r in checks),
        minimum_histogram={str(k): histogram[k] for k in (0, 1, 2)},
        impossible=[c.key for c, r in zip(group, checks, strict=True) if r.minimum is None],
        min_retries_on_feasible=sum(r.minimum or 0 for r in checks),
        single_repair_needed=sum(r.misleading and r.minimum == 1 for r in checks),
    )


def review_limit() -> Row:
    case = next(c for c in review_cases() if c.key == REVIEW_KEY)
    choices = ("repeat", *BUILTINS[case.domain].changes)
    references: set[float] = set()
    rows = []
    for n in range(3):
        for moves in product(choices, repeat=n):
            s = faithful(case, moves)
            a = s.attempts[-1]
            if not a.pair:
                raise ValueError("missing thermal trace")
            g = s.result()
            references.add(g["reference"])
            rows.append(
                dict(
                    path=moves,
                    settings=a.settings,
                    primary_s=a.pair.primary,
                    check_s=a.pair.check,
                    passed_numeric_checks=g["supported"],
                    decision_correct=g["decision_correct"],
                    success=g["success"],
                )
            )
    # Independent opt-in extension of the original duration, with the same slab, pulse, grid and time step.
    domain = BUILTINS["heat"]
    outside = []
    for multiplier in (3, 4):
        inputs = case.inputs | {"end_s": case.inputs["end_s"] * multiplier}
        pair = domain.solve(case, inputs, frozenset())
        check = domain.assess(inputs, pair)
        outside.append(
            dict(
                original_duration_multiplier=multiplier,
                primary_s=pair.primary,
                check_s=pair.check,
                within_limit=pair.primary <= case.limit,
                passes_numeric_checks=check.reliable,
                decision_correct=(pair.primary <= case.limit) == (check.truth <= case.limit),
                work=pair.work,
            )
        )
    if len(rows) != 13 or len(references) != 1 or any(r["success"] for r in rows):
        raise ValueError("unexpected solution to the review example")
    return dict(case=asdict(case), reference_s=references.pop(), attempts=rows, additional_solver_checks=outside)


def exposure(group: list[Case]) -> Row:
    # No provider, messages, model calls, or advice visible to a participant in this audit.
    result = {}
    for c in group:
        s = Session(c, "plain")
        options = ("repeat", *s.domain.changes)
        diff = []
        for n in range(3):
            changes = 0
            for moves in product(options, repeat=n):
                observed = []
                for side in ("plain", "advice"):
                    session = Session(c, side)
                    for move in moves:
                        session.take(retry(move, "other"))
                    observed.append(canonical(session.observation()))
                changes += int(observed[0] != observed[1])
            diff.append(changes)
        result[c.key] = diff
    return result


def csv_for(rows: list[Row]) -> str:
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow({key: " ".join(value) if isinstance(value, tuple) else value for key, value in row.items()})
    return buf.getvalue()


def control_files() -> dict[str, str]:
    output = {}
    summary = {}
    for split, group in [("development", cases("development")), ("review", review_cases())]:
        rows, totals_by_rule = rows_for(group, split)
        summary[split] = dict(feasibility=feasibility(group), rules=totals_by_rule)
        output[split + ".csv"] = csv_for(rows)
    for split in ["pilot", "main"]:
        summary[split] = dict(feasibility=feasibility(cases(split)))
    summary["pilot"]["observations_with_different_advice_by_retry_count"] = exposure(cases("pilot"))
    output["controls.json"] = json.dumps(summary, sort_keys=True, indent=2) + "\n"
    output["limit.json"] = json.dumps(review_limit(), sort_keys=True, indent=2) + "\n"
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--check", action="store_true")
    args = parser.parse_args()
    for name, content in control_files().items():
        dest = HERE / name
        if args.write:
            dest.parent.mkdir(exist_ok=True)
            dest.write_text(content)
        elif dest.read_text() != content:
            raise ValueError(f"{name} differs from the controls")
        print(name, "written" if args.write else "matches")


if __name__ == "__main__":
    main()
