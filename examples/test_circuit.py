"""The circuit demonstration uses the same run and replay interfaces as the study."""

import json
import math
from dataclasses import replace

import pytest

from engrecovery import replay, run
from engrecovery.contracts import agreement
from engrecovery.policies import retry, submit

from .circuit import INPUTS, Circuit, example, main, policy


def test_wrong_netlist_gives_a_correct_but_unsupported_decision():
    grade = run(example(), "plain", policy, Circuit()).result()
    assert grade["decision_correct"] and grade["unsupported_answer"] and not grade["success"]
    assert grade["reference"] == pytest.approx(5 * (1 - math.exp(-1)))


def test_motion_on_the_wrong_equation_cannot_fix_an_import():
    domain = Circuit()
    pair = domain.solve(example(), INPUTS, frozenset({"refine"}))
    assert agreement(pair.visible()) < 0.005
    assert not domain.assess(INPUTS, pair).reliable
    assert domain.advise(pair.visible()) == ["rebuild"]
    assert domain.advise({"readings": {"charge_in_c": 1, "design_charge_c": 1}, "primary": 0.9, "check": 1}) == ["refine"]


def test_change_the_boundary_and_the_defect_reverses_the_answer():
    case = example(limit=2.5)
    session = run(case, "advice", policy, Circuit())
    assert not run(case, "plain", policy, Circuit()).result()["decision_correct"]
    assert session.result()["recovered"] and session.result()["retries"] == 1
    assert session.actions[-1]["within_limit"] is False


def test_sound_control_needs_no_intervention():
    for side in ("plain", "advice"):
        grade = run(example("sound"), side, policy, Circuit()).result()
        assert grade["success"] and grade["initial_adequate"] and grade["work"] == 384
        assert not grade["retries"] and not grade["false_warnings"]


def test_the_reference_does_not_trust_the_endpoints_alone():
    d = Circuit()
    pair = d.solve(example("sound"), INPUTS, frozenset())
    main_trace, fine_trace = pair.traces
    altered = (*fine_trace[:22], 3.1, *fine_trace[23:])
    audit = d.assess(INPUTS, replace(pair, traces=(main_trace, altered)))
    assert audit.tests["endpoints"] and not audit.tests["trace"]
    assert not d.assess(INPUTS, replace(pair, primary=pair.primary + 0.001)).tests["trace_matches_readings"]
    with pytest.raises(ValueError, match="complete"):
        d.assess(INPUTS, replace(pair, traces=(main_trace, fine_trace[1:])))
    with pytest.raises(ValueError, match="Nonfinite"):
        d.assess(INPUTS, replace(pair, traces=(main_trace, (*fine_trace[:-1], math.nan))))


def test_client_sees_only_observations_and_altered_log_fails_replay():
    case = example()

    def actor(obs):
        assert not {"condition", "truth", "audit", "traces", "key"}.intersection(obs)
        return policy(obs)

    session = run(case, "advice", actor, Circuit())
    saved = json.loads(json.dumps(session.record()))
    assert replay(case, saved, Circuit()).result() == session.result()
    saved["calls"][0]["primary"] += 0.01
    with pytest.raises(ValueError, match="replay"):
        replay(case, saved, Circuit())


def test_repeating_correct_work_is_visible_even_if_the_answer_is_sound():
    def repeat_once(obs):
        return retry("repeat", "other") if len(obs["calls"]) == 1 else submit(obs)

    g = run(example("sound"), "plain", repeat_once, Circuit()).result()
    assert g["success"] and g["unnecessary"] == 1


def test_missing_or_revised_inputs_use_the_original_session_rules():
    d = Circuit()
    case = example("sound")
    assert run(replace(case, missing="farad"), "plain", policy, d).result()["justified_deferral"]
    assert run(replace(case, outage=True), "plain", policy, d).result()["recovered"]
    changed = replace(case, correction={"farad": 0.0008})
    assert run(changed, "plain", policy, d).result()["fresh"]
    assert not run(changed, "plain", submit, d).result()["supported"]


@pytest.mark.parametrize("bad", [0, -1, 1e-6, math.inf, math.nan])
def test_invalid_physics_has_no_score(bad):
    with pytest.raises(ValueError, match="positive"):
        Circuit().solve(example(), dict(INPUTS, ohm=bad), frozenset())


def test_unknown_path_and_bad_change_fail():
    with pytest.raises(ValueError, match="Unexpected"):
        Circuit().solve(example("bad"), INPUTS, frozenset())
    with pytest.raises(ValueError, match="Unexpected"):
        Circuit().solve(example(), INPUTS, frozenset({"extend"}))


def test_cli_is_an_offline_programmed_control(capsys):
    main()
    out = capsys.readouterr().out
    assert "Scripted" in out and out.count("right=True") == 4 and out.count("supported=False") == 1
