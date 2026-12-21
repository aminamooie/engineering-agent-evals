"""Use the same single-worker journal and tariff, with no participant code or simulator access."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from types import ModuleType
from typing import Any

import httpx2
from allowance import settings as prior
from factorial import runner
from investigations import registration, transport
from recovery.paired import ROOT
from replication import settings as base

from engevals import runner as provider
from engrecovery.contracts import Row
from engrecovery.session import canonical, decode

from . import design, study

INDEX = ROOT / "prereg" / "haiku-decision-78.json"
LIMIT = {"pilot": 200_000_000, "main": 1_750_000_000}


def projection(bill: int, maximum: int) -> int:
    return max(400_000_000, 18 * bill) + maximum


def inventory() -> Row:
    home = ROOT / "decision"
    if Path(__file__).resolve().parent != home:
        raise ValueError("unexpected module location")
    files = {str(f.relative_to(ROOT)): registration.sha(f) for f in sorted([*home.glob("*.py"), home / "PROTOCOL.md"])}
    for name in ("extension/curves.py", "src/engrecovery/cases.py"):
        files[name] = registration.sha(ROOT / name)
    return dict(
        parent=prior.check(),
        study=design.NAME,
        amendment=78,
        model=base.PARTICIPANT,
        effort="medium",
        thinking="adaptive",
        max_tokens=4096,
        limits_nano=LIMIT,
        files=files,
        schedule={s: design.manifest(s) for s in design.STAGES},
    )


def check() -> str:
    return registration.verify_index(INDEX, inventory())


def preflight(stage: str) -> Row:
    routes = tuple(r for r in provider.ROUTES if r[1] != "/v1/messages")
    job = design.schedule(stage)[0]
    q = study.request(study.screen(job, job.system.estimates[:2]))
    with provider.make_client(routes=routes) as client:
        if client.models.retrieve(base.PARTICIPANT).id != base.PARTICIPANT:
            raise ValueError("model mismatch")
        n = client.messages.count_tokens(**{k: v for k, v in q.items() if k != "max_tokens"}).input_tokens
    return dict(model=base.PARTICIPANT, count=n, reserved=base.reserve(n, q["max_tokens"]))


class Script:
    """Serve only registered SDK requests in local practice."""

    def __init__(self, name: str, offset: int):
        self.calls = self.counts = 0
        self.offset = offset

    def __call__(self, req: Any) -> Any:
        sent = decode(req.content.decode())
        obs = decode(sent["messages"][0]["content"])
        q = study.request(obs)
        if req.url.path == "/v1/messages/count_tokens":
            del q["max_tokens"]
            if q != sent:
                raise ValueError("count mismatch")
            self.counts += 1
            return httpx2.Response(200, json=dict(input_tokens=1000))
        if req.url.path != "/v1/messages" or sent != q or self.counts != self.calls + 1:
            raise ValueError("dispatch mismatch")
        self.calls += 1
        return httpx2.Response(
            200,
            json=dict(
                id=f"mock-decision-{self.calls + self.offset}",
                model=base.PARTICIPANT,
                type="message",
                role="assistant",
                stop_reason="end_turn",
                stop_sequence=None,
                content=[dict(type="text", text=canonical(study.scripted(obs)))],
                usage=dict(input_tokens=1000, output_tokens=100, inference_geo="global", service_tier="standard"),
            ),
        )


@contextmanager
def participant(reg: str, directory: Path | None = None) -> Iterator[None]:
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
                Fixture=Script,
                preflight=preflight,
                schedule=design.schedule,
                verify=design.verify,
                conduct=study.conduct,
                summarize=study.summarize,
            )
            yield
        finally:
            for module, name, prior_value in reversed(old):
                setattr(module, name, prior_value)
