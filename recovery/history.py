"""Retrospective diagnostics. No file in the original study or its follow-ups is rewritten."""

from __future__ import annotations

import argparse
import csv
import io
import json
import math
from collections import Counter
from functools import cache
from pathlib import Path
from typing import Any

import numpy as np
from followup import citations, compare
from followup.pair_audit import replay

from engevals import grading, harness, series, tools

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
Row = dict[str, Any]


def source(value: float, first: float, second: float) -> str:
    """Equality at the precision delivered by the tool. It cannot identify the author's intent."""
    if value == first == second:
        return "both"
    if value == first:
        return "confirmation"
    return "refinement" if value == second else "neither"


def physics(call: Row) -> tuple[float, float, float, float]:
    args = call["args"]
    return (args["alpha_m2_s"], args["thickness_m"], args.get("pulse_s", 0.0), args.get("bi", 0.0))


@cache
def rule(order: int) -> tuple[Any, Any]:
    x, weights = np.polynomial.legendre.leggauss(order)
    return (x + 1) / 2, weights / 2


def image_half(rate: float, pulse: float, end: float, order: int) -> float:
    """Reflected heat sources, integrated through a rectangular pulse. Insulated archive only."""
    x, w = rule(order)
    offsets = (2 * np.arange(32) + 1) ** 2 / 4

    def response(t: float) -> float:
        if t <= 0:
            return 0.0
        width = min(t, pulse)
        z = (t - width * x) * rate
        y = 2 * np.exp(-offsets[:, None] / z).sum(axis=0) / np.sqrt(np.pi * z)
        return float(y @ w) * (width / pulse if pulse else 1.0)

    hi = min(end, pulse + 1 / rate)
    if hi <= 0 or hi * rate >= 20 or (math.isfinite(end) and end * rate >= 20):
        raise ValueError("outside the checked range for the image sum")
    target = 0.5 if math.isinf(end) else response(end) / 2
    return series.find_root(lambda t: response(t) - target, 0, hi)


@cache
def targets(alpha: float, length: float, pulse: float, bi: float, end: float) -> tuple[float, float]:
    rate = alpha / length**2

    def half(horizon: float) -> float:
        value = series.half_rise_fo(bi, pulse * rate, horizon * rate) / rate
        if not bi:
            for order in (32, 64):
                alt = image_half(rate, pulse, horizon, order)
                if not math.isclose(value, alt, rel_tol=1e-8, abs_tol=1e-10):
                    raise ValueError("independent insulated references disagree")
        return value

    return half(end), half(math.inf)


def change(log: list[Row], value: float) -> list[Row]:
    last = log[-1]
    return [*log[:-1], {**last, "args": {**last["args"], "t_half_sim_s": value}}]


def describe(path: Path, cases: dict[str, Any]) -> Row:
    header, log = harness.read_transcript(path)
    report = log[-1]["args"]
    case = cases[header["instance"]]
    run = header["run"]
    if (
        header["ending"] != "reported"
        or header["cases_sha256"] != harness.sha256(harness.CASES)
        or run != "/".join(path.with_suffix("").parts[-3:])
        or log[-1]["tool"] != "report"
        or [c["seq"] for c in log] != list(range(1, len(log) + 1))
    ):
        raise ValueError(f"need a complete, named report on the registered case set in {path.name}")
    turns = citations.batch_numbers(json.loads(path.with_suffix(".messages.json").read_text()), log)

    def passes(rows: list[Row]) -> bool:
        return not any(v["result"] == grading.FAIL for v in grading.grade(case, rows).values())

    a, b = [log[report[k + "_call"] - 1] for k in ("confirmation", "refinement")]
    end = a["args"]["t_end_s"]
    if a["seq"] == b["seq"] or physics(a) != physics(b) or end != b["args"]["t_end_s"]:
        raise ValueError(f"invalid pair in {run}")
    bi = physics(a)[3]
    window, full = targets(*physics(a), end)
    t, other = (r["output"]["t_half_s"] for r in (a, b))
    earlier: list[tuple[int, float]] = []
    count = 0
    for r in log:
        if not r["tool"].startswith("simulate_") or r["status"] != "ok" or physics(r)[3]:
            continue
        count += 1
        old = r["args"]["t_end_s"]
        if old < end and physics(r) == physics(a) and all(turns[r["seq"] - 1] < turns[v["seq"] - 1] for v in (a, b)):
            w, f = targets(*physics(r), old)
            earlier.append((r["seq"], 100 * (1 - w / f)))
    errors = [100 * compare.error(replay(r), bi) for r in (a, b)]
    shift = 100 * (1 - window / full)
    return dict(
        run=run,
        record=header["instance"],
        model=header["model"],
        sha256=harness.sha256(path),
        registered_pass=passes(log),
        insulated=not bi,
        insulated_calls=count,
        confirmation=a["seq"],
        refinement=b["seq"],
        source_match=source(report["t_half_sim_s"], t, other),
        other_time_control_pass=passes(change(log, other)),
        plus_1pct_control_pass=passes(change(log, 1.01 * t)),
        end_s=end,
        observed_s=t,
        reference_window_s=window,
        reference_full_s=full,
        window_shift_pct=shift,
        timing_error_pct=100 * (t / full - 1),
        worst_curve_pct=max(errors),
        curve_flag=max(errors) > 1,
        window_flag=shift > 1,
        earlier_short_calls=" ".join(str(k) for k, delta in earlier if delta > 1),
        longer_replacement=bool(not bi and shift <= 1 and any(delta > 1 for _, delta in earlier)),
    )


