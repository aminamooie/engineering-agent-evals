"""A fresh schedule, request ceilings and ledger. The measured engineering task stays fixed."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from types import ModuleType
from typing import Any

from decision import settings as earlier
from factorial import replay, runner, study
from investigations import ledger, registration, transport, wire
from recovery.paired import ROOT
from replication import settings as base

from engrecovery.contracts import Row

from . import design
from .analysis import summarize

INDEX = ROOT / "prereg" / "haiku-confirmation-79.json"
LIMIT = {"pilot": 300_000_000, "main": 3_000_000_000}
CAP = 12_288


def request(obs: Row) -> Row:
    return {**wire.request(obs), "max_tokens": CAP}


def reserve(count: int, output: int) -> int:
    ledger.positive(count, 50_000)
    if type(output) is not int or output != CAP:
        raise ValueError("unregistered output cap")
    return 550 * (120_000 + 5 * output)


def projection(bill: int, maximum: int) -> int:
    return max(ledger.UNIT, 48 * bill) + max(maximum, reserve(1, CAP))


def inventory() -> Row:
    root = ROOT / "confirmation"
    if Path(__file__).resolve().parent != root:
        raise ValueError("unexpected module location")
    files = {str(f.relative_to(ROOT)): registration.sha(f) for f in sorted([*root.glob("*.py"), root / "PROTOCOL.md"])}
    return dict(
        parent=earlier.check(),
        study=design.NAME,
        amendment=79,
        model=base.PARTICIPANT,
        effort="medium",
        thinking="adaptive",
        limits_nano=LIMIT,
        max_tokens=CAP,
        draw=design.DRAW,
        primary="python_advice minus python",
        interventions=1,
        arms=list(design.ARMS),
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
            bind(
                runner,
                NAME=design.NAME,
                LIMIT=LIMIT,
                check=check,
                projection=projection,
                schedule=design.schedule,
                verify=design.verify,
                inherited=design.inherited,
                request=request,
                summarize=summarize,
            )
            yield
        finally:
            for module, key, prior in reversed(old):
                setattr(module, key, prior)
