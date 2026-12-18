"""Run the registered diagnosis study. All commands except live are offline."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import registration
from .cases import STAGES
from .policies import CONTROLS


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    commands = p.add_subparsers(dest="command", required=True)
    commands.add_parser("check", help="verify all three registrations")
    commands.add_parser("inventory", help="print a candidate inventory without changing files")
    commands.add_parser("verify", help="recalculate all cases and rebuild the scripted controls in memory")
    practice = commands.add_parser("rehearse", help="simulate the provider with an in-memory endpoint and a temporary journal")
    practice.add_argument("--all-cases", action="store_true", help="include the main stage")
    show = commands.add_parser("example", help="see a scripted pilot report")
    show.add_argument("--rule", choices=sorted(CONTROLS), default="override")
    report = commands.add_parser("report", help="replay the local journal without a provider connection")
    run = commands.add_parser(
        "live", help="PAID. Explicit approval for the named stage and current account reading required", allow_abbrev=False
    )
    run.add_argument("--approval", type=Path, required=True)
    for sub in (report, run):
        sub.add_argument("stage", choices=STAGES)
    for sub in (show, report, run):
        sub.add_argument("--json", action="store_true", help="includes detailed observations and any private provider receipts")
    args = p.parse_args(argv)
    try:
        if args.command == "inventory":
            print(registration.inventory_text(), end="")
            return 0
        digest = registration.check()
        if args.command in ("check", "verify"):
            print("1A primary and secondary registrations unchanged. 1B registry", digest)
            if args.command == "verify":
                from . import controls, independent, page, preflight

                preflight.verify()
                independent.check()
                controls.check()
                page.check()
                print("Schedules, observations, controls and the offline reader reproduced.")
            return 0
        from . import reporting, trial

        if args.command == "rehearse":
            print(json.dumps(trial.rehearse(digest, all_cases=args.all_cases), indent=2))
            return 0
        if args.command == "example":
            packet = reporting.example(args.rule, digest)
        elif args.command == "report":
            packet = trial.operate(args.stage)
        elif args.command == "live":
            packet = trial.operate(args.stage, args.approval)
        else:
            raise ValueError("unknown command")
        print(json.dumps(packet, indent=2, sort_keys=True, allow_nan=False) if args.json else reporting.markdown(packet).rstrip())
        return 0
    except (ValueError, KeyError, TypeError, OSError, OverflowError) as e:
        print("Study stopped.", str(e), file=sys.stderr)
    except Exception as e:
        # Avoid printing raw provider payloads, credentials or private file contents.
        print("Study stopped.", type(e).__name__, file=sys.stderr)
    if args.command == "live":
        print("Keep the private journal. Check the account and replay the report before resuming.", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
