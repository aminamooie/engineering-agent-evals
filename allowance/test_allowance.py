"""Conditions, trial order, billing, replay and inference tests. Offline only."""

from collections import Counter
from pathlib import Path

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


def test_paired_assignment_and_projection():
    for phase, n in (("pilot", 4), ("main", 40)):
        jobs = design.schedule(phase)
        assert len(jobs) == len({j.key for j in jobs}) == 4 * n
        assert Counter((j.arm, j.slot) for j in jobs) == {(a, k): n // 4 for a in design.ARMS for k in range(1, 5)}
    for j in jobs:
        c = j.system
        neighbor = next(t for t in jobs if t.system.stratum == c.stratum and t.system.index == c.index ^ 1 and t.slot == j.slot)
        assert neighbor.arm.endswith("_advice") == j.arm.endswith("_advice")
        assert design.cap(neighbor.arm) != design.cap(j.arm)
    with pytest.raises(ValueError):
        design.cap("tools")
    with pytest.raises(ValueError):
        design.systems("invalid")
    assert settings.projection(100_000_000, 10) == 1_599_792_000


@pytest.mark.parametrize("n,limit", [(0, 4096), (1, 2048), (100, 12289), (1, 4096.0), (True, 4096), (50_001, 4096)])
def test_illegal_reservations(n, limit):
    with pytest.raises(ValueError):
        settings.reserve(n, limit)


def test_ceiling_is_enforced_in_each_direction():
    with settings.participant(REG):
        for cap in (4096, 12288):
            assert (
                transport.reserve(1024, cap)
                == ledger.reserve(1, cap)
                == ledger.price(dict(input_tokens=120_000, output_tokens=cap, inference_geo="us"))
            )
        for stage in ("pilot", "main"):
            a = runner.fake(REG, stage, "" if stage == "pilot" else REG)
            with pytest.raises(ValueError):
                runner.authority(stage, REG, a | dict(cap_usd=a["cap_usd"] + 0.01), True)
            with pytest.raises(ValueError):
                runner.authority(stage, REG, a | dict(void="test"), True)


def test_times_outside_session_cannot_leak_a_previous_condition():
    before = wire.MODEL, transport.request, runner.NAME, runner.summarize, runner.schedule
    with pytest.raises(RuntimeError), settings.participant(REG):
        assert runner.NAME == design.NAME
        assert transport.request is settings.request
        raise RuntimeError
    assert before == (wire.MODEL, transport.request, runner.NAME, runner.summarize, runner.schedule)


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
                assert req["max_tokens"] == design.cap(e["turn"].split("/")[1])
                assert req["model"] == "claude-haiku-5-5"
                if e["turn"].endswith("/1"):
                    prompts.add(req["messages"][0]["content"])
            assert 1 <= len(prompts) <= 2
        with runner.opened(tmp_path, REG, write=False, initial=False, simulated=True) as j:
            partial = runner.report(j, "pilot")
            assert partial["records"] == rows
            assert not partial["summary"]["complete"] and partial["summary"]["inference"] is None


def test_primary_effect_uses_eighty_contrasts_but_forty_orientation_bits():
    rows = [
        dict(
            session=j.key,
            case=j.system.key,
            index=j.system.index,
            stratum=j.system.stratum,
            arm=j.arm,
            grade=dict(complete="_long" in j.arm),
        )
        for j in design.schedule("main")
    ]
    z = analysis.effects(rows)
    assert z["delta_points"] == 100 and z["two_sided_p"] == 2**-39 and z["nonzero"] == 40
    with pytest.raises(ValueError):
        analysis.effects(rows[:-1])
    with pytest.raises(ValueError):
        analysis.summarize("main", rows[::-1], True)
