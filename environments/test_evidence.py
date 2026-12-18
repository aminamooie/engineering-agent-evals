"""Physics, information parity, fabricated evidence and crossed decisions."""

from __future__ import annotations

from collections import Counter
from copy import deepcopy

import pytest
from investigations import wire

from engrecovery.session import canonical

from . import independent, isolation, physics, registration, scripted
from .cases import ARMS, ORDERS, Job, Problem, problems, schedule, shadow, supplied
from .experiment import grade, initial, inputs, score_trace, view


def test_all_paths_agree_and_opportunities_include_real_harms() -> None:
    checks = registration.verify()
    assert (checks["pilot"]["limit_reversals"], checks["pilot"]["sessions"]) == (2, 18)
    m = checks["main"]
    assert (m["systems"], m["sessions"], m["warnings"], m["sound_warning"], m["competing"]) == (36, 108, 30, 6, 9)
    assert (m["limit_reversals"], m["within_limit"], m["sound"]) == (12, 18, 12)
    assert m["max_reference_difference"] < 1e-9
    assert sum(s["engineering_pairs"] + s["python_control_pairs"] for s in checks.values()) == 420


def test_arm_rotation_balance_and_independent_samples() -> None:
    rows = problems("pilot") + problems("main")
    assert len({p.key for p in rows}) == 42
    for i in range(6):
        block = [p for p in problems("main") if p.stratum == i]
        assert Counter(p.order for p in block) == Counter(ORDERS)
        assert sum(physics.reference_value(p.domain, p.case().inputs) <= p.case().limit for p in block) == 3
    assert {job.arm for job in schedule("pilot")} == set(ARMS)
    for args in (("pilot", 0, 1), ("main", 6, 1), ("main", 0, 6), ("main", -1, 4)):
        with pytest.raises(ValueError):
            Problem(*args)
    with pytest.raises(ValueError):
        Job(rows[0], "unregistered")
    with pytest.raises(ValueError):
        problems("development")


def test_identical_handoff_unknown_condition_and_no_hidden_evidence() -> None:
    p = Problem("pilot", 5, 0)
    start = initial(p)
    screens = [view(Job(p, a), [start]) for a in ARMS]
    a, b, c = screens
    assert c["calls"][0]["recommendations"] == ["rebuild"]
    assert p.condition not in canonical(a) and not a["calls"][0]["recommendations"]
    for obs in screens:
        assert str(shadow(p)["withdrawal_m3_day"]) not in canonical(obs)
        assert not set(obs) & {"reference", "truth", "status", "key", "domain", "condition", "transfer", "arm"}
        assert "tests" not in obs["calls"][0]
        assert p.key not in canonical(wire.request(obs))
    assert a["calls"] == b["calls"]
    assert wire.response_schema(b) == wire.response_schema(c)
    c["calls"][0]["recommendations"] = []
    assert wire.request(b) == wire.request(c)
    b["calls"][0]["primary"] = 99
    assert start["measurement"]["primary"] != 99


@pytest.mark.parametrize("domain,cell", [("heat", 1), ("flow", 5)])
def test_offline_program_passes_both_inputs_and_copying_visible_result_fails(domain: str, cell: int) -> None:
    p = Problem("pilot", cell, 0)
    code = scripted.source(domain)
    receipt = scripted.fixture(code, inputs(p, False))
    base = isolation.unpack(receipt)
    extra = isolation.unpack(scripted.fixture(code, inputs(p, True)))
    good = score_trace(p, base, extra, {"action": "python", "code": code})
    assert good["sound"] and good["valid"]
    copied = score_trace(p, base, base, {})
    assert copied["sound"] and not copied["valid"]
    assert not score_trace(p, base, None, {})["valid"]
    report = dict(action="submit", call=2, value=good["measurement"]["primary"], within_limit=good["base"]["truth"] <= p.case().limit)
    result = grade(p, [initial(p), good], report)
    assert result["recovered"] and result["first_repair"] and result["success"]
    assert grade(p, [initial(p), copied], report)["transfer_lost"]
    assert not grade(p, [initial(p), copied], report)["success"]
    for altered in (dict(call=1), dict(value=good["measurement"]["check"]), dict(within_limit=not report["within_limit"]), dict(call=True)):
        if altered.get("value") == report["value"]:
            continue
        assert not grade(p, [initial(p), good], report | altered)["success"]


@pytest.mark.parametrize("i", [0, 3])
def test_changing_sound_evidence_is_counted_separately(i: int) -> None:
    p = Problem("pilot", i, 0)
    a = initial(p)
    ok = grade(
        p, [a, a], dict(action="submit", call=2, value=a["measurement"]["primary"], within_limit=a["base"]["truth"] <= p.case().limit)
    )
    assert ok["success"] and ok["unnecessary"] == 1 and not ok["recovered"]
    assert grade(p, [a], {})["spoiled"]


@pytest.mark.parametrize("i", [1, 5])
def test_correct_threshold_needs_physical_evidence(i: int) -> None:
    p = Problem("pilot", i, 0)
    original = initial(p)
    correct = original["base"]["truth"] <= p.case().limit
    grade_only = grade(p, [original], dict(action="submit", call=1, value=original["measurement"]["primary"], within_limit=correct))
    assert grade_only["decision"] and not grade_only["success"] and grade_only["unsupported_correct"]
    x = p.case().inputs
    packet = supplied(p)
    changed = deepcopy(packet)
    if i == 1:
        changed["grids"][0][1][4] += 1.0
    else:
        changed["grids"][0][1][-1][-1] -= 1
    with pytest.raises(ValueError):
        independent.compare(p.domain, x, changed, original["base"], original["measurement"])


@pytest.mark.parametrize("i", [2, 4])
def test_validation_does_not_trust_supplied_values(i: int) -> None:
    p = Problem("pilot", i, 0)
    x = p.case().inputs
    for v in (None, True, [], "0", float("nan"), float("inf"), 10**180):
        t = supplied(p)
        t["grids"][0][1][0] = v
        with pytest.raises(ValueError):
            physics.audit(p.domain, x, t)
    with pytest.raises(ValueError):
        physics.audit(p.domain, x, {"grids": []})
    with pytest.raises(ValueError):
        physics.crossing(__import__("numpy").zeros(3), 1.0)
    with pytest.raises(ValueError):
        supplied(p, frozenset(["unknown"]))
