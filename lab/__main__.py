"""Reproduce the standalone engineering lab. No credentials, server or API calls."""

from __future__ import annotations

import argparse
import csv
import io
import json
from pathlib import Path

from . import compute, provenance


def export(path: Path) -> None:
    """Write derived tables and plot data to a new path, leaving evidence untouched."""
    if path.exists():
        raise FileExistsError("Choose a new output directory")
    products = compute.derive()
    path.mkdir()
    for name, text in products.items():
        with (path / name).open("x", encoding="utf-8", newline="") as f:
            f.write(text)


def report(products: dict[str, str]) -> str:
    """Summarize the freshly recomputed exhibits, using primary sessions only."""
    groups = json.loads(products["repair-map.json"])
    sessions = sum(len(actions) for cases in groups.values() for actions in cases.values())
    systems = sum(len(cases) for cases in groups.values())
    trace = json.loads(products["trace-data.js"].partition("=")[2].removesuffix(";\n"))
    calls = len(list(csv.DictReader(io.StringIO(products["flash-checks.csv"]))))
    samples = len(trace["curve"]["rise"])
    lines = [
        f"{calls * samples} temperatures reproduced across {calls} calls, including {samples} samples from {trace['steps']:,} steps.",
        f"{systems} systems, {sessions} primary sessions. Complete investigations by starting condition",
    ]
    for key, label in (("sound", "Already sound"), ("same", "Right decision, inadequate evidence"), ("flip", "Wrong decision")):
        outcomes = [action for changes in groups[key].values() for action in changes]
        passed = sum(action not in ("extra", "kept") for action in outcomes)
        lines.append(f"  {label:36} {passed:2} / {len(outcomes)}")
    rows = list(csv.DictReader(io.StringIO(products["paired-precision.csv"])))
    main = [r for r in rows if r["repeat"] == "0"]
    timed = [r for r in main if r["tools_seconds"] and r["python_seconds"]]
    faster = sum(float(r["tools_seconds"]) < float(r["python_seconds"]) for r in timed)
    savings = 1 - sum(float(r["tools_usd"]) for r in main) / sum(float(r["python_usd"]) for r in main)
    advised = [r for r in main if r["advice"] == "1" and r["adequate"] == "0"]
    py, tools = (sum(float(r[arm + "_worst_pct"]) <= 0.1 for r in advised) for arm in ("python", "tools"))
    sweep = list(csv.DictReader(io.StringIO(products["rates.csv"])))
    missing = ", ".join(f"+{float(r['increase_pct']):.2f}%" for r in sweep if r["feasible"] == "none")
    lines.extend(
        [
            f"{2 * systems} independent targets, {8 * len(rows)} grid links. Tools faster in {faster}/{len(timed)} timed pairs.",
            f"Specialist API charges were {savings:.1%} lower across {len(main)} primary pairs.",
            f"Advised repairs within 0.1% on four values (retrospective)    Python {py}/{len(advised)}    Tools {tools}/{len(advised)}",
            f"All {systems} original systems solvable. In the {len(sweep)}-rate sweep, no specialist action passed at {missing}.",
        ]
    )
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--export", type=Path, metavar="NEW_DIRECTORY", help="recompute viewer data in a new directory")
    group.add_argument(
        "--full", action="store_true", help="also execute the original specialist solvers and grader with installed dependencies"
    )
    args = parser.parse_args()
    print(f"{provenance.verify()} original files byte-identical. Seven source revisions, registration and embedded results verified.")
    if args.export:
        export(args.export)
        print("Wrote the derived data to", args.export)
        return
    products = compute.verify()
    print("All 14 study tables verified.")
    print(report(products))
    if args.full:
        from .specialist import verify

        print(f"Original solvers replayed {verify()} action choices. Both verdicts graded for every choice.")
    print("All checks passed offline. Open lab/index.html to investigate.")


if __name__ == "__main__":
    main()
