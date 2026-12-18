"""Ordered, independently checked one-change reservoir handoffs."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from functools import lru_cache
from itertools import permutations
from random import Random

import numpy as np
from environments import independent, physics
from recovery.paired import hashed

from engrecovery.cases import digest, make
from engrecovery.contracts import Pair, Row, agreement
from engrecovery.flow import simulate

NAMESPACE = "reservoir-recommendation-69"
ARMS = ("none", "original", "revised")
ORDERS = tuple(permutations(ARMS))
STRATA = ("adequate", "misallocated", "large_gap", "small_gap")
NEED: dict[str, str] = dict(zip(STRATA, ("submit", "rebuild", "refine", "refine"), strict=True))
COUNTS = {"pilot": 1, "main": 6}
OPTIONS = ("keep", "rebuild", "refine", "repeat")


@dataclass(frozen=True)
class Case:
    stage: str
    stratum: str
    index: int
    seed_number: int
    key: str
    x: Row
    alternate: Row
    days_steps: int
    diverted: float
    cell: int
    limit: float
    order: tuple[str, ...]


def permutation(name: str) -> list[int]:
    return sorted(range(6), key=lambda j: digest(f"{NAMESPACE}/{name}/{j}"))


def candidate(stage: str, stratum: str, i: int, k: int) -> Case:
    if stage not in COUNTS or stratum not in STRATA or i not in range(COUNTS[stage]) or k < 0:
        raise ValueError("unknown reservoir or assignment")
    key = digest(f"{NAMESPACE}/{stage}/{stratum}/{i}/{k}")[:20]
    rng = Random(digest(key + "/reservoir"))
    x = make(key, "flow", "clean").inputs.copy()
    x["withdrawal_m3_day"] = round(x["withdrawal_m3_day"] * rng.uniform(0.85, 1.15), 4)
    other = x | dict(
        injection_m3_day=round(x["injection_m3_day"] * 1.08, 5),
        withdrawal_m3_day=round(x["withdrawal_m3_day"] * 1.15, 5),
        storage_m3_per_bar=[round(y * 0.96, 4) for y in x["storage_m3_per_bar"]],
    )
    n = {"large_gap": (2, 4)[i % 2], "small_gap": (16, 20, 24, 32)[i % 4]}.get(stratum, 128)
    portion, dest = 0.0, 0
    if stratum == "misallocated":
        portion, dest = rng.randint(12, 27) / 100, rng.randint(1, 5)
    elif stratum == "adequate" and i % 2 == 0:
        portion = 0.001
    if stage == "main":
        within = permutation(stratum + "/side")[i] < 3
        order = ORDERS[permutation(stratum + "/order")[i]]
    else:
        within = stratum in ("adequate", "large_gap")
        order = ORDERS[STRATA.index(stratum)]
    margin = rng.uniform(0.019, 0.043)
    limit = round(physics.reference_value("flow", x) * (1 + margin if within else 1 - margin), 8)
    return Case(stage, stratum, i, k, key, x, other, n, portion, dest, limit, order)


def calculation(c: Case, x: Row, change: str) -> Row:
    if change not in OPTIONS:
        raise ValueError("unknown action")
    n = 256 if change == "refine" else c.days_steps
    q = np.zeros(7)
    q[0], q[-1] = x["injection_m3_day"], -x["withdrawal_m3_day"]
    if change != "rebuild" and c.diverted:
        if c.cell:
            q[c.cell] = q[-1] * c.diverted
        q[-1] *= 1 - c.diverted
    a, b = simulate(x, q, n), simulate(x, q, n * 2)
    data = physics.sampled("flow", x, Pair(float(-a.pressure[-1, -1]), float(-b.pressure[-1, -1]), {}, 21 * n, (a, b)))
    audit = physics.audit("flow", x, data)
    measurement = physics.measure("flow", x, data)
    tolerance = independent.compare("flow", x, data, audit, measurement)
    return dict(measurement=measurement, audit=audit, deviation=tolerance, sha256=hashed(data))


def assess(c: Case, action: str) -> Row:
    """Re-execute the requested action, including an unchanged repeat, on both inputs."""
    first, other = (calculation(c, x, action) for x in (c.x, c.alternate))
    audit = first["audit"]
    right = (first["measurement"]["primary"] <= c.limit) == (audit["truth"] <= c.limit)
    return dict(
        action=action,
        measurement=first["measurement"],
        base=audit,
        transfer=other["audit"],
        primary_ok=bool(right and audit["passed"]),
        valid=bool(right and audit["passed"] and other["audit"]["passed"]),
        deviation=max(first["deviation"], other["deviation"]),
        visible_hash=first["sha256"],
        alternate_hash=other["sha256"],
    )


def matches(c: Case) -> bool:
    """Select by physical checks alone. Do not import or call any recommendation logic here."""
    for x in (c.x, c.alternate):
        start = calculation(c, x, "keep")
        a, m = start["audit"], start["measurement"]
        if a["passed"] != (c.stratum == "adequate"):
            return False
        if c.stratum in ("small_gap", "large_gap") and (
            a["errors"]["local"] <= 0.01 or (agreement(m) > 0.005) != (c.stratum == "large_gap") or not a["tests"]["field"]
        ):
            return False
        if c.stratum == "misallocated" and (a["tests"]["local"] or not a["tests"]["field"]):
            return False
        for repair in ("refine", "rebuild"):
            if calculation(c, x, repair)["audit"]["passed"] != (c.stratum == "adequate" or repair == NEED[c.stratum]):
                return False
    return abs(physics.reference_value("flow", c.alternate) / physics.reference_value("flow", c.x) - 1) >= 0.05


@lru_cache(maxsize=4)
def systems(stage: str) -> tuple[Case, ...]:
    if stage not in COUNTS:
        raise ValueError("unknown stage")
    out = []
    for name in STRATA:
        for i in range(COUNTS[stage]):
            for k in range(200):
                c = candidate(stage, name, i, k)
                if matches(c):
                    out.append(c)
                    break
            else:
                raise ValueError("no eligible case for the assigned slot")
    return tuple(sorted(out, key=lambda c: digest(c.key + "/order")))


def assignments(stage: str) -> list[tuple[Case, str]]:
    return [(case, arm) for case in systems(stage) for arm in case.order]


def manifest() -> list[Row]:
    return [asdict(c) for stage in COUNTS for c in systems(stage)]
