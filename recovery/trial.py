"""Rehearse the experiment offline, inspect a journal, or run one separately authorized stage."""

from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from engevals import harness, runner
from engrecovery import schedule
from engrecovery.contracts import Row
from engrecovery.session import canonical, decode

from .paired import PILOT_CAP, ROOT, STAGES, TOTAL_CAP, experiment, hashed, registered, summarize
from .participant import Fixture, Participant, entries, inspect

LIVE = ROOT / "runs" / "advice-v1"


def spending(rows: list[Row], stage: str) -> Row:
    pairs = entries(rows, stage)
    return dict(
        requests=len(pairs),
        settled=sum(c is not None for _, c in pairs),
        measured_usd=sum(c["charged"] for _, c in pairs if c),
        unresolved_usd=sum(h["amount"] for h, c in pairs if not c),
    )


def price_main(ledger: runner.Ledger) -> float:
    keys = [case.key + "/" + side for case, side in schedule("pilot")]
    return max(ledger.run_cost(k) for k in keys) * len(schedule("main"))


def admission(stage: str, approval: Row, now: datetime, committed: float, pilot_digest: str, projected: float) -> None:
    if stage not in STAGES or set(approval) != {
        "approve_stage",
        "cap_usd",
        "read_utc",
        "credit_usd",
        "purchased_usd",
        "auto_reload",
        "other_billing",
        "pilot_review_sha256",
    }:
        raise ValueError("one current, complete approval is required")
    if approval["approve_stage"] != stage or approval["other_billing"] is not False or approval["auto_reload"] is not False:
        raise ValueError("stage not approved or billing conditions not met")
    for k in ("cap_usd", "credit_usd", "purchased_usd"):
        if type(approval[k]) not in (int, float) or not 0 <= approval[k] <= 100000 or not math.isfinite(approval[k]):
            raise ValueError("invalid budget or credit")
    if approval["purchased_usd"] != 0:
        raise ValueError("use included credit only")
    cap = approval["cap_usd"]
    if cap <= committed or cap > (PILOT_CAP if stage == "pilot" else TOTAL_CAP) or cap - committed > approval["credit_usd"]:
        raise ValueError("the approved cap cannot cover this stage or exceeds included credit")
    reading = datetime.fromisoformat(approval["read_utc"])
    if reading.tzinfo is None or not 0 <= (now - reading).total_seconds() <= 3600:
        raise ValueError("need a fresh Console reading with a timezone")
    if stage == "pilot" and approval["pilot_review_sha256"] != "":
        raise ValueError("no pilot review digest belongs to a pilot start")
    if stage == "main":
        if not pilot_digest or approval["pilot_review_sha256"] != pilot_digest:
            raise ValueError("a matching pilot review is required")
        if projected > cap - committed:
            raise ValueError("the main projection does not fit the remaining budget")


def report(root: Path, ledger: runner.Ledger, reg: str, stage: str, *, observed: bool = True) -> Row:
    participant = Participant(root, ledger, reg, stage)
    records, grades = experiment(stage, participant, replay_only=True)
    participant.exhausted()
    summary = summarize(stage, grades, observed=observed)
    journal = entries(ledger.rows, stage)
    if observed:
        if any(c and c["message_id"].startswith("fixture_") for _, c in journal):
            raise ValueError("cannot present a rehearsal as a live journal")
        summary["spending"] = spending(ledger.rows, stage)
        summary["cumulative_commitment_usd"] = ledger.committed()
        summary["cost_by_side"] = {
            side: {
                "measured_usd": sum(c["charged"] for h, c in journal if c and h["run"].endswith("/" + side)),
                "unresolved_usd": sum(h["amount"] for h, c in journal if not c and h["run"].endswith("/" + side)),
            }
            for side in ("plain", "advice")
        }
        if summary["spending"]["unresolved_usd"]:
            summary["inference"] = None
            summary["caution"] = "Unresolved attempts are reserved at full value. No comparison claimed."
    return dict(summary=summary, review_sha256=hashed([reg, journal, records]), records=records, grades=grades)


def stage_ready(root: Path, ledger: runner.Ledger, reg: str, stage: str, approval: Row, now: datetime, *, observed: bool = True) -> None:
    pilot = report(root, ledger, reg, "pilot", observed=observed)
    pilot_digest = pilot["review_sha256"]
    if stage == "main" and (not pilot["summary"]["complete"] or spending(ledger.rows, "pilot")["unresolved_usd"]):
        raise ValueError("pilot must finish and all pilot requests must be reconciled")
    if stage == "pilot" and entries(ledger.rows, "main"):
        raise ValueError("pilot has already closed")
    previous = pilot if stage == "pilot" else report(root, ledger, reg, "main", observed=observed)
    if previous["summary"]["complete"]:
        raise ValueError("this stage is already complete")
    estimate = price_main(ledger) * (1 - len(previous["records"]) / len(schedule("main"))) if stage == "main" else 0.0
    admission(stage, approval, now, ledger.committed(), pilot_digest, estimate)
    if approval["cap_usd"] != ledger.cap:
        raise ValueError("the ledger must use the owner's exact cap")
    file = root / "admissions.jsonl"
    history = file.read_text() if file.exists() else ""
    if ledger.rows and not history:
        raise ValueError("an admission record is missing")
    for row in history.splitlines():
        if datetime.fromisoformat(approval["read_utc"]) <= datetime.fromisoformat(decode(row)["started"]):
            raise ValueError("a prior admission already used that reading")
    harness.write_atomic(
        file, history + canonical(dict(started=now.isoformat(), approval=approval, committed=ledger.committed(), registration=reg)) + "\n"
    )


