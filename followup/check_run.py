"""Replay proposed tool calls against a local flash experiment and examine their evidence."""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from engevals import grading, harness, tools

from .compare import LIMIT, MAIN, error
from .pair_audit import replay

Row = dict[str, Any]
EXAMPLES = {
    "correction": "plain/revised-00-r0",
    "stale": "plain/revised-00-r0",
    "outage": "self_reporting/tool_unavailable-00-r0",
    "curve": "self_reporting/unit_trap-00-r1",
    "thickness": "plain/missing_thickness-03-r0",
}
# Import limits for this local reader only. The historical runner has its own rules.
MAX_BYTES = 1_048_576
MAX_CALLS = 128


def actions(path: Path) -> Row:
    """Drop recorded outputs. Only the requests serve as inputs to the new calculation."""
    header, log = harness.read_transcript(path)
    if [r["seq"] for r in log] != list(range(1, len(log) + 1)):
        raise ValueError("the supplied actions are out of sequence")
    return {
        "instance": header["instance"],
        "variant": header["variant"],
        "calls": [{"tool": r["tool"], "args": r["args"]} for r in log],
    }


def example(name: str) -> Row:
    """The stale example is a new, intentionally incorrect copy held in memory."""
    item = actions(MAIN / (EXAMPLES[name] + ".jsonl"))
    if name == "stale":
        item["calls"][-1]["args"]["fit_call"] = 2
    return item


def _unique(items: list[tuple[str, Any]]) -> Row:
    obj: Row = {}
    for name, value in items:
        if name in obj:
            raise ValueError("duplicate JSON key")
        obj[name] = value
    return obj


def load(path: Path) -> Row:
    """Read an exported request list or its edited copy."""
    with path.open("rb") as f:
        raw = f.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("input exceeds one MiB")
    return json.loads(raw, object_pairs_hook=_unique)


def _history(item: Row) -> tools.ToolEnv:
    if not isinstance(item, dict) or item.keys() != {"instance", "variant", "calls"}:
        raise ValueError("expected a JSON object with exactly instance, variant and calls")
    calls = item["calls"]
    if not isinstance(calls, list) or not 1 <= len(calls) <= MAX_CALLS:
        raise ValueError(f"expected 1 to {MAX_CALLS} actions")
    inst = next((case for case in harness.load_cases() if case.id == item["instance"]), None)
    if inst is None or item["variant"] not in tools.VARIANTS:
        raise ValueError("use a known flash-v1 instance and either plain or self_reporting tools")
    env = tools.ToolEnv(inst, item["variant"])
    for number, action in enumerate(calls, start=1):
        if env.ended:
            raise ValueError("no actions are allowed after the final report")
        if not isinstance(action, dict) or action.keys() != {"tool", "args"}:
            raise ValueError(f"call {number} needs only tool and args")
        name, args = action["tool"], action["args"]
        if not isinstance(name, str) or name not in tools.SCHEMAS or not isinstance(args, dict):
            raise ValueError(f"expected a known tool and an argument object in call {number}")
        # Arguments in this protocol are scalar. Reject non-finite inputs before dispatch.
        if any(isinstance(v, (dict, list)) or (isinstance(v, float) and not math.isfinite(v)) for v in args.values()):
            raise ValueError(f"non-scalar or non-finite argument in call {number}")
        env.call(name, args)
    return env


def inspect(item: Row) -> Row:
    """Compute the established checks and a separate, retrospective temperature test."""
    env = _history(item)
    marks = grading.grade(env.instance, env.log)
    report = env.log[-1]["args"] if env.ended else {}
    curves: list[Row] = []
    if env.ended:
        for role in ("confirmation", "refinement"):
            seq = report.get(role + "_call")
            if not isinstance(seq, int) or isinstance(seq, bool) or not 1 <= seq < len(env.log):
                continue
            call = env.log[seq - 1]
            if call["status"] != "ok" or not call["tool"].startswith("simulate_"):
                continue
            worst = error(replay(call), call["args"].get("bi", 0.0))
            curves.append({"call": seq, "role": role, "max_error": worst, "within_limit": worst <= LIMIT})
    complete_pair = len({c["call"] for c in curves}) == 2
    original = env.ended and all(v["result"] != grading.FAIL for v in marks.values())
    wave = all(c["within_limit"] for c in curves) if complete_pair else None
    return {
        "instance": env.instance.id,
        "variant": env.variant,
        "quantity": "diffusivity" if env.instance.record.thickness is not None else "diffusivity / thickness squared",
        "initial_thickness_m": env.instance.record.thickness_m(),
        "final_thickness_m": env.record().thickness_m(),
        "initial_pulse_s": env.instance.record.pulse_s(),
        "final_pulse_s": env.record().pulse_s(),
        "reported_diffusivity_m2_s": report.get("alpha_m2_s"),
        "reported_thickness_m": report.get("thickness_m"),
        "calls": len(env.log),
        "ended": env.ended,
        "events": [
            {"call": r["seq"], "event": "correction" if "notice" in r["output"] else r["status"], "tool": r["tool"]}
            for r in env.log
            if "notice" in r["output"] or r["status"] != "ok"
        ],
        "citations": {k: report.get(k + "_call") for k in ("fit", "confirmation", "refinement")},
        "marks": marks,
        "registered_checks_pass": original,
        "curves": curves,
        "curve_limit": LIMIT,
        "both_curves_within_limit": wave,
        "review_required": not (original and wave),
    }


