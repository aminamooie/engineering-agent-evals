"""Exercise exactly the new public message boundary, including the original failure mode."""

from __future__ import annotations

import json
from copy import deepcopy

import pytest
from recovery.paired import MODEL, OUTPUT
from study1b import cases, policies
from study1b.protocol import inspect, reconsider

from engrecovery import Session, schedule
from engrecovery.contracts import Row
from engrecovery.session import canonical

from . import paired, trial, wire

DECISION = dict(action="submit", call=1, value=12.5, within_limit=False)


def response(text: str, stop: str = "end_turn", blocks: int = 1) -> Row:
    return dict(text=text, stop=stop, text_blocks=blocks)


def test_old_markdown_does_not_become_a_retroactive_pass() -> None:
    obs = trial.first_view("1a", "pilot")
    req = wire.request(obs)
    text = wire.encode(obs, DECISION)
    assert wire.parse(req, response(text)) == (DECISION, "accepted")
    for bad in ("Here is my answer " + text, "~~~json\n" + text + "\n~~~", " \x60\x60\x60json\n" + text + "\n\x60\x60\x60", text + text):
        assert wire.parse(req, response(bad)) == ({}, "invalid JSON")
    assert wire.parse(req, response(text, "max_tokens")) == ({}, "truncated")
    assert wire.parse(req, response(text, blocks=2)) == ({}, "invalid blocks")
    assert wire.parse(req, response(text, "refusal")) == ({}, "refused")
    assert wire.parse(req, response(text, "tool_use")) == ({}, "unexpected stop")
    assert wire.parse(req, response(text.replace('"call":1', '"call":1,"call":2'))) == ({}, "invalid JSON")


@pytest.mark.parametrize(
    "bad",
    [
        {"call": True},
        {"call": 1.0},
        {"within_limit": 0},
        {"action": "wrong"},
        {"value": False},
        {"value": None},
        {"extra": "field"},
        {"value": 1e101},
        {"value": "12.5"},
    ],
)
def test_bad_types_extra_keys_and_labels_cannot_cross_boundary(bad: Row) -> None:
    obs = trial.first_view("1a", "pilot")
    assert wire.parse(wire.request(obs), response(wire.encode(obs, DECISION | bad))) == ({}, "invalid shape")


def test_valid_form_does_not_confer_engineering_credit() -> None:
    c, side = paired.a_plan("pilot")[0]

    def bad_action(key: str, obs: Row) -> Row:
        assert key and obs
        return wire.parse(wire.request(obs), response(wire.encode(obs, DECISION | {"call": -10})))[0]

    result = paired.run_a(c, side, bad_action)
    assert not result["grade"]["success"]
    assert result["grade"]["answered"]


def test_a_exact_same_json_schema_and_prompt_except_visible_advice() -> None:
    for stage in ("pilot", "main"):
        jobs = paired.a_plan(stage)
        if stage == "main":
            assert jobs == schedule("main")
        for i in range(0, len(jobs), 2):
            c, side = jobs[i]
            d, other = jobs[i + 1]
            assert c == d and {side, other} == {"plain", "advice"}
            raw, advised = (Session(c, s).observation() for s in ("plain", "advice"))
            req = wire.request(raw)
            assert req["output_config"] == wire.request(advised)["output_config"]
            assert req["output_config"]["format"]["type"] == "json_schema"
            assert req["max_tokens"] == OUTPUT and req["model"] == MODEL
            assert c.key not in canonical(req)
            if "advice" in advised["calls"][0]:
                advised["calls"][0]["advice"] = []
            assert req == wire.request(advised)
            assert "Return ONLY" in raw["task"] and "single field called decision" in req["messages"][0]["content"]


def test_inspect_and_reconsider_have_same_contract_with_or_without_suggestions() -> None:
    assert paired.b_plan("main") == cases.schedule("main")
    for t in paired.b_plan("pilot"):
        s = Session(t.case(), "plain", t.lab())
        initial = inspect(s)
        prior = policies.CONTROLS["measure"](initial)
        for arm in t.arms:
            obs = reconsider(initial, prior, t.display(arm, s.attempts[0].advice))
            assert wire.response_schema(obs) == wire.response_schema(initial)
            original = deepcopy(obs)
            req = wire.request(obs)
            assert wire.parse(req, response(canonical(prior))) == (prior, "accepted")
            assert json.loads(req["messages"][0]["content"]) == obs == original
            assert t.key not in canonical(req)
            assert arm not in json.loads(req["messages"][0]["content"])


def test_new_cases_do_not_reuse_any_old_pilot_and_paths_remain_feasible() -> None:
    checks = paired.check_cases()
    assert checks["visible_warnings"] == {"pilot_warnings": 2, "main_warnings": 32}
    assert len(checks["pilot_map"]) == 6
    assert sum(not x["decisions"]["accept"]["right_side"] for x in checks["pilot_map"] if x["domain"] == "flow") == 2
    assert (trial.max_messages("1b", "pilot"), trial.max_messages("1b", "main")) == (34, 816)
    assert (trial.max_messages("1a", "pilot"), trial.max_messages("1a", "main")) == (24, 384)


def test_no_field_guessing_or_leakage() -> None:
    with pytest.raises(ValueError):
        wire.request(dict(stage="unregistered"))
    with pytest.raises(ValueError):
        wire.request(dict(changes=[], task="unregistered"))
    with pytest.raises(ValueError):
        wire.matches({"type": "anything"}, "x")
    with pytest.raises(ValueError):
        trial.plan("1b", "foo")
    with pytest.raises(ValueError):
        trial.plan("x", "pilot")
