"""Fresh synthetic pressure systems, eight distinct operator questions per system."""

from __future__ import annotations

from collections import Counter
from dataclasses import asdict, dataclass
from functools import lru_cache
from random import Random

from environments.physics import reference_value
from extension.curves import pressure
from recovery.paired import hashed

from engrecovery.cases import digest
from engrecovery.contracts import Row

from .bounds import BAR, GRIDS, Reading, justified, solve

NAME = "haiku-decision-78"
STAGES = ("pilot", "main")
ARMS = ("radius", "interval")
TYPES = ("clear_below", "clear_above", "closer_below", "closer_above", "split", "false_comfort", "unresolved_high", "unresolved_low")


@dataclass(frozen=True)
class System:
    key: str
    inputs: Row
    estimates: tuple[Reading, ...]

    @property
    def limits(self) -> dict[str, int]:
        c, f, h = self.estimates
        return dict(
            zip(
                TYPES,
                (
                    f.center + f.radius * 11 // 10,
                    f.center - f.radius * 11 // 10,
                    f.center + f.radius // 2,
                    f.center - f.radius // 2,
                    (c.center + f.center) // 2,
                    (f.center + h.center - h.radius) // 2,
                    h.center + 2 * h.radius // 3,
                    h.center - 2 * h.radius // 3,
                ),
                strict=True,
            )
        )


@dataclass(frozen=True)
class Task:
    system: System
    category: str
    arm: str

    @property
    def key(self) -> str:
        return f"{self.system.key}-{TYPES.index(self.category)}/{self.arm}"

    @property
    def limit(self) -> int:
        return self.system.limits[self.category]


def draw(stage: str, index: int, k: int) -> System:
    tag = digest(f"{NAME}/{stage}/{index}/{k}")
    generator = Random(tag)
    x = dict(
        storage_m3_per_bar=[generator.randint(10, 22) for _ in range(7)],
        conductance_m3_per_day_bar=[generator.randint(5, 15) for _ in range(6)],
        injection_m3_day=generator.randint(65, 130),
        withdrawal_m3_day=generator.randint(90, 155),
        days=generator.randint(2, 5),
    )
    return System(tag[:16], x, tuple(solve(x, n) for n in GRIDS))


def qualifies(s: System) -> bool:
    # Select on the numerical design alone. No model responses or reference decisions enter.
    c, f, h = s.estimates
    lo, hi = h.band()
    return (
        c.center < f.center < lo
        and f.center - c.center >= 50
        and 200 * (f.center - c.center) < f.center
        and 2 * (f.center - c.center) < f.radius
        and f.center > 2 * f.radius
        and lo - f.center >= 100
        and hi < f.center + f.radius // 2
        and len(set(s.limits.values())) == 8
    )


@lru_cache(maxsize=2)
def systems(stage: str) -> tuple[System, ...]:
    if stage not in STAGES:
        raise ValueError("unknown phase")
    out = []
    for index in range(1 if stage == "pilot" else 12):
        for k in range(250):
            s = draw(stage, index, k)
            if qualifies(s):
                out.append(s)
                break
        else:
            raise ValueError("no admissible system")
    return tuple(out)


def schedule(stage: str) -> list[Task]:
    cases = [(s, c) for s in systems(stage) for c in TYPES]
    cases.sort(key=lambda t: digest(f"{NAME}/order/{t[0].key}/{t[1]}"))
    jobs = []
    for s, c in cases:
        arms = ARMS if int(digest(s.key + "/first")[0], 16) % 2 == TYPES.index(c) % 2 else ARMS[::-1]
        jobs.extend(Task(s, c, a) for a in arms)
    return jobs


def manifest(stage: str) -> Row:
    return dict(systems=[asdict(s) | dict(limits=s.limits) for s in systems(stage)], sessions=[j.key for j in schedule(stage)])


def verify() -> Row:
    import numpy as np
    from allowance import design as extra
    from factorial import design as earlier
    from replication import design as prev

    from engrecovery.flow import simulate

    seen = {
        hashed(c.inputs(h)["physical"])
        for design in (earlier, prev, extra)
        for stage in STAGES
        for c in design.systems(stage)
        for h in (False, True)
    }
    result: Row = {}
    worst = 0.0
    for stage in STAGES:
        counts: Counter[str] = Counter()
        for s in systems(stage):
            x = s.inputs
            if hashed(x) in seen:
                raise ValueError("input reuse")
            seen.add(hashed(x))
            truth = reference_value("flow", x)
            if abs(truth + float(pressure(x, 256)[-1, -1])) > 1e-8:
                raise ValueError("independent solution")
            q = np.zeros(7)
            q[0], q[-1] = x["injection_m3_day"], -x["withdrawal_m3_day"]
            for r in s.estimates:
                direct = -simulate(x, q, r.steps).pressure[-1, -1]
                worst = max(worst, abs(float(direct) - r.center / BAR))
                if abs(direct - r.center / BAR) > 1e-6 or abs(truth * BAR - r.center) > r.radius:
                    raise ValueError("time-step calculation or interval")
            c, f, h = s.estimates
            for category, limit in s.limits.items():
                first = justified(f, limit, True)
                final = justified(h, limit, False) if first == "refine" else first
                counts[first] += 1
                counts["final_" + final] += 1
                if final != "withhold" and (final == "allow") != (truth * BAR <= limit):
                    raise ValueError("invalid reference policy")
                if category == "false_comfort" and not c.center < f.center < limit < truth * BAR:
                    raise ValueError("false agreement")
                counts["initially_misleading"] += (f.center <= limit) != (truth * BAR <= limit)
        n = len(systems(stage))
        if (counts["allow"], counts["reject"], counts["refine"], counts["final_withhold"]) != (n, n, 6 * n, 2 * n):
            raise ValueError("unbalanced challenge")
        result[stage] = dict(counts, systems=n, sessions=len(schedule(stage)))
    return dict(stages=result, max_center_difference_bar=worst)
