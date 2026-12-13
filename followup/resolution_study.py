"""Offline study. Only this scorer reads the series reference. See resolution-plan.md."""

from __future__ import annotations

import argparse
import csv
import io
import json
import random
from collections.abc import Iterator
from typing import Any

from checked_flash.guard import Reading
from checked_flash.resolution import MAX_WORK, resolve, work
from checked_flash.tool import evaluate
from engevals import harness

from .compare import HERE, LIMIT, Case, error, records
from .grid_view import assets
from .score_tool import boundary_cases

PLAN = "48f0c60c6c48b63b8d70b309c2e3c27460ee1f0cf8f94a2cd40bf3761f190189"
RANGES = ((4, 7), (8, 15), (16, 31), (32, 63), (64, 159))
POLICIES = ("requested", "shape", "minimum", "agreement")
Row = dict[str, Any]


def fresh() -> Iterator[Case]:
    rng = random.Random(73142026)
    for lo, hi in RANGES:
        for j in range(24):
            a, b, c, d, e = (rng.random() for _ in range(5))
            n = lo + int(a * (hi - lo + 1))
            r = 0.5 if j % 3 == 0 else 0.10 + 0.40 * b
            length = 0.0006 + 0.002 * c
            seconds = length**2 / 1e-6
            dt = r / n**2 * seconds
            yield Case(
                f"trial-{lo}-{hi}-{j:02}",
                1,
                {
                    "thickness_m": length,
                    "alpha_m2_s": 1e-6,
                    "n_cells": n,
                    "dt_s": dt,
                    "pulse_s": 0.0 if j % 4 == 0 else 9 * d * dt,
                    "t_end_s": min(0.40 + 0.4 * e, 59000 * r / n**2) * seconds,
                },
            )


def measure(group: str, c: Case) -> Row:
    shape = evaluate(c.args)
    minimum = resolve(c.args, "minimum")
    agreement = resolve(c.args, "agreement")
    initial = shape.first
    row: Row = {
        "set": group,
        "case": c.name,
        "seq": c.seq,
        "cited_as": c.cited,
        "cells": initial.n_cells,
        "dt_s": initial.dt,
        "alpha_m2_s": c.args["alpha_m2_s"],
        "thickness_m": c.args["thickness_m"],
        "pulse_s": c.args.get("pulse_s", 0.0),
        "t_end_s": c.args["t_end_s"],
    }
    if c.original is not None and not all(harness.same(v, c.original[k]) for k, v in initial.output.items()):
        raise ValueError(f"cannot replay {c.name} {c.seq}")

    # Compare the selected arrays independently after all selection decisions.
    # Shared solves count in full for each policy.
    def add(k: str, selected: Reading | None, updates: int, reason: str | None = None) -> None:
        if not 0 <= updates <= MAX_WORK:
            raise ValueError("work limit")
        row[k + "_work"] = updates
        row[k + "_reason"] = reason or ""
        row[k + "_grid"] = "" if selected is None else selected.n_cells
        if selected is None:
            row[k + "_error"] = ""
            row[k] = "withheld"
        else:
            err = error(selected)
            row[k + "_error"] = f"{err:.7g}"
            row[k] = "accurate" if err <= LIMIT else "inaccurate"

    add("requested", initial, initial.steps * (initial.n_cells + 1))
    add("shape", shape.selected, work(shape), shape.refusal)
    for choice in (minimum, agreement):
        reply = choice.reply()
        if (choice.selected is None) != ("result" not in reply) or (choice.selected and reply["result"] != choice.selected.output):
            raise ValueError("scored the wrong return")
        add(choice.policy, choice.selected, choice.updates, choice.refusal)
    row["agreement_gaps"] = "|".join(f"{d:.7g}" for d in agreement.differences)
    return row


def summarize(rows: list[Row]) -> dict[str, dict[str, int]]:
    return {
        k: {
            "inputs": len(rows),
            "accurate": sum(r[k] == "accurate" for r in rows),
            "inaccurate": sum(r[k] == "inaccurate" for r in rows),
            "withheld": sum(r[k] == "withheld" for r in rows),
            "gained_vs_shape": sum(r[k] == "accurate" and r["shape"] != "accurate" for r in rows),
            "lost_vs_shape": sum(r[k] != "accurate" and r["shape"] == "accurate" for r in rows),
            "bad_to_refusal": sum(r[k] == "withheld" and r["shape"] == "inaccurate" for r in rows),
            "node_updates": sum(r[k + "_work"] for r in rows),
        }
        for k in POLICIES
    }


def render_resolution() -> dict[str, str]:
    if harness.sha256(HERE / "resolution-plan.md") != PLAN:
        raise ValueError("resolution plan changed")
    with (HERE / "tool.csv").open(encoding="utf-8", newline="") as file:
        old = {(r["set"], r["case"], int(r["seq"])): r for r in csv.DictReader(file) if r["set"] in {"saved", "new_grid"}}
    table: list[Row] = []
    results = {}
    for name, cases in (("saved", records()[0]), ("new_grid", list(boundary_cases())), ("fresh", list(fresh()))):
        rows = [measure(name, c) for c in cases]
        table.extend(rows)
        if name != "fresh":
            for r in rows:
                original = old.pop((name, r["case"], r["seq"]))
                if (
                    int(original["before"]) != (r["requested"] == "accurate")
                    or int(original["after"]) != (r["shape"] == "accurate")
                    or (original["status"] == "withheld") != (r["shape"] == "withheld")
                    or int(original["total_steps"]) * (r["cells"] + 1) != r["shape_work"]
                ):
                    raise ValueError(f"earlier shape comparison differs on {r['case']}")
        results[name] = summarize(rows)
        if name == "saved":
            results["cited"] = summarize([r for r in rows if r["cited_as"]])
        if name == "fresh":
            for lo, hi in RANGES:
                results[f"fresh-{lo}-{hi}"] = summarize([r for r in rows if lo <= r["cells"] <= hi])
    if old or len(table) != 336:
        raise ValueError("different input set")
    report = io.StringIO()
    writer = csv.DictWriter(report, fieldnames=list(table[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(table)
    return {"resolution.csv": report.getvalue(), "resolution.json": json.dumps(results, indent=2) + "\n", **assets(table, results)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    flag = parser.add_mutually_exclusive_group(required=True)
    flag.add_argument("--write", action="store_true")
    flag.add_argument("--check", action="store_true")
    args = parser.parse_args()
    for name, text in render_resolution().items():
        file = HERE / name
        if args.write:
            file.write_bytes(text.encode())
        if not file.is_file() or text.encode() != file.read_bytes():
            print("Different or missing:", name)
            return 1
    print("All 336 rows, summaries, worked input, figure and explorer match.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
