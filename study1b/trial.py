"""Pilot, main and interruption handling for 1B. Explicit stage approval is the only live entry."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from recovery.paired import ROOT, hashed

from engrecovery.contracts import Row
from engrecovery.session import canonical, decode

from .account import PILOT_CAP, TOTAL_CAP, funding, usd
from .analysis import summarize
from .cases import SCHEMA, STAGES, max_requests
from .engine import run_stage
from .journal import Journal, journal
from .transport import Fixture, Tape

LIVE = ROOT / "runs" / SCHEMA


def _packet(j: Journal, stage: str) -> Row:
    tape = Tape(j, stage)
    records = run_stage(stage, tape, review=True)
    tape.exhausted()
    from .binding import verify_decisions

    verify_decisions(stage, records)
    book = j.book
    costs = book.totals(stage)
    settled = not costs["pending_digest"] and not book.breach
    summary = summarize(stage, records, live=not book.simulated, settled=settled)
    if book.simulated:
        summary["source"] = "offline SDK rehearsal"
    scope = [e for e in book.events if e["stage"] == stage]
    asks = sum(len(r["events"]) for r in records)
    summary["spending"] = costs
    summary["saved_answers_in_partial_case"] = costs["settled"] - asks
    if summary["complete"] and (not settled or asks != costs["settled"]) and not book.breach:
        raise ValueError("completed stage has unmatched requests")
    if stage == "pilot" and summary["complete"] and settled:
        summary["projected_main_usd_at_pilot_close"] = usd(max(a["cost"] for _, a in book.receipts["pilot"] if a) * max_requests("main"))
    return dict(
        summary=summary,
        registration=book.registration,
        records=records,
        receipts=[e for e in scope if e["kind"] in ("hold", "answer")],
        review_sha256=hashed([book.registration, book.simulated, stage, scope, records]),
    )


def review(j: Journal, stage: str) -> Row:
    if stage not in STAGES:
        raise ValueError("expected pilot or main")
    pilot = _packet(j, "pilot")
    if j.book.stage == "main" and (not pilot["summary"]["complete"] or j.book.prior_digest != pilot["review_sha256"]):
        raise ValueError("the main admission no longer matches the confirmed pilot")
    if stage == "pilot":
        return pilot
    if j.book.stage != "main":
        raise ValueError("main has not started")
    return _packet(j, "main")


def admit(j: Journal, stage: str, approval: Row, now: datetime) -> None:
    """Replay before any admission. An old approval can never be reused after an interruption."""
    if j.book.breach:
        raise ValueError("cannot continue after a reservation breach")
    pilot = review(j, "pilot")
    digest = ""
    if stage == "main":
        if not pilot["summary"]["complete"] or pilot["summary"]["spending"]["pending_digest"]:
            raise ValueError("finish and reconcile the pilot before main")
        digest = pilot["review_sha256"]
        if j.book.stage == "main" and review(j, "main")["summary"]["complete"]:
            raise ValueError("main is already complete")
    elif stage != "pilot" or j.book.stage == "main" or pilot["summary"]["complete"]:
        raise ValueError("the pilot is closed or the stage is invalid")
    event = j.book.approval_event(stage, approval, now, digest)
    j.append(event)


def execute(j: Journal, stage: str, client: Any) -> Row:
    tape = Tape(j, stage, client)
    acts = run_stage(stage, tape)
    tape.exhausted()
    packet = review(j, stage)
    if canonical(acts) != canonical(packet["records"]) or not packet["summary"]["complete"]:
        raise ValueError("journal differs from the executed investigation")
    return packet


def operate(stage: str, approval: Path | None = None) -> Row:
    """Only a named CLI live command passes an approval. Read-only reporting never builds a client."""
    from .registration import check

    reg = check()
    if approval is None:
        with journal(LIVE, reg, simulated=False) as j:
            return review(j, stage)
    authorization = decode(approval.read_text())
    if not LIVE.exists():
        if stage != "pilot":
            raise ValueError("a reviewed pilot is required")
        funding(stage, authorization, datetime.now(UTC), 0, reg)
    # Confirm this machine reproduces the registered readings before it can spend.
    from . import preflight

    preflight.verify()
    with journal(LIVE, reg, simulated=False, create=stage == "pilot") as j:
        admit(j, stage, authorization, datetime.now(UTC))
        from engevals import runner

        with runner.make_client() as client:
            execute(j, stage, client)
    with journal(LIVE, reg, simulated=False) as j:
        return review(j, stage)


def simulate_approval(stage: str, reg: str, now: datetime, pilot: str = "") -> Row:
    return dict(
        experiment=SCHEMA,
        mode="rehearsal",
        registration=reg,
        approve_stage=stage,
        read_utc=now.isoformat(),
        credit_usd=TOTAL_CAP,
        auto_reload=False,
        other_billing=False,
        purchased_usd=0,
        cap_usd=PILOT_CAP if stage == "pilot" else TOTAL_CAP,
        pilot_review_sha256=pilot,
    )


def rehearse(registration: str, *, all_cases: bool = False) -> list[Row]:
    """Through the real SDK on an in-memory endpoint. No live client, files or authorizations."""
    import httpx2

    from engevals import runner

    fixture = Fixture()
    out = []
    with TemporaryDirectory() as tmp:
        root = Path(tmp) / "fixture"
        pilot = ""
        for i, stage in enumerate(STAGES if all_cases else ("pilot",)):
            now = datetime(2026, 12, 18, 1, tzinfo=UTC) + timedelta(hours=i)
            approval = simulate_approval(stage, registration, now, pilot)
            with journal(root, registration, simulated=True, create=not i) as j:
                admit(j, stage, approval, now)
                with runner.make_client(httpx2.MockTransport(fixture), api_key="offline-fixture", base_url=runner.API_URL) as client:
                    result = execute(j, stage, client)
            with journal(root, registration, simulated=True) as j:
                saved = review(j, stage)
                if canonical(result) != canonical(saved):
                    raise ValueError("reopening the journal changed the outcome")
                summary = saved["summary"]
                requests = summary["spending"]["settled"]
                if (
                    requests != max_requests(stage)
                    or summary["inference"] is not None
                    or fixture.counts != fixture.requests
                    or len(j.book.ids) != fixture.requests
                ):
                    raise ValueError("incomplete or mislabeled rehearsal")
                pilot = saved["review_sha256"]
                out.append(
                    dict(
                        stage=stage,
                        source=summary["source"],
                        cases=summary["cases"],
                        systems=summary["systems"],
                        branches=sum(len(r["branches"]) for r in saved["records"]),
                        mock_messages=requests,
                        replay_after_restart=True,
                        real_spend_usd=0,
                        inference=None,
                    )
                )
    return out
