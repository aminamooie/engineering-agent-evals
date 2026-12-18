from __future__ import annotations

import math

import pytest

from . import plateau, plateau_check, plateau_demo
from .advice import Row


def packet(peak: float, power: float = 2.0) -> Row:
    return {"grids": [[1.0, [peak * (i / n) ** power for i in range(n + 1)]] for n in (128, 256)]}


def test_crossing_interpolates_the_first_upward_intersection():
    assert plateau.first_crossing([0, 0.8, 0.4, 0.7], 3, 0.6) == pytest.approx(0.75)
    assert plateau.first_crossing([0, 0.25, 0.5, 0.5], 3, 0.5) == 2
    assert plateau.first_crossing([0, 0.4], 1, 0.5) is None
    with pytest.raises(ValueError):
        plateau.first_crossing([0.6, 0.7], 1, 0.5)


def test_equal_peaks_can_have_different_timing_errors():
    curved = plateau.review(packet(0.985))
    linear = plateau.review(packet(0.985, 1.0))
    assert curved.actions == () and curved.observations["observed_shift"] < 0.01
    assert linear.actions == ("extend",) and linear.observations["observed_shift"] > 0.01


def test_absent_fixed_crossing_and_instability_keep_their_warnings():
    assert plateau.review(packet(0.42)).actions == ("extend",)
    steady = packet(0.985)
    for _, curve in steady["grids"]:
        curve[-2] = 1.015
    assert plateau.review(steady).actions[0] == "refine"


def test_the_other_grid_can_veto_removing_a_warning():
    observed = packet(0.985)
    observed["grids"][1][0] = 1.04
    assert plateau.review(observed).actions == ("extend", "refine")
    assert not plateau.review(packet(1.0)).actions


@pytest.mark.parametrize("bad", [True, 1e33, math.nan, math.inf, None, "1"])
def test_malformed_data_cannot_silence_an_alarm(bad: object):
    v = packet(0.985)
    v["grids"][0][1][45] = bad
    with pytest.raises(ValueError):
        plateau.review(v)


@pytest.mark.parametrize("bad", [{}, packet(0.985) | dict(grade=True), {"grids": [[1, [0, 0.7]], [1, [0, 0.7]]]}, packet(0)])
def test_missing_grids_or_extra_metadata_are_refused(bad: Row):
    with pytest.raises(ValueError):
        plateau.review(bad)


def test_original_sample_labels_and_separate_seeds():
    assert plateau_check.identity("earlier", 0) == plateau_check.validation.sample_id("heat", 0)
    assert plateau_check.identity("earlier", 0) != plateau_check.identity("fresh", 0)
    for stage, i in (("fresh", 32), ("earlier", -1), ("other", 0)):
        with pytest.raises(ValueError):
            plateau_check.identity(stage, i)


def test_a_missing_variant_cannot_enter_the_table():
    with pytest.raises(ValueError):
        plateau_check.counts([dict(system="unit", condition="clean")])


def test_edited_early_signal_keeps_both_crossings_while_failing_full_history():
    value = plateau_demo.generate()
    rows = value["windows"]
    assert len(rows) == 62
    assert sum(int(w["adequate"]) for w in rows) == 23
    assert all(w["curve_error"] < 0.01 < w["altered_error"] for w in rows)
    example = rows[value["index"]]
    assert example["adequate"] and example["old"] == ["extend"] and not example["new"]
    assert example["altered"] != example["trace"]
    assert example["actual"] < 0.01 and example["measured"] < 0.01 and example["rise"] < 0.99
