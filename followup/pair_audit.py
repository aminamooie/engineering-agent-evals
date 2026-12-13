"""Score both full simulation histories behind each final report, without changing its grade."""

from __future__ import annotations

import argparse
import csv
import io
import json
import math
from collections import Counter
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from checked_flash.guard import Reading, observation
from checked_flash.pair import Pair, evaluate_pair, separated
from checked_flash.tool import evaluate
from engevals import grading, harness, numerics, series, tools

from .compare import HERE, LIMIT, MAIN, error, records

PLAN = "dd1a257fbc6ac4458782cee162c562b3cb656423cf90e7ef0b25282ea79934ec"
Row = dict[str, Any]
THRESHOLDS = (0.005, LIMIT, 0.02, 0.05)


def replay(call: Row) -> Reading:
    """Reconstruct every solver step. Neither a recorded peak time nor any fit is needed."""
    if call["tool"] not in ("simulate_explicit", "simulate_implicit") or call["status"] != "ok":
        raise ValueError("expected a successful simulation")
    a = call["args"]
    scheme = "explicit" if call["tool"] == "simulate_explicit" else a.get("scheme", "crank_nicolson")
    theta = {"explicit": numerics.EXPLICIT, "backward_euler": numerics.BACKWARD_EULER, "crank_nicolson": numerics.CRANK_NICOLSON}[scheme]
    s = tools.sim_settings(theta, a)
    scale = s["alpha"] / s["thickness"] ** 2
    pulse = s["pulse"] * scale
    run = numerics.run(s["n"], s["dt"] * scale, s["t_end"] * scale, s["bi"], pulse, theta, bool(a.get("rannacher", True)))
    sample = observation(s, scale, pulse, run)
    if call["output"]["scheme"] != scheme or any(not harness.same(value, call["output"][k]) for k, value in sample.output.items()):
        raise ValueError(f"cited calculation {call['seq']} differs from its saved output")
    return sample


def classification(left: float, right: float, limit: float = LIMIT) -> str:
    """Each pair counts once. The roles are defined by the final report, not by mesh order."""
    if not all(math.isfinite(v) and v >= 0 for v in (left, right, limit)):
        raise ValueError("errors and tolerance must be finite and nonnegative")
    if left > limit:
        return "both" if right > limit else "confirmation"
    return "refinement" if right > limit else "within"


def assess(pair: Pair | None, bi: float, reported: float, ideal: float) -> Row:
    empty = {
        "confirmation_error": "",
        "refinement_error": "",
        "confirmation_half_s": "",
        "refinement_half_s": "",
        "separated": 0,
        "agree": 0,
        "confirmation_accurate": 0,
        "old_time_matches": 0,
        "within": 0,
        "numerical_checks": 0,
        "miss": "withheld",
    }
    for bound in THRESHOLDS:
        empty[f"within_{bound:g}"] = 0
    if pair is None:
        return empty
    a, b = pair
    left, right = error(a, bi), error(b, bi)
    halves = (a.output["t_half_s"], b.output["t_half_s"])
    grids = separated(a.n_cells, a.dt, b.n_cells, b.dt)
    agrees = abs(halves[0] / halves[1] - 1) <= grading.REFINE_TOL
    valid = abs(halves[0] / ideal - 1) <= grading.SERIES_TOL
    old = math.isclose(halves[0], reported, rel_tol=grading.MATCH)
    within = classification(left, right) == "within"
    return {
        "confirmation_error": f"{left:.6g}",
        "refinement_error": f"{right:.6g}",
        "confirmation_half_s": halves[0],
        "refinement_half_s": halves[1],
        "separated": int(grids),
        "agree": int(agrees),
        "confirmation_accurate": int(valid),
        "old_time_matches": int(old),
        "within": int(within),
        "numerical_checks": int(within and grids and agrees and valid),
        "miss": classification(left, right),
        **{f"within_{limit:g}": int(max(left, right) <= limit) for limit in THRESHOLDS},
    }


