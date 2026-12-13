"""Check what an agent actually receives and reconcile every row of the report comparison."""

from __future__ import annotations

import csv
import io
import json
import math
import sys
from collections import Counter

import pytest

from checked_flash import pair
from checked_flash.guard import Args, solve
from engevals import harness, tools

from . import pair_audit as audit
from .compare import EXAMPLE, HERE, MAIN


def request(n: int, r: float = 0.5) -> Args:
    return dict(alpha_m2_s=1e-6, thickness_m=0.001, t_end_s=0.47, n_cells=n, dt_s=r / n**2)


def test_each_schema_is_independent_of_the_registered_api_and_of_its_partner():
    schema = pair.definition()["input_schema"]
    assert set(schema["required"]) == set(schema["properties"]) == {"confirmation", "refinement"}
    assert schema["additionalProperties"] is False
    for value in schema["properties"].values():
        assert "bi" not in value["properties"]
    del schema["properties"]["confirmation"]["properties"]["n_cells"]
    assert "n_cells" in schema["properties"]["refinement"]["properties"]
    assert "bi" in tools.SCHEMAS["simulate_explicit"]["properties"]


def test_the_report_can_choose_either_grid_for_confirmation():
    for left, right in ((8, 16), (16, 8)):
        decision = pair.checked_pair({"confirmation": request(left), "refinement": request(right)})
        assert decision["status"] == "recovered" and decision["method"] == "half"
        assert decision["original_steps"] == 302 and decision["retry_steps"] == 603 and decision["total_steps"] == 905
        for key, n in (("confirmation", left), ("refinement", right)):
            actual = decision["result"][key]
            assert decision["initial_flags"][key] == ["overshoot", "fall"]
            assert actual["base_dt_s"] == 0.25 / n**2
            assert actual["n_cells"] == n
            assert actual["t_half_s"] == solve(request(n, 0.25)).output["t_half_s"]
            assert actual["peak_rise"] <= 1
        assert decision["half_rise_relative_change"] < decision["half_rise_limit"] == 0.005


def test_clear_pair_is_returned_without_a_retry():
    r = pair.checked_pair({"confirmation": request(8, 0.25), "refinement": request(16, 0.25)})
    assert r["status"] == "unchanged" and r["retry_steps"] == 0
    assert r["original_steps"] == r["total_steps"] == 603
    assert not any(r["initial_flags"].values())


def test_good_shapes_alone_do_not_license_an_answer():
    assert pair.evaluate_pair(request(4, 0.25), request(8, 0.25)).selected is None
    r = pair.checked_pair({"confirmation": request(4, 0.25), "refinement": request(8, 0.25)})
    assert r["status"] == "withheld" and "disagree" in r["reason"]
    assert not any(r["initial_flags"].values()) and r["half_rise_relative_change"] > 0.01
    assert "result" not in r and "t_half_s" not in str(r)


@pytest.mark.parametrize(
    "bad",
    [
        None,
        [],
        {},
        {"confirmation": request(8)},
        {"extra": 3, "confirmation": request(8), "refinement": request(16)},
        {"confirmation": request(8), "refinement": "no"},
        {"confirmation": request(8), "refinement": request(16) | {"bi": 0.0}},
        {"confirmation": request(8), "refinement": request(16) | {"alpha_m2_s": math.nan}},
        {"confirmation": request(8), "refinement": request(16) | {"n_cells": True}},
        {"confirmation": request(8), "refinement": request(16) | {"unknown": 1}},
        {"confirmation": request(8), "refinement": request(16) | {"t_end_s": 0.46}},
        {"confirmation": request(8), "refinement": request(16) | {"pulse_s": 1e-17}},
        {"confirmation": request(8), "refinement": request(16) | {"thickness_m": 0.00101}},
        {"confirmation": request(8), "refinement": request(15)},
        {"confirmation": request(8, 0.2), "refinement": request(16)},
        {"confirmation": request(8), "refinement": request(16, 0.6)},
    ],
)
def test_invalid_input_rejected_before_either_solve(monkeypatch, bad):
    monkeypatch.setattr(pair, "solve", lambda _: pytest.fail("validated too late"))
    d = pair.checked_pair(bad)
    assert d["status"] == "invalid" and d["reason"] and "result" not in d


def test_failure_after_first_split_counts_the_work_without_showing_partial_answers(monkeypatch):
    monkeypatch.setattr(tools, "MAX_STEPS", 241)
    r = pair.checked_pair({"confirmation": request(8), "refinement": request(16)})
    assert r["method"] == "split" and r["status"] == "withheld" and "no room" in r["reason"]
    assert r["original_steps"] == 302 and r["retry_steps"] == 62 and r["total_steps"] == 364
    assert "result" not in r and "t_half_s" not in str(r)


def test_a_second_bad_shape_withholds_the_pair(monkeypatch):
    monkeypatch.setattr(pair, "inspect", lambda _: ("fall",))
    r = pair.checked_pair({"confirmation": request(8), "refinement": request(16)})
    assert r["status"] == "withheld" and r["total_steps"] == 905 and "shape" in r["reason"]
    assert "result" not in r


def test_retry_is_not_returned_if_a_solver_loses_the_two_grid_relationship(monkeypatch):
    from dataclasses import replace

    def wrong_grid(a):
        r = solve(a)
        return replace(r, n_cells=8)

    monkeypatch.setattr(pair, "solve", wrong_grid)
    r = pair.checked_pair({"confirmation": request(8), "refinement": request(16)})
    assert r["status"] == "withheld" and "separation" in r["reason"]
    assert "result" not in r


