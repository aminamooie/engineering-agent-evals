"""The harness: a case set frozen by digest, transcripts committed as replayable data, offline regrading.

    python -m engevals.harness build          rebuild the case set (slow: about 5 minutes)
    python -m engevals.harness arms           run the scripted arms in a scratch folder and compare them with the
                                              committed set: the grades exactly, each transcript within replay's
                                              tolerance; transcripts/ is not touched
    python -m engevals.harness arms --write   rewrite transcripts/ and their grades (to rebuild the frozen set)
    python -m engevals.harness regrade        regrade every committed transcript; fail on any difference
    python -m engevals.harness replay         re-run every logged tool call; fail on any differing output
    python -m engevals.harness replay runs/main
                                              the same for every transcript under the folders or files given (a
                                              *.jsonl whose first line is its header): the paid runs, at no cost

Checks are read from the tool log only. A transcript is one JSON line of header, then one line per tool
call exactly as the tool returned it.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path
from typing import Any

from . import arms, grading, instances
from .instances import Instance
from .tools import UNIT_SCALED, VARIANTS, ToolEnv

ROOT = Path(__file__).resolve().parents[2]
CASES = ROOT / "cases" / "flash-v1" / "cases.json"
CASES_DIGEST = ROOT / "cases" / "flash-v1" / "SHA256"
TRANSCRIPTS = ROOT / "transcripts"
GRADES = TRANSCRIPTS / "grades.json"


class FrozenMismatch(RuntimeError):
    pass


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_cases(path: Path = CASES, digest_file: Path = CASES_DIGEST) -> list[Instance]:
    """The case set, refused unless its bytes match the frozen digest."""
    want, got = digest_file.read_text().split()[0], sha256(path)
    if want != got:
        raise FrozenMismatch(f"{path.name} has sha256 {got}; the frozen digest is {want}")
    return instances.load(path)


def transcript_path(arm: str, variant: str, instance_id: str, root: Path = TRANSCRIPTS) -> Path:
    return root / arm / variant / f"{instance_id}.jsonl"


class TornRecord(ValueError):
    """A record file that a write did not finish: a line cut off, or not the JSON it should be."""


def write_atomic(path: Path, text: str) -> None:
    """Write text so that the path holds either its old bytes or all of the new ones, never a part: a temporary
    file in the same folder, flushed to disk, then renamed over the path."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.tmp")
    with tmp.open("w") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def write_transcript(path: Path, header: dict[str, Any], log: list[dict[str, Any]]) -> None:
    lines = [json.dumps({"header": header}, sort_keys=True)] + [json.dumps(r, sort_keys=True) for r in log]
    write_atomic(path, "\n".join(lines) + "\n")


def read_transcript(path: Path) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """A transcript's header and tool log. Raises TornRecord for a file a write did not finish."""
    text = path.read_text()
    try:
        rows = [json.loads(line) for line in text.splitlines() if line.strip()]
    except json.JSONDecodeError as exc:
        raise TornRecord(f"{path}: a line is not JSON ({exc}): a write did not finish") from None
    if not text.endswith("\n") or not rows or not isinstance(rows[0], dict) or "header" not in rows[0]:
        raise TornRecord(f"{path}: cut off, or without its header line: a write did not finish")
    return rows[0]["header"], rows[1:]


def run_arm(arm: str, variant: str, inst: Instance) -> list[dict[str, Any]]:
    env = ToolEnv(inst, variant)
    arms.ARMS[arm](env)
    return env.log


def run_scripted(cases: list[Instance], root: Path = TRANSCRIPTS) -> dict[str, Any]:
    digest = sha256(CASES)
    grades: dict[str, Any] = {}
    for arm in arms.ARMS:
        for variant in VARIANTS:
            for inst in cases:
                log = run_arm(arm, variant, inst)
                header = {"arm": arm, "variant": variant, "instance": inst.id, "cases_sha256": digest, "ending": "reported"}
                write_transcript(transcript_path(arm, variant, inst.id, root), header, log)
                grades[f"{arm}/{variant}/{inst.id}"] = grading.grade(inst, log)
    (root / "grades.json").write_text(json.dumps(grades, indent=1, sort_keys=True) + "\n")
    return grades


