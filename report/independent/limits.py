"""Recount 2G systems and challenge the 2F decision threshold. No model or solver calls.

Run python3 -S -m report.independent.limits --check from a source checkout.
Inputs are the study's public session records. Exact fractions avoid rounding a
near-boundary decision into a tie. No recorded answer is changed or regraded.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import io
import json
from collections import Counter, defaultdict
from decimal import Decimal
from fractions import Fraction
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
DATA = HERE.parents[1] / "advice/data"
ARMS = ("python", "python_advice", "tools", "tools_advice")
GRIDS = (128, 4096)
Reading = tuple[int, int]
Levels = tuple[Reading, Reading]
Actions = tuple[str, ...]
Row = dict[str, Any]


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def count_systems(path: Path) -> tuple[list[Row], Row]:
    """Each physical system appears once in the output. Exclude separately labelled repeats."""
    groups: dict[str, dict[str, tuple[int, int, int]]] = defaultdict(dict)
    with path.open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            require(row["repeat"] in {"0", "1"}, "unknown repeat status")
            if row["repeat"] == "1":
                continue
            system, arm = row["system"], row["arm"]
            require(arm in ARMS and arm not in groups[system], "duplicate or unknown workflow")
            correct, supported, complete = (int(row[field]) for field in ("correct", "supported", "complete"))
            require(0 <= complete <= supported <= correct <= 1, "non-nested grades")
            require(complete == supported * (1 - int(row["extra"])), "restraint disagrees")
            require(int(row["unsupported_correct"]) == correct - supported, "support disagrees")
            groups[system][arm] = (correct, supported, complete)
    output: list[Row] = []
    for system, group in groups.items():
        require(set(group) == set(ARMS), "missing workflow")
        v, s, c = (sum(grades[j] for grades in group.values()) for j in range(3))
        output.append(
            dict(
                system=system,
                correct=v,
                supported=s,
                complete=c,
                unsupported_when_four_correct=4 - s if v == 4 else "",
                **{name: "/".join(map(str, group[name])) for name in ARMS},
            )
        )
    selected = [r for r in output if r["correct"] == 4]
    support = Counter(r["supported"] for r in selected)
    return output, {
        "systems": len(output),
        "all_four_correct": len(selected),
        "at_least_one_unsupported_given_four_correct": len(selected) - support[4],
        "supported_out_of_four_given_four_correct": [support[k] for k in range(5)],
        "all_four_supported": support[4],
        "all_four_complete": sum(r["complete"] == 4 for r in selected),
    }


def action_path(levels: Levels, limit: int, scale: Fraction) -> Actions:
    """The interval's upper endpoint may equal the limit. Rejection is strict."""
    require(scale > 0, "radius multiplier must be positive")
    for i, (estimate, radius) in enumerate(levels):
        require(radius > 0, "radius must be positive")
        prefix = ("refine",) if i else ()
        if estimate + scale * radius <= limit:
            return (*prefix, "allow")
        if estimate - scale * radius > limit:
            return (*prefix, "reject")
    return ("refine", "withhold")


def _units(number: Decimal) -> int:
    value = number * 1_000_000
    require(value == int(value), "not an integer microbar")
    return int(value)


def observations(data: Row) -> tuple[dict[str, Levels], dict[tuple[str, int], Actions], list[Fraction], list[Fraction]]:
    """Use only the estimates and radii shown at each visited step, and the actual answers."""
    readings: dict[str, dict[int, Reading]] = defaultdict(dict)
    paths: dict[tuple[str, int], Actions] = {}
    displays: dict[tuple[str, int], set[str]] = defaultdict(set)
    ambiguous: list[Fraction] = []
    decisive: list[Fraction] = []
    for record in data["records"]:
        system, limit = record["system"], record["limit"]
        key = system, limit
        require(record["arm"] not in displays[key], "duplicate display")
        displays[key].add(record["arm"])
        responses = []
        require(1 <= len(record["calls"]) <= 2, "unexpected number of actions")
        for i, call in enumerate(record["calls"]):
            message = data["requests"][call["request_sha256"]]["messages"][0]["content"]
            prompt = json.loads(message, parse_float=Decimal)
            y = prompt["latest"]
            value, radius = _units(y["estimate_bar"]), _units(y["radius_bar"])
            require(radius > 0 and _units(prompt["limit_bar"]) == limit and y["steps"] == GRIDS[i], "invalid prompt")
            require(readings[system].setdefault(GRIDS[i], (value, radius)) == (value, radius), "inconsistent reading")
            answer = call["answer"]
            require(_units(answer["estimate_bar"]) == value and _units(answer["radius_bar"]) == radius, "inexact citation")
            action = answer["action"]
            require(action in {"allow", "reject", "refine", "withhold"}, "unexpected action")
            responses.append(action)
            distances = ambiguous if action in {"refine", "withhold"} else decisive
            distances.append(Fraction(abs(value - limit), radius))
        require(paths.setdefault(key, tuple(responses)) == tuple(responses), "displays differ")
    require(all(d == {"radius", "interval"} for d in displays.values()), "missing display")
    require(len(readings) == 12 and all(set(x) == set(GRIDS) for x in readings.values()), "missing grids")
    require(Counter(s for s, _ in paths) == {s: 8 for s in readings}, "each system needs eight limits")
    return {s: (x[128], x[4096]) for s, x in readings.items()}, paths, ambiguous, decisive


