"""Run the Haiku high-allowance advice comparison. Only 'live' can send messages."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from factorial import replay, runner

from . import design, settings


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(required=True, dest="action")
    for name in ("check", "verify", "practice", "preflight", "report", "live", "rerun-programs"):
        mode = modes.add_parser(name)
        if name in ("preflight", "report", "live", "rerun-programs"):
            mode.add_argument("stage", choices=design.STAGES)
        if name in ("live", "report", "rerun-programs"):
            mode.add_argument("--records", required=True, type=Path)
        if name == "live":
            mode.add_argument("--authority", required=True, type=Path)
    args = parser.parse_args()
    reg = settings.check()
    output: dict[str, Any] = {"registration": reg}
    with settings.participant(reg, getattr(args, "records", None)):
        if args.action == "verify":
            output["design"] = design.verify()
        elif args.action == "practice":
            output["rehearsal"] = runner.practice(reg)
        elif args.action == "preflight":
            output["preflight"] = runner.preflight(args.stage)
        elif args.action == "rerun-programs":
            output["replay"] = replay.rerun(args.stage, reg)
        elif args.action in ("report", "live"):
            output = runner.operate(args.stage, getattr(args, "authority", None))
            if output["registration"] != reg:
                raise ValueError("registration changed during collection")
    print(json.dumps(output, indent=2, allow_nan=False))


if __name__ == "__main__":
    try:
        main()
    except (Exception, KeyboardInterrupt) as exc:
        msg = str(exc)[:180] if isinstance(exc, ValueError) else type(exc).__name__
        print("Stopped. Inspect the journal before any restart.", msg, getattr(exc, "status_code", ""), file=sys.stderr)
        raise SystemExit(1) from None
