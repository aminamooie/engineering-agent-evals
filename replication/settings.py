"""One Haiku process, one study namespace and one cumulative ledger.

Apply only the participant, study and allocation parameters in this CLI's
single worker. All existing experiment modules and evidence remain unchanged.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from threading import Lock
from types import ModuleType
from typing import Any

from factorial import analysis, registration, replay, runner, study
from followup.models import HAIKU
from investigations import ledger, transport, trial, wire
from investigations import registration as record
from modelcost import authority
from recovery.paired import ROOT

from engrecovery.contracts import Row

from . import design

INDEX = ROOT / "prereg/haiku-repair-76.json"
PARTICIPANT = "claude-haiku-5-5"
LIMIT = {"pilot": 500_000_000, "main": 5_000_000_000}
_guard = Lock()
_validate = ledger.price


def price(usage: Row) -> int:
    """Use the existing no-cache, no-server-tool validation and the Haiku tariff, in nanodollars."""
    _validate(usage)
    n = usage["input_tokens"]
    rate = 100 if n <= 100_000 else 500
    if usage.get("inference_geo") != "global":
        rate = rate * 11 // 10
    return rate * (n + 5 * usage["output_tokens"])


def reserve(count: int, output: int) -> int:
    """Hold the long-context rate and regional uplift, even on these very short prompts."""
    ledger.positive(count, 50_000)
    if type(output) is not int or output != 4096:
        raise ValueError("wrong output cap")
    return 550 * (120_000 + 5 * output)


def projection(bill: int, maximum: int) -> int:
    # A 50% margin on the pilot rate plus one full hold and a $1 floor.
    return max(ledger.UNIT, (bill * len(design.schedule("main")) * 3 + 31) // 32) + maximum


def inventory() -> Row:
    home = Path(__file__).resolve().parent
    files = sorted([*home.glob("*.py"), home / "PROTOCOL.md"])
    if home != ROOT / "replication" or (HAIKU.id, HAIKU.effort, wire.EFFORT) != (PARTICIPANT, "medium", "medium"):
        raise ValueError("wrong setting")
    for directory in ("factorial", "investigations", "environments", "diagnostics", "src/engrecovery"):
        files += sorted((ROOT / directory).glob("*.py"))
    files += [
        ROOT / name
        for name in (
            "modelcost/authority.py",
            "followup/models.py",
            "followup/container.py",
            "src/engevals/runner.py",
            "triage/session.py",
            "recovery/paired.py",
            "src/engevals/prereg.py",
            "study1b/engine.py",
        )
    ]
    return dict(
        study=design.NAME,
        amendment=76,
        parent=record.sha(registration.INDEX),
        image=registration.isolation.IMAGE,
        model=PARTICIPANT,
        effort="medium",
        thinking="adaptive",
        max_tokens=4096,
        interventions=1,
        arms=list(design.ARMS),
        limits_nano=LIMIT,
        schedule={s: design.manifest(s) for s in LIMIT},
        files={str(p.relative_to(ROOT)): record.sha(p) for p in files},
    )


def check() -> str:
    return record.verify_index(INDEX, inventory())


@contextmanager
def participant(reg: str, directory: Path | None = None) -> Iterator[None]:
    """Bind the immutable Opus implementation to this allocation only in a dedicated CLI process.

    No historical ledger is opened. Simulated requests use the same bindings.
    Restore even on a failed prompt or incomplete session. Do not call concurrently.
    """
    if not _guard.acquire(blocking=False):
        raise RuntimeError("exclusive replication process required")
    old: list[tuple[ModuleType, str, Any]] = []

    def bind(module: ModuleType, **attrs: Any) -> None:
        for name, value in attrs.items():
            old.append((module, name, getattr(module, name)))
            setattr(module, name, value)

    try:
        if directory is not None:
            if directory.resolve().is_relative_to(ROOT.resolve()) or directory.is_symlink() or not directory.is_dir():
                raise ValueError("dedicated external journal directory required")
            bind(trial, LIVE=directory)
            bind(authority, LIVE=directory)
        if not reg or wire.MODEL != "claude-opus-5-5" or ledger.MODEL != wire.MODEL or transport.MODEL != wire.MODEL:
            raise ValueError("unexpected baseline participant")
        for mod in (ledger, transport):
            bind(mod, MODEL=PARTICIPANT, price=price, reserve=reserve)
        bind(wire, MODEL=PARTICIPANT)
        bind(study, inherited=design.inherited)
        bind(analysis, schedule=design.schedule)
        bind(replay, schedule=design.schedule)
        bind(
            runner,
            NAME=design.NAME,
            MODEL=PARTICIPANT,
            LIMIT=LIMIT,
            projection=projection,
            schedule=design.schedule,
            inherited=design.inherited,
            verify=design.verify,
            check=check,
        )
        yield
    finally:
        for mod, attr, value in reversed(old):
            setattr(mod, attr, value)
        _guard.release()
