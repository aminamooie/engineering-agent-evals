"""Explicit live command only. All summaries use the saved experiment without external calls."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from . import registration, runner


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(required=True, dest="action")
    for key in ("check", "verify", "practice", "report", "live", "preflight", "rerun-programs"):
        sub = modes.add_parser(key)
        if key in ("report", "live", "preflight", "rerun-programs"):
            sub.add_argument("stage", choices=("pilot", "main"))
        if key == "live":
            sub.add_argument("--approval", type=Path, required=True)
    args = parser.parse_args()
    reg = registration.check()
    out: Any = {"registration": reg}
    if args.action == "verify":
        out["checks"] = registration.verify()
    elif args.action == "practice":
        out["rehearsal"] = runner.practice(reg)
    elif args.action == "preflight":
        out["preflight"] = runner.preflight(args.stage)
    elif args.action == "rerun-programs":
        from .replay import rerun

        out["replay"] = rerun(args.stage, reg)
    elif args.action != "check":
        out = runner.operate(args.stage, getattr(args, "approval", None))
    print(json.dumps(out, indent=2, allow_nan=False))


if __name__ == "__main__":
    try:
        main()
    except (Exception, KeyboardInterrupt) as exc:
        print(
            "Stopped. Inspect the journal before any restart.",
            str(exc)[:250] if isinstance(exc, ValueError) else type(exc).__name__,
            file=sys.stderr,
        )
        raise SystemExit(1) from None
