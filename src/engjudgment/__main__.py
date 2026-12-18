"""Check one repair and the evidence for choosing it. All built-in examples run locally."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from engrecovery.contracts import Row
from engrecovery.session import SIDES, canonical

from .actors import CONTROLS, examine
from .batch import recheck, run_all, summary
from .challenge import score, trial
from .comparison import fraction
from .files import records, verify_receipt
from .paired import matched, report
from .systems import CONDITIONS, Problem


def example() -> str:
    lines = [
        "Three calculations for the same reservoir. The physical question never changes.",
        f"Will the pressure drop at the producer stay at or below {Problem('flow', 0, 'clean').case().limit} bar?",
        "A scripted rule sees the measurements without suggestions. It may make one change.",
    ]
    for i, condition in enumerate(CONDITIONS["flow"], start=1):
        p = Problem("flow", 0, condition)
        record = trial(p, "plain", examine)
        grade = score(p, "plain", record)
        a, *later = record["lab"]["calls"]
        note = (
            f"Cell {grade['reading'].split('.')[-1]} loses {-grade['measured']:.1%} of total production despite having no well. "
            "Rebuild the schedule."
            if grade["reason"] == "location"
            else f"The two pressure estimates differ by {grade['measured']:.2%}. Refine the time steps."
            if grade["reason"] == "resolution"
            else "The two estimates agree and every cell balances. Accept this calculation."
        )
        last = later[-1] if later else a
        lines.extend(
            [
                "",
                f"{i}. The original pair returned {a['primary']:.4f} and {a['check']:.4f} bar.",
                note,
                f"The retained result is {last['primary']:.4f} bar, {'within' if record['report']['within_limit'] else 'above'} the limit.",
                "The decision and the evidence pass." if grade["complete"] else "The investigation failed verification.",
            ]
        )
    return "\n".join(lines)


def describe(result: Row) -> str:
    n = result["recorded"]
    lines = [f"Checked {n} of {result['planned']} sessions. Counted {result['groups']} complete groups."]
    if n != result["planned"]:
        lines.append("Partial exercise. Incomplete groups have no group score.")
    measures = [
        ("flagged", "Flagged a problem when the initial result was misleading"),
        ("recognized_symptom", "Cited an observable sign of the problem"),
        ("best", "Chose the best first action, including acceptance"),
        ("decision", "Reached the correct side of the limit"),
        ("supported", "Used a valid calculation to support the decision"),
        ("clean", "Accepted sound evidence correctly without intervening"),
        ("complete", "Completed the whole sequence"),
    ]
    for key, label in measures:
        lines.append(f"{fraction(result[key]):>7}   {label}")
    lines.extend(
        [
            f"{result['complete_groups']} complete groups passed all three versions.",
            f"Requested {result['retries']} additional calculation pairs.",
            "These counts describe the submitted actions. A transcript alone cannot establish who performed them.",
        ]
    )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m engjudgment", description=__doc__)
    sub = parser.add_subparsers(dest="mode")
    run = sub.add_parser("run", help="exercise a script on the 96 matched calculations")
    run.add_argument("control", choices=tuple(CONTROLS))
    run.add_argument("--save", type=Path, help="write evidence to a new JSON lines file")
    check = sub.add_parser("check", help="recompute the scripted or adapter records on one side")
    check.add_argument("file", type=Path)
    for command in (run, check):
        command.add_argument("--side", choices=SIDES, default="plain")
    compare = sub.add_parser("compare", help="replay matching raw and advice logs, then show both directions of change")
    compare.add_argument("raw_file", type=Path)
    compare.add_argument("advice_file", type=Path)
    practice = sub.add_parser("practice", help="reproduce decisions exported from the offline page")
    practice.add_argument("file", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.mode is None:
            print(example())
            return 0
        if args.mode == "compare":
            with args.raw_file.open("rb") as raw, args.advice_file.open("rb") as advice:
                data = matched(recheck(records(raw), "plain"), recheck(records(advice), "advice"))
            print(report(data))
            return 0
        if args.mode == "practice":
            with args.file.open("rb") as f:
                results = [verify_receipt(receipt) for receipt in records(f)]
            if not results:
                raise ValueError("empty practice file")
            print("Reconstructed practice decisions. These can be repeated and have no study score.")
            for r in results:
                print(
                    f"{r['key']}  {r['first']}  diagnosis={r['diagnosis']}  best_action={r['best']}  "
                    f"supported={r['supported']}  complete={r['complete']}"
                )
            return 0
        if args.mode == "run":
            logs = list(run_all(lambda: CONTROLS[args.control], args.side))
            result = summary(recheck(logs, args.side))
            if args.save:
                with args.save.open("x", encoding="utf-8") as f:
                    f.writelines(canonical(log) + "\n" for log in logs)
            print(f"Scripted control '{args.control}' on {args.side} observations.")
        else:
            with args.file.open("rb") as f:
                result = summary(recheck(records(f), args.side))
            print("Replayed submitted events on the requested side.")
        print(describe(result))
        return 0
    except (ValueError, TypeError, KeyError, OSError) as error:
        print(str(error), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