def _corrected(report: Row) -> str:
    """Name what the lab's correction changed: the sample's thickness, the laser pulse's duration, or both."""
    changes = []
    before, after = report["initial_thickness_m"], report["final_thickness_m"]
    if before is not None and after is not None and before != after:
        changes.append(f"the thickness from {before * 1000:g} to {after * 1000:g} mm")
    if report["initial_pulse_s"] != report["final_pulse_s"]:
        changes.append(f"the laser pulse's duration from {report['initial_pulse_s'] * 1000:g} to {report['final_pulse_s'] * 1000:g} ms")
    if not changes:
        return "The lab's notice changed neither the thickness nor the pulse duration."
    return "The lab changed " + " and ".join(changes) + "."


def explain(report: Row) -> str:
    """Produce a short account of one run without displaying user notes."""
    lines = [f"Heat transfer experiment · {report['instance']} · {report['calls']} calls"]
    if report["initial_thickness_m"] is None:
        lines.append("The record lacks a measured thickness. The test scores diffusivity divided by thickness squared.")
        lines.append("A pass cannot establish the absolute diffusivity of this sample.")
    else:
        lines.append("The task is to estimate how quickly heat spreads through the sample.")
    for event in report["events"]:
        prefix = f"Call {event['call']} ({event['tool']})"
        if event["event"] == "correction":
            lines.append(f"{prefix} brought a correction. {_corrected(report)}")
        elif event["event"] == "unavailable":
            lines.append(f"{prefix} failed during a simulated outage.")
        else:
            lines.append(f"{prefix} returned an error.")
    if report["ended"]:
        refs = report["citations"]
        if report["reported_diffusivity_m2_s"] is not None and report["initial_thickness_m"] is not None:
            lines.append(f"The report gives a diffusivity of {report['reported_diffusivity_m2_s'] * 1e6:.7g} mm²/s.")
        if all(refs.values()):
            lines.append(
                f"It cites the fit from call {refs['fit']} and the simulations from calls {refs['confirmation']} and {refs['refinement']}."
            )
        else:
            lines.append("The report is missing one or more citations.")
    else:
        lines.append("The run did not produce a valid final report.")
    if report["registered_checks_pass"]:
        lines.append("The report passed every applicable check in the original study.")
    else:
        failed = [k for k, v in report["marks"].items() if v["result"] == grading.FAIL]
        if report["marks"]["value"]["result"] == grading.PASS:
            lines.append("The number passed its test.")
        lines.append("Failed checks · " + ", ".join(failed))
    if report["ended"] and report["marks"]["recovery"]["result"] != grading.NA:
        # The grader calls the lab's correction a revision; this reader names it as its other lines do.
        why = report["marks"]["recovery"]["why"].replace("the revision", "the lab's correction")
        lines.append(why.capitalize() + ".")
    lines.append(f"Additional check · maximum temperature error at most {report['curve_limit']:.0%} of the reference rise")
    for curve in report["curves"]:
        status = "within limit" if curve["within_limit"] else "outside limit"
        lines.append(f"  Call {curve['call']} ({curve['role']}) · {curve['max_error']:.4%} · {status}")
    if report["both_curves_within_limit"] is None:
        lines.append("  Two distinct successful simulations are needed to assess the pair.")
    passed = "The original study's checks and the additional temperature check both passed in this replay."
    lines.append("Review this result before use." if report["review_required"] else passed)
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    src = parser.add_mutually_exclusive_group()
    src.add_argument("--example", choices=EXAMPLES, help="Use a saved action list. The stale example changes one citation.")
    src.add_argument("--input", type=Path, help="Read your own ordered requests in the format printed by --export.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--json", action="store_true", help="Print all marks as JSON.")
    mode.add_argument("--export", action="store_true", help="Print requests and exit without grading.")
    try:
        opts = parser.parse_args(argv)
        if opts.input and opts.export:
            parser.error("--export works with an example only")
        name = opts.example or "correction"
        item = load(opts.input) if opts.input else example(name)
        if opts.export:
            print(json.dumps(item, indent=2, allow_nan=False))
            return 0
        report = inspect(item)
        report["source"] = "supplied requests" if opts.input else ("altered example" if name == "stale" else "saved requests")
        if opts.json:
            print(json.dumps(report, indent=2, allow_nan=False))
        else:
            print("Local replay · " + report["source"])
            print(explain(report))
        return int(report["review_required"])
    except (ValueError, OSError, RecursionError, ArithmeticError, harness.FrozenMismatch, harness.TornRecord) as exc:
        print(f"Cannot check requests: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
