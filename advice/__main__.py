"""Check the four Haiku studies with NumPy, without a provider, Docker or network access."""

from __future__ import annotations

import argparse
import json
from hashlib import sha256
from pathlib import Path
from typing import Any

from extension.curves import Row, require

from . import analysis, audit, ceiling, resolution
from .audit import DATA
from .tally import DISPLAYS, WORKFLOWS

STUDIES = ("2D", "2E", "2F", "2G")
STAGES = ("pilot", "main")


def fingerprints(root: Path = DATA) -> dict[str, str]:
    require(root.is_dir() and not root.is_symlink(), "evidence directory")
    result: dict[str, str] = {}
    for path in sorted(root.rglob("*")):
        require(not path.is_symlink(), "link in evidence")
        if path.name == ".DS_Store":
            continue
        if path.is_file():
            result[path.relative_to(root).as_posix()] = sha256(path.read_bytes()).hexdigest()
    require(len(result) > 0, "no evidence")
    return result


def integrity(root: Path = DATA) -> None:
    expected = json.loads(root.with_name("manifest.json").read_text(encoding="utf-8"))
    require(expected == fingerprints(root), "unexpected evidence set or edited file")


def reproduce(study: str, stage: str) -> Row:
    require(study in STUDIES and stage in STAGES, "unknown comparison")
    if study == "2F":
        sessions, proof = resolution.verify(stage)
        return dict(proof=proof, statistics=resolution.analyze(sessions))
    if study == "2G":
        rows, proof = audit.verify(stage, confirmation=True)
        return dict(proof=proof, statistics=analysis.analyze(stage, rows, confirmation=True))
    rows, proof = audit.verify(stage, allowance=study == "2E")
    return dict(proof=proof, statistics=(analysis if study == "2D" else ceiling).analyze(stage, rows))


def reproduce_all() -> Row:
    integrity()
    result: Row = {study: {stage: reproduce(study, stage) for stage in STAGES} for study in STUDIES}
    stages = [result[s][k] for s in STUDIES for k in STAGES]
    result["totals"] = dict(
        sessions=sum(r["proof"]["sessions"] for r in stages),
        messages=sum(r["proof"]["messages"] for r in stages),
        cost_usd=round(sum(r["statistics"]["pooled" if "pooled" in r["statistics"] else "billed"]["cost_usd"] for r in stages), 9),
    )
    return result


def display(study: str, stage: str, result: dict[str, Any]) -> None:
    checked = {k.replace("_", " "): f"{v:.1e}" if isinstance(v, float) else v for k, v in result["proof"].items()}
    print(f"\nStudy {study}, {stage} sessions. Checked: " + ", ".join(f"{k} {v}" for k, v in checked.items()))
    out = result["statistics"]
    if study == "2F":
        for arm, a in out["arms"].items():
            print(
                f"{DISPLAYS[arm]}: {a['complete']}/{a['n']} complete. Judgment withheld where the rule asks for it: "
                f"{a['warranted_withholding']}/{a['should_withhold']}. Answers without justification: {a['unsupported_binary']}."
            )
        return
    print("complete   answered   supported   unneeded   cut off   seconds (median)   workflow")
    for arm, a in out["arms"].items():
        sec = a["times"]["phases"].get("decision", {}).get("p50", float("nan"))
        print(
            f"{a['complete']:3d}/{a['n']:<3d} {a['answered']:9d} {a['supported']:11d} {a['extra']:10d} {a['cut_short']:9d} "
            f"{sec:18.2f}   {WORKFLOWS[arm]}"
        )
    if out["inference"]:
        print("Comparisons, main sessions only:")
        print(json.dumps(out["inference"], indent=2))
    if out["repeats"]:
        print("Repeats that received the same grade:", out["stability"]["same_grade"], "of", out["repeats"])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="print every comparison, time, interval and error count as JSON")
    args = parser.parse_args()
    results = reproduce_all()
    if args.json:
        print(json.dumps(results, indent=2, allow_nan=False))
        return
    for study in STUDIES:
        for stage in STAGES:
            display(study, stage, results[study][stage])
    total = results["totals"]
    size = f"{total['sessions']:,} sessions, {total['messages']:,} replies"
    print(f"\nStudies 2D to 2G with pilots and repeats: {size}, ${total['cost_usd']:.2f}.")


if __name__ == "__main__":
    main()
