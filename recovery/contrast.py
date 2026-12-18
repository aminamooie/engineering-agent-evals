"""Regenerate the offline one-repair controls and check all three actions on every problem."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

from engjudgment.actors import CONTROLS
from engjudgment.batch import recheck, run_all, summary
from engjudgment.diagnostic import faithful
from engjudgment.findings import signs
from engjudgment.paired import matched, report
from engjudgment.systems import problems
from engrecovery.contracts import Row
from engrecovery.session import SIDES

from .baselines import csv_for

HERE = Path(__file__).resolve().parent / "behavior"


def check_actions() -> list[Row]:
    rows = []
    shared = {}
    for p in problems():
        c = p.case()
        lab = p.lab()
        route = p.possibilities()
        supported = []
        for action in ("accept", *lab.changes):
            s = faithful(c, () if action == "accept" else (action,), lab)
            grade = s.result()
            a = s.attempts[-1]
            if not a.pair:
                raise ValueError("missing calculation pair")
            initial = s.attempts[0].visible("plain")
            evidence = signs(c.domain, initial)
            truth = grade["reference"]
            ref, limit = shared.setdefault(p.group, (truth, c.limit))
            if c.limit != limit or not math.isclose(truth, ref, rel_tol=1e-13):
                raise ValueError("group has different physical decisions")
            if grade["success"]:
                supported.append(action)
            rows.append(
                dict(
                    key=p.key,
                    group=p.group,
                    domain=p.domain,
                    condition=p.condition,
                    action=action,
                    initial_advice=" ".join(s.attempts[0].advice),
                    indicators=" ".join(k for k, v in evidence.items() if v),
                    limit=c.limit,
                    reference=round(truth, 10),
                    primary=a.pair.primary,
                    check=a.pair.check,
                    decision_correct=grade["decision_correct"],
                    supported=grade["success"],
                    best=action in route.openings,
                    updates=grade["work"],
                )
            )
        best = ("accept",) if "accept" in supported else tuple(supported)
        if set(best) != set(route.openings):
            raise ValueError("independent one-change route enumeration disagrees")
    return rows


def artifacts() -> dict[str, str]:
    choices = check_actions()
    data = {}
    paired = {}
    table = []
    for name, actor in CONTROLS.items():
        sides = {}
        results = {}
        for side in SIDES:
            rows = recheck(run_all(lambda actor=actor: actor, side), side)
            sides[side] = summary(rows)
            results[side] = rows
            for row in rows:
                table.append({"control": name, **row, "suggestions": " ".join(row["suggestions"])})
        data[name] = sides
        paired[name] = matched(results["plain"], results["advice"])
    return {
        "actions.csv": csv_for(choices),
        "paired.json": json.dumps(paired, sort_keys=True, indent=2) + "\n",
        "override.md": "This **script** inspects the readings, then lets the first suggestion override its choice.\n\n"
        + report(paired["override"])
        + "\n",
        "one-repair.csv": csv_for(table),
        "one-repair.json": json.dumps(data, sort_keys=True, indent=2) + "\n",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--check", action="store_true")
    args = parser.parse_args()
    for name, text in artifacts().items():
        dest = HERE / name
        if args.write:
            dest.parent.mkdir(exist_ok=True)
            dest.write_text(text)
        elif dest.read_text() != text:
            raise SystemExit(f"{name} differs")
        print(name, "written" if args.write else "matches")


if __name__ == "__main__":
    main()
