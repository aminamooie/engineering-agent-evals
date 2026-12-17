"""The experiment owns the log. A domain supplies calculations and a separate reference."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, ClassVar, Protocol

Row = dict[str, Any]


@dataclass(frozen=True)
class Case:
    """Never pass this object to the participant. The observation is the public interface."""

    key: str
    domain: str
    condition: str
    inputs: Row
    limit: float
    correction: Row | None = None
    missing: str | None = None
    outage: bool = False

    @property
    def current(self) -> Row:
        return self.inputs | (self.correction or {})


@dataclass(frozen=True)
class Pair:
    """Each calculation carries a displayed value and its own full numerical history."""

    primary: float
    check: float
    readings: Row
    work: int
    traces: tuple[Any, Any]

    def __post_init__(self) -> None:
        if not all(math.isfinite(x) and x > 0 for x in (self.primary, self.check)):
            raise ValueError("expected two positive, finite readings")
        if self.work <= 0 or len(self.traces) != 2:
            raise ValueError("need two calculations and a positive work count")

    def visible(self) -> Row:
        return dict(primary=self.primary, check=self.check, readings=self.readings)


@dataclass(frozen=True)
class Audit:
    """Truth is calculated on current inputs. Every returned test is required."""

    truth: float
    tests: dict[str, bool]
    metrics: dict[str, float]

    def __post_init__(self) -> None:
        if not math.isfinite(self.truth) or self.truth <= 0 or not self.tests or any(type(ok) is not bool for ok in self.tests.values()):
            raise ValueError("need a positive reference and explicit Boolean checks")
        if any(not math.isfinite(x) for x in self.metrics.values()):
            raise ValueError("non-finite diagnostic")

    @property
    def reliable(self) -> bool:
        return all(self.tests.values())


class Domain(Protocol):
    """A diagnostic sees just the returned measurements. A reference sees the full calculation."""

    name: str
    question: str
    unit: str
    changes: ClassVar[dict[str, str]]

    def solve(self, case: Case, inputs: Row, changes: frozenset[str]) -> Pair: ...
    def advise(self, values: Row) -> list[str]: ...
    def assess(self, inputs: Row, pair: Pair) -> Audit: ...


def agreement(values: Row) -> float:
    return abs(values["primary"] / values["check"] - 1)


def shown(x: float) -> float:
    return float(f"{x:.8g}")
