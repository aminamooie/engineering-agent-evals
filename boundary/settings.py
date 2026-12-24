"""The plan, the spending limits and the bindings that let the existing runner carry out this study."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from statistics import median
from types import ModuleType
from typing import Any

from decision import settings as prior
from decision import study
from factorial import runner
from investigations import registration, transport
from recovery.paired import ROOT
from replication import settings as base

from engevals import runner as provider
from engrecovery.contracts import Row

from . import design

HOME = ROOT / "boundary"
INDEX = ROOT / "prereg" / "haiku-boundary-83.json"
LIMIT = {"pilot": 100_000_000, "main": 200_000_000}  # billionths of a dollar. The second includes the first.


def projection(bill: int, maximum: int) -> int:
    """The main sessions are twelve times the pilot. Allow half as much again, and one full reservation."""
    return 18 * bill + maximum


def inventory() -> Row:
    if Path(__file__).resolve().parent != HOME:
        raise ValueError("unexpected module location")
    files = sorted([*HOME.glob("*.py"), HOME / "PROTOCOL.md", design.QUESTIONS])
    return dict(
        parent=prior.check(),
        study=design.NAME,
        amendment=83,
        model=base.PARTICIPANT,
        effort="medium",
        thinking="adaptive",
        max_tokens=4096,
        limits_nano=LIMIT,
        files={str(f.relative_to(ROOT)): registration.sha(f) for f in files},
        schedule={s: design.manifest(s) for s in design.STAGES},
    )


def check() -> str:
    return registration.verify_index(INDEX, inventory())


def preflight(stage: str) -> Row:
    """Free requests only. Renew the login, confirm the model and count the tokens of the first question."""
    routes = tuple(r for r in provider.ROUTES if r[1] != "/v1/messages")
    job = design.schedule(stage)[0]
    q = study.request(study.screen(job, job.system.estimates[:2]))
    with provider.make_client(routes=routes) as client:
        if client.models.retrieve(base.PARTICIPANT).id != base.PARTICIPANT:
            raise ValueError("model mismatch")
        n = client.messages.count_tokens(**{k: v for k, v in q.items() if k != "max_tokens"}).input_tokens
    return dict(model=base.PARTICIPANT, count=n, reserved=base.reserve(n, q["max_tokens"]))


def summarize(stage: str, rows: list[Row], live: bool) -> Row:
    plan = design.schedule(stage)
    if [q.key for q in plan[: len(rows)]] != [r["session"] for r in rows]:
        raise ValueError("order")
    arms = {}
    for arm in design.ARMS:
        sample = [r for r in rows if r["arm"] == arm]
        counts: Counter[str] = Counter()
        for r in sample:
            counts.update(r["grade"])
        times = [r["timing"]["decision_ns"] / 1e9 for r in sample if not r["timing"]["resumed"] and not r["timing"]["clock_flag"]]
        arms[arm] = dict(n=len(sample), **counts, timed=len(times), median_seconds=median(times) if times else None)
    return dict(complete=len(rows) == len(plan), sessions=len(rows), planned=len(plan), inference=None, arms=arms)


@contextmanager
def participant(reg: str, directory: Path | None = None) -> Iterator[None]:
    """Point the shared runner at this study, in this process only, and restore it afterwards."""
    with base.participant(reg, directory):
        old: list[tuple[ModuleType, str, Any]] = []

        def bind(module: ModuleType, **kwargs: Any) -> None:
            for name, v in kwargs.items():
                old.append((module, name, getattr(module, name)))
                setattr(module, name, v)

        try:
            bind(transport, request=study.request)
            bind(
                runner,
                NAME=design.NAME,
                LIMIT=LIMIT,
                check=check,
                projection=projection,
                Fixture=prior.Script,
                preflight=preflight,
                schedule=design.schedule,
                verify=design.verify,
                conduct=study.conduct,
                summarize=summarize,
            )
            yield
        finally:
            for module, name, value in reversed(old):
                setattr(module, name, value)
