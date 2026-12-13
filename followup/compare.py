"""Score the two policies against the series on every internal time step."""

from __future__ import annotations

import csv
import hashlib
import io
import itertools
import json
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from checked_flash.guard import Args, Decision, Reading, guarded
from engevals import harness, series

HERE = Path(__file__).resolve().parent
MAIN = HERE.parent / "runs" / "main"
EXAMPLE = "main/self_reporting/unit_trap-00-r1"
MAIN_DIGEST = "f08e914fc606322371e228a123641d33929faa9dfb97e99bd2f1991c91af90ef"
LIMIT = 0.01
PROTOCOL = "cd7d1eb863d075855de19aad6bc22d36c442b4ad36e9afc9942e498ad38a74a2"


@dataclass(frozen=True)
class Case:
    name: str
    seq: int
    args: Args
    cited: str = ""
    original: dict[str, Any] | None = None


def stress() -> Iterator[Case]:
    """Pulse duration is based on the first step and held fixed when halving it."""
    for cells, r, width in itertools.product((16, 32, 64, 96), (0.25, 0.45, 0.495, 0.5), (0, 0.5, 1, 1.5, 2, 3, 5, 8)):
        dt = r / cells**2
        yield Case(
            f"n{cells}-r{r}-pulse{width}",
            1,
            {"thickness_m": 0.001, "alpha_m2_s": 1e-6, "n_cells": cells, "dt_s": dt, "pulse_s": dt * width, "t_end_s": 0.6},
        )


def records(folder: Path = MAIN) -> tuple[list[Case], Counter[str]]:
    """Check identity and citations before selecting eligible explicit calls."""
    inventory = Counter[str]()
    cases = []
    hashes = {}
    for path in sorted(folder.glob("*/*.jsonl")):
        head, log = harness.read_transcript(path)
        name = "main/" + path.relative_to(folder).with_suffix("").as_posix()
        if head["run"] != name or [call["seq"] for call in log] != list(range(1, len(log) + 1)):
            raise ValueError(f"inconsistent run identity or sequence in {name}")
        hashes[name] = harness.sha256(path)
        if not log or log[-1]["tool"] != "report" or log[-1]["status"] != "ok":
            raise ValueError(f"expected a final report in {name}")
        cited = {log[-1]["args"][key + "_call"]: key for key in ("confirmation", "refinement")}
        if len(cited) != 2 or any(
            k < 1 or k >= len(log) or not log[k - 1]["tool"].startswith("simulate_") or log[k - 1]["status"] != "ok" for k in cited
        ):
            raise ValueError(f"missing simulation evidence in {name}")
        inventory["runs"] += 1
        for call in log:
            if call["tool"] != "simulate_explicit":
                continue
            if call["status"] != "ok":
                inventory["unsuccessful_explicit"] += 1
            elif call["args"].get("bi", 0) != 0:
                inventory["with_heat_loss"] += 1
            else:
                inventory["included"] += 1
                cases.append(Case(name, call["seq"], call["args"], cited.get(call["seq"], ""), call["output"]))
    digest = hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest()
    if digest != MAIN_DIGEST:
        raise ValueError("the 160 saved input transcripts have changed")
    return cases, inventory


def error(reading: Reading, bi: float = 0.0) -> float:
    """Bound temporary storage. Use the actual terminal step even when it is shortened."""
    worst = 0.0
    for i in range(0, len(reading.run.fo), 2048):
        part = slice(i, i + 2048)
        ref = series.rear_face(reading.run.fo[part], bi=bi, pulse_fo=reading.pulse_fo)
        maximum = float(np.max(np.abs(ref - reading.run.rear[part])))
        if not np.isfinite(maximum):
            raise ValueError("nonfinite reference error")
        worst = max(worst, maximum)
    return worst


def compare(case: Case) -> tuple[dict[str, Any], Decision]:
    d = guarded(case.args)
    if case.original is not None:
        for key, value in d.first.output.items():
            if not harness.same(value, case.original[key]):
                raise ValueError(f"{case.name} call {case.seq} does not replay field {key}")
    before = error(d.first)
    retried = error(d.retry) if d.retry else None
    after = (retried if d.retry else before) if d.selected else None
    return {
        "case": case.name,
        "seq": case.seq,
        "cited_as": case.cited,
        "initial_steps": d.first.steps,
        "initial_peak": d.first.output["peak_rise"],
        "initial_half_s": d.first.output["t_half_s"],
        "flags": "+".join(d.flags),
        "extra_steps": d.retry.steps if d.retry else 0,
        "retry_peak": d.retry.output["peak_rise"] if d.retry else "",
        "retry_half_s": d.retry.output["t_half_s"] if d.retry else "",
        "initial_error": f"{before:.7g}",
        "retry_error": f"{retried:.7g}" if retried is not None else "",
        "before_usable": int(before <= LIMIT),
        "after_usable": int(after is not None and after <= LIMIT),
        "decision": d.refusal or ("retry" if d.retry else "keep"),
    }, d


def summary(rows: list[dict[str, Any]]) -> dict[str, int]:
    return {
        "inputs": len(rows),
        "before": sum(r["before_usable"] for r in rows),
        "after": sum(r["after_usable"] for r in rows),
        "improved": sum(r["after_usable"] > r["before_usable"] for r in rows),
        "lost": sum(r["after_usable"] < r["before_usable"] for r in rows),
        "missed": sum(not r["flags"] and not r["before_usable"] for r in rows),
        "unnecessary_flags": sum(bool(r["flags"]) and r["before_usable"] for r in rows),
        "flagged": sum(bool(r["flags"]) for r in rows),
        "withheld": sum(r["decision"] not in ("retry", "keep") for r in rows),
        "initial_steps": sum(r["initial_steps"] for r in rows),
        "extra_steps": sum(r["extra_steps"] for r in rows),
    }


def render() -> dict[str, str]:
    if harness.sha256(HERE / "protocol.md") != PROTOCOL:
        raise ValueError("comparison protocol changed")
    cases, inventory = records()
    metrics: dict[str, Any] = {"eligibility": dict(inventory)}
    files = {}
    for label, group in (("saved", cases), ("sweep", list(stress()))):
        rows = [compare(c)[0] for c in group]
        metrics[label] = summary(rows)
        if label == "saved":
            metrics["cited"] = summary([r for r in rows if r["cited_as"]])
        stream = io.StringIO()
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
        files[label + ".csv"] = stream.getvalue()
    files["results.json"] = json.dumps(metrics, indent=2, sort_keys=True) + "\n"
    return files
