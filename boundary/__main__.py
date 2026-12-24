"""Study 2H. Only 'live' can send paid messages, and 'preflight' sends free requests. Everything else works offline."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from decision import study
from factorial import runner
from investigations import trial

from engrecovery.contracts import Row

from . import design, records, settings


def export(stage: str, reg: str) -> Row:
    """Read the private journal and return the records that are published."""
    with runner.opened(trial.LIVE, reg, write=False, initial=False) as journal:
        packet = runner.report(journal, stage)
        receipts = [e for e in journal.book.scope(stage) if e["kind"] == "answer"]
    if not packet["summary"]["complete"]:
        raise ValueError("the stage is not finished")
    packet["messages"] = [m | dict(request=study.request(m["observed"])) for m in packet["messages"]]
    return records.public(packet, receipts)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(required=True, dest="action")
    for name in ("check", "verify", "practice", "preflight", "report", "live", "export"):
        mode = modes.add_parser(name)
        if name in ("preflight", "report", "live", "export"):
            mode.add_argument("stage", choices=design.STAGES)
        if name in ("live", "report", "export"):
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
            output["preflight"] = settings.preflight(args.stage)
        elif args.action == "export":
            path = records.write(args.stage, export(args.stage, reg))
            output["written"] = str(path)
        elif args.action in ("report", "live"):
            output = runner.operate(args.stage, getattr(args, "authority", None))
            if output["registration"] != reg:
                raise ValueError("the plan changed during the run")
    print(json.dumps(output, indent=2, allow_nan=False))


if __name__ == "__main__":
    try:
        main()
    except (Exception, KeyboardInterrupt) as exc:
        msg = str(exc)[:180] if isinstance(exc, ValueError) else type(exc).__name__
        print("Stopped. Inspect the journal before any restart.", msg, getattr(exc, "status_code", ""), file=sys.stderr)
        raise SystemExit(1) from None
