"""Inspect real calculations, make one engineering decision, or replay a recorded investigation."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .cases import cases
from .contracts import Row
from .flash import full_rise
from .policies import RULES
from .session import Session, decode, replay, run


def read(path: Path) -> Row:
    with path.open("rb") as stream:
        raw = stream.read(262145)
    if len(raw) > 262144:
        raise ValueError("document exceeds 256 KiB")
    return decode(raw.decode("utf-8"))


def show(session: Session) -> str:
    r = session.result()
    c = session.case
    unit = session.domain.unit
    lines = [f"{c.key}   |   {session.side}   |   limit {c.limit:g} {unit}"]
    for a, grade in zip(session.attempts, r["audits"], strict=True):
        if a.pair and grade:
            problems = ", ".join(k.replace("_", " ") for k, ok in grade["tests"].items() if not ok)
            lines.append(
                f"  Call {a.number} returned {a.pair.primary:.8g} {unit} on record {a.version}. "
                + (f"Failed checks: {problems}." if problems else "Numerical checks passed.")
            )
            if c.domain == "flow":
                m = grade["metrics"]
                lines.append(f"    Balance error   Field {m['field_residual']:.2%}   Worst cell {m['local_residual']:.2%} of withdrawal")
            else:
                m = grade["metrics"]
                lines.append(f"    Window bias {m['window_bias']:.2%}   Maximum curve error {m['max_rise_error']:.2%} of final rise")
            if a.number == 1 and c.correction:
                lines.append("    A correction invalidated this pair.")
            if c.missing:
                lines.append(f"    The value of {c.missing} is nominal only.")
        else:
            lines.append(f"  Call {a.number} was unavailable.")
        move = session.actions[a.number - 1]
        if move.get("action") == "retry" and a.number < len(session.attempts):
            lines.append(f"    Next action   {move['change']}")
    if r["reference"] is not None:
        lines.append(f"  Independent reference   {r['reference']:.7g} {unit}")
    lines.append("  " + ("PASS" if r["success"] else "REVIEW") + f"   {r['ending']}   |   {r['retries']} extra calls")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, prog="python -m engrecovery")
    sub = parser.add_subparsers(dest="command")
    demo = sub.add_parser("demo", help="compare a fixed scripted operator with and without advice")
    demo.add_argument("case", nargs="?", default="flow-misplaced")
    sub.add_parser("list", help="list example names")
    export = sub.add_parser("export", help="write an example record to standard output")
    export.add_argument("case")
    export.add_argument("--rule", choices=list(RULES), default="advised")
    for name in ("check", "full-rise"):
        sub.add_parser(name).add_argument("file", type=Path)
    opts = parser.parse_args(argv)
    catalog = {c.key[5:-2]: c for c in cases()}
    try:
        if opts.command == "list":
            print("\n".join(catalog))
            return 0
        if opts.command == "full-rise":
            result = full_rise(read(opts.file))
            print(json.dumps(result, indent=2, allow_nan=False))
            return {"invalid": 2, "withheld": 1}.get(result["status"], 0)
        if opts.command == "check":
            item = read(opts.file)
            case = next((c for split in ("demo", "development", "pilot", "main") for c in cases(split) if c.key == item.get("case")), None)
            if not case:
                raise ValueError("unknown case")
            grade = replay(case, item).result()
            print(json.dumps(grade, indent=2, allow_nan=False))
            return 0 if grade["success"] else 1
        name = getattr(opts, "case", "flow-misplaced")
        if name not in catalog:
            raise ValueError("unknown example, run python -m engrecovery list")
        case = catalog[name]
        if opts.command == "export":
            session = run(case, *RULES[opts.rule])
            print(json.dumps(session.record(), indent=2, allow_nan=False))
        else:
            print("OFFLINE EXAMPLE   |   Same scripted operator, two tool settings")
            print("Can the calculation support the decision?\n")
            for rule in ("routine", "advised"):
                print(show(run(case, *RULES[rule])) + "\n")
        return 0
    except (KeyError, TypeError, ValueError, ArithmeticError, OSError) as exc:
        print(f"Cannot evaluate this input: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