def test_cli_returns_a_result_only_for_valid_and_accepted_pairs(monkeypatch, capsys):
    for text, code in (
        ("{", 2),
        (json.dumps({"confirmation": request(4, 0.25), "refinement": request(8, 0.25)}), 3),
        (json.dumps({"confirmation": request(8), "refinement": request(16)}), 0),
    ):
        monkeypatch.setattr(sys, "stdin", io.StringIO(text))
        assert pair.main() == code
        assert ("result" in json.loads(capsys.readouterr().out)) == (code == 0)


def test_documented_input_is_the_cited_pair_and_the_split_retries_obey_the_cap():
    _, log = harness.read_transcript(MAIN.parent / f"{EXAMPLE}.jsonl")
    req = json.loads((HERE / "pair-input.json").read_bytes())
    assert req == {"confirmation": log[8]["args"], "refinement": log[9]["args"]}
    assert log[10]["args"]["t_half_sim_s"] == log[8]["output"]["t_half_s"] == 0.22659
    assert log[9]["output"]["t_half_s"] == 0.22655
    selected = pair.evaluate_pair(**req)
    assert selected.selected and max(s.steps for s in selected.selected) <= tools.MAX_STEPS
    r = selected.reply()
    assert r["method"] == "split" and r["status"] == "recovered"
    assert r["original_steps"] == 58828 and r["retry_steps"] == 58830 and r["total_steps"] == 117658
    assert r["result"]["confirmation"]["t_half_s"] == 0.22654
    assert r["result"]["refinement"]["t_half_s"] == 0.22657
    assert r["half_rise_relative_change"] == pytest.approx(0.00013241, abs=1e-8)


def test_sensitivity_counts_are_inclusive_and_double_misses_are_counted_once():
    assert audit.classification(0, 0.01) == "within"
    assert audit.classification(0.01, 0.01000001) == "refinement"
    assert audit.classification(0.02, 0.01) == "confirmation"
    assert audit.classification(0.04, 0.02) == "both"
    for val in (-1.0, math.nan, math.inf):
        with pytest.raises(ValueError, match="finite"):
            audit.classification(0, val)
    r = audit.assess(None, 0, 0.1, 0.1)
    assert r["miss"] == "withheld" and r["within"] == 0 and r["numerical_checks"] == 0


def test_replay_requires_a_successful_matching_simulation():
    _, log = harness.read_transcript(MAIN / "plain/finite_pulse-03-r1.jsonl")
    call = log[4]
    assert audit.replay(call).output["t_half_s"] == 0.19677
    with pytest.raises(ValueError, match="differs"):
        audit.replay({**call, "output": call["output"] | {"peak_rise": 1}})
    with pytest.raises(ValueError, match="successful"):
        audit.replay({**call, "status": "error"})
    with pytest.raises(ValueError, match="successful"):
        audit.replay(log[-1])


def test_cited_waveforms_and_updates_reconcile_from_the_saved_rows():
    rows = list(csv.DictReader((HERE / "report-pairs.csv").read_text().splitlines()))
    summary = json.loads((HERE / "report-pairs.json").read_bytes())
    base = [r for r in rows if r["policy"] == "original"]
    assert len(rows) == 234 and len(base) == len({r["report"] for r in base}) == 160
    assert sum(float(r["bi"]) > 0 for r in base) == 60
    assert Counter(r["scheme"] for r in base) == {"explicit": 61, "crank_nicolson": 99}
    assert Counter(r["miss"] for r in base) == {"within": 158, "refinement": 1, "both": 1}
    assert sum(float(r[k + "_error"]) <= 0.01 for r in base for k in ("confirmation", "refinement")) == 317
    assert {r["report"] for r in base if r["miss"] != "within"} == {EXAMPLE, "main/plain/finite_pulse-03-r1"}
    for arm, counts in (("plain", [77, 79, 80, 80]), ("self_reporting", [77, 79, 79, 79])):
        for threshold, expected in zip(audit.THRESHOLDS, counts, strict=True):
            assert sum(int(r[f"within_{threshold:g}"]) for r in base if r["arm"] == arm) == expected
            assert summary["by_arm"][arm]["sensitivity"][f"{threshold:g}"] == expected
    included = {r["report"] for r in base if r["eligible"] == "1"}
    for policy, passed, steps in (("original", 35, 1061688), ("separate", 37, 1162152), ("joint", 37, 1269863)):
        subset = [r for r in rows if r["eligible"] == "1" and r["policy"] == policy]
        assert {r["report"] for r in subset} == included and len(subset) == 37
        assert sum(int(r["numerical_checks"]) for r in subset) == summary["eligible"][policy]["within"] == passed
        assert sum(int(r["updates"]) for r in subset) == summary["eligible"][policy]["updates"] == steps
        for k in ("separated", "agree", "confirmation_accurate", "old_time_matches"):
            assert all(r[k] == "1" for r in subset)


def test_check_mode_distinguishes_a_missing_output_from_a_valid_comparison(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(audit, "render_pairs", lambda: {"report-pairs.json": (HERE / "report-pairs.json").read_text()})
    monkeypatch.setattr(audit, "HERE", tmp_path)
    assert audit.main(["--check"]) == 1 and "missing" in capsys.readouterr().out
    assert audit.main(["--write"]) == 0 and audit.main(["--check"]) == 0
    assert "158/160" in capsys.readouterr().out
