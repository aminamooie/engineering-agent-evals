"""New independent handoffs, blocked by discipline and fault with balanced orders."""

from __future__ import annotations

from dataclasses import dataclass, replace
from functools import lru_cache
from itertools import permutations
from random import Random
from typing import Any

from engjudgment.systems import ScheduleImport
from engrecovery import Case, Domain
from engrecovery.cases import digest, make
from engrecovery.contracts import Row
from engrecovery.flow import Reservoir
from engrecovery.thermal import Thermal, scale_of

from . import physics

SCHEMA = "engineering-environments-v1"
ARMS = ("python", "tools", "advice")
ORDERS = tuple(permutations(ARMS))
STRATA = (("heat", "sound"), ("heat", "short"), ("heat", "oscillation"), ("flow", "sound"), ("flow", "coarse"), ("flow", "misplaced"))
REPAIR = {"sound": "accept", "short": "extend", "oscillation": "refine", "coarse": "refine", "misplaced": "rebuild"}
SIZES = {"pilot": 2, "main": 6}


@dataclass(frozen=True)
class Problem:
    stage: str
    stratum: int
    i: int

    def __post_init__(self) -> None:
        if (
            self.stage not in SIZES
            or type(self.stratum) is not int
            or type(self.i) is not int
            or not 0 <= self.stratum < len(STRATA)
            or not 0 <= self.i < SIZES[self.stage]
        ):
            raise ValueError("unknown environment assignment")

    @property
    def key(self) -> str:
        return digest(f"{SCHEMA}/{self.stage}/{self.stratum}/{self.i}")[:20]

    @property
    def domain(self) -> str:
        return STRATA[self.stratum][0]

    @property
    def condition(self) -> str:
        return STRATA[self.stratum][1]

    @property
    def order(self) -> tuple[str, ...]:
        if self.stage == "pilot":
            return ORDERS[self.stratum]
        order = sorted(range(6), key=lambda i: digest(f"{SCHEMA}/order/{self.stratum}/{i}"))
        return ORDERS[order[self.i]]

    def lab(self) -> Domain:
        if self.domain == "heat":
            return Thermal()
        if self.condition == "misplaced":
            rng = Random(digest(self.key + "/divert"))
            return ScheduleImport(rng.randint(2, 6), rng.randint(14, 25))
        return Reservoir()

    def case(self) -> Case:
        return create(self)

    def spec(self) -> Row:
        c = self.case()
        return dict(
            key=self.key,
            stage=self.stage,
            discipline=self.domain,
            condition=self.condition,
            order=self.order,
            inputs=c.inputs,
            limit=c.limit,
            shadow=shadow(self),
            import_parameters=vars(self.lab()),
        )


@dataclass(frozen=True)
class Job:
    problem: Problem
    arm: str

    def __post_init__(self) -> None:
        if self.arm not in ARMS:
            raise ValueError("unknown environment")


@lru_cache(maxsize=64)
def create(p: Problem) -> Case:
    rng = Random(digest(p.key + "/inputs"))
    # Generate all slabs with the same pulse distribution. Solver settings never enter the task objective.
    warn = p.condition == "sound" and (p.i % 2 == 0 if p.stage == "main" else p.domain == "heat")
    tag = "oscillation" if p.domain == "heat" else ("borderline" if warn else "clean") if p.condition == "sound" else p.condition
    base = make(p.key, p.domain, tag)
    if p.domain == "heat":
        ratio = rng.uniform(0.4991, 0.49988) if p.condition == "oscillation" else rng.uniform(0.29, 0.344)
        horizon = rng.uniform(0.313, 0.351) if p.condition == "short" else 0.552 if warn else rng.uniform(0.88, 1.02)
        inputs = base.inputs | dict(cells=20, diffusion_number=round(ratio, 7), end_s=round(scale_of(base.inputs) * horizon, 11))
        base = replace(base, inputs=inputs, condition=p.condition if p.condition != "sound" else "clean")
    target = physics.reference_value(p.domain, base.inputs)
    if p.stage == "pilot":
        inside = p.stratum in (0, 2, 4)
    else:
        rank = sorted(range(6), key=lambda i: digest(f"{SCHEMA}/side/{p.stratum}/{i}"))
        inside = rank.index(p.i) < 3
    margin = rng.uniform(0.019, 0.043)
    return replace(base, limit=round(target * (1 + margin if inside else 1 - margin), 9))


def shadow(p: Problem) -> Row:
    """Independent perturbation for every program, action sequence and retained handoff."""
    x = p.case().inputs.copy()
    rng = Random(digest(p.key + "/check"))
    if p.domain == "heat":
        scale = scale_of(x)
        x["thickness_m"] *= rng.uniform(1.08, 1.18)
        x["diffusivity_m2_s"] *= rng.uniform(0.87, 0.94)
        # Also change the dimensionless shape, preserving the same numerical condition.
        x["pulse_s"] *= scale_of(x) / scale * rng.uniform(0.6, 1.2)
        x["end_s"] *= scale_of(x) / scale
    else:
        x["withdrawal_m3_day"] *= rng.uniform(1.16, 1.27)
        x["days"] *= rng.uniform(0.88, 1.15)
        x["conductance_m3_per_day_bar"] = [v * rng.uniform(0.87, 1.19) for v in x["conductance_m3_per_day_bar"]]
    return x


def problems(stage: str) -> list[Problem]:
    if stage not in SIZES:
        raise ValueError("unknown stage")
    rows = [Problem(stage, i, j) for i in range(len(STRATA)) for j in range(SIZES[stage])]
    # The first 18 sessions must replay in their original order before any new request.
    return sorted(rows, key=lambda p: (p.i if stage == "pilot" else 0, digest("environment-order/" + p.key)))


def schedule(stage: str) -> list[Job]:
    return [Job(p, a) for p in problems(stage) for a in p.order]


def supplied(p: Problem, changes: frozenset[str] = frozenset(), *, hidden: bool = False) -> Row:
    lab = p.lab()
    if not changes.issubset(lab.changes):
        raise ValueError("unknown calculation setting")
    c = p.case()
    x = shadow(p) if hidden else c.inputs
    pair = lab.solve(c, x, changes)
    return physics.sampled(p.domain, x, pair)


def evaluate(p: Problem, changes: frozenset[str] = frozenset(), *, hidden: bool = False) -> dict[str, Any]:
    x = shadow(p) if hidden else p.case().inputs
    data = supplied(p, changes, hidden=hidden)
    a = physics.audit(p.domain, x, data)
    m = physics.measure(p.domain, x, data)
    return dict(audit=a, measurement=m, advice=physics.advise(p.domain, x, m))
