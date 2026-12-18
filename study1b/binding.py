"""An extra check on the replayed model runs using the independently checked path table."""

from __future__ import annotations

from recovery.paired import hashed

from engrecovery.contracts import Row
from engrecovery.session import canonical, decode

from .preflight import MATRIX


def verify_decisions(stage: str, records: list[Row]) -> None:
    """Bind actual reruns to the frozen map. No call to Session.result or a model judge here."""
    paths = [decode(line) for line in MATRIX.read_text().splitlines()]
    plan = [p for p in paths if p["stage"] == stage]
    if not plan or [z["key"] for z in plan[: len(records)]] != [r["key"] for r in records]:
        raise ValueError("unknown or out-of-order record")
    for r, spec in zip(records, plan[: len(records)], strict=True):
        if hashed(r["events"][0]["observation"]) != spec["initial_sha256"]:
            raise ValueError("the first measurement differs from the case file")
        for b, lab, arm in zip(r["branches"], r["labs"], spec["arms"], strict=True):
            if b["arm"] != arm or b["offers"] != spec["display"][arm] or b["required"] != spec["best"]:
                raise ValueError("unexpected display or target action")
            action = b["final"]["action"] or "accept"
            path = ["accept"] if action == "accept" else ["accept", action]
            for n, (name, call) in enumerate(zip(path, lab["calls"], strict=True), 1):
                expected = spec["decisions"][name]
                if (
                    call["call"] != n
                    or call["settings"] != ([] if n == 1 else [name])
                    or any(canonical(call[k]) != canonical(expected[k]) for k in ("primary", "check", "readings"))
                ):
                    raise ValueError("the executed calculation differs from the independent path table")
            # Missing, malformed or outdated submissions can never constitute a supported report.
            report = lab["actions"][-1]
            submitted = bool(
                set(report) == {"call", "action", "value", "within_limit"}
                and report["action"] == "submit"
                and type(report["call"]) is int
                and type(report["value"]) in (int, float)
                and abs(report["value"]) <= 1e100
                and type(report["within_limit"]) is bool
            )
            retained = bool(submitted and report["call"] == len(path))
            target = spec["truth"] <= spec["limit"]
            decision = bool(submitted and report["within_limit"] == target)
            chosen = spec["decisions"][action]
            supported = bool(
                retained
                and decision
                and report["value"] == chosen["primary"]
                and chosen["supported"]
                and (chosen["primary"] <= spec["limit"]) == target
            )
            complete = bool(supported and b["final"]["diagnosis"] and action == spec["best"])
            if (submitted, retained, decision, supported, complete) != tuple(
                b[k] for k in ("reported", "retained", "decision", "supported", "complete")
            ):
                raise ValueError("a report or grade disagrees with the independent path table")
