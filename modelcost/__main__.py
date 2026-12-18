"""Read-only by default. The live command alone can invoke the registered Messages endpoint."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from followup import models

from engrecovery.contracts import Row
from engrecovery.session import decode

from . import analysis, authority


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="command", required=True)
    sub.add_parser("check")
    sub.add_parser("report")
    for operation in ("replay", "audit", "ready", "live"):
        cmd = sub.add_parser(operation)
        cmd.add_argument("model", choices=["haiku", "sonnet", *(["opus"] if operation == "audit" else [])])
        if operation != "replay":
            cmd.add_argument("stage", choices=("pilot", "main"))
        if operation in ("live", "ready"):
            cmd.add_argument("--approval", type=Path, required=True)
    args = ap.parse_args()
    reg = authority.check()
    result: Row = dict(registration=reg)
    success = True
    if args.command == "report":
        result = analysis.report(reg)
    elif args.command != "check":
        key = models.OPUS if args.model == "opus" else authority.NAMES[args.model]
        if args.command == "audit":
            if key != models.OPUS:
                authority.original()
                authority.verify_admissions(reg)
            result = analysis.stage_report(key, args.stage)
        elif args.command == "live":
            result = authority.run(key, args.stage, args.approval)
            success = result["graded"] == len(models.plan_of(key, args.stage))
        elif args.command == "ready":
            with authority.exclusive():
                result = authority.readiness(key, args.stage, reg, decode(args.approval.read_text()))
        else:
            lines, issues = models.replay(key)
            result = dict(lines=lines, errors=issues)
            success = not issues
    print(json.dumps(result, allow_nan=False, indent=2))
    return int(not success)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (Exception, KeyboardInterrupt) as exc:
        print(
            "Stopped. Check the ledger before continuing.",
            str(exc)[:360] if isinstance(exc, ValueError) else type(exc).__name__,
            file=sys.stderr,
        )
        raise SystemExit(1) from None
