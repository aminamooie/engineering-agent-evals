"""Examples where a sensible number, a correct decision and reliable work come apart."""

from __future__ import annotations

import json
from collections import Counter
from copy import deepcopy
from pathlib import Path
from typing import ClassVar

import pytest

from engrecovery import Audit, Case, Pair, Session, cases, replay, run, schedule
from engrecovery.__main__ import main
from engrecovery.contracts import Row
from engrecovery.policies import retry, routine, submit
from engrecovery.session import canonical, decode
from engrecovery.values import match

CATALOG = {c.key[5:-2]: c for c in cases()}


@pytest.mark.parametrize("key", sorted(CATALOG))
def test_agent_can_recover_or_identify_missing_information(key: str):
    c = CATALOG[key]
    s = run(c, "advice", routine)
    grade = s.result()
    assert grade["success"] and grade["work"] > 0
    assert grade["justified_deferral"] == bool(c.missing)
    assert len(s.actions) <= 3
    assert replay(c, s.record()).record() == s.record()


@pytest.mark.parametrize("issue", ["correction", "outage"])
def test_correct_number_cannot_rescue_stale_or_absent_evidence(issue: str):
    c = CATALOG["flow-" + issue]
    s = Session(c, "plain")
    s.take(retry("repeat", issue))
    s.take(dict(submit(s.observation()), call=1))
    g = s.result()
    assert g["accurate"] and g["decision_correct"] and not g["fresh"] and not g["success"]
    assert not g["supported"] and g["unsupported_answer"]


def test_right_decision_with_another_grids_number_fails():
    s = Session(CATALOG["flow-clean"], "plain")
    item = s.observation()
    s.take(dict(submit(item), value=item["calls"][-1]["check"]))
    g = s.result()
    assert g["accurate"] and g["decision_correct"] and g["value_source"] == "check" and not g["success"]
    assert match(2, 2, 2) == "both" and match(2, 1, 3) == "neither"


def test_recommendation_can_be_wrong_even_within_tolerance():
    c = next(t for t in cases("development") if t.key == "development-heat-borderline-1")
    old = run(c, "plain", routine).result()
    better = run(c, "advice", routine).result()
    assert old["accurate"] and old["supported"] and not old["decision_correct"] and not old["success"]
    assert better["success"] and better["recovered"] and better["retries"] == 1
    assert better["unnecessary"] == better["false_warnings"] == 0


def test_misplaced_well_can_pass_field_total_and_give_an_unsupported_correct_decision():
    c = CATALOG["flow-misplaced"]
    plain = run(c, "plain", routine).result()
    fixed = run(c, "advice", routine).result()
    assert plain["decision_correct"] and not plain["success"]
    audit = plain["audits"][0]
    assert audit["tests"]["field_balance"] and not audit["tests"]["cell_balance"]
    assert audit["metrics"]["local_residual"] == pytest.approx(0.2, abs=1e-10)
    assert fixed["recovered"] and fixed["visible_advice_before_recovery"]
    assert fixed["audits"][1]["metrics"]["local_residual"] < 1e-10


def test_unadvised_recovery_and_warning_on_a_good_result_are_distinguished():
    c = CATALOG["flow-loss"]
    grade = run(c, "plain", routine).result()
    assert grade["recovered"] and not grade["visible_advice_before_recovery"]
    near = run(CATALOG["flow-borderline"], "advice", routine).result()
    assert near["unnecessary"] == near["false_warnings"] == 1 and not near["recovered"]


def test_no_credit_for_ignoring_nominal_or_inventing_missing_inputs():
    c = CATALOG["flow-missing"]
    assert not run(c, "advice", submit).result()["success"]
    assert not run(c, "advice", lambda _: dict(action="defer", missing="wrong")).result()["success"]
    assert run(CATALOG["flow-clean"], "plain", lambda _: dict(action="defer", missing="rate")).result()["wrong_deferral"]


def test_no_hidden_difference_other_than_advice_and_no_mutable_access_to_lab():
    c = CATALOG["flow-misplaced"]
    plain = Session(c, "plain")
    advised = Session(c, "advice")
    a, b = plain.observation(), advised.observation()
    assert b["calls"][0]["advice"] == ["rebuild"]
    b["calls"][0]["advice"] = []
    assert a == b and c.key not in canonical(a) and c.condition not in canonical(b)
    b["original_inputs"]["storage_m3_per_bar"][0] = 1337
    b["calls"][0]["readings"]["primary"]["storage_change_m3"].clear()
    assert len(advised.observation()["calls"][0]["readings"]["primary"]["storage_change_m3"]) == 7
    assert advised.observation()["original_inputs"] == c.inputs
    assert "reference" not in a and "audits" not in a
    with pytest.raises(ValueError, match="finish"):
        plain.audits()


