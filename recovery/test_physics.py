"""Independent checks of the actual calculations, including counterexamples."""

from __future__ import annotations

import json
import math
from copy import deepcopy
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from engrecovery import Case, cases
from engrecovery.contracts import Row
from engrecovery.flash import full_rise
from engrecovery.flow import Reservoir
from engrecovery.thermal import Thermal

from .history import source, targets

HERE = Path(__file__).resolve().parent
CATALOG = {case.key[5:-2]: case for case in cases()}


def test_closed_two_block_limit_against_exact_drawdown():
    # C dp/dt = Q - 2 T p under equal and opposite rates. Geometry reduces by symmetry.
    inputs = dict(
        storage_m3_per_bar=[20.0, 20.0], conductance_m3_per_day_bar=[8.0], injection_m3_day=100.0, withdrawal_m3_day=100.0, days=2.0
    )
    c = Case("two", "flow", "clean", inputs, 10)
    d = Reservoir()
    pair = d.solve(c, inputs, frozenset())
    grade = d.assess(inputs, pair)
    expected = 100 / 16 * (1 - math.exp(-16 * 2 / 20))
    assert grade.truth == pytest.approx(expected, abs=1e-12)
    assert abs(pair.check - expected) < abs(pair.primary - expected) < 0.01 * expected
    for trace in pair.traces:
        assert np.max(np.abs(np.sum(trace.pressure, axis=1))) < 1e-10


def test_corrected_net_withdrawal_balances_storage_without_source_cancellation():
    d = Reservoir()
    c = CATALOG["flow-correction"]
    p = d.solve(c, c.current, frozenset())
    for trace in p.traces:
        storage = trace.pressure[-1] @ c.current["storage_m3_per_bar"]
        assert storage == pytest.approx(c.current["days"] * (c.current["injection_m3_day"] - c.current["withdrawal_m3_day"]))
    assert d.assess(c.current, p).reliable and not d.advise(p.visible())


def test_equal_and_opposite_flux_edits_cancel_in_displayed_totals_but_fail_per_step():
    d = Reservoir()
    c = CATALOG["flow-clean"]
    pair = d.solve(c, c.current, frozenset())
    broken = deepcopy(pair)
    broken.traces[1].flux[3, 2] += 12
    broken.traces[1].flux[4, 2] -= 12
    assert broken.visible() == pair.visible()
    a = d.assess(c.current, broken)
    assert a.tests["field_balance"] and not a.tests["cell_balance"] and not a.tests["face_flux"]


def test_well_rebuild_and_refinement_address_different_problems():
    d = Reservoir()
    for condition, fix, wrong in [("misplaced", "rebuild", "refine"), ("coarse", "refine", "rebuild")]:
        c = CATALOG["flow-" + condition]
        bad = d.solve(c, c.inputs, frozenset([wrong]))
        assert not d.assess(c.inputs, bad).reliable
        good = d.solve(c, c.inputs, frozenset([fix]))
        assert d.assess(c.inputs, good).reliable
        assert d.advise(bad.visible()) == [fix] and not d.advise(good.visible())


def test_shape_alone_cannot_clear_a_short_interval():
    c = CATALOG["heat-both"]
    d = Thermal()
    first = d.solve(c, c.inputs, frozenset())
    second = d.solve(c, c.inputs, frozenset(["refine"]))
    final = d.solve(c, c.inputs, frozenset(["extend", "refine"]))
    assert not d.assess(c.inputs, first).tests["waveform"]
    grade = d.assess(c.inputs, second)
    assert grade.tests["waveform"] and not grade.tests["duration"]
    assert d.advise(second.visible()) == ["extend"]
    assert d.assess(c.inputs, final).reliable and not d.advise(final.visible())


def test_oscillation_with_accurate_timing_requires_review():
    c = CATALOG["heat-oscillation"]
    d = Thermal()
    grade = d.assess(c.inputs, d.solve(c, c.inputs, frozenset()))
    assert grade.tests["timing"] and not grade.tests["waveform"]


