"""Verify the production-rate example on R2.2. Standard library, Python 3.11+.

The study input and primary sessions come from extension/data/. This program computes
the four numerical estimates and the reference at each rate. It checks the
consequences of the recorded physical tests under both possible verdicts.
specialist.py separately recreates those tests with the original study code.
Neither command invokes an agent or executes its submitted programs.
"""

import csv
import gzip
import io
import json
import math
from collections import Counter
from pathlib import Path

from . import compare as reference
from . import lessons as observed

ROOT = Path(__file__).resolve().parents[1]
WELL = "R2.2"
RATES = tuple(f"{i / 20:.2f}" for i in range(51))
MEASURES = ("supplied", "primary", "check", "finer", "reference")
ACTIONS = ("keep", "repeat", "refine", "rebuild")


require = observed.require


def same(x, y):
    return math.isclose(float(x), float(y), rel_tol=2e-11, abs_tol=2e-13)


def inputs():
    systems = observed.system_labels()
    sessions, groups = observed.primary(observed.read("extension/data/2c-main-sessions.csv"), systems)
    repairs = Counter()
    for case in groups["same"]:
        for row in sessions[case].values():
            if row["complete"] == "1":
                require(row["changed"] == row["recovered"] == "1", "repair")
                repairs[row["domain"]] += 1
    require(repairs == {"heat": 36, "flow": 54}, "repair split")
    margins = {}
    for label, record in sessions.items():
        r = record["tools"]
        q = float(r["initial_visible_truth"])
        require(q > 0, "positive reference")
        margins[label] = 100 * abs(float(r["limit"]) / q - 1)
    require(min(margins, key=margins.__getitem__) == WELL, "closest original case")
    require(
        (round(min(margins.values()), 4), round(max(margins.values()), 4)) == (1.4120, 3.3420),
        "original margins",
    )
    r = sessions[WELL]["tools"]
    with gzip.open(ROOT / "extension/data/2c-main-curves.json.gz") as f:
        data = json.load(f)["systems"][r["system"]]["visible"]
    return sessions, data, float(r["limit"])


def index(rows):
    """Check one complete table of 40 main systems and 51 optional settings."""
    menus = {}
    for r in rows:
        key = (r["case"], r["setting"])
        choices = menus.setdefault(key, {})
        name = r["action"]
        require(name not in choices, "duplicate intervention")
        require(
            all(
                r[t] in ("0", "1")
                for t in (
                    "visible_ok",
                    "hidden_ok",
                    "within_complete",
                    "exceeds_complete",
                )
            ),
            "binary grade",
        )
        for field in ("primary", "check", "truth", "limit"):
            require(0 < float(r[field]) < math.inf, "invalid " + field)
        choices[name] = r
    return menus


def physical(item):
    return item["visible_ok"] == item["hidden_ok"] == "1"


def feasible(choices):
    """Check support, restraint and the verdict assuming an exact citation of the required call and value."""
    require("keep" in choices, "missing supplied calculation")
    initial = choices["keep"]
    limit, truth = float(initial["limit"]), float(initial["truth"])
    allowed = []
    for action, item in choices.items():
        require(
            float(item["limit"]) == limit and same(item["truth"], truth),
            "unmatched action",
        )
        eligible = physical(item) and (action == "keep" or not physical(initial))
        for within, key in ((True, "within_complete"), (False, "exceeds_complete")):
            correct = (truth <= limit) == within
            consistent = (float(item["primary"]) <= limit) == within
            complete = eligible and correct and consistent
            require(complete == (item[key] == "1"), "verdict grade")
            if complete:
                allowed.append(action)
    return allowed


def validate(sessions, menus):
    expected = {(c, "main") for c in sessions} | {(WELL, tag) for tag in RATES}
    require(set(menus) == expected, "missing or unexpected case")
    for (case, tag), choices in menus.items():
        change = "extend" if case.startswith("H") else "rebuild"
        require(set(choices) == {"keep", "repeat", "refine", change}, "choice set")
        possible = feasible(choices)
        if tag != "main":
            require(
                possible == ([] if tag in ("1.45", "1.50") else ["rebuild"]),
                "rate feasibility",
            )
            original = menus[(WELL, "main")]
            for action, row in choices.items():
                require(row["hidden_ok"] == original[action]["hidden_ok"], "hidden test")
                if tag == "0.00":
                    require(dict(row, setting="main") == original[action], "original")
            continue
        require(len(possible) == 1, "main feasibility")
        for arm in ("tools", "tools_advice"):
            session = sessions[case][arm]
            action = session["first"] if session["changed"] == "1" else "keep"
            item = choices[action]
            require(same(item["limit"], session["limit"]), "session limit")
            for field in ("primary", "check", "truth"):
                require(same(item[field], session["last_visible_" + field]), field)
            for side in ("visible", "hidden"):
                require(item[side + "_ok"] == session[f"last_{side}_passed"], side)
            require((action in possible) == (session["complete"] == "1"), "session")


