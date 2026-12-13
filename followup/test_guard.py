"""Focused tests for an offline policy. No credentials or provider calls involved."""

from dataclasses import replace

import pytest

from checked_flash.guard import guarded, screen, solve

from .compare import EXAMPLE, Case, compare, records, stress, summary

SAMPLE = {"alpha_m2_s": 1e-6, "thickness_m": 0.001, "n_cells": 16, "t_end_s": 0.6}


def test_screen_reads_only_reported_values_and_requires_finite_samples():
    assert not screen(1.005, [0.0] + [1.0] * 40)
    assert screen(1.006, [0.0] * 41) == ("overshoot",)
    assert screen(1, [0] + [1] * 39 + [0.994]) == ("fall",)
    assert screen(1, [-0.006] + [0] * 40) == ("negative",)
    for data in ([0.0] * 40, [float("nan")] * 41, [True] * 41):
        with pytest.raises(ValueError):
            screen(1, data)


@pytest.mark.parametrize("override", [{"bi": 0.001}, {"dt_s": 1}, {"t_end_s": 30}, {"n_cells": True}, {"alpha_m2_s": 0}, {"dt_s": 1e-10}])
def test_does_not_apply_an_insulated_rise_test_to_a_cooling_or_invalid_problem(override):
    with pytest.raises(ValueError):
        solve(SAMPLE | override)


def test_retry_changes_only_time_step_and_never_overwrites_the_request():
    args = SAMPLE | {"pulse_s": 0.001}
    seen = []

    def recording(a):
        seen.append(dict(a))
        return solve(a)

    d = guarded(args, solver=recording)
    assert len(seen) == 2 and seen[0] == args and seen[1] == args | {"dt_s": d.first.dt / 2}
    assert d.selected is d.retry and d.retry is not None
    assert d.first.pulse_fo == d.retry.pulse_fo and d.first.run.fo[-1] == d.retry.run.fo[-1]
    assert d.first.n_cells == d.retry.n_cells
    assert guarded(seen[1]).retry is None


def test_no_second_retry_and_no_silent_fallback():
    bad = solve(SAMPLE)
    calls = []

    def stuck(a):
        calls.append(a)
        return bad

    d = guarded(SAMPLE, solver=stuck)
    assert len(calls) == 2 and d.selected is None and d.refusal == "retry still flagged"


def test_underresolved_refinement_is_recovered_but_companion_would_exceed_cap():
    cases, inventory = records()
    assert inventory == {"runs": 160, "included": 129, "with_heat_loss": 48, "unsuccessful_explicit": 1}
    selected = [c for c in cases if c.name == EXAMPLE and c.cited]
    assert [x.seq for x in selected] == [9, 10]
    rows = [compare(c)[0] for c in selected]
    assert rows[0]["decision"].startswith("retry unavailable") and rows[0]["after_usable"] == 0
    assert rows[1]["initial_peak"] == 1.378 and rows[1]["decision"] == "retry"
    assert rows[1]["initial_half_s"] == 0.22655 and rows[1]["retry_half_s"] == 0.22656
    assert summary(rows)["improved"] == 1 and summary(rows)["withheld"] == 1


def test_grid_is_crossed_and_a_missed_bad_result_stays_visible():
    grid = list(stress())
    assert len(grid) == len({c.name for c in grid}) == 128
    case = next(c for c in grid if c.name == "n16-r0.495-pulse1.5")
    row, _ = compare(case)
    assert row["decision"] == "keep" and summary([row])["missed"] == 1
    with pytest.raises(ValueError, match="replay field"):
        compare(replace(Case("changed", 1, SAMPLE), original={"peak_rise": 42.0}))
