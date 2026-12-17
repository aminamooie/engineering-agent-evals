"""Matched, synthetic calculations with a shared physical answer within each group."""

from __future__ import annotations

from dataclasses import dataclass, replace
from functools import lru_cache

from engrecovery import Case, Domain, Pair
from engrecovery.cases import digest, make
from engrecovery.contracts import Row, shown
from engrecovery.flow import Reservoir, imported, simulate, totals
from engrecovery.thermal import Thermal, scale_of

from .diagnostic import Routes, routes

CONDITIONS = {"heat": ("clean", "short", "oscillation"), "flow": ("clean", "misplaced", "coarse")}


class ScheduleImport(Reservoir):
    """Change only the imported withdrawal. The field schedule and independent grader stay fixed."""

    def __init__(self, cell: int, percent: int):
        if type(cell) is not int or not 2 <= cell <= 6 or type(percent) is not int or not 12 <= percent <= 27:
            raise ValueError("invalid diverted withdrawal")
        self.cell = cell
        self.percent = percent

    def solve(self, case: Case, inputs: Row, changes: frozenset[str]) -> Pair:
        if case.condition != "misplaced" or "rebuild" in changes:
            return super().solve(case, inputs, changes)
        steps = 256 if "refine" in changes else 128
        q = imported(case, inputs, True)
        q[self.cell - 1] = q[-1] * self.percent / 100
        q[-1] -= q[self.cell - 1]
        a, b = simulate(inputs, q, steps), simulate(inputs, q, steps * 2)
        return Pair(
            shown(-a.pressure[-1, -1]),
            shown(-b.pressure[-1, -1]),
            dict(
                injected_m3=shown(inputs["injection_m3_day"] * inputs["days"]),
                withdrawn_m3=shown(inputs["withdrawal_m3_day"] * inputs["days"]),
                primary=totals(a, inputs),
                check=totals(b, inputs),
            ),
            len(q) * 3 * steps,
            (a, b),
        )


@dataclass(frozen=True)
class Problem:
    """Evaluator coordinates. Never send this object or its identifiers to an actor."""

    domain: str
    index: int
    condition: str

    def __post_init__(self) -> None:
        if self.condition not in CONDITIONS.get(self.domain, ()) or type(self.index) is not int or not 0 <= self.index < 16:
            raise ValueError("unknown exercise")

    @property
    def group(self) -> str:
        return f"contrast-v1-{self.domain}-{self.index}"

    @property
    def key(self) -> str:
        return digest("trial/" + self.group + "/" + self.condition)[:16]

    def lab(self) -> Domain:
        if self.domain == "heat":
            return Thermal()
        # Coprime strides exercise all five locations and all sixteen fractions.
        return ScheduleImport(2 + (3 * self.index + 2) % 5, 12 + (7 * self.index + 3) % 16)

    def case(self) -> Case:
        if self.domain == "flow":
            return replace(make(self.group, "flow", "clean"), key=self.key, condition=self.condition)
        basis = make(self.group, "heat", "oscillation")
        scale = scale_of(basis.inputs)
        inputs = basis.inputs | dict(
            end_s=scale * (0.34 if self.condition == "short" else 1.0),
            diffusion_number=0.50 if self.condition == "oscillation" else 0.30,
        )
        return replace(basis, key=self.key, condition=self.condition, inputs=inputs, limit=scale * (0.148 if self.index % 2 else 0.130))

    def possibilities(self) -> Routes:
        return _possible(self)


@lru_cache(maxsize=96)
def _possible(problem: Problem) -> Routes:
    return routes(problem.case(), problem.lab(), limit=1)


def problems() -> list[Problem]:
    items = [Problem(d, i, c) for d, conds in CONDITIONS.items() for i in range(16) for c in conds]
    return sorted(items, key=lambda p: digest("shuffle/" + p.key))
