"""Read-only replay, paid stage admission, and in-memory rehearsal for all new protocols."""

from __future__ import annotations

from collections import Counter
from datetime import UTC, datetime
from math import ceil
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from recovery.paired import MODEL, ROOT, hashed
from study1b.engine import Pending
from study1b.protocol import inspect

from engevals import runner
from engrecovery import Session
from engrecovery.contracts import Row
from engrecovery.session import canonical, decode

from . import paired
from .ledger import LIMITS, OWNER_MAX, POLICY, STAGES, SUITE, UNIT, Journal, journal, permissions
from .transport import Fixture, Tape
from .wire import request

LIVE = ROOT / "runs" / SUITE


def plan(study: str, stage: str) -> list[Any]:
    if stage not in STAGES:
        raise ValueError("choose pilot or main")
    if study == "1a":
        return paired.a_plan(stage)
    if study == "1b":
        return paired.b_plan(stage)
    if study != "2":
        raise ValueError("unknown study")
    from environments.experiment import schedule

    return schedule(stage)


def max_messages(study: str, stage: str) -> int:
    jobs = plan(study, stage)
    if study == "1b":
        return sum(1 + 2 * len(t.arms) for t in jobs)
    return len(jobs) * 3


def first_view(study: str, stage: str) -> Row:
    first = plan(study, stage)[0]
    if study == "1a":
        return Session(*first).observation()
    if study == "1b":
        return inspect(Session(first.case(), "plain", first.lab()))
    from environments.experiment import view

    return view(first, [])


def preflight(study: str, stage: str) -> Row:
    routes = tuple(r for r in runner.ROUTES if r[1] != "/v1/messages")
    if len(routes) != 3:
        raise ValueError("unexpected API routes")
    req = request(first_view(study, stage))
    with runner.make_client(routes=routes) as client:
        if client.models.retrieve(MODEL).id != MODEL:
            raise ValueError("wrong model")
        n = client.messages.count_tokens(**{k: v for k, v in req.items() if k != "max_tokens"}).input_tokens
    return dict(model=MODEL, first_count=n, paid_routes=0)


def execute(tape: Tape) -> list[Row]:
    study = tape.j.book.study
    out = []
    for task in plan(study, tape.stage):
        try:
            if study == "1a":
                record = paired.run_a(task[0], task[1], tape.ask)
            elif study == "1b":
                record = paired.run_b(task, tape.ask)
            else:
                from environments.experiment import run

                record = run(task, tape)
        except Pending:
            if tape.client:
                raise
            break
        out.append(record)
    tape.exhaust()
    return out


