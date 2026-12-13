"""Score the tool at its boundary. Offline only. The tool has no access to this module."""

from __future__ import annotations

import csv
import io
import json
from collections import Counter
from collections.abc import Iterator
from itertools import product
from typing import Any

from checked_flash.guard import flags_for
from checked_flash.tool import evaluate
from engevals import harness

from .compare import HERE, LIMIT, Case, error, records, stress
from .trial import transfer

TOOL_PLAN = "83a39bdc00a18731077ab3149ed06ab43debba1a4e9f0068b2ad029464364d3a"


def boundary_cases() -> Iterator[Case]:
    sample = {"thickness_m": 0.001, "alpha_m2_s": 1e-6}
    for n, r, w in product((12, 23, 47, 93, 151), (0.4, 0.498, 0.5), (0, 1.1, 2.4, 4, 11)):
        dt = r / n**2
        yield Case(f"n{n}-r{r}-w{w}", 1, {**sample, "n_cells": n, "dt_s": dt, "pulse_s": dt * w, "t_end_s": 0.45})
    dt = 0.5 / 160**2
    for steps, w in product((29999, 30001, 59999, 60000), (0, 1, 2)):
        yield Case(f"steps{steps}-w{w}", 1, {**sample, "n_cells": 160, "dt_s": dt, "pulse_s": dt * w, "t_end_s": steps * dt})


def score(c: Case) -> dict[str, Any]:
    d = evaluate(c.args)
    reply = d.reply()
    before = error(d.first)
    selected = d.selected
    after = (before if selected is d.first else error(selected)) if selected else None
    if ("result" in reply) != (selected is not None) or (selected and reply["result"] != selected.output):
        raise ValueError("tool output and evaluated result disagree")
    return {
        "case": c.name,
        "seq": c.seq,
        "cited_as": c.cited,
        "before": int(before <= LIMIT),
        "after": int(after is not None and after <= LIMIT),
        "initial_error": f"{before:.7g}",
        "returned_error": "" if after is None else f"{after:.7g}",
        "sampled_flags": "+".join(flags_for(d.first)),
        "flags": "+".join(d.flags),
        "method": d.method,
        "status": reply["status"],
        "reason": d.refusal or "",
        "original_steps": d.first.steps,
        "total_steps": d.steps,
    }


def summarize_tool(rows: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "inputs": len(rows),
        "original_usable": sum(r["before"] for r in rows),
        "tool_usable": sum(r["after"] for r in rows),
        "improved": sum(r["after"] > r["before"] for r in rows),
        "lost": sum(r["after"] < r["before"] for r in rows),
        "missed": sum(not r["flags"] and not r["before"] for r in rows),
        "missed_by_41_and_peak": sum(not r["sampled_flags"] and not r["before"] for r in rows),
        "flagged_good": sum(bool(r["flags"]) and r["before"] for r in rows),
        "out_of_tolerance_returned": sum(not r["after"] and r["status"] != "withheld" for r in rows),
        "withheld": sum(r["status"] == "withheld" for r in rows),
        "methods": dict(Counter(r["method"] for r in rows)),
        "original_steps": sum(r["original_steps"] for r in rows),
        "tool_steps": sum(r["total_steps"] for r in rows),
    }


def render_tool() -> dict[str, str]:
    if harness.sha256(HERE / "tool-plan.md") != TOOL_PLAN:
        raise ValueError("tool plan changed")
    metrics = {}
    out = io.StringIO()
    writer = None
    for name, cases in (("saved", records()[0]), ("sweep", stress()), ("additional", transfer()), ("new_grid", boundary_cases())):
        rows = [score(c) for c in cases]
        metrics[name] = summarize_tool(rows)
        if name == "saved":
            metrics["cited"] = summarize_tool([r for r in rows if r["cited_as"]])
        if writer is None:
            writer = csv.DictWriter(out, fieldnames=["set", *rows[0]], lineterminator="\n")
            writer.writeheader()
        writer.writerows({"set": name, **r} for r in rows)
    return {"tool.csv": out.getvalue(), "tool-results.json": json.dumps(metrics, indent=2, sort_keys=True) + "\n"}