def _results(grades: dict[str, dict[str, str]]) -> dict[str, str]:
    return {check: v["result"] for check, v in grades.items()}


def regrade(cases: list[Instance], root: Path = TRANSCRIPTS) -> list[str]:
    """Grade every committed transcript again from its log; list each verdict that differs from grades.json."""
    by_id = {i.id: i for i in cases}
    committed = json.loads((root / "grades.json").read_text())
    found, problems = set(), []
    digest = sha256(CASES)
    for path in sorted(root.glob("*/*/*.jsonl")):
        header, log = read_transcript(path)
        key = f"{header['arm']}/{header['variant']}/{header['instance']}"
        found.add(key)
        if header["cases_sha256"] != digest:
            problems.append(f"{key}: ran on another case set")
        if key not in committed or _results(grading.grade(by_id[header["instance"]], log)) != _results(committed[key]):
            problems.append(f"{key}: verdicts differ")
    problems += [f"{key}: no transcript" for key in sorted(set(committed) - found)]
    return problems


def _numbers(values: list[Any]) -> bool:
    return all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in values)


def same(a: Any, b: Any, rel: float = 2e-4, scale: float = 0.0) -> bool:
    """Equal, except that numbers may differ by `rel` of their scale: another platform's floating
    point, or another library version, can round the other way or stop a fit a little elsewhere.
    A number's scale is its own size, and at least:
    - for an entry of a list of numbers, the list's largest entry: the list is one quantity, and a
      residual near zero carries the rounding of the whole fit, not a precision of its own;
    - for a dimensionless output (tools.UNIT_SCALED, or a correlation under a key holding "~"), one,
      its natural unit, for the same reason."""
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(same(a[k], b[k], rel, 1.0 if _unit_scaled(k) else scale) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            return False
        if a and _numbers(a) and _numbers(b):
            top = max(scale, *(abs(v) for v in a + b))
            return all(abs(x - y) <= rel * top for x, y in zip(a, b, strict=True))
        return all(same(x, y, rel, scale) for x, y in zip(a, b, strict=True))
    if isinstance(a, bool) or isinstance(b, bool):
        return type(a) is type(b) and a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(a - b) <= rel * max(abs(a), abs(b), scale)
    return a == b


def _unit_scaled(key: str) -> bool:
    return key in UNIT_SCALED or "~" in key


def replay(cases: list[Instance], paths: list[Path]) -> list[str]:
    """Re-run each transcript's tool calls in order on a fresh environment; list the first differing
    output of each transcript. A paid run is named by its header's run, a scripted one by arm, variant and instance."""
    by_id = {i.id: i for i in cases}
    problems = []
    for path in paths:
        header, log = read_transcript(path)
        env = ToolEnv(by_id[header["instance"]], header["variant"])
        name = header.get("run") or f"{header['arm']}/{header['variant']}/{header['instance']}"
        for rec in log:
            out = env.call(rec["tool"], rec["args"])
            if env.log[-1]["status"] != rec["status"] or not same(out, rec["output"]):
                problems.append(f"{name}: seq {rec['seq']} differs")
                break
    return problems


def is_transcript(path: Path) -> bool:
    """A *.jsonl file whose first line is a header object; a journal, a message file or a note is not."""
    if path.suffix != ".jsonl" or not path.is_file():
        return False
    with path.open() as f:
        first = f.readline()
    try:
        row = json.loads(first)
    except json.JSONDecodeError:
        return False
    return isinstance(row, dict) and "header" in row


def transcripts_under(paths: list[Path]) -> list[Path]:
    """Every transcript among the files given and under the folders given, in sorted order, each file once however it
    is spelled (by its resolved path; the first spelling given is kept). A path that does not exist holds none; main
    refuses it before asking."""
    found: dict[Path, Path] = {}
    for path in paths:
        for p in sorted(path.rglob("*.jsonl")) if path.is_dir() else [path]:
            if is_transcript(p):
                found.setdefault(p.resolve(), p)
    return sorted(found.values())


def compare(new: Path, old: Path) -> tuple[int, int, list[str]]:
    """Compare a regenerated set of scripted transcripts (new) with the committed one (old). The grades must be equal
    exactly; a transcript may differ in its bytes only within replay's tolerance (same()), its header not at all.
    Returns how many files are byte-identical, how many were compared, and each difference."""
    problems: list[str] = []
    grades_new, grades_old = json.loads((new / "grades.json").read_text()), json.loads((old / "grades.json").read_text())
    problems += [f"{k}: grades differ" for k in sorted(set(grades_new) | set(grades_old)) if grades_new.get(k) != grades_old.get(k)]
    identical = int((new / "grades.json").read_bytes() == (old / "grades.json").read_bytes())
    made, kept = ({p.relative_to(root) for p in root.glob("*/*/*.jsonl")} for root in (new, old))
    problems += [f"{rel}: not in the committed set" for rel in sorted(made - kept)]
    problems += [f"{rel}: not regenerated" for rel in sorted(kept - made)]
    for rel in sorted(made & kept):
        if (new / rel).read_bytes() == (old / rel).read_bytes():
            identical += 1
            continue
        (header_new, log_new), (header_old, log_old) = read_transcript(new / rel), read_transcript(old / rel)
        if header_new != header_old or len(log_new) != len(log_old) or not all(map(same, log_new, log_old)):
            problems.append(f"{rel}: differs beyond replay's tolerance")
    return identical, len(made) + 1, problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m engevals.harness")
    parser.add_argument("command", choices=["build", "arms", "regrade", "replay"])
    parser.add_argument("paths", nargs="*", type=Path, help="replay only: folders or transcripts to replay instead of transcripts/")
    parser.add_argument("--write", action="store_true", help="arms only: rewrite transcripts/ and their grades")
    args = parser.parse_args(argv)
    if args.write and args.command != "arms":
        parser.error("--write goes with arms only")
    if args.paths and args.command != "replay":
        parser.error("folders or files go with replay only")
    paths = sorted(TRANSCRIPTS.glob("*/*/*.jsonl"))  # replay's default: the scripted arms' committed transcripts
    if args.paths:
        missing = [p for p in args.paths if not p.exists()]
        if missing:
            parser.error(f"{missing[0]}: no such file or folder")
        empty = [p for p in args.paths if not transcripts_under([p])]  # each path given must hold one, on its own
        if empty:
            parser.error(f"{empty[0]}: holds no transcript")
        paths = transcripts_under(args.paths)
    if args.command == "build":
        instances.save(CASES, instances.build())
        CASES_DIGEST.write_text(f"{sha256(CASES)}  cases.json\n")
        print(f"wrote {CASES.relative_to(ROOT)}; sha256 {sha256(CASES)}")
        return 0
    cases = load_cases()
    if args.command == "arms":
        with tempfile.TemporaryDirectory() as scratch:
            grades = run_scripted(cases, TRANSCRIPTS if args.write else Path(scratch))
            for key, value in grading.tally(list(grades.values())).items():
                print(key, dict(value))
            if args.write:
                print(f"wrote both scripted arms' transcripts and grades into {TRANSCRIPTS}")
                return 0
            identical, compared, problems = compare(Path(scratch), TRANSCRIPTS)
        print(f"{identical} of {compared} files byte-identical to the committed set (its transcripts and grades.json)")
        print("\n".join(problems) if problems else "arms: the grades are equal and every file is within replay's tolerance")
        return 1 if problems else 0
    if args.paths:
        problems = replay(cases, paths)
        print("\n".join(problems) if problems else f"replay: all transcripts match ({len(paths)} replayed)")
        return 1 if problems else 0
    problems = regrade(cases) if args.command == "regrade" else replay(cases, paths)
    print("\n".join(problems) if problems else f"{args.command}: all transcripts match")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