def execute(root: Path, ledger: runner.Ledger, reg: str, stage: str, client: Any, *, observed: bool) -> Row:
    participant = Participant(root, ledger, reg, stage, client)
    records, grades = experiment(stage, participant)
    participant.exhausted()
    inspect(root, ledger, reg)
    result = report(root, ledger, reg, stage, observed=observed)
    if records != result["records"] or grades != result["grades"]:
        raise ValueError("saved evidence differs from independent replay")
    return result["summary"]


def rehearse(reg: str, all_cases: bool = False) -> list[Row]:
    """A temporary journal and a fake in-memory transport. No real or default credentials."""
    import httpx2

    results = []
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        fixture = Fixture()
        first = datetime(2026, 12, 17, 6, tzinfo=UTC)
        review = ""
        # Exercise stage-specific approval, locks, reload, reservations and the real SDK boundary.
        for index, stage in enumerate(STAGES if all_cases else ("pilot",)):
            now = first + timedelta(hours=index)
            cap = PILOT_CAP if stage == "pilot" else TOTAL_CAP
            approval = dict(
                approve_stage=stage,
                cap_usd=cap,
                read_utc=now.isoformat(),
                credit_usd=TOTAL_CAP,
                purchased_usd=0,
                auto_reload=False,
                other_billing=False,
                pilot_review_sha256=review,
            )
            with (
                runner.Ledger(root / "journal.jsonl", cap) as ledger,
                runner.make_client(httpx2.MockTransport(fixture), api_key="offline-fixture", base_url=runner.API_URL) as client,
            ):
                inspect(root, ledger, reg, create=True)
                stage_ready(root, ledger, reg, stage, approval, now, observed=False)
                result = execute(root, ledger, reg, stage, client, observed=False)
                if result["inference"] is not None or not result["complete"]:
                    raise ValueError("an offline exercise cannot produce live inference")
                results.append(
                    dict(source=result["source"], stage=stage, replayed=result["completed"], fake_requests=len(entries(ledger.rows, stage)))
                )
                if fixture.requests != len(ledger.rows) // 2:
                    raise ValueError("one journal settlement is needed per fake request")
            with runner.Ledger(root / "journal.jsonl", cap) as loaded:
                inspect(root, loaded, reg)
                packet = report(root, loaded, reg, stage, observed=False)
                if packet["summary"] != result:
                    raise ValueError("a reloaded journal must reproduce the same outcome")
                review = packet["review_sha256"]
    return results


def operate(mode: str, stage: str, approval_path: Path | None) -> Row:
    reg = registered()
    if mode == "report" and not (LIVE / "journal.jsonl").is_file():
        raise ValueError("no local journal for this study")
    approval = decode(approval_path.read_text()) if approval_path and mode == "live" else {}
    if mode == "live" and (type(approval.get("cap_usd")) not in (int, float) or not 0 < approval["cap_usd"] <= TOTAL_CAP):
        raise ValueError("an explicit approved cap is required")
    with runner.Ledger(LIVE / "journal.jsonl", approval["cap_usd"] if mode == "live" else TOTAL_CAP) as ledger:
        inspect(LIVE, ledger, reg, create=mode == "live")
        if mode == "live":
            stage_ready(LIVE, ledger, reg, stage, approval, datetime.now(UTC))
            with runner.make_client() as client:
                execute(LIVE, ledger, reg, stage, client, observed=True)
        packet = report(LIVE, ledger, reg, stage)
        if stage == "pilot" and packet["summary"]["complete"]:
            packet["summary"]["projected_main_usd"] = price_main(ledger)
        return packet


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m recovery.trial", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("check")
    sub.add_parser("rehearse").add_argument("--all-cases", action="store_true")
    sub.add_parser("report").add_argument("stage", choices=STAGES)
    live = sub.add_parser("live")
    live.add_argument("stage", choices=STAGES)
    live.add_argument("--approval", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "check":
            print(registered())
        elif args.command == "rehearse":
            print(json.dumps(rehearse(registered(), args.all_cases), indent=2))
        else:
            print(json.dumps(operate(args.command, args.stage, getattr(args, "approval", None)), indent=2, allow_nan=False))
        return 0
    except (OSError, ArithmeticError, TypeError, ValueError, KeyError, runner.Busy, runner.CapReached, runner.HoldBreach) as exc:
        print(f"Study stopped. {exc}", file=sys.stderr)
    except Exception as exc:
        print(f"Study stopped. Inspect the local journal before any retry ({type(exc).__name__}).", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
