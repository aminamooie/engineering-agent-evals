"""Run the pre-specified retrospective tool comparison on all eligible archived pairs."""

from __future__ import annotations

import argparse
import json

from followup import compare
from followup.pair_audit import replay

from checked_flash.pair import Pair
from engevals import harness
from engrecovery.contracts import Row
from engrecovery.flash import evaluate

from .history import HERE, physics, table, targets


def assess(pair: Pair | None, args: Row) -> Row:
    if not pair:
        return dict(usable=False, withheld=True, max_temperature_pct="", max_time_pct="", duration_bias_pct="")
    a, b = pair
    end = float(a.run.fo[-1]) / a.scale
    window, full = targets(*physics(args), end)
    t = a.output["t_half_s"]
    u = b.output["t_half_s"]
    error = max(compare.error(a), compare.error(b))
    bias = abs(window / full - 1)
    timing = max(abs(t / full - 1), abs(u / full - 1))
    return dict(
        usable=max(error, bias, timing) <= 0.01 and abs(t / u - 1) <= 0.005,
        withheld=False,
        max_temperature_pct=100 * error,
        max_time_pct=100 * timing,
        duration_bias_pct=100 * bias,
    )


def results() -> list[Row]:
    compare.records()
    rows: list[Row] = []
    for path in sorted(compare.MAIN.glob("*/*.jsonl")):
        head, log = harness.read_transcript(path)
        a, b = [log[log[-1]["args"][k + "_call"] - 1] for k in ("confirmation", "refinement")]
        if not all(c["tool"] == "simulate_explicit" and not physics(c)[3] for c in (a, b)):
            continue
        original = (replay(a), replay(b))
        decision = evaluate(a["args"], b["args"])
        screen = decision.attempts[0]
        for name, candidate, steps in (
            ("original", original, original[0].steps + original[1].steps),
            ("shape", screen.selected, screen.steps),
            ("full_rise", decision.selected, sum(d.steps for d in decision.attempts)),
        ):
            rows.append(
                dict(
                    report=head["run"],
                    method=name,
                    steps=steps,
                    extensions=len(decision.attempts) - 1 if name == "full_rise" else 0,
                    **assess(candidate, a),
                )
            )
    if len(rows) != 3 * 37:
        raise ValueError("expected all 37 eligible pairs")
    return rows


def summarize(rows: list[Row]) -> Row:
    before = {r["report"]: r for r in rows if r["method"] == "original"}
    summary = {}
    for method in ("original", "shape", "full_rise"):
        group = [r for r in rows if r["method"] == method]

        def changed(prior: bool, now: bool, group: list[Row] = group) -> list[str]:
            return [r["report"] for r in group if before[r["report"]]["usable"] == prior and r["usable"] == now]

        summary[method] = dict(
            pairs=len(group),
            usable=sum(r["usable"] for r in group),
            withheld=sum(r["withheld"] for r in group),
            improved=changed(False, True),
            lost=changed(True, False),
            still_outside=changed(False, False),
            changed_adequate=sum(r["steps"] != before[r["report"]]["steps"] and before[r["report"]]["usable"] for r in group),
            extended=sum(r["extensions"] > 0 for r in group),
            steps=sum(r["steps"] for r in group),
        )
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--write", action="store_true")
    args = parser.parse_args()
    rows = results()
    summary = json.dumps(summarize(rows), sort_keys=True, indent=2) + "\n"
    print(summary, end="")
    for name, data in (("transfer.csv", table(rows)), ("transfer.json", summary)):
        if args.write:
            (HERE / name).write_text(data)
        elif (HERE / name).read_text() != data:
            raise ValueError(f"{name} differs from replay")


if __name__ == "__main__":
    main()
