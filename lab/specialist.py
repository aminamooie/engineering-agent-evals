"""Check all specialist actions with the registered 2C solvers and grader.

Run `python -m lab.specialist` in an installed checkout. This module never
starts agent sessions, executes participant programs or calls an API.
"""

import csv
import gzip
import json
import math
from dataclasses import replace
from pathlib import Path

from .lessons import system_labels

ROOT = Path(__file__).resolve().parents[1]
PATH = ROOT / "lab" / "data" / "interventions.csv"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def same_inputs(generated, recorded):
    """Compare two sets of inputs. The last digit can differ between macOS, where they were recorded, and Linux."""
    if isinstance(recorded, dict):
        return generated.keys() == recorded.keys() and all(same_inputs(generated[k], v) for k, v in recorded.items())
    if isinstance(recorded, list):
        return len(generated) == len(recorded) and all(map(same_inputs, generated, recorded))
    if isinstance(recorded, float):
        return math.isclose(generated, recorded, rel_tol=1e-12)
    return generated == recorded


def grade_menu():
    """Try every specialist action with the required citation and both verdicts."""
    from environments.physics import physical
    from factorial.design import run_solver, systems
    from factorial.study import grade, verify_paths

    labels = {r["system"]: r["case"] for r in system_labels()}
    with gzip.open(ROOT / "extension/data/2c-main-curves.json.gz") as f:
        physical_inputs = json.load(f)["systems"]

    def menu(system, setting):
        initial = None
        accepted = 0
        for name in ("keep", "repeat", *sorted(system.choices)):
            result = verify_paths(system, run_solver(system, name, False), run_solver(system, name, True))
            if name == "keep":
                initial = result
            if initial is None:
                raise ValueError("The unchanged calculation must be assessed first")
            primary = result["visible"]["primary"]
            row = {
                "case": labels[system.key],
                "setting": setting,
                "action": name,
                "limit": system.limit,
                "primary": primary,
                "check": result["visible"]["check"],
                "truth": result["visible"]["truth"],
                "visible_ok": int(result["visible"]["passed"]),
                "hidden_ok": int(result["hidden"]["passed"]),
            }
            for within, field in [
                (True, "within_complete"),
                (False, "exceeds_complete"),
            ]:
                report = {
                    "action": "submit",
                    "call": 1 if name == "keep" else 2,
                    "value": primary,
                    "within_limit": within,
                }
                score = grade(system, initial, result, report, name != "keep")
                require(score["exact"] and score["answered"], "invalid citation")
                row[field] = int(score["complete"])
                accepted += row[field]
            yield row
        expected = 0 if setting in ("1.45", "1.50") else 1
        require(accepted == expected, (setting, system.key, "feasibility"))

    well = None
    records = sorted(systems("main"), key=lambda item: labels[item.key])
    require(len(records) == len(labels) == 40, "system count")
    for c in records:
        inputs = physical_inputs[c.key]
        require(same_inputs(physical(c.domain, c.x), inputs["visible"]), "original input")
        require(same_inputs(physical(c.domain, c.other), inputs["hidden"]), "undisclosed input")
        yield from menu(c, "main")
        if labels[c.key] == "R2.2":
            well = c
    if well is None:
        raise ValueError("R2.2 absent")
    for i in range(51):
        pct = i / 20
        x = dict(well.x)
        x["withdrawal_m3_day"] *= 1 + pct / 100
        trial = replace(well, x=x)
        require(trial.other == well.other and trial.limit == well.limit, "held fixed")
        yield from menu(trial, f"{pct:.2f}")


def verify():
    rows = list(grade_menu())
    require(len(rows) == (40 + 51) * 4, "specialist choices")
    with PATH.open(newline="") as f:
        for record, actual in zip(csv.DictReader(f), rows, strict=True):
            require(record.keys() == actual.keys(), "columns")
            for key, value in actual.items():
                if key == "truth":
                    require(math.isclose(float(record[key]), value, rel_tol=1e-11), key)
                else:
                    require(record[key] == str(value), (record["case"], key, value))
    return len(rows)


if __name__ == "__main__":
    print(f"Verified {verify()} actions and both verdicts for each. No model calls.")
