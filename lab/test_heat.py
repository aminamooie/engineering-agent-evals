"""Distinguish what the model returned from what a later numerical check found."""

from __future__ import annotations

import copy
import json

import pytest

from . import heat, lessons


def test_registered_sample_and_citations_separate_an_actual_repair_from_the_later_control():
    before, after = (heat.call("S-122", i) for i in (7, 9))
    assert not before["cited"] and after["cited"]
    assert after["inputs"] == {**before["inputs"], "dt_s": 4.95e-5}
    old, new = map(heat.reconstruct, (before, after))
    assert (len(old.times), len(new.times)) == (2019, 4042)
    assert (round(old.error_pct, 5), round(new.error_pct, 5)) == (99.60526, 0.08146)
    assert round(1000 * (old.half - new.half), 3) == 0.181
    assert all(heat.call("S-136", i)["cited"] for i in (9, 10))


def test_time_slider_uses_physics_at_each_true_step_including_the_last_partial_step():
    source = lessons.original_call()
    x = source["inputs"]
    series: dict = {}
    lessons.flash_trace(source, series)
    reference = series["reference"]
    assert len(reference) == len(series["split"]) == len(series["original"]) == series["steps"] + 1
    assert reference[0] == reference[1] == 0
    assert reference[586] == 0.022277577
    assert (series["steps"] - 1) * series["dt"] < series["end"] < series["steps"] * series["dt"]
    inputs = dict(x, diffusivity_m2_s=x["alpha_m2_s"])
    for i in [586, 1776, 1777, 5504, series["steps"]]:
        time = min(i * series["dt"], series["end"])
        assert reference[i] == pytest.approx(lessons.slab(inputs, time), abs=6e-10)
    assert series["split_error_pct"] == pytest.approx(0.037564, abs=1e-6)
    assert series["record"]["max_error_pct"] == pytest.approx(37.820802, abs=1e-6)
    js = (lessons.ROOT / "lab/data/trace-data.js").read_text()
    assert json.loads(js.partition("=")[2].strip()[:-1])["reference"] == reference


@pytest.mark.parametrize("replacement", [{"n_cells": 0}, {"dt_s": 0.1}, {"thickness_m": 0}, {"alpha_m2_s": -1}, {"pulse_s": 2.0}])
def test_wrong_grid_or_material_rejected_before_solving(replacement):
    sample = heat.call("S-122", 7)
    sample["inputs"].update(replacement)
    with pytest.raises(ValueError, match=r"thermal grid|material"):
        heat.reconstruct(sample)


def test_a_matching_peak_cannot_hide_a_wrong_time_or_an_incomplete_history():
    sample = heat.call("S-122", 7)
    results = sample["result"]
    run = heat.reconstruct(sample)
    with pytest.raises(ValueError, match="outside interval"):
        run.sample(run.times[-1] + 0.1)
    assert run.sample(0.0) == 0 and run.sample(run.times[-1]) == pytest.approx(run.rise[-1])
    with pytest.raises(ValueError, match="crossing time"):
        heat.check_visible(run, {**results, "t_half_s": 0.05})
    short = copy.deepcopy(results)
    short["curve"]["rise"].pop()
    with pytest.raises(ValueError, match="reported times"):
        heat.check_visible(run, short)


def test_short_pulse_reference_rejects_the_wrong_regime():
    with pytest.raises(ValueError, match="short pulses only"):
        heat.rear(1.0, 2.0, 0.01)
