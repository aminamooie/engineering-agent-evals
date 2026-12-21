"""Assign response ceilings within matched instances. No participant output enters the design."""

from __future__ import annotations

from collections import Counter
from dataclasses import asdict, replace
from functools import lru_cache
from random import Random

from factorial import design as original
from factorial.design import NEED, PILOT, SIZES, STRATA, Session, System, run_solver
from factorial.study import observation, recommendations, verify_paths, visible
from investigations.wire import request
from recovery.paired import hashed
from replication import design as prior

from engrecovery.cases import digest
from engrecovery.contracts import Row
from engrecovery.session import canonical

NAME = "haiku-allowance-77"
STAGES = ("pilot", "main")
SHORT = 4096
LONG = 12288
ARMS = ("python", "python_long", "python_advice", "python_long_advice")


def cap(arm: str) -> int:
    if arm not in ARMS:
        raise ValueError("Python workflows only")
    return LONG if "_long" in arm else SHORT


@lru_cache(maxsize=2)
def systems(stage: str) -> tuple[System, ...]:
    if stage not in STAGES:
        raise ValueError("stage")
    result = []
    for label, n in zip(STRATA, SIZES, strict=True):
        for i in range(n if stage == "main" else int(label in PILOT)):
            for k in range(250):
                c = replace(original.candidate(stage, label, 2000 + i, k), index=i)
                if original.qualifies(c):
                    result.append(c)
                    break
            else:
                raise ValueError("failed physical screen")
    return tuple(sorted(result, key=lambda c: digest(NAME + "/rank/" + c.key)))


def order(c: System, stage: str) -> list[str]:
    block = c.index // 4 if stage == "main" else 0
    row = c.index % 4 if stage == "main" else PILOT.index(c.stratum)
    prefix = f"{NAME}/{stage}/{c.stratum if stage == 'main' else 'all'}/{block}"
    adv = [True, True, False, False]
    Random(digest(prefix + "/advice")).shuffle(adv)
    if row >= 2:
        adv = [not a for a in adv]
    arms = ["python"] * 4
    for a in (False, True):
        pos = [i for i, t in enumerate(adv) if a == t]
        orientation = Random(digest(f"{prefix}/{row // 2}/{a}")).randrange(2)
        arms[pos[orientation ^ (row % 2)]] += "_long"
        if a:
            for j in pos:
                arms[j] += "_advice"
    return arms


def schedule(stage: str) -> list[Session]:
    return [Session(c, 0, arm, slot) for c in systems(stage) for slot, arm in enumerate(order(c, stage), 1)]


@lru_cache(maxsize=44)
def inherited(key: str) -> tuple[Row, Row]:
    c = next(c for s in STAGES for c in systems(s) if c.key == key)
    data = run_solver(c, "keep", False)
    return data, visible(c, data)


def manifest(stage: str) -> Row:
    return dict(systems=[asdict(c) for c in systems(stage)], sessions=[j.key for j in schedule(stage)])


def verify() -> Row:
    """Validate physical inputs, prompt equivalence and the independent numerical solution."""
    from environments import cases, physics
    from triage import cases as pilot

    seen = {hashed(c.inputs(h)["physical"]) for gen in (prior, original) for s in STAGES for c in gen.systems(s) for h in (False, True)}
    seen.update(
        hashed(physics.physical(c.domain, x)) for s in STAGES for c in cases.problems(s) for x in (c.case().inputs, cases.shadow(c))
    )
    seen.update(hashed(x) for s in STAGES for c in pilot.systems(s) for x in (c.x, c.alternate))
    out: Row = {}
    for stage in STAGES:
        plan = schedule(stage)
        n = 4 if stage == "pilot" else 40
        if len(plan) != n * 4 or len({j.key for j in plan}) != len(plan):
            raise ValueError("allocation")
        if Counter((j.slot, j.arm) for j in plan) != {(i, a): n // 4 for i in range(1, 5) for a in ARMS}:
            raise ValueError("position imbalance")
        counts: Counter[str] = Counter()
        for c in systems(stage):
            for h in (False, True):
                tag = hashed(c.inputs(h)["physical"])
                if tag in seen:
                    raise ValueError("previously used inputs")
                seen.add(tag)
            data, m = inherited(c.key)
            hints = recommendations(c, data, m)
            counts["advice_available"] += bool(hints)
            counts["first_correct_or_silent"] += (hints or ["keep"])[0] == NEED[c.stratum]
            for act in {"keep", NEED[c.stratum]}:
                values = verify_paths(c, run_solver(c, act, False), run_solver(c, act, True))
                if all(v["passed"] for v in values.values()) != (act == NEED[c.stratum]):
                    raise ValueError("inconsistent physical target")
                if act == "keep":
                    counts["within"] += values["visible"]["truth"] <= c.limit
            prompts = set()
            for j in (j for j in plan if j.system == c):
                view = observation(j, m, hints if j.arm.endswith("_advice") else [])
                if c.key in canonical(view) or set(view["available"]) != {"python"}:
                    raise ValueError("invalid participant view")
                view["calls"][0]["recommendations"] = []
                prompts.add(canonical(request(view)))
            if len(prompts) != 1:
                raise ValueError("conditional prompt")
        if counts["within"] * 2 != n:
            raise ValueError("decision balance")
        out[stage] = dict(systems=n, sessions=len(plan), **counts)
    return out
