"""Build or verify the local exhibits from original evidence. Python 3.11+, standard library only."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import math
from pathlib import Path
from typing import Any

from . import compare, graphics, heat, lessons, rates
from .lessons import ARMS, ROOT, require

DATA = ROOT / "lab/data"
CUTOFFS = (1.0, 0.5, 0.25, 0.1, 0.05, 0.01)


def fingerprint_tables(folder: Path = ROOT / "extension") -> None:
    """Check all released tables, including the pilots and original model comparison."""
    manifest = (folder / "data.sha256").read_bytes()
    require(hashlib.sha256(manifest).hexdigest() == "b5d013403670abd8a81135ce4eb9d6c482bbe568659d13fa333fb9bdbd9cd495", "table manifest")
    seen = set()
    for line in manifest.decode().splitlines():
        digest, name = line.split("  ")
        require(hashlib.sha256((folder / name).read_bytes()).hexdigest() == digest, "changed table " + name)
        seen.add(name)
    require(len(seen) == 14, "table coverage")


def grouped_rows() -> list[dict[str, Any]]:
    """Reconcile each plotted cell to the corresponding primary session."""
    rows, groups = lessons.primary(lessons.read("extension/data/2c-main-sessions.csv"), lessons.system_labels())
    observations = []
    for group in ("same", "flip", "sound"):
        for label, choices in groups[group].items():
            sessions = rows[label]
            r = sessions[ARMS[0]]
            trial = {
                "case": label,
                "group": group,
                "stratum": r["stratum"],
                "limit": float(r["limit"]),
                "initial": float(r["initial_visible_primary"]),
                "reference": float(r["initial_visible_truth"]),
                "records": [],
            }
            for arm, choice in zip(ARMS, choices, strict=True):
                s = sessions[arm]
                require((s["complete"] == "1") == (choice not in ("extra", "kept")), "wrong cell")
                trial["records"].append(
                    {
                        "arm": arm,
                        "first": s["first"],
                        "complete": int(s["complete"]),
                        "supported": int(s["supported"]),
                        "submitted": float(s["submitted"]),
                        "outcome": choice,
                        "local": float(s["last_visible_local"] or 0) * 100,
                        "hiddenLocal": float(s["last_hidden_local"] or 0) * 100,
                    }
                )
            observations.append(trial)
    return observations


def compare_pairs(pairs: list[dict]) -> dict:
    """No regrading. Vary only the error criterion on the same two grids and two inputs."""
    main = [r for r in pairs if r["repeat"] == 0]
    main_faults = [r for r in main if not r["adequate"] and r["advice"]]
    require(len(main) == 80 and len(main_faults) == 32 and len({r["case"] for r in main_faults}) == 32, "paired sample")
    cutoffs = [[cut, *(sum(r[path + "_worst_pct"] <= cut for r in main_faults) for path in ("python", "tools"))] for cut in CUTOFFS]
    require([x[1:] for x in cutoffs] == [[32, 32], [32, 32], [32, 23], [31, 16], [28, 0], [21, 0]], "precision sensitivity")
    stats = compare.counts(main)
    require((stats["quicker_tools"]["lower"], stats["quicker_tools"]["n"]) == (69, 79), "timed pairs")
    require(round(100 * (1 - stats["tools"]["total_usd"] / stats["python"]["total_usd"]), 1) == 23.1, "usage comparison")
    require(all(r["python_worst_pct"] < r["tools_worst_pct"] for r in main_faults), "precision comparison")
    keys = (
        "case",
        "domain",
        "stratum",
        "repeat",
        "advice",
        "adequate",
        "reference",
        "limit",
        *(
            side + "_" + k
            for side in ("python", "tools")
            for k in ("usd", "seconds", "value", "visible_pct", "visible_both_pct", "hidden_both_pct", "worst_pct", "passed")
        ),
    )
    return {"pairs": [{k: r[k] for k in keys} for r in pairs], "thresholds": cutoffs}


def js(name: str, obj: Any) -> str:
    """Only local, generated data. The browser needs no server or dynamic code evaluation."""
    return "window." + name + "=" + json.dumps(obj, allow_nan=False, sort_keys=True, separators=(",", ":")).replace("<", "\\u003c") + ";\n"


def derive() -> dict[str, str]:
    fingerprint_tables()
    trace: dict = {}
    items, groups = lessons.products(trace)
    heat_table, recovery = heat.comparison(lessons.original_call(), trace)
    sessions = grouped_rows()
    pairs, delta = compare.analyze()
    pricing = compare_pairs(pairs)
    well = rates.products()
    menu = rates.index(lessons.read("lab/data/interventions.csv"))
    # The challenge offers only actions from the actual R2.2 menu.
    offered = {
        action: {"primary": float(q["primary"]), "check": float(q["check"]), "complete": int(q["within_complete"])}
        for action, q in menu["R2.2", "main"].items()
    }
    require(rates.feasible(menu["R2.2", "main"]) == ["rebuild"], "unique repair")
    require(trace["original"][1776:1778] == [0.310376231, 0.689101331], "adjacent temperatures")
    return {
        "flash-checks.csv": heat_table,
        "recovery.svg": graphics.recorded_repair(recovery),
        "recovery-small.svg": graphics.recorded_repair(recovery, stacked=True),
        "lesson-data.js": js("simulationLessons", items),
        "trace-data.js": js("heatTrace", trace),
        "cases.js": js("studyCases", {"trials": sessions, "actions": offered}),
        "comparison.js": js("studyPairs", pricing),
        "repair-map.json": json.dumps(groups, indent=2, sort_keys=True) + "\n",
        **compare.outputs(pairs, delta),
        **rates.encode(well),
        **graphics.render(items, trace, well, groups),
    }


def equal(expected: Any, stored: Any, path: str = "data") -> None:
    """Tolerate library rounding in computed floats only. Decisions and membership must be exact."""
    require(type(expected) is type(stored), path + " type")
    if isinstance(expected, dict):
        require(expected.keys() == stored.keys(), path + " keys")
        for k in expected:
            equal(expected[k], stored[k], path + "." + k)
    elif isinstance(expected, list):
        require(len(expected) == len(stored), path + " length")
        for i, (x, y) in enumerate(zip(expected, stored, strict=True)):
            equal(x, y, f"{path}[{i}]")
    elif isinstance(expected, float):
        require(math.isfinite(stored) and math.isclose(expected, stored, rel_tol=2e-11, abs_tol=2e-12), path + " value")
    else:
        require(expected == stored, path + " value")


def verify_export(name: str, expected: str, stored: str) -> None:
    if name.endswith(".svg"):
        require(expected == stored, name + " image")
    elif name.endswith(".js"):
        prefix = expected.partition("=")[0] + "="
        require(stored.startswith(prefix) and stored.endswith(";\n"), name + " envelope")
        equal(json.loads(expected[len(prefix) : -2]), json.loads(stored[len(prefix) : -2]), name)
    elif name.endswith(".csv"):
        wanted, received = csv.reader(io.StringIO(expected)), csv.reader(io.StringIO(stored))
        require(next(wanted) == next(received), name + " header")
        for j, (rw, rs) in enumerate(zip(wanted, received, strict=True)):
            for x, y in zip(rw, rs, strict=True):
                if x == y:
                    continue
                require("." in x or "e-" in x, f"{name} row {j + 2}")
                equal(float(x), float(y), f"{name} row {j + 2}")
    else:
        equal(json.loads(expected), json.loads(stored), name)


def verify(folder: Path = DATA) -> dict[str, str]:
    products = derive()
    for name, content in products.items():
        verify_export(name, content, (folder / name).read_text(encoding="utf-8"))
    return products
