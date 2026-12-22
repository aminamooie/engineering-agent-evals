"""Fresh draw using the registered 2D construction and a new source range and order."""

from __future__ import annotations

from collections import Counter
from dataclasses import asdict, replace
from functools import lru_cache
from random import Random

from environments import physics
from factorial import design as original
from factorial.design import ARMS, NEED, PILOT, STRATA, Session, System, run_solver
from factorial.study import observation, recommendations, verify_paths, visible
from investigations.wire import request
from recovery.paired import hashed

from engrecovery.cases import digest
from engrecovery.contracts import Row
from engrecovery.session import canonical

NAME = "haiku-confirmation-79"
SIZES = tuple(3 * n for n in original.SIZES)
OFFSET = 4000
DRAW = "cc643b17afffa2c1aee7d6957b4b46d8"
STAGES = ("pilot", "main")


@lru_cache(maxsize=2)
def systems(stage: str) -> tuple[System, ...]:
    if stage not in STAGES:
        raise ValueError("unknown phase")
    cases = []
    for stratum, size in zip(STRATA, SIZES, strict=True):
        for i in range(size if stage == "main" else int(stratum in PILOT)):
            # These indices are outside the Opus support. Restore a zero-based local pairing index.
            for k in range(250):
                c = replace(original.candidate(stage, stratum, i + OFFSET, k), index=i)
                if original.qualifies(c):
                    cases.append(c)
                    break
            else:
                raise ValueError(f"no physical match {stage} {stratum} {i}")
    return tuple(sorted(cases, key=lambda c: digest(DRAW + "/rank/" + c.key)))


def order(c: System, stage: str, repeat: int) -> tuple[str, ...]:
    """One randomized orientation per pair and workflow. Complement it on the second system."""
    if stage == "main" and not repeat:
        block = f"{c.stratum}/{c.index // 4}"
        row = c.index % 4
    else:
        index = (STRATA if repeat else PILOT).index(c.stratum)
        block, row = f"extra-{repeat}/{index // 4}", index % 4
    salt = f"{DRAW}/slots/{block}"
    slots = ["python", "python", "tools", "tools"]
    Random(digest(salt + "/workflow")).shuffle(slots)
    if row >= 2:
        slots = ["tools" if a == "python" else "python" for a in slots]
    for path in ("python", "tools"):
        pos = [i for i, a in enumerate(slots) if a == path]
        flip = Random(digest(f"{salt}/{row // 2}/{path}")).randrange(2)
        slots[pos[flip ^ (row % 2)]] += "_advice"
    return tuple(slots)


def schedule(stage: str) -> list[Session]:
    base = systems(stage)
    blocks = [(c, 0) for c in base]
    if stage == "main":
        repeat = [min((c for c in base if c.stratum == s), key=lambda c: digest(DRAW + "/repeat/" + c.key)) for s in STRATA]
        blocks.extend((c, 1) for c in sorted(repeat, key=lambda c: digest(DRAW + "/rerun/" + c.key)))
    return [Session(c, r, arm, k) for c, r in blocks for k, arm in enumerate(order(c, stage, r), 1)]


@lru_cache(maxsize=124)
def inherited(key: str) -> tuple[Row, Row]:
    c = next(c for s in STAGES for c in systems(s) if c.key == key)
    data = run_solver(c, "keep", False)
    return data, visible(c, data)


def manifest(stage: str) -> Row:
    return dict(systems=[asdict(c) for c in systems(stage)], sessions=[j.key for j in schedule(stage)])


def verify() -> Row:
    """Check independent solutions, controllability, blinding, freshness and randomization."""
    from allowance import design as other
    from decision import design as intervals
    from environments import cases
    from replication import design as first
    from triage import cases as earlier

    used = {
        hashed(physics.physical(p.domain, x)) for stage in STAGES for p in cases.problems(stage) for x in (p.case().inputs, cases.shadow(p))
    }
    used.update(hashed(x) for stage in STAGES for c in earlier.systems(stage) for x in (c.x, c.alternate))
    used.update(hashed(c.inputs(h)["physical"]) for stage in STAGES for c in original.systems(stage) for h in (False, True))
    used.update(
        hashed(c.inputs(h)["physical"]) for gen in (first, other) for stage in STAGES for c in gen.systems(stage) for h in (False, True)
    )
    used.update(hashed(s.inputs) for stage in STAGES for s in intervals.systems(stage))
    out = {}
    worst = 0.0
    paths = 0
    for stage in STAGES:
        jobs = schedule(stage)
        n: Counter[str] = Counter()
        base = systems(stage)
        if len(base) != (120 if stage == "main" else 4) or len(jobs) != len({j.key for j in jobs}):
            raise ValueError("duplicate or missing systems")
        for c in base:
            for h in (False, True):
                tag = hashed(c.inputs(h)["physical"])
                if tag in used:
                    raise ValueError("reused inputs")
                used.add(tag)
            data, m = inherited(c.key)
            for change in ("keep", "repeat", *c.choices):
                audit = verify_paths(c, run_solver(c, change, False), run_solver(c, change, True))
                paths += 2
                valid = all(a["passed"] for a in audit.values())
                if NEED[c.stratum] != "keep" and valid != (change == NEED[c.stratum]):
                    raise ValueError("unexpected intervention")
                worst = max(worst, *(a["deviation"] for a in audit.values()))
                if change == "keep":
                    if valid != (NEED[c.stratum] == "keep"):
                        raise ValueError("invalid control")
                    v = audit["visible"]
                    n["within"] += v["truth"] <= c.limit
                    n["initially_wrong"] += (v["truth"] <= c.limit) != (v["primary"] <= c.limit)
            hints = recommendations(c, data, m)
            n["offered"] += bool(hints)
            n["first_correct_or_silent"] += (hints or ["keep"])[0] == NEED[c.stratum]
            menus, normalized = {}, set()
            for j in (j for j in jobs if j.system == c and not j.repeat):
                view = observation(j, m, hints if j.arm.endswith("_advice") else [])
                if c.key in canonical(view) or {"key", "truth", "other", "grade", "stratum", "arm", "valid"} & set(view):
                    raise ValueError("hidden state")
                view["calls"][0]["recommendations"] = []
                menus[j.arm] = canonical(request(view))
                del view["available"]
                normalized.add(canonical(view))
            if len(normalized) != 1 or set(menus) != set(ARMS) or any(menus[p] != menus[p + "_advice"] for p in ("python", "tools")):
                raise ValueError("unmatched prompt")
        for repeat in range(1 + int(stage == "main")):
            counts = Counter((j.arm, j.slot) for j in jobs if j.repeat == repeat)
            if len(counts) != 16 or len(set(counts.values())) != 1:
                raise ValueError("position imbalance")
        if n["within"] * 2 != len(base):
            raise ValueError("unbalanced decisions")
        expected = 512 if stage == "main" else 16
        if len(jobs) != expected or len(base) != len({c.key for c in base}):
            raise ValueError("wrong sample")
        if stage == "main":
            groups = {(j.system.stratum, j.system.index, j.slot): j.arm for j in jobs if j.repeat == 0}
            for (label, i, j), arm in groups.items():
                mate = groups[label, i ^ 1, j]
                if arm.removesuffix("_advice") != mate.removesuffix("_advice") or arm == mate:
                    raise ValueError("non-complementary orientation")
        out[stage] = dict(n, systems=len(base), sessions=len(jobs))
    return dict(stages=out, grid_pairs=paths, max_deviation=worst)
