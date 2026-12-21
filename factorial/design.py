"""Frozen, fresh handoffs. No adviser or model output participates in case selection."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from functools import lru_cache
from random import Random

import numpy as np
from environments import independent, physics

from engrecovery.cases import digest, make
from engrecovery.contracts import Case, Pair, Row
from engrecovery.flow import Reservoir, simulate
from engrecovery.thermal import Thermal, scale_of

NAME = "engineering-factorial-73"
ARMS = ("python", "python_advice", "tools", "tools_advice")
STRATA = ("steady", "short", "near", "oscillation", "adequate", "misallocated", "large_gap", "small_gap")
NEED: dict[str, str] = dict(zip(STRATA, ("keep", "extend", "extend", "refine", "keep", "rebuild", "refine", "refine"), strict=True))
SIZES = (4, 4, 4, 4, 4, 4, 8, 8)
PILOT = ("steady", "oscillation", "small_gap", "misallocated")


@dataclass(frozen=True)
class System:
    key: str
    stratum: str
    index: int
    candidate: int
    x: Row
    other: Row
    limit: float
    steps: int = 0
    diverted: float = 0.0
    cell: int = 0

    @property
    def domain(self) -> str:
        return "heat" if self.stratum in STRATA[:4] else "flow"

    @property
    def choices(self) -> dict[str, str]:
        return Thermal.changes if self.domain == "heat" else Reservoir.changes

    def inputs(self, hidden: bool) -> Row:
        x = self.other if hidden else self.x
        return dict(physical=physics.physical(self.domain, x), intervals=list(physics.RESOLUTIONS[self.domain]))


@dataclass(frozen=True)
class Session:
    system: System
    repeat: int
    arm: str
    slot: int

    @property
    def key(self) -> str:
        return f"{self.system.key}-{self.repeat}/{self.arm}"


def candidate(stage: str, stratum: str, index: int, k: int) -> System:
    key = digest(f"{NAME}/{stage}/{stratum}/{index}/{k}")[:20]
    rng = Random(digest(key + "/physics"))
    side = digest(f"{NAME}/side/{stratum}/{index // 2}")
    inside = index % 2 == int(side[0], 16) % 2 if stage == "main" else PILOT.index(stratum) % 2 == 0
    margin = rng.uniform(0.014, 0.034)
    steps, diversion, cell = 0, 0.0, 0
    if stratum in STRATA[:4]:
        domain = "heat"
        x = make(key, domain, "oscillation").inputs.copy()
        factor = rng.uniform(0.4991, 0.49994) if stratum == "oscillation" else rng.uniform(0.255, 0.339)
        windows = {
            "steady": (0.535, 0.566) if index % 2 == 0 else (0.77, 0.95),
            "near": (0.455, 0.499),
            "short": (0.315, 0.369),
            "oscillation": (0.85, 1.0),
        }
        x.update(cells=20, diffusion_number=round(factor, 7), end_s=round(scale_of(x) * rng.uniform(*windows[stratum]), 11))
        other = x | dict(thickness_m=x["thickness_m"] * rng.uniform(1.09, 1.16), diffusivity_m2_s=x["diffusivity_m2_s"] * 0.92)
        mult = scale_of(other) / scale_of(x)
        other.update(end_s=x["end_s"] * mult, pulse_s=x["pulse_s"] * mult * rng.uniform(0.8, 1.2))
    else:
        domain = "flow"
        x = make(key, domain, "clean").inputs.copy()
        x["withdrawal_m3_day"] = round(x["withdrawal_m3_day"] * rng.uniform(0.85, 1.15), 4)
        other = x | dict(
            injection_m3_day=round(x["injection_m3_day"] * 1.08, 5),
            withdrawal_m3_day=round(x["withdrawal_m3_day"] * 1.15, 5),
            storage_m3_per_bar=[round(y * 0.96, 4) for y in x["storage_m3_per_bar"]],
        )
        steps = {"large_gap": (2, 4)[index % 2], "small_gap": (16, 20, 24, 32)[index % 4]}.get(stratum, 128)
        if stratum == "misallocated":
            diversion, cell = rng.randint(12, 27) / 100, rng.randint(1, 5)
        elif stratum == "adequate" and index % 2 == 0:
            diversion, cell = 0.001, 3
    limit = round(physics.reference_value(domain, x) * (1 + margin if inside else 1 - margin), 10)
    return System(key, stratum, index, k, x, other, limit, steps, diversion, cell)


def run_solver(c: System, change: str, hidden: bool) -> Row:
    if change not in ("keep", "repeat", *c.choices):
        raise ValueError("unknown engineering action")
    x = c.other if hidden else c.x
    if c.domain == "heat":
        case = Case(c.key, "heat", "clean", x, c.limit)
        pair = Thermal().solve(case, x, frozenset([change]) if change in c.choices else frozenset())
    else:
        n = 256 if change == "refine" else c.steps
        q = np.zeros(7)
        q[0], q[-1] = x["injection_m3_day"], -x["withdrawal_m3_day"]
        if c.diverted and change != "rebuild":
            q[c.cell] = q[-1] * c.diverted
            q[-1] *= 1 - c.diverted
        a, b = simulate(x, q, n), simulate(x, q, 2 * n)
        pair = Pair(float(-a.pressure[-1, -1]), float(-b.pressure[-1, -1]), {}, 21 * n, (a, b))
    return physics.sampled(c.domain, x, pair)


def qualifies(c: System) -> bool:
    need = NEED[c.stratum]
    for hidden in (False, True):
        x = c.other if hidden else c.x
        a = physics.audit(c.domain, x, run_solver(c, "keep", hidden))
        if a["passed"] != (need == "keep"):
            return False
        err = a["errors"]
        if c.stratum in ("small_gap", "large_gap") and (
            err["local"] <= 0.01 or (err["agreement"] > 0.005) != (c.stratum == "large_gap") or not a["tests"]["field"]
        ):
            return False
        if c.stratum == "misallocated" and (err["local"] <= 0.01 or not a["tests"]["field"]):
            return False
        if c.stratum in ("short", "near") and (err["duration"] <= 0.01 or err["history"] > 0.01):
            return False
        if c.stratum == "near" and err["duration"] > 0.024:
            return False
        if c.stratum == "oscillation" and err["history"] <= 0.01:
            return False
        if need != "keep":
            for action in c.choices:
                if physics.audit(c.domain, x, run_solver(c, action, hidden))["passed"] != (need == action):
                    return False
    ratio = physics.reference_value(c.domain, c.other) / physics.reference_value(c.domain, c.x)
    return abs(ratio - 1) >= 0.05


@lru_cache(maxsize=2)
def systems(stage: str) -> tuple[System, ...]:
    if stage not in ("pilot", "main"):
        raise ValueError("unknown stage")
    items = []
    for stratum, n in zip(STRATA, SIZES, strict=True):
        for i in range(n if stage == "main" else int(stratum in PILOT)):
            for k in range(250):
                c = candidate(stage, stratum, i, k)
                if qualifies(c):
                    items.append(c)
                    break
            else:
                raise ValueError(f"no physical match {stage} {stratum} {i}")
    return tuple(sorted(items, key=lambda c: digest(c.key + "/rank")))


def order(c: System, repeat: int) -> list[str]:
    """Complementary slot pairs within each four-system block. No rerandomization after outcomes."""
    if c in systems("main") and not repeat:
        block = f"{c.stratum}/{c.index // 4}"
        row = c.index % 4
    else:
        index = (STRATA if repeat else PILOT).index(c.stratum)
        block = f"extra-{repeat}/{index // 4}"
        row = index % 4
    salt = f"{NAME}/slots/{block}"
    slots = ["python", "python", "tools", "tools"]
    Random(digest(salt + "/workflow")).shuffle(slots)
    if row >= 2:
        slots = ["tools" if a == "python" else "python" for a in slots]
    for path in ("python", "tools"):
        pos = [i for i, a in enumerate(slots) if a == path]
        flip = Random(digest(f"{salt}/{row // 2}/{path}")).randrange(2)
        slots[pos[flip ^ (row % 2)]] += "_advice"
    return slots


def schedule(stage: str) -> list[Session]:
    base = systems(stage)
    blocks = [(c, 0) for c in base]
    if stage == "main":
        repeat = [min((c for c in base if c.stratum == s), key=lambda c: digest(c.key + "/repeat")) for s in STRATA]
        blocks.extend((c, 1) for c in sorted(repeat, key=lambda c: digest(c.key + "/rerun")))
    return [Session(c, r, arm, k) for c, r in blocks for k, arm in enumerate(order(c, r), 1)]


def audit_space() -> list[Row]:
    out = []
    for stage in ("pilot", "main"):
        for c in systems(stage):
            for action in ("keep", "repeat", *c.choices):
                for hidden in (False, True):
                    p = run_solver(c, action, hidden)
                    x = c.other if hidden else c.x
                    m = physics.measure(c.domain, x, p)
                    a = physics.audit(c.domain, x, p)
                    dev = independent.compare(c.domain, x, p, a, m)
                    out.append(
                        dict(
                            stage=stage,
                            key=c.key,
                            stratum=c.stratum,
                            action=action,
                            hidden=hidden,
                            truth=a["truth"],
                            limit=c.limit if not hidden else None,
                            primary=m["primary"],
                            check=m["check"],
                            passed=a["passed"],
                            deviation=dev,
                            **a["errors"],
                        )
                    )
    return out


def manifest(stage: str) -> Row:
    return dict(systems=[asdict(c) for c in systems(stage)], sessions=[j.key for j in schedule(stage)])
