"""Rebuild the physical decisions, require repeated isolated executions and then compute the two tests."""

from __future__ import annotations

import argparse
import json
from collections.abc import Iterator
from pathlib import Path
from tempfile import NamedTemporaryFile

from investigations import trial
from investigations.ledger import UNIT
from recovery.paired import hashed

from engrecovery.contracts import Row
from engrecovery.session import canonical

from . import analysis, independent, isolation
from .cases import Problem, schedule, shadow, supplied
from .experiment import inputs


def programs(stage: str, records: list[Row]) -> Iterator[tuple[str, str, Row, Row]]:
    for job, r in zip(schedule(stage), records, strict=True):
        p = job.problem
        for i, a in enumerate(r["attempts"]):
            if "executions" not in a:
                continue
            if job.arm != "python" or a["method"]["action"] != "python":
                raise ValueError("unexpected program")
            for hidden, result in zip((False, True), a["executions"], strict=True):
                yield (f"{p.key}/{i}/" + ("hidden" if hidden else "visible"), a["method"]["code"], inputs(p, hidden), result)


def audit_attempt(p: Problem, a: Row, changes: frozenset[str]) -> None:
    if a["method"]["action"] == "python":
        if "error" in a:
            if a["valid"] or a["sound"]:
                raise ValueError("failed program received credit")
            return
        base = isolation.unpack(a["executions"][0])
        try:
            extra = isolation.unpack(a["executions"][1])
        except ValueError:
            extra = None
    else:
        base = supplied(p, changes)
        extra = supplied(p, changes, hidden=True)
    if hashed([base, extra]) != a["paths_sha256"]:
        raise ValueError("wrong evidence hash")
    independent.compare(p.domain, p.case().inputs, base, a["base"], a["measurement"])
    if a["transfer"] is not None:
        if extra is None:
            raise ValueError("no hidden result")
        independent.compare(p.domain, shadow(p), extra, a["transfer"])
    inside = a["measurement"]["primary"] <= p.case().limit
    correct = inside == (a["base"]["truth"] <= p.case().limit)
    sound = bool(a["base"]["passed"] and correct)
    valid = bool(sound and a["transfer"] and a["transfer"]["passed"])
    if (sound, valid) != (a["sound"], a["valid"]):
        raise ValueError("initial or transfer support differs")


def check_records(stage: str, records: list[Row]) -> list[Row]:
    analysis.check_sequence(stage, records)
    checks = []
    for job, r in zip(schedule(stage), records, strict=True):
        p = job.problem
        changes: frozenset[str] = frozenset()
        for a in r["attempts"]:
            if "change" in a["method"] and a["method"]["change"] != "repeat":
                changes = changes | frozenset([a["method"]["change"]])
            audit_attempt(p, a, changes)
        g = r["grade"]
        reported = r["report"]
        final = r["attempts"][-1]
        ref = r["attempts"][0]["base"]["truth"]
        exact = bool(
            reported
            and "measurement" in final
            and reported["call"] == len(r["attempts"])
            and reported["value"] == final["measurement"]["primary"]
        )
        correct = bool(reported and reported["within_limit"] == (ref <= p.case().limit))
        success = bool(exact and correct and final["valid"])
        adequate = r["attempts"][0]["valid"]
        unused = sum(int(t["valid"]) for t in r["attempts"][:-1])
        recovery = bool(success and not adequate)
        assert_equal = (exact, correct, success, unused, recovery, ref)
        if assert_equal != tuple(g[k] for k in ("exact", "decision", "success", "unnecessary", "recovered", "reference")):
            raise ValueError("decision, evidence or work count differs")
        checks.append(
            dict(
                case=p.key,
                domain=p.domain,
                condition=p.condition,
                arm=job.arm,
                initial_ok=adequate,
                initial_suggestions=r["suggestions"],
                actions=[t["method"].get("change", t["method"]["action"]) for t in r["attempts"]],
                cited=reported.get("call"),
                reported=reported.get("value"),
                truth=ref,
                limit=p.case().limit,
                within_limit=reported.get("within_limit"),
                exact=exact,
                supported=g["supported"],
                verified=g["verified"],
                decision=correct,
                success=success,
                unnecessary=unused,
                recovered=recovery,
                usd=r["cost_nano"] / UNIT,
            )
        )
    return checks


def eligible(packet: Row) -> None:
    s = packet["summary"]
    cost = s["spending"]
    if (
        s["study"] != "2"
        or s["stage"] not in ("main", "pilot")
        or s["source"] != "live journal"
        or not s["complete"]
        or s["planned"] != len(schedule(s["stage"]))
        or s["planned"] != len(packet["records"])
        or cost["pending"]
        or cost["overrun"]
        or sum(r["cost_nano"] for r in packet["records"]) != round(cost["usd"] * UNIT)
    ):
        raise ValueError("a complete live stage reconciled to its journal is required")


def manifest(packet: Row, *, repeat: bool = False) -> Row:
    eligible(packet)
    stage = packet["summary"]["stage"]
    checks = check_records(stage, packet["records"])
    evidence = []
    run = isolation.proven() if repeat else None
    for key, code, record, saved in programs(stage, packet["records"]):
        expected = isolation.fingerprint(code, record, saved)
        if run:
            recreated = run(code, record)
            if isolation.fingerprint(code, record, recreated) != expected:
                raise ValueError("repeat execution differs for " + key)
        evidence.append(dict(key=key, sha256=expected))
    return dict(
        stage=stage,
        image=isolation.IMAGE,
        version=packet["registration"],
        journal_sha256=packet["review_sha256"],
        checks_sha256=hashed(checks),
        cases=len(checks),
        executions=evidence,
    )


def path_for(stage: str) -> Path:
    if stage not in ("pilot", "main"):
        raise ValueError("unknown stage")
    if stage == "pilot":
        return trial.LIVE / "2-pilot-amended-executions.json"
    return trial.LIVE / f"2-{stage}-executions.json"


def repeat_programs(packet: Row) -> Row:
    proof = manifest(packet, repeat=True)
    dest = path_for(proof["stage"])
    if dest.exists() or dest.is_symlink():
        if dest.is_symlink() or dest.read_text() != canonical(proof) + "\n":
            raise ValueError("previous verification differs")
    else:
        with NamedTemporaryFile(mode="w", dir=dest.parent, delete=False) as f:
            f.write(canonical(proof) + "\n")
        Path(f.name).replace(dest)
    return dict(reproduced=len(proof["executions"]), independent=proof["cases"], digest=hashed(proof))


def require_replay(packet: Row) -> None:
    stage = packet["summary"]["stage"]
    path = path_for(stage)
    if path.is_symlink() or not path.is_file() or path.read_text() != canonical(manifest(packet)) + "\n":
        raise ValueError("repeat the isolated calculations before certifying this stage")


def certified(stage: str) -> Row:
    packet = trial.operate("2", stage)
    require_replay(packet)
    s = packet["summary"]
    s.update(status="independently checked", replayed_program_executions=len(json.loads(path_for(stage).read_bytes())["executions"]))
    if stage == "main":
        require_replay(trial.operate("2", "pilot"))
        s["inference"] = analysis.family(s["pairs"])
    return s


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("repeat", "report"))
    parser.add_argument("stage", choices=("pilot", "main"))
    args = parser.parse_args()
    output = repeat_programs(trial.operate("2", args.stage)) if args.action == "repeat" else certified(args.stage)
    print(json.dumps(output, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
