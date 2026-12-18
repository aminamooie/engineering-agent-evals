"""Bind every environment, treatment, hidden physical record, and numerical check before enrollment."""

from __future__ import annotations

import json
from collections import Counter
from copy import deepcopy
from pathlib import Path

from investigations import registration as base
from investigations.ledger import LIMITS, OWNER_MAX, UNIT
from investigations.wire import request
from recovery.paired import EFFORT, MODEL, ROOT, hashed

from engrecovery.contracts import Row
from engrecovery.session import canonical

from . import calibration, independent, isolation, physics, scripted
from .analysis import PAIRS
from .cases import ARMS, ORDERS, REPAIR, SCHEMA, SIZES, Job, problems, shadow, supplied
from .experiment import initial, inputs, view

HERE = Path(__file__).resolve().parent
INDEX = HERE / "registry.json"
REVISION = ROOT / "prereg" / "environments-68.json"
MODIFIED = {
    "environments/" + f
    for f in (
        "README.md",
        "cases.py",
        "experiment.py",
        "review.py",
        "calibration.py",
        "registration.py",
        "test_evidence.py",
        "test_runner.py",
        "test_calibration.py",
    )
}


def inventory(prior: str) -> Row:
    files = sorted(
        p for p in HERE.iterdir() if p != INDEX and p.is_file() and (p.suffix in (".py", ".md", ".json", ".csv") or p.name == "Dockerfile")
    )
    return dict(
        schema=SCHEMA,
        shared=prior,
        participant=dict(model=MODEL, effort=EFFORT, thinking="adaptive", output_limit=4096),
        image=isolation.IMAGE,
        contrasts=PAIRS,
        arms=ARMS,
        pilot_usd=LIMITS["2"],
        cumulative_usd=OWNER_MAX / UNIT,
        schedules={
            stage: dict(
                problems=len(problems(stage)),
                ordered_sha256=hashed([p.spec() for p in problems(stage)]),
                max_messages=len(problems(stage)) * len(ARMS) * 3,
            )
            for stage in SIZES
        },
        files={str(p.relative_to(ROOT)): base.sha(p) for p in [*files, ROOT / "followup/container.py"]},
    )


def addendum(prior: str) -> Row:
    first = json.loads(INDEX.read_bytes())
    if base.verify_index(INDEX, first) != calibration.STUDY:
        raise ValueError("unknown initial registration")
    current = json.loads(base.encoded(inventory(prior)))
    left = first.pop("files")
    right = current.pop("files")
    changes = {f for f in set(left) | set(right) if left.get(f) != right.get(f)}
    old = first["schedules"].pop("pilot")
    new = current["schedules"].pop("pilot")
    pilot = problems("pilot")
    n = old["problems"]
    if changes != MODIFIED or first != current or len(pilot) != 2 * n or hashed([p.spec() for p in pilot[:n]]) != old["ordered_sha256"]:
        raise ValueError("unapproved change to the matched study")
    return dict(
        amendment=68,
        original=calibration.STUDY,
        first=calibration.FIRST,
        extended_pilot=new,
        next_six=hashed([p.spec() for p in pilot[n:]]),
        files={f: right[f] for f in sorted(MODIFIED)},
    )


def check_extension(prior: str) -> str:
    if HERE != ROOT / "environments":
        raise ValueError("wrong environment checkout")
    base.verify_index(REVISION, addendum(prior))
    return calibration.STUDY


def verify() -> Row:
    seen = set()
    out = {}
    for stage in SIZES:
        rows = problems(stage)
        count = Counter()
        max_error = 0.0
        for p in rows:
            x = p.case().inputs
            d = p.domain
            for use_shadow in (False, True):
                record = inputs(p, use_shadow)
                key = hashed(record)
                if key in seen:
                    raise ValueError("reused physical system")
                seen.add(key)
                full_x = shadow(p) if use_shadow else x
                controls = scripted.fixture(scripted.source(d), record)
                code_output = isolation.unpack(controls)
                code_audit = physics.audit(d, full_x, code_output)
                if not code_audit["passed"]:
                    raise ValueError("trusted Python control failed")
                max_error = max(max_error, independent.compare(d, full_x, code_output, code_audit))
                count["python_control_pairs"] += 1
                for action in ("accept", *p.lab().changes, "both"):
                    flags = frozenset(p.lab().changes) if action == "both" else frozenset() if action == "accept" else frozenset([action])
                    data = supplied(p, flags, hidden=use_shadow)
                    m = physics.measure(d, full_x, data)
                    a = physics.audit(d, full_x, data)
                    max_error = max(max_error, independent.compare(d, full_x, data, a, m))
                    count["engineering_pairs"] += 1
                    if action == "both":
                        continue
                    needed = REPAIR[p.condition]
                    if (action == needed and not a["passed"]) or (needed != "accept" and action != needed and a["passed"]):
                        raise ValueError("fault or single repair is ambiguous")
            if abs(physics.reference_value(d, shadow(p)) / physics.reference_value(d, x) - 1) < 0.05:
                raise ValueError("hidden input does not change the solution materially")
            starting = initial(p)
            if starting["valid"] != (p.condition == "sound"):
                raise ValueError("wrong status at handoff")
            screens = [view(Job(p, arm), [starting]) for arm in ARMS]
            for s in screens:
                if p.key in canonical(s) or "shadow" in s or "reference" in s:
                    raise ValueError("disclosed case metadata")
            unassisted, tools, advice = deepcopy(screens)
            offered = advice["calls"][0]["recommendations"]
            count["warnings"] += bool(offered)
            count["competing"] += int(len(offered) > 1)
            count["sound_warning"] += bool(offered and p.condition == "sound")
            count["sound"] += p.condition == "sound"
            count["limit_reversals"] += bool(
                (starting["measurement"]["primary"] <= p.case().limit) != (starting["base"]["truth"] <= p.case().limit)
            )
            count["within_limit"] += starting["base"]["truth"] <= p.case().limit
            advice["calls"][0]["recommendations"] = []
            if request(tools) != request(advice):
                raise ValueError("tool alternatives differ beyond advice")
            unassisted.pop("available")
            tools.pop("available")
            if unassisted != tools:
                raise ValueError("the raw assignments differ")
        if stage == "main" and any({p.order for p in rows if p.stratum == i} != set(ORDERS) for i in range(6)):
            raise ValueError("unbalanced order")
        if count["within_limit"] * 2 != len(rows) or not 0 < count["sound_warning"] < count["sound"] or not count["limit_reversals"]:
            raise ValueError("one-sided outcomes, missing negative controls or trivial decision")
        out[stage] = dict(count, systems=len(rows), sessions=len(rows) * len(ARMS), max_reference_difference=max_error)
    return out
