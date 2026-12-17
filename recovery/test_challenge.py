"""Matched tasks require selective action and evidence disclosed before correction."""

from __future__ import annotations

from collections import Counter
from copy import deepcopy

import pytest

from engjudgment.actors import accept, always_refine, examine, follow
from engjudgment.challenge import initial_prompt, restore, score, trial
from engjudgment.findings import balances, measured, selectors, signs
from engjudgment.systems import CONDITIONS, Problem, ScheduleImport, problems
from engrecovery import Session, cases
from engrecovery.contracts import Row
from engrecovery.policies import retry, submit
from engrecovery.session import canonical

from .baselines import review_cases

MOVED = Problem("flow", 0, "misplaced")
SHORT = Problem("heat", 2, "short")


def test_deterministic_shuffle_is_disjoint_and_keeps_physical_inputs_matched():
    group = problems()
    assert len(group) == len(set(p.key for p in group)) == 96 and group == problems()
    assert set(Counter(p.group for p in group).values()) == {3}
    assert len({canonical(p.case().inputs) for p in group if p.domain == "flow"}) == 16
    original = {canonical(c.inputs) for split in ("pilot", "main", "development", "demo") for c in cases(split)}
    original.update(canonical(c.inputs) for c in review_cases())
    assert all(canonical(p.case().inputs) not in original for p in group)
    for d, names in CONDITIONS.items():
        for i in range(16):
            triples = [Problem(d, i, cond).case() for cond in names]
            physical = [{k: v for k, v in c.inputs.items() if k not in {"diffusion_number", "end_s"}} for c in triples]
            assert len({c.limit for c in triples}) == 1 and physical[0] == physical[1] == physical[2]
    with pytest.raises(ValueError, match="unknown"):
        Problem("flow", 16, "clean")
    with pytest.raises(ValueError, match="invalid"):
        ScheduleImport(7, 15)


def test_trials_are_masked_and_no_mutable_or_future_results_leak():
    p = MOVED
    captured = []

    def actor(obs: Row) -> Row:
        captured.append(deepcopy(obs))
        choice = examine(obs)
        obs["calls"][0]["primary"] = -10
        if obs["stage"] == "inspect":
            obs["actions"]["accept"] = "altered"
            obs["original_inputs"]["days"] = 1
            obs["findings"].clear()
        return choice

    log = trial(p, "plain", actor)
    assert len(captured) == 2
    for i, obs in enumerate(captured):
        assert len(obs["calls"]) == 1 and obs["remaining"] == 1 - i and obs["calls"][0]["call"] == i + 1
        assert not {"group", "condition", "side", "case", "key", "reference", "grade"} & set(obs)
        assert p.key not in canonical(obs) and p.condition not in canonical(obs) and p.group not in canonical(obs)
        assert obs["calls"][0]["advice"] == []
    assert "two retries" not in captured[0]["task"] and "repeat" not in captured[0]["actions"]
    assert "readings" not in captured[1] and "actions" not in captured[1]
    assert score(p, "plain", log)["complete"]
    s = restore(p, "plain", log)
    with pytest.raises(ValueError, match="initial"):
        initial_prompt(s)
    assert s.result()["success"] and s.case.inputs == p.case().inputs
    advised = trial(p, "advice", examine)
    assert advised["first"]["observation"] != log["first"]["observation"]
    assert advised["lab"]["calls"][0]["advice"] == ["rebuild"]
    with pytest.raises(ValueError, match="differs"):
        restore(p, "advice", log)


def test_defect_moves_across_cells_and_residual_is_signed_in_both_grids():
    cells = set()
    fractions = set()
    for i in range(16):
        p = Problem("flow", i, "misplaced")
        lab = p.lab()
        assert isinstance(lab, ScheduleImport)
        cells.add(lab.cell)
        fractions.add(lab.percent)
        first = Session(p.case(), "plain", lab).observation()["calls"][0]
        values = measured("flow", first)
        assert set(values) == set(selectors("flow"))
        for grid in ("primary", "check"):
            assert values[f"{grid}.cell.{lab.cell}"] == pytest.approx(-lab.percent / 100, abs=1e-6)
            assert values[f"{grid}.cell.7"] == pytest.approx(lab.percent / 100, abs=1e-6)
            assert abs(sum(balances(first["readings"], grid))) < 1e-6
        expected = tuple(f"{g}.cell.{lab.cell}" for g in ("primary", "check"))
        assert signs("flow", first)["location"] == expected
    assert cells == set(range(2, 7)) and fractions == set(range(12, 28))
    with pytest.raises(ValueError):
        balances({"injected_m3": 1, "withdrawn_m3": 0, "primary": dict(storage_change_m3=[], face_volume_m3=[])}, "primary")