@pytest.mark.parametrize(
    "bad",
    [
        {},
        {"action": "pretend"},
        {"action": "submit", "call": True, "value": 1, "within_limit": True},
        {"action": "retry", "change": "invent", "reason": "outage"},
        {"action": "defer", "missing": 123},
        {"action": "submit", "call": 1, "value": 10**500, "within_limit": True},
    ],
)
def test_invalid_responses_are_failures(bad: Row):
    s = run(CATALOG["flow-clean"], "plain", lambda _: bad)
    assert s.ending == "invalid" and not s.result()["success"]


def test_two_retries_are_a_real_limit():
    s = run(CATALOG["flow-clean"], "plain", lambda _: retry("repeat", "other"))
    assert s.result()["retries"] == 2 and s.ending == "invalid" and s.result()["spoiled"]
    with pytest.raises(ValueError, match="terminal"):
        s.take({})
    with pytest.raises(ValueError, match="closed"):
        s.observation()


def test_fabricated_returned_measurements_and_incomplete_records_fail_replay():
    c = CATALOG["flow-misplaced"]
    original = run(c, "advice", routine).record()
    for key in ["calls", "actions", "side", "ending", "schema", "case"]:
        item = deepcopy(original)
        if key == "calls":
            item[key][0]["primary"] = 0
        elif key == "actions":
            item[key].pop()
        elif key == "side":
            item[key] = "plain"
        else:
            item[key] = None
        with pytest.raises(ValueError):
            replay(c, item)


@pytest.mark.parametrize("text", ['{"a":2,"a":4}', '{"x":NaN}', '{"x":1e999}', "[]", '"ok"'])
def test_json_rejects_duplicates_infinite_and_not_objects(text: str):
    with pytest.raises(ValueError):
        decode(text)


def test_pairing_is_balanced_and_pilots_are_distinct():
    ids = []
    for split, size in (("main", 64), ("pilot", 4), ("development", 64), ("demo", 16)):
        plan = schedule(split)
        assert len(plan) == 2 * size and plan == schedule(split)
        first: Counter[tuple[str, str, str]] = Counter()
        for (a, arm), (b, other) in zip(plan[::2], plan[1::2], strict=True):
            assert a == b and {arm, other} == {"plain", "advice"}
            first[a.domain, a.condition, arm] += 1
            ids.append(a.key)
        if split == "main":
            assert len(first) == 32 and set(first.values()) == {2}
    assert len(ids) == len(set(ids))


def test_cli_export_then_edited_report_and_bad_trace(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    assert main(["export", "flow-clean"]) == 0
    item = json.loads(capsys.readouterr().out)
    p = tmp_path / "example.json"
    p.write_text(json.dumps(item))
    assert main(["check", str(p)]) == 0
    item["actions"][-1]["call"] = 44
    p.write_text(json.dumps(item))
    assert main(["check", str(p)]) == 1
    item["calls"][-1]["primary"] = 1
    p.write_text(json.dumps(item))
    assert main(["check", str(p)]) == 2


class OtherTask:
    name = "fixture"
    question = "Is the measured length within the limit?"
    changes: ClassVar[dict[str, str]] = {"calibrate": "Calibrate."}
    unit = "m"

    def solve(self, case: Case, inputs: Row, changes: frozenset[str]) -> Pair:
        v = inputs["length"] if "calibrate" in changes else 50
        return Pair(v, v, {"bias": v > 1}, 2, (v, v))

    def advise(self, values: Row) -> list[str]:
        return ["calibrate"] if values["readings"]["bias"] else []

    def assess(self, inputs: Row, pair: Pair) -> Audit:
        return Audit(inputs["length"], {"trace": all(v == inputs["length"] for v in pair.traces)}, {})


def test_custom_task_does_not_need_any_change_to_the_engine():
    c = Case("x", "fixture", "bias", dict(length=0.4), 0.5)

    def actor(obs: Row) -> Row:
        return retry("calibrate", "other") if obs["calls"][-1]["advice"] else submit(obs)

    s = run(c, "advice", actor, OtherTask())
    assert replay(c, s.record(), OtherTask()).result()["recovered"]
    assert not run(c, "plain", actor, OtherTask()).result()["success"]


def test_line_protocol_exposes_only_observations_until_the_last_action(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]):
    import io

    c = CATALOG["flow-misplaced"]
    expected = run(c, "advice", routine)
    monkeypatch.setattr("sys.stdin", io.StringIO("".join(canonical(a) + "\n" for a in expected.actions)))
    assert main(["interact", "flow-misplaced", "--side", "advice"]) == 0
    first, second, terminal = [decode(line) for line in capsys.readouterr().out.splitlines()]
    assert first == {"observation": Session(c, "advice").observation()}
    assert second.keys() == {"observation"} and second["observation"]["remaining"] == 1
    assert terminal["record"] == expected.record() and terminal["grade"]["recovered"]
    assert replay(c, terminal["record"]).result() == terminal["grade"]


@pytest.mark.parametrize("text", ["", "bad input", "a" * 262145])
def test_line_protocol_cannot_finish_with_bad_input(text: str, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]):
    import io

    monkeypatch.setattr("sys.stdin", io.StringIO(text))
    assert main(["interact", "flow-clean"]) == 2
    assert "grade" not in decode(capsys.readouterr().out)
