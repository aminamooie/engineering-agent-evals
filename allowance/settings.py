"""A fresh schedule, request ceilings and ledger. The measured engineering task stays fixed."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
from types import ModuleType
from typing import Any

from factorial import replay, runner, study
from factorial.design import Session
from factorial.timing import TimedTape
from investigations import ledger, registration, transport, wire
from recovery.paired import ROOT
from replication import settings as base

from engrecovery.contracts import Row

from . import design
from .analysis import summarize

INDEX = ROOT / "prereg" / "haiku-allowance-77.json"
LIMIT = {"pilot": 300_000_000, "main": 2_500_000_000}
_ceiling: ContextVar[int] = ContextVar("token_allowance")


def request(obs: Row) -> Row:
    q = wire.request(obs)
    q["max_tokens"] = _ceiling.get()
    return q


def conduct(job: Session, tape: TimedTape) -> Row:
    t = _ceiling.set(design.cap(job.arm))
    try:
        return study.conduct(job, tape)
    finally:
        _ceiling.reset(t)


def reserve(count: int, output: int) -> int:
    ledger.positive(count, 50_000)
    if type(output) is not int or output not in {design.SHORT, design.LONG}:
        raise ValueError("unregistered output cap")
    return 550 * (120_000 + 5 * output)


def projection(bill: int, maximum: int) -> int:
    return max(500_000_000, 15 * bill) + max(maximum, reserve(1, design.LONG))


def inventory() -> Row:
    root = ROOT / "allowance"
    if Path(__file__).resolve().parent != root:
        raise ValueError("unexpected module location")
    files = {str(f.relative_to(ROOT)): registration.sha(f) for f in sorted([*root.glob("*.py"), root / "PROTOCOL.md"])}
    return dict(
        parent=base.check(),
        study=design.NAME,
        amendment=77,
        model=base.PARTICIPANT,
        effort="medium",
        thinking="adaptive",
        limits_nano=LIMIT,
        output={a: design.cap(a) for a in design.ARMS},
        files=files,
        schedule={s: design.manifest(s) for s in design.STAGES},
    )


def check() -> str:
    return registration.verify_index(INDEX, inventory())


@contextmanager
def participant(reg: str, directory: Path | None = None) -> Iterator[None]:
    """Use the same isolated single-worker engine, with reversible study-local bindings."""
    with base.participant(reg, directory):
        old: list[tuple[ModuleType, str, Any]] = []

        def bind(module: ModuleType, **kwargs: Any) -> None:
            for key, v in kwargs.items():
                old.append((module, key, getattr(module, key)))
                setattr(module, key, v)

        try:
            bind(ledger, reserve=reserve)
            bind(transport, reserve=reserve, request=request)
            bind(replay, schedule=design.schedule)
            bind(study, inherited=design.inherited)
            # Preflight uses the same counting request in either condition. Counts omit max_tokens.
            bind(
                runner,
                NAME=design.NAME,
                LIMIT=LIMIT,
                check=check,
                projection=projection,
                schedule=design.schedule,
                verify=design.verify,
                inherited=design.inherited,
                conduct=conduct,
                summarize=summarize,
            )
            yield
        finally:
            for module, key, prior in reversed(old):
                setattr(module, key, prior)
