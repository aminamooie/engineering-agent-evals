"""Offline checks by default. The live subcommand alone accepts an admission file."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import paired, registration, trial
from .ledger import LIMITS, STAGES


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="action", required=True)
    history = sub.add_parser("history")
    history.add_argument("checkout", type=Path)
    history.add_argument("evidence", type=Path)
    for action in ("check", "verify", "rehearse", "preflight", "live", "report"):
        cmd = sub.add_parser(action)
        cmd.add_argument("study", choices=tuple(LIMITS))
        if action in ("preflight", "live", "report"):
            cmd.add_argument("stage", choices=STAGES)
        if action == "rehearse":
            cmd.add_argument("--all-cases", action="store_true")
        if action == "live":
            cmd.add_argument("--approval", type=Path, required=True)
        if action in ("live", "report"):
            cmd.add_argument("--json", action="store_true", help="Include private observations and responses")
    args = ap.parse_args(argv)
    result: dict[str, object]
    if args.action == "history":
        result = registration.history(args.checkout, args.evidence)
    elif args.action in ("live", "report"):
        packet = trial.operate(args.study, args.stage, getattr(args, "approval", None))
        result = packet if args.json else dict(summary=packet["summary"], review_sha256=packet["review_sha256"])
    else:
        digest = registration.check(args.study)
        result = dict(registration=digest, study=args.study)
        if args.action == "rehearse":
            result["stages"] = trial.rehearse(args.study, digest, all_cases=args.all_cases)
        if args.action == "preflight":
            result["preflight"] = trial.preflight(args.study, args.stage)
        if args.action == "verify":
            if args.study == "2":
                from environments.registration import verify

                result["checks"] = verify()
            else:
                checks = paired.check_cases()
                result["checks"] = dict(warnings=checks["visible_warnings"], independent=len(checks["pilot_map"]))
    print(json.dumps(result, allow_nan=False, indent=2))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (KeyboardInterrupt, Exception) as exc:
        # Provider exceptions can contain private request or response data. Do not echo them.
        reason = str(exc) if isinstance(exc, (ValueError, FileNotFoundError)) else type(exc).__name__
        print("Stopped. Inspect the journal before any restart.", reason[:450], file=sys.stderr)
        raise SystemExit(1) from None
