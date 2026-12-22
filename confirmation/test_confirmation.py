"""Conditions, trial order, billing, replay and inference tests. Offline only."""

from collections import Counter
from copy import deepcopy
from pathlib import Path
from typing import Any

import httpx2
import pytest
from environments.scripted import fixture
from factorial import runner
from factorial.timing import TimedTape
from investigations import ledger, transport, wire
from investigations.transport import Fixture

from engevals import runner as provider

from . import analysis, design, settings

REG = "a" * 64


def test_schedule_is_fresh_balanced_and_complementary():
    for stage, n in [("pilot", 16), ("main", 512)]:
        jobs = design.schedule(stage)
        assert len({j.key for j in jobs}) == len(jobs) == n
        assert Counter((j.arm, j.slot) for j in jobs) == {(a, i): n // 16 for a in design.ARMS for i in range(1, 5)}
    first = {(j.system.stratum, j.system.index, j.slot): j.arm for j in jobs if not j.repeat}
    assert len(first) == 480
    for (s, i, k), a in first.items():
        b = first[s, i ^ 1, k]
        assert a.split("_")[0] == b.split("_")[0] and a != b
    assert len({j.system.key for j in jobs if j.repeat}) == 8
    with pytest.raises(ValueError):
        design.systems("test")


@pytest.mark.parametrize("n,limit", [(0, 12288), (50001, 12288), (True, 12288), (104, 4096), (40, 12289), (3, 12288.0)])
def test_forbid_other_allowances_or_input_counts(n, limit):
    with pytest.raises(ValueError):
        settings.reserve(n, limit)


def test_request_and_projected_ceiling_are_scoped_to_this_study():
    before = (transport.request, runner.schedule, runner.request, runner.NAME, ledger.reserve, wire.MODEL)
    with pytest.raises(ArithmeticError), settings.participant(REG):
        assert runner.NAME == design.NAME
        assert ledger.reserve(50000, 12288) == 99_792_000 == transport.reserve(1, 12288)
        assert settings.projection(0, 0) == 1_099_792_000
        assert settings.projection(40_000_000, 99_792_000) == 2_019_792_000
        assert dict(pilot=300_000_000, main=3_000_000_000) == runner.LIMIT
        for stage in ("pilot", "main"):
            a = runner.fake(REG, stage, REG if stage == "main" else "")
            with pytest.raises(ValueError):
                runner.authority(stage, REG, a | dict(cap_usd=a["cap_usd"] + 0.01), True)
        with pytest.raises(RuntimeError), settings.participant(REG):
            raise AssertionError
        raise ArithmeticError
    assert before == (transport.request, runner.schedule, runner.request, runner.NAME, ledger.reserve, wire.MODEL)


def test_four_conditions_same_problem_and_ceiling_preserved_on_replay(tmp_path: Path):
    mock = Fixture("2")
    with (
        settings.participant(REG, tmp_path),
        provider.make_client(httpx2.MockTransport(mock), api_key="offline", base_url=provider.API_URL) as sdk,
    ):
        with runner.opened(tmp_path, REG, write=True, initial=True, simulated=True) as j:
            runner.admit(j, "pilot", runner.fake(REG, "pilot"))
            tape = TimedTape(j, "pilot", sdk, fixture)
            rows = [runner.conduct(job, tape) for job in design.schedule("pilot")[:4]]
            prompts = set()
            for e in j.book.events:
                if e["kind"] != "hold":
                    continue
                req = e["request"]
                assert req["max_tokens"] == 12288
                assert req["model"] == "claude-haiku-5-5"
                if e["turn"].endswith("/1"):
                    prompts.add(req["messages"][0]["content"])
            assert 2 <= len(prompts) <= 4
        with runner.opened(tmp_path, REG, write=False, initial=False, simulated=True) as j:
            partial = runner.report(j, "pilot")
            assert partial["records"] == rows
            assert not partial["summary"]["complete"] and partial["summary"]["inference"] is None


def decisive() -> list[dict[str, Any]]:
    return [
        dict(session=j.key, case=j.system.key, repeat=j.repeat, arm=j.arm, grade=dict(complete=j.arm == "python_advice"))
        for j in design.schedule("main")
        if not j.repeat and j.arm.startswith("python")
    ]


def test_exact_distribution_has_sixty_signs_instead_of_120_independent_exposures():
    rows = decisive()
    out = analysis.effects(rows)
    assert out["nonzero"] == 60 and out["delta_points"] == 100 and out["two_sided_p"] == 2**-59
    assert out["descriptive_range_points"] == [100, 100]
    for r in rows:
        r["grade"]["complete"] = False
    assert analysis.effects(rows)["two_sided_p"] == 1
    assert analysis.effects(rows)["delta_points"] == 0
    assert analysis.effects(rows)["nonzero"] == 0


def test_swapped_repeat_missing_or_wrong_workflow_cannot_enter_the_primary_test():
    rows = decisive()
    for invalid in (rows[::-1], rows[1:], [*rows[:-1], rows[0]]):
        with pytest.raises(ValueError):
            analysis.effects(invalid)
    for k, v in (("arm", "tools"), ("case", "other"), ("repeat", 1), ("grade", dict(complete=1))):
        changed = deepcopy(rows)
        changed[0][k] = v
        with pytest.raises(ValueError):
            analysis.effects(changed)
    with pytest.raises(ValueError):
        analysis.summarize("main", rows, True)
    with pytest.raises(ValueError):
        analysis.summarize("pilot", rows, True)


def test_cancelled_opposite_outcomes_do_not_make_evidence():
    subjects = {j.key: j for j in design.schedule("main")}
    rows = decisive()
    for r in rows:
        j = subjects[r["session"]]
        r["grade"]["complete"] = bool(j.system.index % 2) == j.arm.endswith("_advice")
    assert analysis.effects(rows)["nonzero"] == 0
    assert analysis.effects(rows)["two_sided_p"] == 1
