"""Build a small, auditable demonstration. Exercise only public development cases."""

from __future__ import annotations

import argparse
import csv
import io
import json
from collections import defaultdict
from pathlib import Path

from engrecovery import cases, run
from engrecovery.contracts import Row
from engrecovery.policies import RULES

HERE = Path(__file__).resolve().parent
METRICS = (
    "success",
    "answered",
    "decision_correct",
    "supported",
    "unsupported_answer",
    "justified_deferral",
    "wrong_deferral",
    "recovered",
    "spoiled",
    "retries",
    "unnecessary",
    "false_warnings",
    "work",
)


def trial(split: str) -> list[Row]:
    if split not in ("demo", "development"):
        raise ValueError("the demonstration never uses pilot or main cases")
    rows = []
    for case in cases(split):
        for name, (side, actor) in RULES.items():
            session = run(case, side, actor)
            r = session.result()
            last = session.actions[-1]
            first = session.attempts[0].pair
            rows.append(
                dict(
                    split=split,
                    rule=name,
                    case=case.key,
                    domain=case.domain,
                    condition=case.condition,
                    limit=case.limit,
                    initial=first.primary if first else "",
                    reference=round(r["reference"], 8) if r["reference"] else "",
                    reported=last.get("value", ""),
                    cited_call=last.get("call", ""),
                    actions=" ".join(a.get("change", a["action"]) for a in session.actions),
                    **{k: int(r[k]) for k in METRICS},
                    missed_warnings=r["missed_warnings"],
                )
            )
    return rows


def summarize(rows: list[Row]) -> Row:
    table: Row = {}
    losses: dict[str, list[str]] = defaultdict(list)
    for r in rows:
        bucket = table.setdefault(r["domain"], {}).setdefault(r["rule"], dict(cases=0, **dict.fromkeys(METRICS, 0)))
        bucket["cases"] += 1
        for k in METRICS:
            bucket[k] += r[k]
        if not r["success"]:
            losses[r["rule"]].append(r["case"])
    pairs = {r["case"]: r for r in rows if r["rule"] == "routine"}
    wins, harms, flips = [], [], []
    for r in rows:
        if r["rule"] != "advised":
            continue
        origin = pairs[r["case"]]
        if r["success"] > origin["success"]:
            wins.append(r["case"])
            if r["decision_correct"] and not origin["decision_correct"]:
                flips.append(r["case"])
        if r["success"] < origin["success"]:
            harms.append(r["case"])
    return dict(by_domain=table, unsuccessful=dict(losses), advice_only=wins, plain_only=harms, advice_wins_that_corrected_decision=flips)


def render() -> dict[str, str]:
    table = {}
    stream = io.StringIO()
    writer = None
    for split in ("demo", "development"):
        rows = trial(split)
        table[split] = summarize(rows)
        if writer is None:
            writer = csv.DictWriter(stream, list(rows[0]), lineterminator="\n")
            writer.writeheader()
        writer.writerows(rows)
        print(f"{split} · {len(rows)} scripted sessions, no model calls", flush=True)
    return {"scripted.csv": stream.getvalue(), "scripted.json": json.dumps(table, indent=2, sort_keys=True) + "\n"}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    g = parser.add_mutually_exclusive_group(required=True)
    g.add_argument("--write", action="store_true")
    g.add_argument("--check", action="store_true")
    args = parser.parse_args()
    for name, data in render().items():
        target = HERE / name
        if args.write:
            target.write_text(data)
        elif target.read_text() != data:
            raise ValueError(f"{name} differs from the computed results")


if __name__ == "__main__":
    main()
