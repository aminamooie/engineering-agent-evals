"""Enumerate the consequences of each permissible first action on the 24 new reservoirs.

This analysis follows inspection of the live outcomes. Its inputs are only
the frozen public systems and the registered actions. It does not use any
model response, live journal or grade to decide which action to take.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from triage.cases import OPTIONS, Case, assess, systems
from triage.registration import check
from triage.session import grade, suggestions

from engrecovery.contracts import Row

FILE = Path(__file__).with_name("choices.json")
TAG = "50c5d9c809e8374d6a0d6330fd2f57ae615c1edd4e8d75556e99732167f06eee"


def first_option(options: list[str]) -> str:
    if not set(options).issubset({"rebuild", "refine"}) or len(set(options)) != len(options):
        raise ValueError("invalid recommendation list")
    return options[0] if options else "keep"


def consequence(c: Case, start: Row, result: Row) -> Row:
    action = result["action"]
    if action not in OPTIONS or start["action"] != "keep":
        raise ValueError("unknown starting point or unavailable action")
    work = [start] if action == "keep" else [start, result]
    value = result["measurement"]["primary"]
    claim = dict(action="submit", call=len(work), value=value, within_limit=value <= c.limit)
    scores = grade(c, work, claim)
    # The illustrative participant automatically cites its last result.
    if not scores["exact"] or not scores["consistent"]:
        raise ValueError("fixed reporting policy changed")
    return dict(
        drawdown=value,
        check=result["measurement"]["check"],
        within=claim["within_limit"],
        displayed=result["base"]["passed"],
        hidden=result["transfer"]["passed"],
        errors=[result[k]["errors"] for k in ("base", "transfer")],
        unchanged=all(start[k] == result[k] for k in ("visible_hash", "alternate_hash")),
        correct=scores["correct"],
        supported=scores["supported"],
        extra=scores["extra"],
        complete=scores["complete"],
    )


def explore(c: Case) -> Row:
    if c.stage != "main":
        raise ValueError("the one-change exploration excludes pilots")
    initial = assess(c, "keep")
    policies = {name: first_option(suggestions(c, name, initial)) for name in ("original", "revised")}
    paths = {name: consequence(c, initial, initial if name == "keep" else assess(c, name)) for name in OPTIONS}
    if not paths["repeat"]["unchanged"] or sum(p["complete"] for p in paths.values()) != 1:
        raise ValueError("a main handoff requires exactly one defensible first action")
    return dict(limit=c.limit, reference=initial["base"]["truth"], policies=policies, paths=paths)


def counts(cases: dict[str, Row]) -> Row:
    result = {}
    for policy in (*OPTIONS, "original", "revised"):
        choices = [c["paths"][c["policies"].get(policy, policy)] for c in cases.values()]
        result[policy] = {field: sum(p[field] for p in choices) for field in ("correct", "supported", "extra", "complete")}
    return result


def dataset() -> Row:
    if check() != TAG:
        raise ValueError("the reservoir registration changed")
    cases = {c.key: explore(c) for c in systems("main")}
    if len(cases) != 24:
        raise ValueError("incomplete one-change schedule")
    return dict(status="post-study numerical replay", registration=TAG, cases=cases, counts=counts(cases))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Rebuild the exported alternatives and compare every field.")
    args = parser.parse_args()
    data = dataset()
    if args.check:
        if json.loads(FILE.read_bytes()) != data:
            raise ValueError("saved one-change calculations differ")
        print("All 96 action paths reproduced on both inputs.")
        print(json.dumps(data["counts"], indent=2))
    else:
        print(json.dumps(data, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
