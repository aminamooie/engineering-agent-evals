"""Four policies on identical inputs. Solver work is measured in time steps, not wall time."""

from __future__ import annotations

import csv
import io
import json
import random
from collections.abc import Iterator
from typing import Any

from checked_flash.guard import StepLimit, solve
from checked_flash.split import split_step
from engevals import harness

from .compare import HERE, LIMIT, PROTOCOL, Case, compare, error, records, stress

PLAN = "8a0cb7de798d5c458a275e67dcbe448674417a465b4470b8c564dbd70af37f5c"
POLICIES = ("original", "retry", "half", "split")


def transfer() -> Iterator[Case]:
    rng = random.Random(20261213)
    for i in range(96):
        a, b, c, d = (rng.random() for _ in range(4))
        n = 12 + int(69 * a)
        r = 0.5 if i % 3 == 0 else 0.20 + 0.30 * b
        dt = r / n**2
        pulse = 0.0 if i % 5 == 0 else 12 * c * dt
        yield Case(
            f"additional-{i:02}",
            1,
            {"thickness_m": 0.001, "alpha_m2_s": 1e-6, "n_cells": n, "pulse_s": pulse, "dt_s": dt, "t_end_s": 0.35 + 0.5 * d},
        )


def trial(case: Case) -> dict[str, Any]:
    row, d = compare(case)
    out = {
        "case": case.name,
        "seq": case.seq,
        "cited_as": case.cited,
        "cells": d.first.n_cells,
        "original_dt_s": f"{d.first.dt:.10g}",
        "pulse_s": f"{case.args.get('pulse_s', 0):.10g}",
        "end_s": f"{case.args['t_end_s']:.10g}",
        "original_error": row["initial_error"],
        "original_steps": row["initial_steps"],
        "original_usable": row["before_usable"],
        "retry_error": row["initial_error"] if d.selected is d.first else row["retry_error"] if d.selected else "",
        "retry_steps": row["initial_steps"] + row["extra_steps"],
        "retry_usable": row["after_usable"],
    }
    for policy in ("half", "split"):
        try:
            choice = solve({**case.args, "dt_s": d.first.dt / 2}) if policy == "half" else split_step(case.args)
        except StepLimit:
            out[policy + "_error"] = ""
            out[policy + "_steps"] = 0
            out[policy + "_usable"] = 0
        else:
            e = error(choice)
            out[policy + "_error"] = f"{e:.7g}"
            out[policy + "_steps"] = choice.steps
            out[policy + "_usable"] = int(e <= LIMIT)
    return out


def summarize(rows: list[dict[str, Any]]) -> dict[str, dict[str, int]]:
    return {
        key: {
            "usable": sum(r[key + "_usable"] for r in rows),
            "lost": sum(r[key + "_usable"] < r["original_usable"] for r in rows),
            "improved": sum(r[key + "_usable"] > r["original_usable"] for r in rows),
            "withheld": sum(r[key + "_error"] == "" for r in rows),
            "steps": sum(r[key + "_steps"] for r in rows),
            "inputs": len(rows),
        }
        for key in POLICIES
    }


def render_trials() -> dict[str, str]:
    if harness.sha256(HERE / "split-plan.md") != PLAN or harness.sha256(HERE / "protocol.md") != PROTOCOL:
        raise ValueError("comparison plan changed")
    files = {}
    results = {}
    for name, cases in (("saved", records()[0]), ("sweep", list(stress())), ("additional", list(transfer()))):
        rows = [trial(c) for c in cases]
        results[name] = summarize(rows)
        if name == "saved":
            results["cited"] = summarize([r for r in rows if r["cited_as"]])
        stream = io.StringIO()
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
        files[f"{name}-comparison.csv"] = stream.getvalue()
    files["comparison.json"] = json.dumps(results, sort_keys=True, indent=2) + "\n"
    return files
