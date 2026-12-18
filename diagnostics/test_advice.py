from __future__ import annotations

import math
from typing import Any

import pytest

from .advice import suggest
from .validation import Evaluated, follow, settings

X = dict(days=1.0, injection_m3_day=100.0, withdrawal_m3_day=100.0)


def flow(gap: float = 0.0, delta: float = 0.0, loss: float = 0.0) -> dict[str, Any]:
    data = dict(storage_change_m3=[0.0] * 5 + [-delta, delta + loss], face_volume_m3=[100.0] * 6)
    return dict(primary=10 * (1 + gap), check=10, readings=dict(primary=data, check=data))


def heat(rise: float, drop: float = 0.0, gap: float = 0.0) -> dict[str, Any]:
    q = dict(end_rise=rise, peak=rise + drop, largest_drop=drop)
    return dict(primary=0.1 * (1 + gap), check=0.1, readings=dict(primary=q, check=q))


def test_disagreement_precedes_a_local_schedule_hypothesis():
    r = suggest("flow", X, flow(0.04, 15))
    assert r.actions == ("refine", "rebuild")
    assert r.observations["local"] == 0.15 and r.observations["total"] == 0.0
    assert suggest("flow", X, flow(0.04)).actions == ("refine",)
    assert suggest("flow", X, flow(0.0002, 15)).actions == ("rebuild",)


def test_field_error_is_not_cancelled_by_an_interior_flux():
    assert suggest("flow", X, flow(0.04, 0.0, 12)).actions == ("rebuild", "refine")
    assert suggest("flow", X, flow(0.0001, 0.0, 12)).actions == ("rebuild",)


def test_new_balance_tolerances_are_inclusive():
    assert not suggest("flow", X, flow(delta=1)).actions
    assert not suggest("flow", X, flow(loss=0.25)).actions
    assert suggest("flow", X, flow(delta=1.01)).actions == ("rebuild",)
    assert suggest("flow", X, flow(loss=0.26)).actions == ("rebuild",)
    assert suggest("flow", X, flow(loss=0.1), order_only=True).actions == ("rebuild",)
    assert not suggest("flow", X, flow(loss=0.1)).actions


def test_stability_precedes_duration_but_a_smooth_short_rise_needs_time():
    assert suggest("heat", {}, heat(0.93, 0.02, 0.015)).actions == ("refine", "extend")
    assert suggest("heat", {}, heat(0.93, 0.0, 0.015)).actions == ("extend", "refine")
    assert suggest("heat", {}, heat(0.93)).actions == ("extend",)
    assert suggest("heat", {}, heat(0.999, 0, 0.02)).actions == ("refine",)
    assert not suggest("heat", {}, heat(0.99, 0.005)).actions
    assert suggest("heat", {}, heat(0.992), order_only=True).actions == ("extend",)


def test_a_changed_label_or_reference_cannot_change_advice():
    one = flow(0.04, 15)
    assert suggest("flow", X, one) == suggest("flow", X | dict(condition="clean"), one | dict(label="valid", reference=15))


@pytest.mark.parametrize("value", [None, {}, {"primary": True}, heat(0.9, -0.03), heat(math.nan), flow() | dict(check=0)])
def test_missing_or_invalid_measurements_never_result_in_a_quiet_warning(value: Any):
    with pytest.raises(ValueError):
        suggest("heat", {}, value)


def test_malformed_flux_table_and_unknown_domain():
    values = flow()
    values["readings"]["check"]["face_volume_m3"] = [1.0] * 5
    with pytest.raises(ValueError):
        suggest("flow", X, values)
    with pytest.raises(ValueError):
        suggest("flow", X | dict(days=-1), flow())
    with pytest.raises(ValueError):
        suggest("anything", X, flow())


def test_evaluate_untried_actions_and_recheck_after_each_change():
    order = ("refine", "rebuild")
    paths = {s: Evaluated(len(s) == 2, {"test": order}, str(sorted(s)), {}, 2) for s in settings("flow")}
    result = follow(paths, "test")
    assert result["changes"] == 2 and result["recovered"] and not result["first_restored"]
    paths[frozenset({"refine"})] = Evaluated(True, {"test": ()}, "ok", {}, 2)
    again = follow(paths, "test")
    assert again["changes"] == 1 and again["first_restored"] and again["adequate"]
