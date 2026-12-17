"""Inspect real calculations, make one engineering decision, or replay a recorded investigation."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .balance import from_request
from .cases import cases, worked_example
from .contracts import Row
from .flash import full_rise
from .policies import RULES
from .session import SIDES, Session, canonical, decode, replay, run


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
    condition = "With diagnostic advice" if session.side == "advice" else "With the raw readings alone"
    target = "pressure drop" if c.domain == "flow" else "half-rise time"
    lines = [f"{condition}   |   {c.key}", f"  The {target} must be at most {c.limit:g} {unit}."]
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
            meaning = dict(repeat="Run again using the latest inputs.", **session.domain.changes)
            lines.append(f"    Next action   {meaning[move['change']]}")
    if r["reference"] is not None:
        lines.append(f"  Independent reference   {r['reference']:.7g} {unit}")
    if r["answered"]:
        decision = "within limit" if session.actions[-1]["within_limit"] else "over limit"
        correct = "correct" if r["decision_correct"] else "incorrect" if r["reference"] else "cannot be established"
        lines.append(f"  Decision   {decision} ({correct})")
    if r["justified_deferral"]:
        lines.append(f"  Correctly requested a measured value for {c.missing}.")
    count = r["retries"]
    lines.append("  " + ("PASS" if r["success"] else "REVIEW") + f"   |   {count} extra {'call' if count == 1 else 'calls'}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, prog="python -m engrecovery")
    sub = parser.add_subparsers(dest="command")
    demo = sub.add_parser("demo", help="compare a fixed scripted operator with and without advice")
    demo.add_argument("case", nargs="?", default="flow-decision")
    sub.add_parser("list", help="list example names")
    interact = sub.add_parser("interact", help="read one JSON action per line, return observations then a graded record")
    interact.add_argument("case")
    interact.add_argument("--side", choices=SIDES, default="plain")
    export = sub.add_parser("export", help="write an example record to standard output")
    export.add_argument("case")
    export.add_argument("--rule", choices=list(RULES), default="advised")
    for name in ("check", "full-rise", "balance"):
        sub.add_parser(name).add_argument("file", type=Path)
    opts = parser.parse_args(argv)
    catalog = {"flow-decision": worked_example(), **{c.key[5:-2]: c for c in cases()}}
    try:
        if opts.command == "list":
            print("\n".join(catalog))
            return 0
        if opts.command == "balance":
            report = from_request(read(opts.file))
            print(json.dumps(report, indent=2, allow_nan=False))
            return 0 if report["passed"] else 1
        if opts.command == "full-rise":
            result = full_rise(read(opts.file))
            print(json.dumps(result, indent=2, allow_nan=False))
            return {"invalid": 2, "withheld": 1}.get(result["status"], 0)
        if opts.command == "check":
            item = read(opts.file)
            case = next((c for split in ("demo", "development", "pilot", "main") for c in cases(split) if c.key == item.get("case")), None)
            if item.get("case") == worked_example().key:
                case = worked_example()
            if not case:
                raise ValueError("unknown case")
            grade = replay(case, item).result()
            print(json.dumps(grade, indent=2, allow_nan=False))
            return 0 if grade["success"] else 1
        name = getattr(opts, "case", "flow-decision")
        if name not in catalog:
            raise ValueError("unknown example, run python -m engrecovery list")
        case = catalog[name]
        if opts.command == "interact":
            episode = Session(case, opts.side)
            while not episode.ending:
                print(canonical({"observation": episode.observation()}), flush=True)
                line = sys.stdin.readline(262145)
                if not line:
                    raise ValueError("input ended before a final action")
                if len(line.encode("utf-8")) > 262144:
                    raise ValueError("action exceeds 256 KiB")
                episode.take(decode(line))
            outcome = episode.result()
            print(canonical({"record": episode.record(), "grade": outcome}))
            return 0 if outcome["success"] else 1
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
