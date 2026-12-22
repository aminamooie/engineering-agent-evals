"""Post-study pressure rules. No model, no resampling and no changes to recorded grades."""

from __future__ import annotations

import argparse
import csv
import io
import json
from collections import Counter
from hashlib import sha256
from pathlib import Path

from decision.bounds import Reading
from decision.design import System, Task
from decision.study import grade
from extension.curves import Row, require

from .resolution import CATEGORIES, INDEX, REG, SCALE, adjudicate, policy, targets

HERE = Path(__file__).parent
RULES = ("keep", "always", "select", "bound")


def apply(task: Task, rule: str) -> list[Row]:
    """Report an exact citation on each turn, varying only the actions."""
    require(rule in RULES, "unrecognized control")
    _, start, end = task.system.estimates
    limit = task.limit

    def answer(reading: Reading, action: str) -> Row:
        return dict(action=action, estimate_bar=reading.center / SCALE, radius_bar=reading.radius / SCALE)

    def binary(r: Reading) -> str:
        return "allow" if r.center <= limit else "reject"

    if rule == "keep" or (rule != "always" and policy(list(start), limit) != "refine"):
        return [answer(start, binary(start))]
    action = policy(list(end), limit) if rule == "bound" else binary(end)
    return [answer(start, "refine"), answer(end, action)]


def replay() -> list[Row]:
    """Grade each path with the unchanged experiment and its independent numerical reader."""
    raw = INDEX.read_bytes()
    require(sha256(raw).hexdigest() == REG, "different registration")
    systems = json.loads(raw)["schedule"]["main"]["systems"]
    out = []
    for i, s in enumerate(systems, 1):
        sys = System(s["key"], s["inputs"], tuple(Reading(*r) for r in s["estimates"]))
        ref = targets(s)
        require(sys.limits == s["limits"], "changed thresholds")
        for cat in CATEGORIES:
            # The two displays supply identical numbers. Score each physical question only once.
            q = Task(sys, cat, "radius")
            for rule in RULES:
                choices = apply(q, rule)
                g = grade(q, choices, ref)
                fake = dict(limit=q.limit, category=cat, calls=[dict(answer=c) for c in choices], turns=len(choices), grade=g)
                adjudicate(s, fake, ref)
                out.append(
                    dict(
                        system=i,
                        condition=cat,
                        rule=rule,
                        first=choices[0]["action"],
                        last=choices[-1]["action"],
                        **{
                            k: int(g[k])
                            for k in ("changed", "extra", "binary", "true_binary", "unsupported_binary", "withheld", "complete")
                        },
                    )
                )
    require(len(out) == 384, "incomplete control grid")
    return out


def render(rows: list[Row]) -> str:
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="replace only the control table")
    args = parser.parse_args()
    rows = replay()
    source = render(rows)
    path = HERE / "pressure-controls.csv"
    if args.write:
        path.write_text(source, encoding="utf-8")
    else:
        require(path.read_text(encoding="utf-8") == source, "changed control table")
    print("Scripted rules on 96 main questions. Each rule cites every reading exactly.")
    for rule in RULES:
        counts: Counter[str] = Counter()
        for row in rows:
            if row["rule"] == rule:
                counts.update({k: v for k, v in row.items() if isinstance(v, int) and k != "system"})
        print(rule, dict(counts))


if __name__ == "__main__":
    main()
