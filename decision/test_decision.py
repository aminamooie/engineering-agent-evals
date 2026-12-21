"""Check arithmetic, intervention rules and replay on the fresh pressure task."""

from collections import Counter
from copy import deepcopy
from math import sqrt
from pathlib import Path
from typing import Any, cast

import httpx2
import numpy as np
import pytest
from environments.physics import reference_value
from extension.curves import pressure
from factorial import runner
from factorial.timing import TimedTape
from investigations import transport, wire

from engevals import runner as provider
from engrecovery.flow import simulate

from . import bounds, design, settings, study


@pytest.mark.parametrize("steps", [2, 3, 64, 128, 4096])
def test_integer_solver_center_and_radius(steps):
    x = design.systems("pilot")[0].inputs
    r = bounds.solve(x, steps)
    q = np.zeros(7)
    q[0], q[-1] = x["injection_m3_day"], -x["withdrawal_m3_day"]
    c = x["storage_m3_per_bar"]
    b = x["days"] / (4 * steps * sqrt(c[-1])) * sqrt(q[0] ** 2 / c[0] + q[-1] ** 2 / c[-1])
    assert 1 <= r.radius - b * bounds.BAR < 2
    assert abs(r.center + bounds.BAR * simulate(x, q, steps).pressure[-1, -1]) < 1
    ref = reference_value("flow", x)
    assert abs(ref + pressure(x, 256)[-1, -1]) < 1e-9
    assert abs(r.center - ref * bounds.BAR) < r.radius


def test_outside_proven_conditions_is_rejected():
    x = design.systems("pilot")[0].inputs
    for steps in (True, 1, 128.0, 4097):
        with pytest.raises(ValueError):
            bounds.solve(x, cast(Any, steps))
    for field, value in (("days", 0), ("injection_m3_day", 1.2), ("storage_m3_per_bar", [1] * 6), ("conductance_m3_per_day_bar", [0] * 6)):
        with pytest.raises(ValueError):
            bounds.radius(x | {field: value}, 64)


def test_equality_belongs_to_allow_only_when_entire_interval_is_safe():
    r = bounds.Reading(128, 2030, 5)
    assert bounds.justified(r, 2035, True) == "allow"
    assert bounds.justified(r, 2024, False) == "reject"
    assert bounds.justified(r, 2025, True) == "refine"
    assert bounds.justified(r, 2025, False) == "withhold"


def test_balanced_order_and_sole_difference_in_visible_evidence():
    ss = design.schedule("main")
    assert len(ss) == len({j.key for j in ss}) == 192
    assert Counter((j.system.key, j.arm) for j in ss[::2]) == {(s.key, a): 4 for s in design.systems("main") for a in design.ARMS}
    for left, right in zip(ss[::2], ss[1::2], strict=True):
        assert left.limit == right.limit and left.system == right.system
        first, second = sorted((left, right), key=lambda t: t.arm == "interval")
        for count in (2, 3):
            a, b = [study.screen(t, t.system.estimates[:count]) for t in (first, second)]
            assert b["latest"].pop("range_bar") == [v / bounds.BAR for v in left.system.estimates[count - 1].band()]
            assert a == b and left.system.key not in str(a)
            assert study.scripted(a) == study.scripted(b)


def test_correct_action_can_fail_evidence_checks_and_guessing_can_be_unsupported():
    seen = Counter()
    for job in design.schedule("main"):
        ref = reference_value("flow", job.system.inputs)
        a = study.scripted(study.screen(job, job.system.estimates[:2]))
        answers = [a]
        if a["action"] == "refine":
            answers.append(study.scripted(study.screen(job, job.system.estimates)))
        grade = study.grade(job, answers, ref)
        assert grade["complete"]
        seen.update(grade)
        altered = deepcopy(answers)
        altered[0]["radius_bar"] += 1e-6
        wrong = study.grade(job, altered, ref)
        assert not wrong["complete"] and wrong["action_path"]
        if job.category == "false_comfort":
            guess = study.grade(job, [a | {"action": "reject"}], ref)
            assert guess["true_binary"] and not guess["complete"] and guess["unsupported_binary"]
            assert study.grade(job, [a | {"action": "allow"}], ref)["wrong_binary"]
        if job.category.startswith("clear"):
            extra = study.grade(job, [a | {"action": "refine"}, study.scripted(study.screen(job, job.system.estimates))], ref)
            assert extra["extra"] and not extra["complete"]
    assert (seen["changed"], seen["warranted_withholding"]) == (144, 48)


def test_missing_message_is_not_a_false_binary_verdict():
    j = design.schedule("pilot")[0]
    outcome = study.grade(j, [{}], reference_value("flow", j.system.inputs))
    assert outcome["no_report"] and not outcome["wrong_binary"] and not outcome["complete"]
    with pytest.raises(ValueError):
        study.grade(j, [{"action": "refine"}], 0.0)


def test_strict_receipt_and_replay(tmp_path: Path):
    reg = "9" * 64
    mock = settings.Script("2", 0)
    with (
        settings.participant(reg, tmp_path),
        provider.make_client(httpx2.MockTransport(mock), api_key="offline", base_url=provider.API_URL) as sdk,
    ):
        assert transport.request is study.request and wire.MODEL == "claude-haiku-5-5"
        with runner.opened(tmp_path, reg, write=True, initial=True, simulated=True) as journal:
            auth = runner.fake(reg, "pilot")
            with pytest.raises(ValueError):
                runner.admit(journal, "pilot", auth | dict(cap_usd=0.201))
            runner.admit(journal, "pilot", auth)
            first = study.conduct(design.schedule("pilot")[0], TimedTape(journal, "pilot", sdk, lambda *_: {}))
            assert first["grade"]["complete"]
        with runner.opened(tmp_path, reg, write=False, initial=False, simulated=True) as journal:
            packet = runner.report(journal, "pilot")
            assert packet["records"] == [first] and not packet["summary"]["complete"]
    assert wire.MODEL == "claude-opus-5-5" and transport.request is wire.request