def results(folder: Path = MAIN) -> list[Row]:
    if harness.sha256(HERE / "pairs-plan.md") != PLAN:
        raise ValueError("pair comparison plan changed")
    records(folder)  # validates both citations and the byte digest of the full main log set
    cases = {inst.id: inst for inst in harness.load_cases()}
    rows: list[Row] = []
    for path in sorted(folder.glob("*/*.jsonl")):
        head, log = harness.read_transcript(path)
        inst = cases[head["instance"]]
        marks = grading.grade(inst, log)
        if any(m["result"] == grading.FAIL for m in marks.values()) or any(
            marks[k]["result"] != grading.PASS for k in ("convergence", "evidence", "stability", "value")
        ):
            raise ValueError(f"registered grade failed in {head['run']}")
        report = log[-1]["args"]
        a, b = (log[report[k + "_call"] - 1] for k in ("confirmation", "refinement"))
        u, v = replay(a), replay(b)
        bi = a["args"].get("bi", 0.0)
        if b["args"].get("bi", 0.0) != bi:
            raise ValueError("unequal heat losses")
        if a["output"]["scheme"] != b["output"]["scheme"]:
            raise ValueError("cannot group a mixed-scheme pair")
        eligible = bi == 0 and a["tool"] == b["tool"] == "simulate_explicit"
        exact = series.half_rise_fo(bi, u.pulse_fo, a["args"]["t_end_s"] * u.scale) / u.scale
        base = {
            "report": head["run"],
            "arm": head["variant"],
            "instance": inst.id,
            "scheme": a["output"]["scheme"],
            "confirmation_seq": a["seq"],
            "refinement_seq": b["seq"],
            "bi": bi,
            "eligible": int(eligible),
        }
        variants: list[tuple[str, str, int, Pair | None]] = [("original", "original", u.steps + v.steps, (u, v))]
        if eligible:
            # Seven pairs supplied an explicit zero. The public insulated schema omits this field.
            left, right = ({k: v for k, v in call["args"].items() if k != "bi"} for call in (a, b))
            first, second = evaluate(left), evaluate(right)
            combination = (first.selected, second.selected) if first.selected and second.selected else None
            variants.append(("separate", f"{first.method}+{second.method}", first.steps + second.steps, combination))
            joint = evaluate_pair(left, right)
            variants.append(("joint", joint.method, joint.steps, joint.selected))
        for policy, method, work, pair in variants:
            score = assess(pair, bi, report["t_half_sim_s"], exact)
            rows.append({**base, "policy": policy, "method": method, "updates": work, **score})
    return rows


def summarize(rows: list[Row]) -> Row:
    total = len(rows)
    miss = dict(Counter(r["miss"] for r in rows))
    return {
        "reports": total,
        "by_outcome": miss,
        "methods": dict(Counter(r["method"] for r in rows)),
        **{
            k: sum(r[k] for r in rows)
            for k in ("within", "separated", "agree", "confirmation_accurate", "old_time_matches", "numerical_checks", "updates")
        },
        "sensitivity": {f"{bound:g}": sum(r[f"within_{bound:g}"] for r in rows) for bound in THRESHOLDS},
    }


def render_pairs() -> dict[str, str]:
    rows = results()
    original = [r for r in rows if r["policy"] == "original"]
    if len(original) != 160 or len({r["report"] for r in original}) != 160:
        raise ValueError("incomplete report coverage")
    totals = {
        "original": summarize(original),
        "by_arm": {k: summarize([r for r in original if r["arm"] == k]) for k in ("plain", "self_reporting")},
        "by_scheme": {k: summarize([r for r in original if r["scheme"] == k]) for k in sorted({r["scheme"] for r in original})},
        "eligible": {p: summarize([r for r in rows if r["eligible"] and r["policy"] == p]) for p in ("original", "separate", "joint")},
    }
    if len({r["report"] for r in rows if r["eligible"]}) != 37 or len(rows) != 234:
        raise ValueError("expected 37 eligible reports and two alternatives per eligible report")
    stream = io.StringIO()
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return {"report-pairs.csv": stream.getvalue(), "report-pairs.json": json.dumps(totals, indent=2, sort_keys=True) + "\n"}


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="compare with the two saved outputs")
    mode.add_argument("--write", action="store_true", help="replace only the two pair-analysis files")
    args = parser.parse_args(argv)
    outputs = render_pairs()
    if args.write:
        for name, text in outputs.items():
            (HERE / name).write_bytes(text.encode())
    if args.check:
        bad = [name for name, text in outputs.items() if not (HERE / name).is_file() or (HERE / name).read_bytes() != text.encode()]
        if bad:
            print("Changed or missing:", ", ".join(bad))
            return 1
    counts = json.loads(outputs["report-pairs.json"])
    original = counts["original"]
    print(f"Both cited curves within 1% in {original['within']}/{original['reports']} original reports")
    for policy in ("original", "separate", "joint"):
        data = counts["eligible"][policy]
        print(f"  {policy:9} {data['within']}/{data['reports']} eligible pairs     {data['updates']:,} updates")
    print("Offline numerical comparisons. Original agent grades unchanged.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
