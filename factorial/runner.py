"""One isolated ledger, one immutable order, and strict replay including every timing receipt."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

import httpx2
from environments import isolation, scripted
from investigations import trial
from investigations.ledger import STAGES, UNIT, Journal, journal, permissions
from investigations.transport import Fixture
from investigations.wire import request
from modelcost.authority import exclusive
from recovery.paired import MODEL, hashed
from study1b.engine import Pending

from engevals import runner as provider
from engrecovery.contracts import Row
from engrecovery.session import canonical, decode

from .analysis import summarize
from .design import NAME, schedule
from .registration import LIMIT, check, verify
from .study import conduct, inherited, observation, recommendations
from .timing import TimedTape

# "2" selects the registered workflow ledger type that supports calculations.
# This experiment has its own study ID, journal directory, start marker and single cap.
HISTORY_NANO = 3_916_288_000 + 2_897_884_000
HISTORY_N = 108 + 72


def authority(stage: str, reg: str, a: Row, simulated: bool) -> int:
    cap = permissions("2", stage, reg, simulated, a)
    if cap > LIMIT[stage] or a["void"] or not a["admission_id"].startswith(NAME + "-"):
        raise ValueError("authority outside this one study")
    return cap


def inspect(j: Journal) -> None:
    b = j.book
    if b.breached or b.study != "2":
        raise ValueError("invalid ledger or overrun")
    for e in b.events:
        if e["kind"] == "admit":
            authority(e["stage"], b.reg, e["authority"], b.simulated)


@contextmanager
def opened(base: Path, reg: str, *, write: bool, initial: bool, simulated: bool = False) -> Iterator[Journal]:
    child = base / NAME
    anchor = base / (NAME + ".started")
    tag = hashed([NAME, reg, simulated])
    first = not child.exists() and not anchor.exists()
    if child.is_symlink() or anchor.is_symlink() or base.is_symlink():
        raise ValueError("redirected experiment")
    if first and write and initial:
        with anchor.open("x") as f:
            f.write(tag)
    elif not child.is_dir() or not anchor.is_file() or anchor.read_text() != tag:
        raise ValueError("missing or inconsistent experiment")
    with journal(child, "2", reg, simulated=simulated, write=write, create=first and write and initial) as j:
        inspect(j)
        yield j


def execute(tape: TimedTape) -> list[Row]:
    rows = []
    for job in schedule(tape.stage):
        try:
            rows.append(conduct(job, tape))
        except Pending:
            if tape.client is not None:
                raise
            break
    tape.exhaust()
    return rows


def projection(bill: int, maximum: int) -> int:
    # Round up and retain the greater of the pooled and the original workflow rate.
    n = len(schedule("main"))
    pooled = ((HISTORY_NANO + bill) * n + HISTORY_N + 15) // (HISTORY_N + 16)
    return (max(pooled, (HISTORY_NANO * n + HISTORY_N - 1) // HISTORY_N) * 105 + 99) // 100 + maximum


def report(j: Journal, stage: str) -> Row:
    inspect(j)
    b = j.book
    tape = TimedTape(j, stage)
    rows = execute(tape)
    events = b.scope(stage)
    receipts = [e for e in events if e["kind"] == "answer"]
    active = b.active if b.active and b.active["stage"] == stage else None
    spent = sum(e["cost"] for e in receipts)
    holds = [e["reserved"] for e in events if e["kind"] == "hold"]
    parsed = sum(round(x["usd"] * UNIT) for x in tape.calls)
    if len(receipts) != len(tape.calls) or spent != parsed or len(holds) != len(receipts) + int(bool(active)):
        raise ValueError("unaccounted requests")
    s = summarize(stage, rows, not active and not b.simulated)
    if s["complete"] and (active or sum(r["cost_nano"] for r in rows) != spent):
        raise ValueError("unsettled completed stage")
    s.update(
        study=NAME,
        stage=stage,
        source="fixture" if b.simulated else "live",
        usage=dict(
            settled=len(receipts),
            stage_usd=spent / UNIT,
            pending_nano=active["reserved"] if active else 0,
            cumulative_usd=(spent if stage == "pilot" and b.stage == "main" else b.committed) / UNIT,
            inputs=sum(r["usage"]["input_tokens"] for r in receipts),
            outputs=sum(r["usage"]["output_tokens"] for r in receipts),
        ),
        formats=dict(tape.formats),
    )
    if stage == "pilot" and s["complete"]:
        future = projection(spent, max(holds))
        s["forecast"] = dict(additional_nano=future, combined_usd=(spent + future) / UNIT, fits=spent + future <= LIMIT["main"])
    token = hashed([NAME, b.reg, stage, b.simulated, events, rows])
    if stage == "pilot" and b.stage == "main" and b.review != token:
        raise ValueError("pilot changed since admission")
    return dict(registration=b.reg, summary=s, review_sha256=token, records=rows, messages=tape.calls)


def admit(j: Journal, stage: str, a: Row) -> None:
    inspect(j)
    b = j.book
    limit = authority(stage, b.reg, a, b.simulated)
    if a["admission_id"] in b.used or b.active:
        raise ValueError("reused approval or unresolved reservation")
    future = 0
    if stage == "main":
        prior = report(j, "pilot")
        if not prior["summary"]["complete"] or prior["review_sha256"] != a["review"]:
            raise ValueError("need the complete reviewed pilot")
        forecast = prior["summary"]["forecast"]
        if not forecast["fits"]:
            raise ValueError("stage forecast too high")
        future = max(0, forecast["additional_nano"] - sum(e["cost"] for e in b.scope("main") if e["kind"] == "answer"))
    if b.committed + future > limit or b.committed >= limit:
        raise ValueError("no room for stage")
    if report(j, stage)["summary"]["complete"]:
        raise ValueError("stage already closed")
    j.append(dict(kind="admit", stage=stage, authority=a, time=datetime.now(UTC).isoformat(), prior=b.committed, projection=future))


def drive(j: Journal, stage: str, client: Any) -> Row:
    inspect(j)
    tape = TimedTape(j, stage, client, scripted.fixture if j.book.simulated else None)
    rows = execute(tape)
    saved = report(j, stage)
    if not saved["summary"]["complete"] or canonical(saved["records"]) != canonical(rows):
        raise ValueError("stage replay changed")
    return saved


def preflight(stage: str) -> Row:
    job = schedule(stage)[0]
    c = job.system
    data, m = inherited(c.key)
    req = request(observation(job, m, recommendations(c, data, m) if job.arm.endswith("_advice") else []))
    routes = tuple(r for r in provider.ROUTES if r[1] != "/v1/messages")
    if len(routes) != 3:
        raise ValueError("unexpected API routes")
    probe = isolation.probe()
    with provider.make_client(routes=routes) as client:
        if client.models.retrieve(MODEL).id != MODEL:
            raise ValueError("unexpected model")
        n = client.messages.count_tokens(**{k: v for k, v in req.items() if k != "max_tokens"}).input_tokens
    return dict(model=MODEL, count=n, isolated=probe)


def operate(stage: str, approval: Path | None = None) -> Row:
    reg = check()
    if stage not in STAGES:
        raise ValueError("unknown stage")
    a = decode(approval.read_text()) if approval else None
    env: Row = {}
    with exclusive():
        if a is not None:
            authority(stage, reg, a, False)
            verify()
            with opened(trial.LIVE, reg, write=True, initial=stage == "pilot") as j:
                if j.book.active or a["admission_id"] in j.book.used:
                    raise ValueError("invalid restart")
                env = preflight(stage)
                admit(j, stage, a)
                with provider.make_client() as client:
                    drive(j, stage, client)
        with opened(trial.LIVE, reg, write=False, initial=False) as j:
            if not j.book.scope(stage):
                raise ValueError("missing stage")
            if stage == "main":
                report(j, "pilot")
            result = report(j, stage)
            if a is not None:
                result["preflight"] = env
            return result


def fake(reg: str, stage: str, review: str = "", name: str = "practice") -> Row:
    a = trial.fixture_approval("2", reg, stage, review, NAME + "-" + name)
    a["cap_usd"] = LIMIT[stage] / UNIT
    return a


def practice(reg: str) -> list[Row]:
    results = []
    review = ""
    with TemporaryDirectory() as directory:
        base = Path(directory)
        for stage in STAGES:
            with opened(base, reg, write=True, initial=stage == "pilot", simulated=True) as j:
                admit(j, stage, fake(reg, stage, review))
                model = Fixture("2", len(j.book.ids))
                with provider.make_client(httpx2.MockTransport(model), api_key="offline", base_url=provider.API_URL) as client:
                    packet = drive(j, stage, client)
                if model.calls != model.counts or len(packet["messages"]) != model.calls:
                    raise ValueError("SDK calls changed")
            with opened(base, reg, write=False, initial=False, simulated=True) as j:
                after = report(j, stage)
                if canonical(packet) != canonical(after) or after["summary"]["inference"] is not None:
                    raise ValueError("rehearsal replay changed")
                if stage == "main" and report(j, "pilot")["review_sha256"] != review:
                    raise ValueError("pilot changed")
            review = packet["review_sha256"]
            results.append(
                dict(
                    stage=stage,
                    replayed=True,
                    sessions=len(packet["records"]),
                    messages=model.calls,
                    complete=packet["summary"]["complete"],
                    formats=packet["summary"]["formats"],
                )
            )
    return results
