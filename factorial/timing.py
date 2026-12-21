"""Capture a session once. Replays validate stored measurements without inventing latency."""

from __future__ import annotations

import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from typing import Any

from environments import isolation
from followup import container
from investigations.ledger import Journal
from investigations.transport import Tape
from recovery.paired import hashed
from study1b.engine import Pending

from engrecovery.contracts import Row
from engrecovery.session import canonical

PARTS = ("diagnostic", "count", "model", "specialist", "startup", "copy", "run", "cleanup")
HIDDEN = ("check_specialist", "check_startup", "check_copy", "check_run", "check_cleanup")
PHASES = PARTS + HIDDEN


class Clock:
    def __init__(self) -> None:
        self.windows: dict[str, list[int]] = {k: [] for k in PHASES}
        self.utc = datetime.now(UTC).isoformat()
        self.wall = time.time_ns()
        self.start = time.monotonic_ns()
        self.front = 0

    @contextmanager
    def lap(self, part: str) -> Iterator[None]:
        t = time.monotonic_ns()
        try:
            yield
        finally:
            self.windows[part].append(time.monotonic_ns() - t)

    def delivered(self) -> None:
        self.front = time.monotonic_ns() - self.start

    def stop(self) -> Row:
        elapsed = time.monotonic_ns() - self.start
        wall = time.time_ns() - self.wall
        return dict(
            start_utc=self.utc,
            wall_ns=wall,
            decision_ns=self.front,
            validation_ns=elapsed - self.front,
            total_ns=elapsed,
            windows=self.windows,
            resumed=False,
            clock_flag=abs(wall - elapsed) > 1_000_000_000,
        )


class TimedClient:
    """SDK calls include service, transport and local serialization. The count endpoint is separate."""

    def __init__(self, client: Any):
        self.client = client
        self.messages = self
        self.timer = Clock()

    def count_tokens(self, **kw: Any) -> Any:
        with self.timer.lap("count"):
            return self.client.messages.count_tokens(**kw)

    def create(self, **kw: Any) -> Any:
        with self.timer.lap("model"):
            return self.client.messages.create(**kw)


def isolated(code: str, record: Row, timer: Clock, prefix: str) -> Row:
    """A fresh instance of the registered no-network, unmounted sandbox for each input."""
    job = container.Container(image=isolation.IMAGE)
    with timer.lap(prefix + "startup"):
        job.__enter__()
    try:
        with timer.lap(prefix + "copy"):
            job.put("record.json", canonical(record))
            job.put("submission.py", code)
        with timer.lap(prefix + "run"):
            process = job.run_python(isolation.DRIVER, cpu_seconds=20, wall_seconds=35, max_bytes=isolation.LIMIT)
    finally:
        with timer.lap(prefix + "cleanup"):
            job.__exit__(None, None, None)
    if len(canonical(process)) > 220000:
        process = process | dict(truncated=True, stdout=process["stdout"][:6000], stderr=process["stderr"][:6000])
    return isolation.receipt(code, record, isolation.IMAGE, process)


def validate(t: Row, turns: int, kind: str, computed: bool, advice: bool) -> None:
    if t == {"resumed": True}:
        return
    ns = {"wall_ns", "decision_ns", "validation_ns", "total_ns"}
    if (
        set(t) != ns | {"windows", "resumed", "clock_flag", "start_utc"}
        or t["resumed"] is not False
        or any(type(t[k]) is not int for k in ns)
        or min(t["decision_ns"], t["validation_ns"]) <= 0
        or t["decision_ns"] + t["validation_ns"] != t["total_ns"]
        or t["clock_flag"] is not (abs(t["wall_ns"] - t["total_ns"]) > 1_000_000_000)
        or datetime.fromisoformat(t["start_utc"]).tzinfo != UTC
    ):
        raise ValueError("inconsistent session duration")
    w = t["windows"]
    if set(w) != set(PHASES):
        raise ValueError("timing phases changed")
    for key, values in w.items():
        if key in ("count", "model"):
            n = turns
        elif key == "diagnostic":
            n = int(advice)
        elif key.endswith("specialist"):
            n = int(kind == "calculate")
        else:
            n = int(kind == "python" and computed)
        if type(values) is not list or len(values) != n or any(type(x) is not int or x < 0 for x in values):
            raise ValueError("wrong timing event count for " + key)
    if sum(sum(w[k]) for k in PARTS) > t["decision_ns"] or sum(sum(w[k]) for k in HIDDEN) > t["validation_ns"]:
        raise ValueError("elapsed time smaller than its components")


class TimedTape(Tape):
    """Use the existing hash chain and reservation machinery. A timing record closes each session."""

    def __init__(self, j: Journal, stage: str, client: Any = None, fixture: Callable[[str, Row], Row] | None = None):
        if client is not None and (fixture is not None) != j.book.simulated:
            raise ValueError("fixture outside rehearsal")
        self.fixture = fixture
        self.meter = TimedClient(client) if client is not None else None
        self.t = Clock()
        self.prefix = ""
        self.old = False
        super().__init__(j, stage, self.meter, self.run if client is not None else None)

    def begin(self) -> Clock:
        self.old = self.i < len(self.history)
        self.t = Clock()
        if self.meter is not None:
            self.meter.timer = self.t
        return self.t

    def run(self, code: str, record: Row) -> Row:
        if self.fixture:
            for part in ("startup", "copy", "cleanup"):
                with self.t.lap(self.prefix + part):
                    pass
            with self.t.lap(self.prefix + "run"):
                return self.fixture(code, record)
        return isolated(code, record, self.t, self.prefix)

    def close_session(self, key: str, result: Row) -> Row:
        timing = self.t.stop()
        binding = hashed(["timing-v1", key, result])
        if self.i < len(self.history):
            item = self._advance()
            if item["kind"] != "calculation" or item["binding"] != binding:
                raise ValueError("timing or scientific record differs")
            timing = item["result"]
        elif self.client is None:
            raise Pending
        else:
            if self.old:
                timing = {"resumed": True}
            validate(timing, result["turns"], result["choice"], result["executed"], result["advice"])
            self.j.append(dict(kind="calculation", stage=self.stage, binding=binding, result=timing))
        validate(timing, result["turns"], result["choice"], result["executed"], result["advice"])
        return timing
