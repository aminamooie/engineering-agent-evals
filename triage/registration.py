"""Freeze the new population and public screens separately from every earlier result."""

from __future__ import annotations

from collections import Counter
from copy import deepcopy
from pathlib import Path

from environments.cases import problems
from investigations import registration as registered
from investigations.ledger import OWNER_MAX, UNIT
from investigations.wire import request
from recovery.paired import EFFORT, MODEL, ROOT, hashed

from engrecovery.contracts import Row
from engrecovery.session import canonical

from .cases import ARMS, COUNTS, NEED, OPTIONS, ORDERS, STRATA, assess, manifest, systems
from .session import display

HERE = Path(__file__).resolve().parent
INDEX = ROOT / "prereg" / "triage-69.json"
PARENT = "d3d59cd84a94fee45cc37a4c9d3dd8e0226326d3e4afa2b2cfcf429297732e11"
PRIOR = {
    "pilot": "472f4eba4e9c984950436c1492bcd1c904b52fb37edcf5a9ad8a0c92bbdd8d27",
    "main": "a5b5aac945befd1b8e4deb90f2e115795fc481c3c1cb4861e7bc58272b4e59c0",
}
PREVIOUS = 5_320_212_000
ALLOWED = {"pilot": 1_000_000_000, "main": 4_250_000_000}


def inventory() -> Row:
    if HERE != ROOT / "triage" or registered.check("2") != PARENT or PREVIOUS + ALLOWED["main"] > OWNER_MAX:
        raise ValueError("unexpected original workflow or total budget")
    files = [
        *HERE.glob("*.py"),
        HERE / "PROTOCOL.md",
        ROOT / "diagnostics/advice.py",
        ROOT / "diagnostics/convergence.py",
        ROOT / "prereg/environments-68.json",
        ROOT / "investigations/ledger.py",
        ROOT / "investigations/wire.py",
        ROOT / "investigations/transport.py",
        ROOT / "src/engrecovery/flow.py",
    ]
    return dict(
        amendment=69,
        study="2b",
        parent=PARENT,
        previous_review=PRIOR,
        previous_nanodollars=PREVIOUS,
        limits_nanodollars=ALLOWED,
        joint_limit_usd=OWNER_MAX / UNIT,
        model=MODEL,
        effort=EFFORT,
        assignments=manifest(),
        files={str(p.relative_to(ROOT)): registered.sha(p) for p in sorted(files)},
    )


def check() -> str:
    return registered.verify_index(INDEX, inventory())


def verify() -> Row:
    previous = {hashed(p.case().inputs) for stage in COUNTS for p in problems(stage) if p.domain == "flow"}
    seen = set(previous)
    out = {}
    for stage in COUNTS:
        n: Counter[str] = Counter()
        errors = []
        for c in systems(stage):
            for x in (c.x, c.alternate):
                if hashed(x) in seen:
                    raise ValueError("reused input")
                seen.add(hashed(x))
            paths = {change: assess(c, change) for change in OPTIONS}
            original = paths["keep"]
            if original["valid"] != (c.stratum == "adequate"):
                raise ValueError("initial assessment differs")
            if abs(original["transfer"]["truth"] / original["base"]["truth"] - 1) < 0.05:
                raise ValueError("unseen input lacks a substantial change")
            n["within_limit"] += original["base"]["truth"] <= c.limit
            n["decisions_reversed"] += (original["measurement"]["primary"] <= c.limit) != (original["base"]["truth"] <= c.limit)
            for change, r in paths.items():
                if r["valid"] != (c.stratum == "adequate" or change == NEED[c.stratum]):
                    raise ValueError("intervention credit is ambiguous")
                if change == "repeat" and any(r[k] != original[k] for k in ("visible_hash", "alternate_hash")):
                    raise ValueError("repeat changed trajectory")
                attempts = [original] if change == "keep" else [original, r]
                views = [display(c, arm, attempts) for arm in ARMS]
                blind = deepcopy(views)
                for v in blind:
                    if c.key in canonical(v) or set(v) & {"arm", "stratum", "truth", "alternate", "valid", "audit", "key"}:
                        raise ValueError("hidden information in public prompt")
                    v["calls"][0]["recommendations"] = []
                if len({canonical(request(v)) for v in blind}) != 1:
                    raise ValueError("three tasks differ beyond the optional list")
                if change == "keep":
                    a, b = [v["calls"][0]["recommendations"] for v in views[1:]]
                    n["changed_list"] += a != b
                    n["order_only"] += a != b and sorted(a) == sorted(b)
                n["grid_checks"] += 4
                errors.append(r["deviation"])
        if stage == "main":
            for stratum in STRATA:
                if {c.order for c in systems(stage) if c.stratum == stratum} != set(ORDERS):
                    raise ValueError("unbalanced treatment order")
        if n["within_limit"] * 2 != len(systems(stage)):
            raise ValueError("unbalanced decisions")
        out[stage] = dict(n, systems=len(systems(stage)), sessions=3 * len(systems(stage)), max_relative_discrepancy=max(errors))
    return out
