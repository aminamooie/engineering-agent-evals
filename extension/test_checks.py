"""Known answers, manipulated copies and interruption paths. All tests run offline."""

from __future__ import annotations

import copy
import gzip
import itertools
import json

import numpy as np
import pytest

from . import audit, curves, effects, models, openings
from .__main__ import stage
from .models import DATA, TRIAL, read


def row() -> TRIAL:
    return read("2c-pilot-sessions.csv")[0]


def test_pilot_is_excluded_from_inference_and_reproduces_grids() -> None:
    result = stage("pilot", audit.verify("pilot"))
    assert result["physics"]["pairs"] == 24 and result["prompts"]["common_screens"] == 4
    assert result["physics"]["max_deviation"] < 1e-9
    assert result["statistics"]["inference"] is None
    assert result["timed"] == 16 and result["programs"] == 6


def test_heat_plateau_and_early_time() -> None:
    r = curves.heat(np.array([0.0, 0.001, 0.15, 4.0]), 0.001)
    assert r[0] == 0 and r[1] < 1e-30 and 0.5 < r[2] < 0.65 and abs(1 - r[3]) < 1e-12
    assert curves.crossing(1e-7, 0.5) == pytest.approx(0.13878534704272, abs=1e-10)


def test_pressure_common_mode_follows_integrated_net_withdrawal() -> None:
    x = dict(
        storage_m3_per_bar=[8.0, 7.0, 9.0, 12.0, 8.0, 7.0, 6.0],
        conductance_m3_per_day_bar=[4.0] * 6,
        days=9.0,
        injection_m3_day=150.0,
        withdrawal_m3_day=155.0,
    )
    p = curves.pressure(x, 64)
    np.testing.assert_allclose(p @ x["storage_m3_per_bar"], np.linspace(0.0, -45.0, 65), rtol=1e-12, atol=1e-10)
    assert p[-1, 0] > 0 > p[-1, 6]


def test_bad_shape_rejected() -> None:
    with pytest.raises(ValueError, match="resolution"):
        curves.inspect({}, dict(grids=[[1, [0]], [1, [1]]]))


def test_mutated_sample_is_detected_even_at_same_final_value(tmp_path) -> None:
    with gzip.open(DATA / "2c-pilot-curves.json.gz", "rt") as f:
        z = json.load(f)
    first = row()
    z["pairs"][first["last_visible_digest"]]["grids"][0][1][3] += 0.1
    with gzip.open(tmp_path / "corrupt.gz", "wt") as f:
        json.dump(z, f)
    with pytest.raises(ValueError, match="fingerprint"):
        curves.audit(tmp_path / "corrupt.gz", read("2c-pilot-sessions.csv"))


def test_hidden_error_alone_rejects_a_supported_submission() -> None:
    a = row()
    a["last_hidden_history"] = "0.012"
    a["last_hidden_passed"] = "0"
    with pytest.raises(ValueError, match="grade"):
        audit.verify_last(a)
    for k in ("supported", "physical", "complete", "first_repair", "recovered"):
        a[k] = "0"
    a.update(transfer_lost="1", unsupported_correct="1")
    audit.verify_last(a)


@pytest.mark.parametrize(("field", "wrong"), [("submitted", "0.0"), ("call", "1"), ("within_limit", "True"), ("cost_nano", "100")])
def test_tampering_with_a_saved_report(field: str, wrong: str) -> None:
    a = row()
    a[field] = wrong
    with pytest.raises(ValueError):
        if field == "cost_nano":
            audit.check_timing(a, read("2c-pilot-messages.csv")[:2])
        else:
            audit.verify_last(a)


def test_equal_verdict_cannot_justify_unnecessary_intervention() -> None:
    a = read("2c-pilot-sessions.csv")[4]
    assert a["initial_ok"] == "1" and a["first"] == "submit"
    a.update(first="python", call="2", changed="1", turns="2")
    with pytest.raises(ValueError, match="grade"):
        audit.verify_last(a)
    a.update(complete="0", extra="1")
    audit.verify_last(a)


def test_clock_discontinuity_removes_only_latency() -> None:
    r = row()
    msgs = read("2c-pilot-messages.csv")[:2]
    r["wall_ns"] = str(int(r["total_ns"]) + 10**9 + 1)
    with pytest.raises(ValueError, match="monotonic"):
        audit.check_timing(r, msgs)
    r.update(clock_flag="True", elapsed_ok="0")
    for m in msgs:
        m["eligible"] = "0"
    audit.check_timing(r, msgs)
    assert audit.seconds(r) == {} and effects.aggregate([r])["complete"] == 1


def test_resume_never_splices_elapsed_times() -> None:
    r = row()
    r.update(resumed="1", elapsed_ok="0")
    msgs = read("2c-pilot-messages.csv")[:2]
    for m in msgs:
        m["eligible"] = "0"
    with pytest.raises(ValueError, match="resumed"):
        audit.check_timing(r, msgs)
    r["decision_ns"] = ""
    audit.check_timing(r, msgs)
    assert audit.seconds(r) == {}


