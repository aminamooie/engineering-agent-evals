"""Rehearse or replay by default. Paid actions require an exact per-stage admission."""

import argparse
import json
from pathlib import Path
from typing import Any

from . import registration, runner


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="op", required=True)
    commands.add_parser("check")
    commands.add_parser("practice")
    for name in ("report", "live"):
        action = commands.add_parser(name)
        action.add_argument("stage", choices=["pilot", "main"])
        if name == "live":
            action.add_argument("--approval", required=True, type=Path)
    args = parser.parse_args()
    output: Any
    if args.op == "check":
        output = dict(registration=registration.check(), numerical=registration.verify())
    elif args.op == "practice":
        output = runner.practice(registration.check())
    else:
        output = runner.operate(args.stage, args.approval if args.op == "live" else None)
    print(json.dumps(output, allow_nan=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (Exception, KeyboardInterrupt) as exc:
        raise SystemExit(
            "Stopped. Check saved receipts. " + (str(exc)[:340] if isinstance(exc, ValueError) else type(exc).__name__)
        ) from None