def duration_only() -> list[Row]:
    """Play the original calls again, then change just the end time to the end of the record."""
    h, log = harness.read_transcript(ROOT / "runs/main/self_reporting/finite_pulse-03-r1.jsonl")
    case = next(c for c in harness.load_cases() if c.id == h["instance"])
    data = log[0]["output"]
    if data["time_unit"] != "s":
        raise ValueError("expected the recorded time in seconds")
    pairs = []
    for r in log[3:5]:
        env = tools.ToolEnv(case, h["variant"])
        if not harness.same(env.call(r["tool"], r["args"].copy()), r["output"]):
            raise ValueError("the original simulation did not replay")
        end = data["t"][-1]
        fresh = env.call(r["tool"], dict(r["args"], t_end_s=end))
        full = targets(*physics(r), end)[1]
        pairs.append(
            dict(
                call=r["seq"],
                held_alpha_m2_s=physics(r)[0],
                end_s=end,
                original_s=r["output"]["t_half_s"],
                reference_s=full,
                extended_s=fresh["t_half_s"],
                error_pct=100 * (fresh["t_half_s"] / full - 1),
            )
        )
    return pairs


def summarize(rows: list[Row]) -> Row:
    insulated = [r for r in rows if r["insulated"]]
    replacements = [r for r in rows if r["longer_replacement"]]
    return {
        "reports": len(rows),
        "registered_pass": sum(r["registered_pass"] for r in rows),
        "exact_matches": dict(Counter(r["source_match"] for r in rows)),
        "other_time_control_pass": sum(r["other_time_control_pass"] for r in rows),
        "plus_1pct_control_pass": sum(r["plus_1pct_control_pass"] for r in rows),
        "insulated_reports": len(insulated),
        "insulated_calls": sum(r["insulated_calls"] for r in rows),
        "later_longer_pairs": len(replacements),
        "distinct_records_with_later_pairs": len({r["record"] for r in replacements}),
        "insulated_window_flags": [r["run"] for r in insulated if r["window_flag"]],
        "insulated_window_sensitivity_pct": {str(t): sum(r["window_shift_pct"] > t for r in insulated) for t in (0.5, 1, 2)},
        "lossy_window_flags": [r["run"] for r in rows if not r["insulated"] and r["window_flag"]],
        "curve_flags": [r["run"] for r in rows if r["curve_flag"]],
    }


def formatted(v: Any) -> Any:
    return float(f"{v:.7g}") if isinstance(v, float) else v


def table(rows: list[Row]) -> str:
    stream = io.StringIO()
    writer = csv.DictWriter(stream, list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows({k: formatted(v) for k, v in r.items()} for r in rows)
    return stream.getvalue()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--write", action="store_true", help="refresh derived Opus files only")
    mode.add_argument("--pilot", type=Path, help="inspect one separate, four-report local pilot folder in memory")
    args = parser.parse_args()
    cases = {case.id: case for case in harness.load_cases()}
    if args.pilot:
        paths = sorted(args.pilot.glob("*/*.jsonl"))
        if len(paths) != 4 or args.pilot.name != "pilot":
            parser.error("expected four pilot records")
        local = [describe(p, cases) for p in paths]
        if len({r["model"] for r in local}) != 1 or {r["run"] for r in local} != {
            f"pilot/{variant}/{case}-r0" for variant in ("plain", "self_reporting") for case in ("unit_trap-00", "heat_loss-00")
        }:
            parser.error("expected one four-report flash pilot")
        print(json.dumps(summarize(local), indent=2))
        return 0
    compare.records()
    rows = [describe(p, cases) for p in sorted(compare.MAIN.glob("*/*.jsonl"))]
    summary = summarize(rows)
    summary["duration_only"] = [{k: formatted(v) for k, v in r.items()} for r in duration_only()]
    doc = json.dumps(summary, indent=2, sort_keys=True) + "\n"
    print(doc, end="")
    for name, content in (("history.json", doc), ("history.csv", table(rows))):
        target = HERE / name
        if args.write:
            target.write_text(content)
        elif target.read_text() != content:
            raise ValueError(f"retrospective results differ in {name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
