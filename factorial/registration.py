"""Index the full treatment, schedule, clock, science and inherited sandbox before any model request."""

from __future__ import annotations

from collections import Counter
from pathlib import Path

from environments import cases, isolation, physics
from investigations import registration as base
from investigations.ledger import OWNER_MAX, UNIT
from investigations.wire import request
from recovery.paired import EFFORT, MODEL, ROOT, hashed
from triage import cases as prior
from triage import registration as previous

from engrecovery.contracts import Row
from engrecovery.session import canonical

from .design import ARMS, NAME, NEED, audit_space, manifest, schedule, systems
from .study import inherited, observation, recommendations

HERE = Path(__file__).resolve().parent
INDEX = ROOT / "prereg" / "factorial-73.json"
LIMIT = {"pilot": 1_500_000_000, "main": OWNER_MAX}


def inventory() -> Row:
    if HERE != ROOT / "factorial":
        raise ValueError("wrong study tree")
    files = [
        *HERE.glob("*.py"),
        HERE / "PROTOCOL.md",
        ROOT / "diagnostics/plateau.py",
        ROOT / "diagnostics/advice.py",
        ROOT / "diagnostics/convergence.py",
        ROOT / "investigations/ledger.py",
        ROOT / "investigations/transport.py",
        ROOT / "followup/container.py",
        ROOT / "src/engevals/runner.py",
        ROOT / "triage/session.py",
        ROOT / "src/engrecovery/thermal.py",
    ]
    return dict(
        study=NAME,
        amendment=73,
        parent=previous.check(),
        image=isolation.IMAGE,
        model=MODEL,
        effort=EFFORT,
        thinking="adaptive",
        max_tokens=4096,
        interventions=1,
        arms=list(ARMS),
        limits_usd={k: v / UNIT for k, v in LIMIT.items()},
        schedules={stage: manifest(stage) for stage in LIMIT},
        files={str(p.relative_to(ROOT)): base.sha(p) for p in sorted(files)},
    )


def check() -> str:
    return base.verify_index(INDEX, inventory())


def verify() -> Row:
    old = {
        hashed(physics.physical(p.domain, x)) for stage in LIMIT for p in cases.problems(stage) for x in (p.case().inputs, cases.shadow(p))
    }
    old.update(hashed(x) for stage in LIMIT for c in prior.systems(stage) for x in (c.x, c.alternate))
    out = {}
    checks = audit_space()
    for stage in LIMIT:
        n: Counter[str] = Counter()
        jobs = schedule(stage)
        for c in systems(stage):
            for hidden in (False, True):
                tag = hashed(c.inputs(hidden)["physical"])
                if tag in old:
                    raise ValueError("physical inputs repeated")
                old.add(tag)
            rows = [r for r in checks if r["key"] == c.key]
            keep = next(r for r in rows if r["action"] == "keep" and not r["hidden"])
            if len(rows) != 8 or any(r["passed"] != (NEED[c.stratum] == "keep" or r["action"] == NEED[c.stratum]) for r in rows):
                raise ValueError("incorrect action set")
            n["within"] += keep["truth"] <= c.limit
            n["inherited_reversals"] += (keep["truth"] <= c.limit) != (keep["primary"] <= c.limit)
            path, m = inherited(c.key)
            hints = recommendations(c, path, m)
            n["lists"] += bool(hints)
            n["first_correct_or_silent"] += (hints or ["keep"])[0] == NEED[c.stratum]
            menus = {}
            normalized = set()
            for job in (j for j in jobs if j.system == c and not j.repeat):
                view = observation(job, m, hints if job.arm.endswith("_advice") else [])
                if c.key in canonical(view) or {"key", "truth", "other", "grade", "stratum", "arm", "valid"} & set(view):
                    raise ValueError("hidden information on screen")
                view["calls"][0]["recommendations"] = []
                menus[job.arm] = canonical(request(view))
                del view["available"]
                normalized.add(canonical(view))
            if len(normalized) != 1 or any(menus[p] != menus[p + "_advice"] for p in ("python", "tools")):
                raise ValueError("unmatched prompt")
        for repeat in range(1 + int(stage == "main")):
            counts = Counter((j.arm, j.slot) for j in jobs if j.repeat == repeat)
            if len(counts) != 16 or len(set(counts.values())) != 1:
                raise ValueError("position imbalance")
        if n["within"] * 2 != len(systems(stage)):
            raise ValueError("unbalanced truth")
        out[stage] = dict(n, systems=len(systems(stage)), sessions=len(jobs), slots_balanced=True)
    return dict(stages=out, grid_pairs=len(checks), max_deviation=max(r["deviation"] for r in checks))
