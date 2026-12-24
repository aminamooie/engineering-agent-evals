"""Check the recorded results and the numbers on the interactive pages. Runs offline."""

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


def complete(groups: dict[str, dict[str, list[str]]]) -> int:
    return sum(action not in ("extra", "kept") for cases in groups.values() for actions in cases.values() for action in actions)


def report(products: dict[str, str]) -> str:
    """Summarize the recomputed results. Pilots and repeats are left out."""
    groups = json.loads(products["repair-map.json"])
    sessions = sum(len(actions) for cases in groups.values() for actions in cases.values())
    systems = sum(len(cases) for cases in groups.values())
    trace = json.loads(products["trace-data.js"].partition("=")[2].removesuffix(";\n"))
    calls = len(list(csv.DictReader(io.StringIO(products["flash-checks.csv"]))))
    samples = len(trace["curve"]["rise"])
    lines = [
        "",
        f"Opus on {systems} problems, four sessions each. Complete sessions by starting calculation:",
    ]
    for key, label in (
        ("sound", "Sound"),
        ("same", "Faulty, pointing to the right answer"),
        ("flip", "Faulty, pointing to the wrong answer"),
    ):
        outcomes = [action for changes in groups[key].values() for action in changes]
        passed = sum(action not in ("extra", "kept") for action in outcomes)
        lines.append(f"  {label:38} {passed:2} of {len(outcomes)}")
    lines.append(f"  {'All':38} {complete(groups)} of {sessions}")
    rows = list(csv.DictReader(io.StringIO(products["paired-precision.csv"])))
    main = [r for r in rows if r["repeat"] == "0"]
    timed = [r for r in main if r["tools_seconds"] and r["python_seconds"]]
    faster = sum(float(r["tools_seconds"]) < float(r["python_seconds"]) for r in timed)
    savings = 1 - sum(float(r["tools_usd"]) for r in main) / sum(float(r["python_usd"]) for r in main)
    advised = [r for r in main if r["advice"] == "1" and r["adequate"] == "0"]
    py, tools = (sum(float(r[arm + "_worst_pct"]) <= 0.1 for r in advised) for arm in ("python", "tools"))
    sweep = list(csv.DictReader(io.StringIO(products["rates.csv"])))
    missing = " and ".join(f"+{float(r['increase_pct']):.2f}%" for r in sweep if r["feasible"] == "none")
    lines.extend(
        [
            f"Ready-made tools finished before Python in {faster} of {len(timed)} timed pairs "
            f"and cost {savings:.1%} less over {len(main)} pairs.",
            "Repairs with advice that stay within 0.1% (checked after the study): "
            f"Python {py} of {len(advised)}, tools {tools} of {len(advised)}.",
            f"On all {systems} problems, some choice from the menu of repairs leads to a complete session. "
            f"So it does on {len(sweep)} pumping rates",
            f"tried after the study, except at {missing}.",
            "",
            f"Recomputed: {2 * systems} reference values, {8 * len(rows)} recorded values "
            f"and {calls * samples} temperatures from {calls} flash simulations,",
            f"one of them over all {trace['steps']:,} time steps.",
        ]
    )
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--export", type=Path, metavar="NEW_DIRECTORY", help="write the recomputed data of the pages to a new folder")
    group.add_argument(
        "--full", action="store_true", help="also run the original solvers and the grader again (needs the installed package)"
    )
    args = parser.parse_args()
    print(f"{provenance.verify():,} files from the earlier studies are unchanged, including all recorded trials of the flash study.")
    if args.export:
        export(args.export)
        print("Wrote the derived data to", args.export)
        return
    products = compute.verify()
    print("The 14 data files of the later Opus studies are intact, and the numbers on the pages follow from them.")
    print(report(products))
    if args.full:
        from .specialist import verify

        print(f"The original solvers and grader gave the same result again for all {verify()} choices from the menu of repairs.")
    print("\nAll checks passed. To explore the results, open lab/index.html in a browser.")


if __name__ == "__main__":
    main()
