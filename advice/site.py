"""Build the offline readers directly from checked records. Emit no prompts or answer text."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

from extension.audit import TOOLS
from extension.curves import Row, require
from extension.models import TRIAL

from . import analysis, assignment, audit, ceiling, resolution
from .__main__ import integrity

HERE = Path(__file__).resolve().parent
FIELDS = [
    "first",
    "changed",
    "offered",
    "complete",
    "expected",
    "answered",
    "correct",
    "supported",
    "extra",
    "exact",
    "consistent",
    "last_visible_passed",
    "last_hidden_passed",
    "last_visible_primary",
    "last_visible_check",
    "last_visible_quantity",
    "last_hidden_quantity",
    "within_limit",
    "submitted",
    "call",
    "formats",
    "elapsed_ok",
    "cost_nano",
    "decision_ns",
    "inputs",
    "outputs",
    "program_executed",
    "turns",
]


def pressure_page() -> list[Row]:
    records, _ = resolution.verify("main")
    index = {(r["system"], r["category"], r["arm"]): r for r in records}
    data: list[Row] = json.loads(resolution.INDEX.read_text(encoding="utf-8"))["schedule"]["main"]["systems"]
    with (HERE / "reference.csv").open(newline="", encoding="utf-8") as f:
        bounds = {r["system"]: (r["lower_bar"], r["upper_bar"]) for r in csv.DictReader(f) if r["sample"] == "2F main"}
    require(set(bounds) == {s["key"] for s in data}, "tighter reference coverage")
    for s in data:
        s["enclosure"] = list(bounds[s["key"]])
        s["ref"] = round(resolution.targets(s), 10)
        s["answers"] = {}
        for category in resolution.CATEGORIES:
            s["answers"][category] = {}
            for arm in resolution.ARMS:
                row = index[s["key"], category, arm]
                g = row["grade"]
                s["answers"][category][arm] = dict(
                    actions=[m["answer"].get("action", "missing") for m in row["calls"]], complete=g["complete"], cites=g["exact"]
                )
    return data


def quartet(rows: list[TRIAL], arms: tuple[str, ...]) -> Row:
    first = rows[0]
    descriptions = ("domain", "stratum", "system", "limit", "initial_visible_primary", "initial_visible_check", "initial_visible_truth")
    require(len(rows) == len(arms) == 4 and set(arms) == {r["arm"] for r in rows}, "workflow set")
    require(all(r[k] == first[k] for k in descriptions for r in rows), "identical initial evidence")
    view: Row = {k: first[k] for k in descriptions}
    view["start"] = analysis.start(first)
    view["record"] = {r["arm"]: {**{k: r[k] for k in FIELDS}, "outcome": analysis.failure(r)} for r in rows}
    return view


def comparison(study: str) -> Row:
    is_e = study == "2E"
    rows, _ = audit.verify("main", allowance=is_e, confirmation=study == "2G")
    arms = audit.E_ARMS if is_e else TOOLS
    out = ceiling.analyze("main", rows) if is_e else analysis.analyze("main", rows, confirmation=study == "2G")
    primary = [r for r in rows if r["repeat"] == "0"]
    keys = list(dict.fromkeys(r["system"] for r in primary))
    cases = [quartet([r for r in primary if r["system"] == key], arms) for key in keys]
    z = out["inference"]
    return dict(
        arms=list(arms),
        cases=cases,
        effect=round(z["delta_points" if study != "2D" else "advice_difference_points"], 6),
        p=round(z["two_sided_p"], 12),
        interval=[round(x, 4) for x in z["descriptive_range_points" if study != "2D" else "delta_range_points"]],
    )


def js(name: str, payload: Any) -> str:
    data = json.dumps(payload, allow_nan=False, ensure_ascii=True, sort_keys=True, separators=(",", ":")).replace("<", r"\u003c")
    return f"// Rebuild offline with python -m advice.site\nwindow.{name} = {data};\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Fail on differences instead of writing files")
    args = parser.parse_args()
    integrity()
    pages = {
        "assignment-data.js": js("assignmentData", {code: assignment.read(code) for code in assignment.FILES}),
        "pressure-data.js": js("pressureData", pressure_page()),
        "study-data.js": js("studyData", {s: comparison(s) for s in ("2D", "2E", "2G")}),
    }
    for path, txt in pages.items():
        file = HERE / path
        if args.check:
            require(file.read_text(encoding="utf-8") == txt, path)
        else:
            file.write_text(txt, encoding="utf-8")
        print(path, len(txt), "bytes")


if __name__ == "__main__":
    main()