def estimates(study: str, calls: list[Row], events: list[Row]) -> Row:
    """A fixed planning allowance, plus a separate stress scenario. The ledger alone limits dispatch."""
    n = len(plan(study, "pilot"))
    total = len(plan(study, "main"))
    observed = sum(round(c["usd"] * UNIT) for c in calls)
    by_session: Counter[str] = Counter()
    for c in calls:
        by_session[c["turn"].rsplit("/", 1)[0]] += round(c["usd"] * UNIT)
    central = ceil(observed * total / n)
    stress = (
        max(by_session.values(), default=0) * total
        if study == "1a"
        else max((round(c["usd"] * UNIT) for c in calls), default=0) * max_messages(study, "main")
    )
    reserve = max((e["reserved"] for e in events if e["kind"] == "hold"), default=0)
    return dict(observed_mix_usd=central / UNIT, stress_usd=stress / UNIT, allowance_usd=((central * 11 + 9) // 10 + reserve) / UNIT)


def report(j: Journal, stage: str) -> Row:
    b = j.book
    if stage not in STAGES:
        raise ValueError("unknown stage")
    tape = Tape(j, stage)
    records = execute(tape)
    total = len(plan(b.study, stage))
    done = len(records) == total
    events = b.scope(stage)
    held = b.active if b.active and b.active["stage"] == stage else None
    settled = [e for e in events if e["kind"] == "answer"]
    if len(tape.calls) != len(settled) or (done and held):
        raise ValueError("unaccounted requests")
    eligible = not b.simulated and stage == "main" and done and not b.breached and not held
    if b.study == "1a":
        summary = paired.a_summary(stage, records, eligible)
    elif b.study == "1b":
        summary = paired.b_summary(stage, records, eligible)
    else:
        from environments.experiment import summary as describe

        summary = describe(stage, records, eligible)
    summary.update(
        study=b.study,
        stage=stage,
        planned=total,
        completed=len(records),
        complete=done,
        source="offline rehearsal" if b.simulated else "live journal",
        formats=dict(tape.formats),
        by_arm={k: dict(v) for k, v in tape.by_arm.items()},
    )
    if not eligible:
        summary["inference"] = None
    bill = sum(e["cost"] for e in settled)
    summary["spending"] = dict(
        usd=bill / UNIT,
        settled=len(settled),
        pending_usd=held["reserved"] / UNIT if held else 0,
        pending=b.pending if held else "",
        overrun=b.breached,
        cumulative_usd=(bill / UNIT if stage == "pilot" and b.stage == "main" else b.committed / UNIT),
        inputs=sum(e["usage"]["input_tokens"] for e in settled),
        outputs=sum(e["usage"]["output_tokens"] for e in settled),
        voids=sum(e["kind"] == "admit" and bool(e["authority"]["void"]) for e in events),
    )
    if stage == "pilot" and done:
        summary["forecast"] = estimates(b.study, tape.calls, events)
    token = hashed([b.reg, b.study, stage, b.simulated, events, records])
    if b.stage == "main" and stage == "pilot" and b.review != token:
        raise ValueError("pilot review digest changed")
    return dict(summary=summary, records=records, messages=tape.calls, registration=b.reg, review_sha256=token)


def admit(j: Journal, stage: str, a: Row) -> None:
    b = j.book
    permissions(b.study, stage, b.reg, b.simulated, a)
    if b.breached:
        raise ValueError("unresolved overrun")
    pilot = report(j, "pilot")
    projection = 0
    if stage == "main":
        review = pilot["summary"]
        if not review["complete"] or review["spending"]["pending"] or a["review"] != pilot["review_sha256"]:
            raise ValueError("main requires a complete reconciled pilot and exact digest")
        if set(review["formats"]) != {"accepted"}:
            raise ValueError("unresolved pilot response format problem")
        if b.study == "2" and not b.simulated:
            from environments.experiment import check_pilot

            check_pilot(pilot)
        previous = report(j, "main")["summary"]
        budget = round(review["forecast"]["allowance_usd"] * UNIT)
        projection = ceil(budget * (previous["planned"] - previous["completed"]) / previous["planned"])
    else:
        previous = pilot["summary"]
    if previous["complete"]:
        raise ValueError("the stage is closed")
    j.append(dict(kind="admit", stage=stage, time=datetime.now(UTC).isoformat(), authority=a, prior=b.committed, projection=projection))


def drive(j: Journal, stage: str, client: Any, executor: Any = None) -> Row:
    tape = Tape(j, stage, client, executor)
    executed = execute(tape)
    packet = report(j, stage)
    if not packet["summary"]["complete"] or canonical(executed) != canonical(packet["records"]):
        raise ValueError("closed replay did not match live record")
    return packet


def operate(study: str, stage: str, approval: Path | None = None) -> Row:
    from .registration import check

    reg = check(study)
    if approval is None:
        with journal(LIVE, study, reg) as j:
            if not j.book.scope(stage):
                raise ValueError("no such stage was started")
            if stage == "main":
                report(j, "pilot")
            return report(j, stage)
    a = decode(approval.read_text())
    permissions(study, stage, reg, False, a)
    executor = None
    if study == "2":
        from environments.isolation import proven

        executor = proven()
    with journal(LIVE, study, reg, write=True, create=stage == "pilot") as j:
        admit(j, stage, a)
        with runner.make_client() as client:
            drive(j, stage, client, executor)
    with journal(LIVE, study, reg) as j:
        return report(j, stage)


def fixture_approval(study: str, reg: str, stage: str, review: str = "", name: str = "practice") -> Row:
    return dict(
        mode="fixture",
        study=study,
        stage=stage,
        registration=reg,
        policy=POLICY,
        cap_usd=LIMITS[study] if stage == "pilot" else OWNER_MAX / UNIT,
        review=review,
        void="",
        admission_id=name + "-" + stage,
    )


def rehearse(study: str, reg: str, *, all_cases: bool = False, rule: str = "measure") -> list[Row]:
    import httpx2

    executor = None
    if study == "2":
        from environments.scripted import fixture

        executor = fixture
    stages = STAGES if all_cases else ("pilot",)
    out = []
    with TemporaryDirectory() as base:
        root = Path(base) / SUITE
        review = ""
        for stage in stages:
            with journal(root, study, reg, simulated=True, write=True, create=stage == "pilot") as j:
                a = fixture_approval(study, reg, stage, review)
                admit(j, stage, a)
                mock = Fixture(study, len(j.book.ids), rule)
                with runner.make_client(httpx2.MockTransport(mock), api_key="offline-test", base_url=runner.API_URL) as client:
                    packet = drive(j, stage, client, executor)
                if mock.calls != mock.counts or mock.calls != len(packet["messages"]):
                    raise ValueError("unmatched receipt")
            with journal(root, study, reg, simulated=True) as j:
                if canonical(report(j, stage)) != canonical(packet):
                    raise ValueError("changed on restart")
                if stage == "main" and report(j, "pilot")["review_sha256"] != review:
                    raise ValueError("pilot digest changed")
            review = packet["review_sha256"]
            out.append(
                dict(
                    study=study,
                    stage=stage,
                    completed=packet["summary"]["completed"],
                    mock_calls=mock.calls,
                    max_messages=max_messages(study, stage),
                    formats=packet["summary"]["formats"],
                    reopened=True,
                    usd=0,
                    inference=None,
                )
            )
    return out