def test_zero_pulse_agrees_with_dimensionless_half_rise_constant():
    short, full = targets(1e-6, 0.001, 0, 0, 0.35)
    assert full == pytest.approx(0.13878529704272, abs=2e-12)
    assert short < full * 0.99


def test_thermal_scaling_is_quadratic_in_length():
    c = CATALOG["heat-clean"]
    d = Thermal()
    adjusted = replace(
        c,
        inputs=c.inputs | {"thickness_m": 2 * c.inputs["thickness_m"], "end_s": 4 * c.inputs["end_s"], "pulse_s": 4 * c.inputs["pulse_s"]},
    )
    a = d.solve(c, c.inputs, frozenset())
    b = d.solve(adjusted, adjusted.inputs, frozenset())
    assert b.primary == pytest.approx(4 * a.primary)
    assert d.assess(adjusted.inputs, b).truth == pytest.approx(4 * d.assess(c.inputs, a).truth)


def specimen() -> Row:
    return json.loads((HERE / "short-pair.json").read_text())


def test_retrospective_extension_is_explicit_bounded_and_preserves_request():
    request = specimen()
    before = deepcopy(request)
    r = full_rise(request)
    assert r["status"] == "recalculated" and r["durations_s"] == [0.6, 1.2]
    assert r["result"]["confirmation"]["t_half_s"] == pytest.approx(0.19641836, rel=0.001)
    assert request == before
    for field in ["confirmation", "refinement"]:
        request[field]["t_end_s"] = 1.2
    assert full_rise(request)["status"] == "unchanged"


@pytest.mark.parametrize(
    "bad", [None, [], {}, {"allow_extension": False}, {"allow_extension": 1}, {"another": 2}, {"confirmation": {"bi": 0.2}}]
)
def test_cannot_change_the_window_without_permission_or_on_a_cooling_run(bad):
    r = full_rise(specimen() | bad if bad else bad)
    assert r["status"] == "invalid" and "result" not in r


def test_step_limit_withholds_the_value_instead_of_disclosing_a_bad_window():
    item = specimen()
    for role, step in [("confirmation", 0.00004), ("refinement", 0.000011)]:
        item[role]["dt_s"] = step
    r = full_rise(item)
    assert r["status"] == "withheld" and "result" not in r and r["steps"] > 0


@pytest.mark.parametrize(("field", "expected"), [(1, "confirmation"), (2, "refinement"), (3, "neither")])
def test_tolerance_and_value_source_have_distinct_meanings(field: int, expected: str):
    assert source(field, 1, 2) == expected
    assert source(2, 2, 2) == "both"


@pytest.mark.parametrize("key", ["heat-clean", "flow-clean"])
def test_both_displayed_values_have_to_come_from_the_actual_histories(key: str):
    c = CATALOG[key]
    d = Thermal() if c.domain == "heat" else Reservoir()
    pair = d.solve(c, c.current, frozenset())
    assert d.assess(c.current, pair).reliable
    for field in ("primary", "check"):
        shifted = replace(pair, **{field: getattr(pair, field) * 1.000001})
        audit = d.assess(c.current, shifted)
        assert not audit.reliable and not audit.tests["trace_values"]


def test_invalid_start_and_incomplete_or_nonfinite_histories_are_rejected():
    c = CATALOG["flow-clean"]
    d = Reservoir()
    pair = d.solve(c, c.current, frozenset())
    for offset, value in [(0, 0.1), (1, math.nan)]:
        other = deepcopy(pair)
        other.traces[1].pressure[offset, 2] = value
        with pytest.raises(ValueError, match="history"):
            d.assess(c.current, other)
    h = CATALOG["heat-clean"]
    heat = Thermal()
    p = heat.solve(h, h.current, frozenset())
    p.traces[0].fo[-1] += 0.05
    with pytest.raises(ValueError, match="clock"):
        heat.assess(h.current, p)
