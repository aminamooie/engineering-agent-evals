"""One additional protocol under the same operator lock and the remaining workflow allowance."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from environments.review import require_replay
from investigations import trial
from investigations.ledger import OWNER_MAX, STAGES, UNIT, Journal, journal, permissions
from investigations.transport import Fixture, Tape
from investigations.wire import request
from recovery.paired import MODEL, hashed
from study1b.engine import Pending

from engevals import runner as provider
from engrecovery.contracts import Row
from engrecovery.session import canonical, decode

from .cases import assess, assignments
from .registration import ALLOWED, PARENT, PREVIOUS, PRIOR, check, verify
from .session import aggregate, conduct, display


def guard(j: Journal) -> None:
    if j.book.study != "2" or j.book.reg in ("", PARENT) or j.book.breached:
        raise ValueError("wrong journal or breached limit")
    for event in j.book.events:
        if event["kind"] == "admit":
            authority = event["authority"]
            cap = permissions("2", event["stage"], j.book.reg, j.book.simulated, authority)
            if cap > ALLOWED[event["stage"]] or authority["void"] or PREVIOUS + cap > OWNER_MAX:
                raise ValueError("invalid prior authority for this protocol")
        elif event["kind"] not in ("hold", "answer"):
            raise ValueError("unsupported event")


def execute(tape: Tape) -> list[Row]:
    records = []
    for c, arm in assignments(tape.stage):
        index = len(tape.calls)
        try:
            r = conduct(c, arm, tape.ask)
        except Pending:
            if tape.client is not None:
                raise
            break
        r["messages"] = len(tape.calls) - index
        r["cost_nano"] = sum(round(x["usd"] * UNIT) for x in tape.calls[index:])
        records.append(r)
    tape.exhaust()
    return records


def report(j: Journal, stage: str) -> Row:
    guard(j)
    b = j.book
    tape = Tape(j, stage)
    records = execute(tape)
    events = b.scope(stage)
    active = b.active if b.active and b.active["stage"] == stage else None
    receipts = [e for e in events if e["kind"] == "answer"]
    bill = sum(a["cost"] for a in receipts)
    pending = active["reserved"] if active else 0
    if len(tape.calls) != len(receipts) or bill != sum(r["cost_nano"] for r in tape.by_arm.values()):
        raise ValueError("unreconciled receipts")
    s = aggregate(stage, records, not b.simulated and not active)
    if s["complete"] and (active or bill != sum(x["cost_nano"] for x in records)):
        raise ValueError("incomplete spending record")
    total = b.committed if stage == "main" else bill + pending
    s.update(
        study="2b",
        stage=stage,
        source="offline rehearsal" if b.simulated else "live journal",
        formats=dict(tape.formats),
        by_arm={a: dict(c) for a, c in tape.by_arm.items()},
        spending=dict(
            usd=bill / UNIT,
            settled=len(receipts),
            pending_usd=pending / UNIT,
            pending=b.pending if active else "",
            cumulative_usd=total / UNIT,
            combined_usd=(total + PREVIOUS) / UNIT if not b.simulated else None,
            inputs=sum(a["usage"]["input_tokens"] for a in receipts),
            outputs=sum(a["usage"]["output_tokens"] for a in receipts),
        ),
    )
    if stage == "pilot" and s["complete"]:
        maximum = max(e["reserved"] for e in events if e["kind"] == "hold")
        central = bill * 6
        allowance = (central * 11 + 9) // 10 + maximum
        s["forecast"] = dict(
            allowance_nano=allowance,
            observed_mix_usd=central / UNIT,
            with_pilot_usd=(bill + allowance) / UNIT,
            fits=bill + allowance <= ALLOWED["main"],
        )
    token = hashed(["2b", b.reg, stage, b.simulated, events, records])
    if b.stage == "main" and stage == "pilot" and b.review != token:
        raise ValueError("pilot review digest changed")
    return dict(summary=s, registration=b.reg, review_sha256=token, records=records, messages=tape.calls)


def admit(j: Journal, stage: str, a: Row) -> None:
    guard(j)
    b = j.book
    cap = permissions("2", stage, b.reg, b.simulated, a)
    if cap > ALLOWED[stage] or PREVIOUS + cap > OWNER_MAX:
        raise ValueError("limit for this extension exceeded")
    if b.active or a["void"]:
        raise ValueError("a pending reservation cannot be released")
    projection = 0
    if stage == "main":
        pilot = report(j, "pilot")
        summary = pilot["summary"]
        if not summary["complete"] or pilot["review_sha256"] != a["review"] or set(summary["formats"]) != {"accepted"}:
            raise ValueError("the reviewed and fully parsed pilot is required")
        forecast = summary["forecast"]
        if not forecast["fits"]:
            raise ValueError("the full comparison cannot fit")
        # Count newly committed work against the forecast on every restart.
        projection = max(0, forecast["allowance_nano"] - sum(e["cost"] for e in b.scope(stage) if e["kind"] == "answer"))
    if report(j, stage)["summary"]["complete"]:
        raise ValueError("stage closed")
    j.append(dict(kind="admit", stage=stage, authority=a, time=datetime.now(UTC).isoformat(), prior=b.committed, projection=projection))


def drive(j: Journal, stage: str, client: Any) -> Row:
    guard(j)
    t = Tape(j, stage, client)
    records = execute(t)
    stable = report(j, stage)
    if not stable["summary"]["complete"] or canonical(records) != canonical(stable["records"]):
        raise ValueError("replay of new records changed")
    return stable


def prior(j: Journal) -> None:
    b = j.book
    if (b.study, b.reg, b.simulated, b.stage, b.paid, b.breached, b.active) != ("2", PARENT, False, "main", PREVIOUS, False, None):
        raise ValueError("closed original workflow required")
    for stage, key in PRIOR.items():
        packet = trial.report(j, stage)
        if packet["review_sha256"] != key:
            raise ValueError("earlier review changed")
        require_replay(packet)


@contextmanager
def opened(base: Path, registration: str, *, write: bool, initial: bool, simulated: bool = False) -> Iterator[Journal]:
    """Two directories must agree. A lost child database cannot become a new pilot."""
    child = base / "triage-69"
    anchor = base / "triage-69.started"
    tag = hashed([registration, PRIOR, PREVIOUS, simulated])
    first = not anchor.exists() and not child.exists()
    if child.is_symlink() or anchor.is_symlink():
        raise ValueError("redirected extended journal")
    if first and write and initial:
        with anchor.open("x") as f:
            f.write(tag)
    elif not child.is_dir() or not anchor.is_file() or anchor.read_text() != tag:
        raise ValueError("extension missing or changed")
    with journal(child, "2", registration, simulated=simulated, write=write, create=first and write and initial) as j:
        guard(j)
        yield j


def preflight(stage: str) -> Row:
    c, arm = assignments(stage)[0]
    req = request(display(c, arm, [assess(c, "keep")]))
    routes = tuple(r for r in provider.ROUTES if r[1] != "/v1/messages")
    if len(routes) != 3:
        raise ValueError("unexpected count endpoints")
    with provider.make_client(routes=routes) as client:
        if client.models.retrieve(MODEL).id != MODEL:
            raise ValueError("unexpected participant")
        n = client.messages.count_tokens(**{k: v for k, v in req.items() if k != "max_tokens"}).input_tokens
    return dict(model=MODEL, first_count=n, paid_routes=0)


def operate(stage: str, approval: Path | None = None) -> Row:
    reg = check()
    if stage not in STAGES:
        raise ValueError("unknown stage")
    a = decode(approval.read_text()) if approval else None
    if a is not None:
        cap = permissions("2", stage, reg, False, a)
        if cap > ALLOWED[stage] or a["void"]:
            raise ValueError("invalid standing authority")
    with journal(trial.LIVE, "2", PARENT) as parent:
        prior(parent)
        if a is not None:
            if a["admission_id"] in parent.book.used:
                raise ValueError("reused authorization")
            verify()
            preflight(stage)
            with opened(trial.LIVE, reg, write=True, initial=stage == "pilot") as j:
                admit(j, stage, a)
                with provider.make_client() as client:
                    drive(j, stage, client)
        with opened(trial.LIVE, reg, write=False, initial=False) as j:
            if not j.book.scope(stage):
                raise ValueError("no such stage")
            if stage == "main":
                report(j, "pilot")
            return report(j, stage)


def practice(reg: str) -> list[Row]:
    """Rehearse both stages through the same SDK and on-disk receipts, entirely offline."""
    import httpx2

    output = []
    review = ""
    with TemporaryDirectory() as temp:
        base = Path(temp)
        for stage in STAGES:
            with opened(base, reg, write=True, initial=stage == "pilot", simulated=True) as j:
                a = trial.fixture_approval("2", reg, stage, review)
                a["cap_usd"] = ALLOWED[stage] / UNIT
                admit(j, stage, a)
                mock = Fixture("2", len(j.book.ids))
                with provider.make_client(httpx2.MockTransport(mock), api_key="offline-test", base_url=provider.API_URL) as client:
                    packet = drive(j, stage, client)
                if not mock.calls == mock.counts == len(packet["messages"]):
                    raise ValueError("count, dispatch or receipt differs")
            with opened(base, reg, write=False, initial=False, simulated=True) as j:
                after = report(j, stage)
                if canonical(after) != canonical(packet) or after["summary"]["inference"] is not None:
                    raise ValueError("fixture phase changed after reopening")
                if stage == "main" and report(j, "pilot")["review_sha256"] != review:
                    raise ValueError("earlier stage changed on restart")
            review = packet["review_sha256"]
            output.append(
                dict(
                    stage=stage,
                    mock_calls=mock.calls,
                    count_checks=mock.counts,
                    sessions=len(packet["records"]),
                    accepted=packet["summary"]["formats"],
                    usd=0,
                    reopened=True,
                )
            )
    return output
