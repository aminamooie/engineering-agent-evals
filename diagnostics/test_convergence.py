from __future__ import annotations

from copy import deepcopy

import pytest

from .__main__ import review, unique
from .convergence import diagnose, residuals
from .recount import recount
from .test_advice import X, flow
from .transfer import key_for


def record(a: float, b: float) -> dict:
    x = flow(delta=a)
    x["readings"]["primary"].update(end=1.0, intervals=64)
    x["readings"]["check"] = flow(delta=b)["readings"]["check"] | dict(end=1.0, intervals=128)
    return x


def test_first_order_residual_has_no_persistent_part():
    r = diagnose(X, record(2, 1))
    assert r.observations["persistent"] == 0
    assert r.actions == ("refine", "rebuild")
    assert residuals(X, record(2, 1)["readings"]["primary"])[-2:] == [-0.02, 0.02]


def test_equal_and_opposite_constant_errors_suggest_rebuilding():
    r = diagnose(X, record(18, 18))
    assert r.observations["change"] == 0
    assert r.actions == ("rebuild",)
    assert not diagnose(X, record(0.2, 0.1)).actions


def test_field_error_is_independent_of_local_trend():
    row = record(2, 1)
    for block in row["readings"].values():
        block["storage_change_m3"][-1] += 0.4
    assert diagnose(X, row).actions[0] == "rebuild"


@pytest.mark.parametrize(("name", "value"), [("intervals", 64), ("intervals", 128.0), ("intervals", True), ("end", 2.0)])
def test_incomparable_or_missing_grids_are_rejected(name: str, value: object):
    row = record(2, 1)
    row["readings"]["check"][name] = value
    with pytest.raises(ValueError):
        diagnose(X, row)
    del row["readings"]["check"][name]
    with pytest.raises(ValueError):
        diagnose(X, row)


def test_cli_uses_only_the_observation_and_leaves_the_original_intact():
    row = dict(domain="flow", physical=X, measurement=record(2, 1))
    before = deepcopy(row)
    result = review(row)
    assert result["original"] == ["rebuild"]
    assert result["revised"]["actions"] == ("rebuild",)
    assert result["current"]["actions"] == ("refine", "rebuild")
    assert row == before
    with pytest.raises(ValueError):
        review(row | dict(fault="coarse"))
    with pytest.raises(ValueError):
        unique([("a", 1), ("a", 2)])


def test_new_reservoirs_are_distinct_from_the_development_set():
    first = {key_for(i, True) for i in range(24)}
    second = {key_for(i, False) for i in range(32)}
    assert len(first) == 24 and len(second) == 32 and first.isdisjoint(second)
    with pytest.raises(ValueError):
        key_for(32, False)


def test_recount_denies_duplicate_arms():
    row = dict(
        domain="flow",
        condition="coarse",
        system="sample",
        policy="test",
        available="refine",
        initial="False",
        offered="refine",
        actions="refine",
        changes="1",
        unchanged="0",
        extra="0",
        first_restored="True",
        adequate="True",
        recovered="True",
        spoiled="False",
        avoidable="False",
        grids_checked="8",
        disagreement=".02",
        local=".08",
        total="0",
        final_rise="",
        peak="",
        drop="",
    )
    assert recount([row], ("test",))["cases"] == 1
    with pytest.raises(ValueError):
        recount([row, row], ("test",))