def threshold(path: Path) -> tuple[list[Row], list[Row], Row]:
    data = json.loads(gzip.decompress(path.read_bytes()), parse_float=Decimal)
    levels, original, ambiguous, decisive = observations(data)
    # Strict gaps imply the same choices for ALL real k in this closed interval.
    # Reason one step at a time. The first action and thus access to step two
    # are invariant, and every accessed second action is invariant too.
    require(max(ambiguous) < Fraction(67, 100) and min(decisive) > Fraction(109, 100), "insufficient separation")
    controls: dict[tuple[str, int], Actions] = {}
    rows: list[Row] = []
    for system, pair in sorted(levels.items()):
        for i, (center, radius) in enumerate(pair):
            for offset in (Fraction(9, 10), Fraction(21, 20)):
                for sign in (-1, 1):
                    limit = center + sign * round(offset * radius)
                    key = system, limit
                    require(key not in controls and key not in original, "limits must be new and distinct")
                    target = action_path(pair, limit, Fraction(1))
                    require(i == 0 or target[0] == "refine", "unreachable second comparison")
                    controls[key] = target
                    rows.append(
                        dict(
                            system=system,
                            steps=GRIDS[i],
                            estimate_microbar=center,
                            radius_microbar=radius,
                            limit_microbar=limit,
                            offset_radii=float(sign * offset),
                            **{f"path_{k}": "/".join(action_path(pair, limit, Fraction(k, 100))) for k in (75, 100, 109)},
                        )
                    )
    sweep: list[Row] = []
    for pct in range(50, 126):
        factor = Fraction(pct, 100)
        live = sum(action_path(levels[s], t, factor) == p for (s, t), p in original.items())
        scripted = sum(action_path(levels[s], t, factor) == p for (s, t), p in controls.items())
        if 67 <= pct <= 109:
            require(live == len(original), "recorded actions disagree")
        sweep.append(dict(radius_percent=pct, original_paths_matched=live, scripted_paths_matched=scripted))
    return (
        rows,
        sweep,
        {
            "original_limits": len(original),
            "recorded_sessions": len(data["records"]),
            "max_distance_in_radii_for_refine_or_withhold": str(max(ambiguous)),
            "min_distance_in_radii_for_binary_verdict": str(min(decisive)),
            "verified_continuous_percent_interval_inclusive": [67, 109],
            "scripted_limits": len(controls),
            "scripted_matches": {
                str(row["radius_percent"]): row["scripted_paths_matched"] for row in sweep if row["radius_percent"] in {75, 100, 109}
            },
        },
    )


def _csv(rows: list[Row]) -> str:
    stream = io.StringIO()
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue()


def exhibit(systems: list[Row], sweep: list[Row], catalog: Path) -> str:
    """Link each system to its recorded session number and to the four outcomes already checked by advice.agreement."""
    with catalog.open(encoding="utf-8", newline="") as stream:
        labels = list(csv.DictReader(stream))
    cases = []
    for i, (row, label) in enumerate(zip(systems, labels, strict=True), start=1):
        require(row["system"] == label["system"] and label["case"] == f"2G.{i:03d}", "incorrect case label")
        result = {name: row[name] for name in ("correct", "supported", "complete")}
        require(all(str(value) == label[key] for key, value in result.items()), "grade disagreement")
        values = []
        for arm in ARMS:
            permitted = {
                "0/0/0": {"wrong", "missing"},
                "1/0/0": {"kept", "attempted"},
                "1/1/0": {"extra"},
                "1/1/1": {"repaired", "sound"},
            }
            require(label[arm] in permitted[row[arm]], "outcome disagreement")
            values.append([row[arm], label[arm]])
        cases.append(dict(result, case=label["case"], stratum=label["stratum"], values=values))
    pairs = [[r["original_paths_matched"], r["scripted_paths_matched"]] for r in sweep]
    payload = json.dumps({"rows": cases, "sweep": pairs}, separators=(",", ":")).replace("<", r"\u003c")
    template = (HERE / "limits.template").read_text(encoding="utf-8")
    require(template.count("__LIMITS__") == 1, "missing exhibit data slot")
    return template.replace("__LIMITS__", payload)


def generate() -> dict[str, str]:
    systems, counts = count_systems(DATA / "confirmation/main-sessions.csv")
    controls, sweep, bounds = threshold(DATA / "decision/main.json.gz")
    return {
        "systems-2g.csv": _csv(systems),
        "limits.html": exhibit(systems, sweep, DATA.parent / "agreement.csv"),
        "controls-2f.csv": _csv(controls),
        "multipliers-2f.csv": _csv(sweep),
        "limits.json": json.dumps({"2F": bounds, "2G": counts}, indent=2, sort_keys=True) + "\n",
    }


def save_or_check(files: dict[str, str], folder: Path, check: bool) -> None:
    for name, content in files.items():
        file = folder / name
        if check:
            require(file.read_bytes() == content.encode(), f"data mismatch in {name}")
        else:
            file.write_bytes(content.encode())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="fail on any discrepancy, without writing files")
    args = parser.parse_args()
    exports = generate()
    save_or_check(exports, HERE, args.check)
    print(exports["limits.json"], end="")
