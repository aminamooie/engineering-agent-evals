"""Test what the original grader notices if only one citation in a passing report changes."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
from collections import Counter
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from engevals import grading, harness
from engevals.instances import Instance

from .compare import HERE, MAIN, records

PLAN = "4c72a8d2ea07640e58257ae5fbfe11213073514955104ba045c35d8cc2aea244"
BATCH_DIGEST = "5bda466f8ff0a3bbace1bbd88b0bbfabbf2326fe82f289599cd7ea743e03821c"
Row = dict[str, Any]
Log = list[Row]
Marks = dict[str, dict[str, str]]


@dataclass(frozen=True)
class Pair:
    run: str
    event: str
    event_seq: int
    event_turn: int
    event_tool: str
    field: str
    cited_seq: int
    cited_turn: int
    cited_tool: str
    fit: int
    confirmation: int
    refinement: int
    same_turn_stale: int
    later_turn_stale: int
    corrected_parameter: str
    old_setting: float | None
    new_setting: float | None
    reported_alpha_m2_s: float
    reported_half_s: float
    event_alpha_m2_s: float | None
    original_failures: str
    control_failures: str


def batch_numbers(messages: list[Row], log: Log) -> list[int]:
    """An event returned midway through a batch was invisible when the batch was requested."""
    calls, turns = [], []
    turn = 0
    for message in messages:
        if message["role"] != "assistant":
            continue
        turn += 1
        for item in message["content"]:
            if item.get("type") == "tool_use":
                calls.append((item["name"], item["input"]))
                turns.append(turn)
    if calls != [(r["tool"], r["args"]) for r in log]:
        raise ValueError("message calls disagree with tool log")
    return turns


def substitute(log: Log, field: str, seq: int) -> Log:
    """Path-copy only the report and its arguments. No log is ever written."""
    if field not in ("fit_call", "confirmation_call") or not 1 <= seq < len(log):
        raise ValueError("expected a reference to a preceding call")
    report = log[-1]
    if report["tool"] != "report" or report["status"] != "ok" or field not in report["args"]:
        raise ValueError("missing report or citation")
    if report["args"][field] == seq:
        raise ValueError("citation did not change")
    return [*log[:-1], {**report, "args": {**report["args"], field: seq}}]


def failures(marks: Marks) -> str:
    """Store all failed criteria. An inapplicable criterion cannot count as a pass on its own."""
    if any(marks[key]["result"] not in (grading.PASS, grading.FAIL) for key in ("recovery", "value")):
        raise ValueError("the control requires applicable recovery and value checks")
    return " ".join(k for k in grading.CHECKS if marks[k]["result"] == grading.FAIL)


def audit(run: str, inst: Instance, log: Log, messages: list[Row]) -> Pair:
    turns = batch_numbers(messages, log)
    events = [r for r in log if r["status"] == "unavailable" or "notice" in r["output"]]
    if len(events) != 1:
        raise ValueError(f"{run} needs exactly one event")
    event = events[0]
    seq = event["seq"]
    turn = turns[seq - 1]
    same = later = 0
    key = ""
    if inst.revision:
        if "notice" not in event["output"] or not event["tool"].startswith("fit_") or event["status"] != "ok":
            raise ValueError(f"missing successful fit with notice in {run}")
        key = "thickness_m" if inst.revision.thickness is not None else "pulse_s"
        old = event["args"][key]
        prior = inst.record.thickness_m() if key == "thickness_m" else inst.record.pulse_s()
        if prior is None or not math.isclose(old, prior, rel_tol=1e-6):
            raise ValueError(f"{run} event fit did not use the previous record")
        for row in log[seq:]:
            if row["tool"].startswith("fit_") and row["args"].get(key) == old:
                if turns[row["seq"] - 1] == turn:
                    same += 1
                else:
                    later += 1
        event_name = "correction"
    elif inst.outage and event["status"] == "unavailable" and event["tool"].startswith(inst.outage + "_"):
        event_name = "outage"
    else:
        raise ValueError(f"event does not agree with the case in {run}")
    field = "confirmation_call" if inst.outage == "simulate" else "fit_call"
    args = log[-1]["args"]
    original_seq = args[field]
    control = substitute(log, field, seq)
    original_marks = grading.grade(inst, log)
    modified_marks = grading.grade(inst, control)
    if original_marks["value"] != modified_marks["value"]:
        raise ValueError(f"the reported value score changed in {run}")
    return Pair(
        run,
        event_name,
        seq,
        turn,
        event["tool"],
        field,
        original_seq,
        turns[original_seq - 1],
        log[original_seq - 1]["tool"],
        args["fit_call"],
        args["confirmation_call"],
        args["refinement_call"],
        same,
        later,
        key,
        event["args"].get(key),
        log[original_seq - 1]["args"].get(key),
        args["alpha_m2_s"],
        args["t_half_sim_s"],
        event["output"].get("alpha_m2_s"),
        failures(original_marks),
        failures(modified_marks),
    )


def pairs(folder: Path = MAIN) -> list[Pair]:
    if harness.sha256(HERE / "citation-plan.md") != PLAN:
        raise ValueError("citation plan changed")
    records(folder)  # includes a digest of all 160 main tool logs and their paths
    cases = {c.id: c for c in harness.load_cases() if c.revision or c.outage}
    result = []
    hashes = {}
    for case_id, inst in cases.items():
        for arm in ("plain", "self_reporting"):
            for repeat in range(2):
                path = folder / arm / f"{case_id}-r{repeat}.jsonl"
                head, log = harness.read_transcript(path)
                if head["instance"] != case_id or head["variant"] != arm:
                    raise ValueError(f"inconsistent case or tool configuration in {head['run']}")
                source = path.with_suffix(".messages.json")
                content = source.read_bytes()
                hashes[source.relative_to(folder).as_posix()] = hashlib.sha256(content).hexdigest()
                messages = json.loads(content)
                result.append(audit(head["run"], inst, log, messages))
    if Counter(p.event for p in result) != {"correction": 20, "outage": 20}:
        raise ValueError("expected twenty runs for each event")
    if hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest() != BATCH_DIGEST:
        raise ValueError("the recorded response batches have changed")
    return result


def totals(rows: Sequence[Pair]) -> list[dict[str, str | int]]:
    summary = []
    for category in ("correction", "outage"):
        group = [p for p in rows if p.event == category]
        for variant in ("original", "control"):
            failed = [set(getattr(p, variant + "_failures").split()) for p in group]
            summary.append(
                {
                    "event": category,
                    "citation": variant,
                    "reports": len(group),
                    "value_pass": sum("value" not in f for f in failed),
                    "recovery_pass": sum("recovery" not in f for f in failed),
                    "pass_without_recovery": sum(not (f - {"recovery"}) for f in failed),
                    "pass_all": sum(not f for f in failed),
                    "recovery_alone_decisive": sum(f == {"recovery"} for f in failed),
                }
            )
    return summary


def _csv(rows: list[Row]) -> str:
    f = io.StringIO(newline="")
    w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return f.getvalue()


def render_citations() -> dict[str, str]:
    items = pairs()
    rows = [asdict(p) for p in items]
    return {
        "citations.csv": _csv(rows),
        "citation-totals.csv": _csv(totals(items)),
        "citation-data.js": "const citationPairs = " + json.dumps(rows, allow_nan=False, separators=(",", ":")) + ";\n",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--write", action="store_true", help="write the control tables and viewer data")
    action.add_argument("--check", action="store_true", help="fail on drift in the control tables")
    args = parser.parse_args(argv)
    try:
        files = render_citations()
        print(files["citation-totals.csv"], end="")
        for name, text in files.items():
            out = HERE / name
            if args.write:
                out.write_bytes(text.encode("utf-8"))
            if args.check and (not out.is_file() or out.read_bytes() != text.encode("utf-8")):
                print("Missing or different:", name)
                return 1
    except (OSError, ValueError, KeyError, IndexError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