def test_cost_and_message_durations_reconciled() -> None:
    a = row()
    msgs = read("2c-pilot-messages.csv")[:2]
    msgs[0]["model_ns"] = "0"
    with pytest.raises(ValueError, match="latency"):
        audit.check_timing(a, msgs)
    msgs[0]["usd"] = "0"
    with pytest.raises(ValueError, match="price"):
        audit.check_timing(a, msgs)


def test_archive_detects_swapped_advice_on_identical_screens() -> None:
    rr = read("2c-pilot-sessions.csv")
    rr[0]["offered"] = "extend"
    with pytest.raises(ValueError, match="offered"):
        openings.replay("pilot", rr)


def test_suggestion_uses_only_supplied_numbers() -> None:
    with gzip.open(DATA / "2c-pilot-openings.json.gz", "rt") as f:
        packets = json.load(f)
    prompts = [json.loads(q["messages"][0]["content"]) for q in packets.values()]
    a = next(r for r in prompts if r["calls"][0]["recommendations"] == ["refine", "extend"])
    b = copy.deepcopy(a)
    b["calls"][0].pop("recommendations")
    b["limit"] = 0.0
    assert openings.rank(a) == openings.rank(b) == ["refine", "extend"]


@pytest.mark.parametrize("sums", [[0] * 40, [1] * 5, [-2, -2, 0, 2, 1, 0, -1], [1, -2, 1, 2, 1, 1], [-1, 1, 0, 1, -1], [2, -1, 0]])
def test_exact_pair_test_agrees_with_brute_force(sums: list[int]) -> None:
    v = [k for k in sums if k]
    favorable = sum(
        abs(sum(a * b for a, b in zip(v, bits, strict=True))) >= abs(sum(v)) for bits in itertools.product([-1, 1], repeat=len(v))
    )
    assert effects.exact_tail(sums) == favorable / 2 ** len(v)


def test_against_false_certainty_from_five_favorable_blocks() -> None:
    assert effects.exact_tail([1] * 5) == 0.0625
    assert effects.exact_tail([1] * 6) == 0.03125
    with pytest.raises(ValueError):
        effects.exact_tail([3])


def test_fully_crossed_synthetic_result_and_multiplicity_gate() -> None:
    rr = []
    for stratum, n in audit.STRATA.items():
        for i in range(n):
            for arm in audit.TOOLS:
                rr.append(dict(stratum=stratum, index=str(i), arm=arm, repeat="0", complete=str(int(arm != "tools"))))
    result = effects.estimates(rr)
    assert result["advice_difference_points"] == 50
    assert result["delta_range_points"] == [50, 50]
    assert result["two_sided_p"] == 2**-19
    assert result["by_workflow"]["tools"]["passes_gate"]
    assert not result["by_workflow"]["python"]["passes_gate"]
    assert result["interaction_tools_minus_python_points"] == 100
    rr[-1]["repeat"] = "1"
    with pytest.raises(ValueError):
        effects.estimates(rr)


def test_no_estimate_for_partial_or_duplicate_coverage() -> None:
    with pytest.raises(ValueError):
        effects.summary([row()], True)
    with pytest.raises(ValueError):
        effects.paired([row(), row()], [row(), row()])


def test_no_counting_repeats_as_primary_replication() -> None:
    rr = read("2c-pilot-sessions.csv")
    other = copy.deepcopy(rr)
    for r in other:
        r["repeat"] = "1"
    other.reverse()
    result = effects.repeatability(rr, other)
    assert result["same_action"] == result["same_grade"] == result["same_verdict"] == 16
    assert all(x["mean_difference_s"] == 0 for x in result["by_arm"].values())


def test_registered_comparisons_and_extra_checks_are_distinct() -> None:
    summary = models.summarize()
    scores = summary["models"]
    assert [scores[m]["registered"] for m in models.MODELS] == [160, 138, 157]
    assert [scores[m]["strict"] for m in models.MODELS] == [157, 102, 156]
    assert summary["vs_opus"]["sonnet"]["holm"] == 0.25 and summary["vs_opus"]["haiku"]["holm"] == 2**-12
    assert all(q["criteria"]["value"] == [160, 160] for q in scores.values())
    assert scores["sonnet"]["settings"] == "high"


@pytest.mark.parametrize("field", ["source", "exact", "passed", "strict", "effort", "list_usd"])
def test_trial_tamper(field: str) -> None:
    trial = read("model-trials.csv")[0]
    trial[field] = "0.0" if field == "list_usd" else "False"
    with pytest.raises(ValueError):
        models.review_row(trial)


def test_holm_never_reduces_the_second_value_and_retains_all_ties() -> None:
    assert models.sign([0] * 40) == dict(wins=0, losses=0, ties=40, p=1.0)
    assert models.holm(dict(a=0.04, b=0.05)) == dict(a=0.08, b=0.08)
    with pytest.raises(ValueError):
        models.holm(dict(a=0.04))