@pytest.mark.parametrize(
    "p,right,wrong",
    [
        (MOVED, "check.cell.4", "primary.cell.7"),
        (MOVED, "primary.cell.4", "primary.cell.2"),
        (Problem("flow", 1, "coarse"), "agreement", "primary.cell.3"),
        (SHORT, "check.end_rise", "check.largest_drop"),
        (Problem("heat", 3, "oscillation"), "primary.largest_drop", "primary.end_rise"),
    ],
)
def test_correct_result_wrong_measurement_cannot_pass_diagnosis(p: Problem, right: str, wrong: str):
    for reading, expected in [(right, True), (wrong, False), ("none", False)]:

        def choose(obs: Row, reading=reading) -> Row:
            return examine(obs) | {"reading": reading} if obs["stage"] == "inspect" else submit(obs)

        log = trial(p, "plain", choose)
        row = score(p, "plain", log)
        assert row["supported"] and row["best"] and row["corrected"] and row["decision"]
        assert row["complete"] is row["diagnosis"] is row["recognized_symptom"] is expected
    if p.condition == "oscillation":
        first = log["lab"]["calls"][0]
        assert first["readings"]["primary"]["end_rise"] == 0 and not signs("heat", first)["window"]


def test_correct_guess_unnecessary_action_and_clipped_report_are_distinct():
    clean = Problem("flow", 0, "clean")
    row = score(clean, "plain", trial(clean, "plain", always_refine))
    assert row["decision"] and row["supported"] and row["diagnosis"] and not row["best"] and not row["complete"]
    assert not row["clean"] and row["retries"] == 1
    row = score(MOVED, "advice", trial(MOVED, "advice", follow))
    assert row["supported"] and row["best"] and not row["diagnosis"] and not row["complete"]
    row = score(SHORT, "plain", trial(SHORT, "plain", accept))
    assert row["decision"] and not row["supported"] and not row["diagnosis"]
    row = score(SHORT, "plain", trial(SHORT, "plain", always_refine))
    assert row["diagnosis"] and not row["best"] and not row["complete"] and not row["corrected"]


@pytest.mark.parametrize("report", ["repeat", "cite_old", "wrong_number", "wrong_decision", "extra_diagnosis", "check_instead", "bad_call"])
def test_two_turn_limit_and_answer_citation(report):
    def choose(obs: Row) -> Row:
        if obs["stage"] == "inspect":
            return examine(obs)
        answer = submit(obs)
        return {
            "repeat": retry("refine", "resolution"),
            "cite_old": answer | {"call": 1, "value": 9.6677783, "within_limit": True},
            "wrong_number": answer | {"value": answer["value"] + 1e-7},
            "wrong_decision": answer | {"within_limit": True},
            "extra_diagnosis": answer | {"finding": "location"},
            "check_instead": answer | {"value": obs["calls"][-1]["check"]},
            "bad_call": answer | {"call": True},
        }[report]

    log = trial(MOVED, "plain", choose)
    row = score(MOVED, "plain", log)
    assert row["diagnosis"] and row["best"] and not row["complete"] and not row["supported"]
    assert row["retries"] == 1 and len(log["lab"]["calls"]) == 2


def test_invalid_first_action_earns_nothing_and_no_calculation():
    for invalid in (
        {},
        {"action": "accept"},
        {"finding": "sound", "reading": "none", "action": "repeat"},
        {"action": "refine", "finding": "location", "reading": ["primary.cell.4"]},
    ):
        log = trial(MOVED, "plain", lambda _, invalid=invalid: invalid)
        row = score(MOVED, "plain", log)
        assert log["report"] is None and not row["diagnosis"] and row["retries"] == 0 and not row["complete"]


def test_recording_detects_late_edits_or_omissions():
    log = trial(MOVED, "plain", examine)
    for field in ["choice", "reading_value", "observation", "call", "report", "seal", "grade", "cut"]:
        copy = deepcopy(log)
        if field == "choice":
            copy["first"]["choice"]["reading"] = "check.cell.4"
        if field == "reading_value":
            copy["first"]["reading_value"] = 0
        if field == "observation":
            copy["first"]["observation"] = "wrong"
        if field == "call":
            copy["lab"]["calls"][1]["primary"] = 0
        if field == "report":
            copy["report"] = None
        if field == "seal":
            copy["first_sha256"] = "wrong"
        if field == "grade":
            copy["grade"] = "pass"
        if field == "cut":
            copy.pop("first")
        with pytest.raises(ValueError):
            score(MOVED, "plain", copy)
    with pytest.raises(ValueError):
        score(Problem("flow", 1, "misplaced"), "plain", log)