def terminal(x, shift, steps):
    h = observed.rerun_schedule(x, shift, steps)
    volume = math.fsum(a * p for a, p in zip(x["storage_m3_per_bar"], h[-1], strict=True))
    expected = (x["injection_m3_day"] - x["withdrawal_m3_day"]) * x["days"]
    require(abs(volume - expected) < 1e-8, "total volume")
    return -h[-1][-1]


def sweep(original, limit, menus):
    rows = []
    for tag in RATES:
        pct = float(tag)
        rate = original["withdrawal_m3_day"] * (1 + pct / 100)
        x = dict(original, withdrawal_m3_day=rate)
        # Independent tridiagonal time steps and a Poisson sum for the reference.
        faulty = {n: terminal(x, 0.16, n) for n in (128, 256, 512)}
        correct = {n: terminal(x, 0, n) for n in (128, 256, 512)}
        truth = reference.flow(x)
        choices = menus[WELL, tag]
        for action, item in choices.items():
            steps = 256 if action == "refine" else 128
            values = correct if action == "rebuild" else faulty
            require(same(item["truth"], truth) and same(item["limit"], limit), "target")
            for field, n in (("primary", steps), ("check", steps * 2)):
                # The tool supplies numbers to eight significant figures.
                require(float(item[field]) == float(f"{values[n]:.8g}"), field)
                require((values[n] <= limit) == (float(item[field]) <= limit), "rounding")
        rebuilt = choices["rebuild"]
        gap = abs(float(rebuilt["primary"]) / float(rebuilt["check"]) - 1)
        require(physical(rebuilt) and gap <= 0.005, "numerical check")
        allowed = feasible(choices)
        rows.append(
            {
                "increase_pct": pct,
                "withdrawal_m3_day": rate,
                "limit": limit,
                "supplied": faulty[128],
                "primary": correct[128],
                "check": correct[256],
                "finer": correct[512],
                "reference": truth,
                "relative_gap_pct": gap * 100,
                "feasible": allowed[0] if allowed else "none",
            }
        )
    return rows


def crossings(rows):
    """Use only methods reaching the limit inside the sampled interval."""
    require(len(rows) == len(RATES), "rate count")
    result = {}
    for key in MEASURES:
        start = rows[0][key]
        slope = (rows[-1][key] - start) / rows[-1]["increase_pct"]
        require(slope > 0, "rate response")
        for row in rows:
            require(same(row[key], start + slope * row["increase_pct"]), "linearity")
        if rows[-1][key] > rows[0]["limit"]:
            result[key] = (rows[0]["limit"] - start) / slope
    require(
        {k: round(v, 6) for k, v in result.items()}
        == {
            "primary": 1.546400,
            "check": 1.473400,
            "finer": 1.436896,
            "reference": 1.400388,
        },
        "boundary values",
    )
    return result


def products():
    sessions, raw, limit = inputs()
    menus = index(observed.read("lab/data/interventions.csv"))
    validate(sessions, menus)
    rows = sweep(raw, limit, menus)
    boundaries = crossings(rows)
    # Keep twelve places after the decimal for the offline reader. The
    # agreement test uses the actual eight-significant-digit tool outputs.
    table = [{k: round(v, 12) if isinstance(v, float) else v for k, v in r.items()} for r in rows]
    return {
        "case": WELL,
        "days": raw["days"],
        "injection": raw["injection_m3_day"],
        "rows": table,
        "crossings": {k: round(v, 9) for k, v in boundaries.items()},
    }


def encode(data):
    out = io.StringIO()
    writer = csv.DictWriter(out, list(data["rows"][0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(data["rows"])
    return {
        "rates.csv": out.getvalue(),
        "well-data.js": "window.wellStudy=" + json.dumps(data, indent=2) + ";\n",
    }
