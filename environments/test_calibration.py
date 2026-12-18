"""Preserve the first six live systems and require exactly seven pressure columns."""

from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path

import numpy as np
import pytest
from recovery.paired import hashed

from engrecovery.session import canonical

from . import calibration as c
from . import isolation, scripted
from .cases import Job, Problem, problems, schedule
from .experiment import OUTPUT, PYTHON, inputs, view


def test_old_and_new_pilot_assignments_are_disjoint_and_in_the_original_order() -> None:
    old = problems("pilot")[:6]
    new = problems("pilot")[6:]
    assert hashed([p.spec() for p in old]) == "2d427b2459343fa14b949f19eff89859bbce3bab3705040e40ad3d116418992d"
    assert hashed([p.spec() for p in new]) == "044c8c8e70145dad66d598587b26ef80a5c5ea29e8093c6a7c372156a7bf5799"
    assert hashed([p.spec() for p in problems("main")]) == "87190992183ebae4e3f4b46171aeafac07760af73f2722206e1479d91463a84b"
    assert {p.i for p in old} == {0} and {p.i for p in new} == {1}


def test_explicit_rows_only_where_applicable() -> None:
    for j in schedule("pilot") + schedule("main"):
        p = j.problem
        if j.arm != "python":
            continue
        contract = view(j, [])["available"]["python"]
        if p.domain == "heat" or (p.stage == "pilot" and p.i == 0):
            assert contract == PYTHON + OUTPUT[p.domain]
        else:
            assert "Do not include a time column." in contract and "exactly 7 columns" in contract
            assert "time first" not in contract
            assert view(Job(p, "tools"), [])["calls"] == view(j, [])["calls"]


def test_clock_is_diagnostic_only_and_must_match_all_rows_of_both_inputs() -> None:
    p = Problem("pilot", 5, 0)
    original = []
    with_time = []
    for hidden in (False, True):
        r = scripted.fixture(scripted.source("flow"), inputs(p, hidden))
        original.append(r)
        copy = deepcopy(r)
        result = isolation.unpack(copy)
        days = result["grids"][0][0]
        for end, v in result["grids"]:
            assert end == days
            for row, t in zip(v, np.linspace(0, days, len(v)), strict=True):
                row.insert(0, float(t))
        initial = deepcopy(result)
        plain = c.strip_clock(result, days)
        assert result == initial and plain == isolation.unpack(r)
        assert c.strip_clock(r, days) is None
        assert c.strip_clock(result, days * 2) is None
        assert plain is not None and c.strip_clock(plain, days) is None
        copy["process"]["stdout"] = isolation.MARKER + "\n" + canonical(result) + "\n"
        with_time.append(copy)
        result["grids"][0][1][1][0] += 1.0e-6
        assert c.strip_clock(result, days) is None
    a = dict(error="wrong shape", executions=with_time)
    after = dict(executions=original)
    result = c.time_column(p, a, after)
    assert result and result["valid_without_clock"] and result["exact_retry_both"]
    assert c.time_column(p, dict(executions=with_time), after) is None
    assert c.time_column(p, dict(error="x", executions=with_time[:1] + original[1:]), after) is None
    assert c.time_column(Problem("pilot", 0, 0), a, after) is None


def test_only_the_original_fully_certified_prefix_can_continue(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    proof = tmp_path / "history.json"
    events = [dict(x=1)]
    records = [dict(r=1)]
    messages = [dict(m=1)]
    original = dict(z=1)
    packet = dict(registration=c.STUDY, records=records, messages=messages)
    with pytest.raises(ValueError, match="original pilot ledger"):
        c.require_history(events, proof)
    with pytest.raises(ValueError, match="original choices"):
        c.require_prefix(packet)
    monkeypatch.setattr(
        c,
        "FIRST",
        dict(
            events=1,
            events_sha256=hashed(events),
            sessions=1,
            calls=1,
            executions_sha256=hashed(original),
            messages_sha256=hashed(messages),
            records_sha256=hashed(records),
        ),
    )
    with pytest.raises(ValueError, match="execution review"):
        c.require_history(events, proof)
    proof.write_text(json.dumps(original))
    c.require_history([*events, dict(x=2)], proof)
    c.require_prefix(packet | dict(records=[*records, dict(r=2)]))
    with pytest.raises(ValueError, match="original choices"):
        c.require_prefix(packet | dict(messages=[]))
    proof.write_text("{}")
    with pytest.raises(ValueError, match="execution review"):
        c.require_history(events, proof)
