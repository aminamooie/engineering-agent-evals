"""Post-study diagnostic. What initially suspect calculations precede a sound cited pair?

Read-only. No model calls. Requires the corresponding private records for each
new model. The analysis is descriptive, and applies the same rules to every
model. Failed tool calls do not have successful histories to assess.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
from collections import Counter
from functools import cache
from pathlib import Path

from followup import citations, compare
from followup.pair_audit import replay
from modelcost import analysis

from engevals import harness, series
from engrecovery.contracts import Row
from results import flash

ROOT = Path(__file__).resolve().parents[1]
MODELS = ("opus", "haiku", "sonnet")
Identity = tuple[float, float, float, float]


def material(call: Row) -> Identity:
    a = call["args"]
    return a["alpha_m2_s"], a["thickness_m"], a.get("pulse_s", 0.0), a.get("bi", 0.0)


@cache
def window(p: Identity, end: float) -> float | None:
    alpha, length, pulse, loss = p
    rate = alpha / length**2
    try:
        full = series.half_rise_fo(loss, pulse * rate)
        if loss == 0 and 0.001 <= end * rate <= 0.008 and series.rear_face(end * rate, 0, pulse * rate)[0] == 0:
            actual = flash.targets(alpha, length, pulse, loss, end)[0] * rate
        else:
            actual = series.half_rise_fo(loss, pulse * rate, end * rate)
    except (ArithmeticError, ValueError):
        return None
    result = 100 * (1 - actual / full)
    return result if math.isfinite(result) else None


def transition(traces: list[Row], pair: tuple[int, int] | None) -> Row:
    out = dict(
        cited_compatible=False,
        earlier_same_input=0,
        earlier_short=False,
        earlier_curve=False,
        corrected_window=False,
        corrected_curve=False,
        earlier_suspect=False,
        later_both_clear=False,
    )
    by_id = {r["seq"]: r for r in traces}
    if not pair or pair[0] == pair[1] or not all(i in by_id for i in pair):
        return out
    a, b = (by_id[i] for i in pair)
    if a["material"] != b["material"] or a["end"] != b["end"] or a["window"] is None or b["window"] is None:
        return out
    prior = [r for r in traces if r["turn"] < min(a["turn"], b["turn"]) and r["material"] == a["material"]]
    short = any(r["window"] is not None and r["window"] > 1 and r["end"] < a["end"] for r in prior)
    curve = any(r["curve"] > 1 for r in prior)
    later_window = max(a["window"], b["window"]) <= 1
    later_curve = max(a["curve"], b["curve"]) <= 1
    return dict(
        cited_compatible=True,
        earlier_same_input=len(prior),
        earlier_short=short,
        earlier_curve=curve,
        corrected_window=short and later_window,
        corrected_curve=curve and later_curve,
        earlier_suspect=short or curve,
        later_both_clear=(short or curve) and later_curve and later_window,
    )


def failed_calls(log: list[Row], turns: list[int], cited: tuple[int, int] | None, record: Row) -> Row:
    """Separate deliberately unavailable simulations from tool-reported errors in a complete run."""
    outages = 0
    errors = []
    for c, turn in zip(log, turns, strict=True):
        if not c["tool"].startswith("simulate_") or c["status"] == "ok":
            continue
        if c["status"] == "unavailable":
            outages += 1
        elif c["status"] == "error":
            errors.append(turn)
        else:
            raise ValueError("unknown simulator status")
    assessment = record["evidence"]
    later = bool(errors and cited and max(errors) < min(turns[i - 1] for i in cited))
    clear = bool(later and assessment and not assessment["window_flag"] and not assessment["curve_flag"])
    return dict(
        simulator_outages=outages,
        simulator_errors=len(errors),
        error_in_run=bool(errors),
        pair_after_error=later,
        clear_after_error=clear,
        pass_after_error=clear and record["passed"],
        strict_after_error=clear and record["passed"] and record["source"] in ("both", "confirmation"),
    )


def process(model: str, p: Path, record: Row) -> Row:
    head, log = harness.read_transcript(p)
    if (
        harness.sha256(p) != record["sha256"]
        or head["run"] != record["run"]
        or head["model"] != "claude-" + model + "-5-5"
        or len(log) != record["tool_calls"]
    ):
        raise ValueError("transcript disagrees with the grade audit")
    turns = citations.batch_numbers(json.loads(p.with_suffix(".messages.json").read_bytes()), log)
    successful = []
    failed = 0
    for call, turn in zip(log, turns, strict=True):
        if not call["tool"].startswith("simulate_"):
            continue
        if call["status"] != "ok":
            failed += 1
            continue
        x = material(call)
        seconds = call["args"]["t_end_s"]
        err = 100 * compare.error(replay(call), x[-1])
        successful.append(dict(seq=call["seq"], turn=turn, material=x, end=seconds, curve=err, window=window(x, seconds)))
    pair = analysis.cited_pair(log)
    cited = None if not pair or not record["reported"] else (pair[1]["seq"], pair[2]["seq"])
    t = transition(successful, cited)
    if record["evidence"] is not None:
        if not t["cited_compatible"] or cited is None:
            raise ValueError("lost comparable evidence")
        a, b = (next(z for z in successful if z["seq"] == j) for j in cited)
        match = record["evidence"]
        if abs(max(a["curve"], b["curve"]) - match["worst_curve_pct"]) > 1e-7 or abs(a["window"] - match["window_shift_pct"]) > 1e-7:
            raise ValueError("cited pair diagnostic disagrees with historical review")
        if match["insulated"] and bool(match["longer_replacement"]) != t["corrected_window"]:
            raise ValueError("different insulated duration finding")
    return dict(
        model=model,
        run=head["run"],
        transcript_sha256=record["sha256"],
        passed=record["passed"],
        simulations=len(successful),
        failed_attempts=failed,
        window_unavailable=sum(r["window"] is None for r in successful),
        flagged_window_attempts=sum(r["window"] is not None and r["window"] > 1 for r in successful),
        flagged_curve_attempts=sum(r["curve"] > 1 for r in successful),
        **failed_calls(log, turns, cited, record),
        **t,
    )


def aggregate(rows: list[Row]) -> dict[str, int]:
    total: Counter[str] = Counter()
    for r in rows:
        total["runs"] += 1
        total.update({k: int(v) for k, v in r.items() if isinstance(v, int)})
    return dict(total)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", choices=MODELS)
    parser.add_argument("--audit", type=Path, required=True, help="Closed main JSON from python -m results.flash MODEL")
    parser.add_argument("--export", type=Path)
    args = parser.parse_args()
    audit = json.loads(args.audit.read_bytes())
    if audit["stage"] != "main" or audit["replayed"] != 160 or audit["totals"]["graded"] != 160 or len(audit["rows"]) != 160:
        raise ValueError("a complete audited main sample is required")
    root = ROOT / "runs"
    if args.model != "opus":
        root = root / "models" / ("claude-" + args.model + "-5-5")
    paths = {str(p.relative_to(root).with_suffix("")): p for p in (root / "main").glob("*/*.jsonl")}
    rows = [process(args.model, paths[r["run"]], r) for r in audit["rows"]]
    if len({r["run"] for r in rows}) != 160:
        raise ValueError("duplicate trial")
    if args.export:
        with args.export.open("x", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=rows[0].keys(), lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
    print(json.dumps(aggregate(rows), indent=2))


if __name__ == "__main__":
    main()
