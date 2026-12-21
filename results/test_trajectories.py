from __future__ import annotations

import pytest

from .trajectories import aggregate, failed_calls, material, transition, window

P = (1e-6, 0.001, 0.0, 0.0)
START = dict(seq=1, turn=1, material=P, end=0.25, curve=1.1, window=15.0)
A = dict(seq=2, turn=3, material=P, end=1.0, curve=0.9, window=0.5)
B = dict(seq=3, turn=3, material=P, end=1.0, curve=0.5, window=0.5)


def test_later_clear_pair_on_the_same_inputs_after_both_problems():
    r = transition([START, A, B], (2, 3))
    assert r["corrected_window"] and r["corrected_curve"] and r["later_both_clear"]
    total = aggregate([r, r])
    assert total["later_both_clear"] == total["runs"] == 2


def test_simultaneous_or_different_experiments_do_not_establish_a_later_change():
    for modified in (START | dict(turn=3), START | dict(material=(1e-5, *P[1:]))):
        assert not transition([modified, A, B], (2, 3))["earlier_suspect"]
    assert not transition([START, A | dict(turn=1), B], (2, 3))["earlier_suspect"]


def test_one_bad_curve_invalidates_the_pair_but_keeping_separate_measures():
    r = transition([START, A, B | dict(curve=1.1)], (2, 3))
    assert r["corrected_window"] and not r["later_both_clear"] and not r["corrected_curve"]
    assert transition([START, A, B | dict(curve=1.0)], (2, 3))["later_both_clear"]


def test_incompatible_citations_remain_unassessed():
    for pair in (None, (2, 2), (2, 33), (2, 3)):
        assert not transition([START, A, B | dict(end=2.0)], pair)["cited_compatible"]


def test_physical_parameters_and_insulated_threshold():
    assert material(dict(args=dict(alpha_m2_s=P[0], thickness_m=P[1]))) == P
    early, late = window(P, 0.3), window(P, 1.0)
    assert early is not None and late is not None and early > 1 > late


def test_window_uses_subthreshold_replay_on_an_extremely_short_record():
    value = window((8.7903e-6, 0.0024379, 3.8e-5, 0.0), 0.0008)
    assert value is not None and value == pytest.approx(100 * (1 - 0.00079740239649 / 0.09385544368), abs=1e-7)


def test_simulator_errors_and_injected_outages_have_different_denominators():
    err = dict(tool="simulate_explicit", status="error")
    ok = err | dict(status="ok")
    log = [err, err | dict(status="unavailable"), dict(tool="fit_adiabatic", status="error"), ok, ok]
    record = dict(evidence=dict(curve_flag=False, window_flag=False), passed=True, source="refinement")
    totals = failed_calls(log, [1, 2, 2, 3, 3], (4, 5), record)
    assert totals["simulator_errors"] == totals["simulator_outages"] == 1
    assert totals["pass_after_error"] and not totals["strict_after_error"]
    assert failed_calls(log, [1, 2, 2, 3, 3], (4, 5), record | dict(source="both"))["strict_after_error"]
    assert not failed_calls(log, [1, 1, 1, 1, 2], (4, 5), record)["pair_after_error"]
    assert not failed_calls(log, [1, 2, 2, 3, 3], (4, 5), record | dict(evidence=None))["clear_after_error"]


def test_unknown_status_must_be_investigated():
    with pytest.raises(ValueError, match="status"):
        failed_calls([dict(tool="simulate_implicit", status="unknown")], [1], None, {})
