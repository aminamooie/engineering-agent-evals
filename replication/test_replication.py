"""Confirm participant, controls, allocation and analysis before enabling any external work."""

from collections import Counter
from itertools import product
from math import comb
from pathlib import Path

import httpx2
import pytest
from environments.scripted import fixture
from factorial import analysis, runner, study
from factorial.design import ARMS
from factorial.timing import TimedTape
from investigations import ledger, transport, wire
from investigations.transport import Fixture

from engevals import runner as provider

from . import design, settings

REG = "1" * 64


def test_allocation_retains_matching_and_has_independent_complementary_orientations():
    for stage, n in (("pilot", 16), ("main", 512)):
        jobs = design.schedule(stage)
        assert len({j.key for j in jobs}) == len(jobs) == n
        for repeat in {j.repeat for j in jobs}:
            subset = [j for j in jobs if j.repeat == repeat]
            assert Counter((j.arm, j.slot) for j in subset) == {(a, k): len(subset) // 16 for a, k in product(ARMS, range(1, 5))}
        for j in jobs:
            if stage == "main" and not j.repeat:
                neighbor = next(c for c in design.systems(stage) if c.stratum == j.system.stratum and c.index == j.system.index ^ 1)
                reverse = j.arm.removesuffix("_advice") if j.arm.endswith("_advice") else j.arm + "_advice"
                assert design.order(neighbor, stage, 0)[j.slot - 1] == reverse


def test_power_example_and_minimum_discordance():
    assert analysis.tail([1] * 5) > 0.05 > analysis.tail([1] * 6)
    assert analysis.tail([1] * 14 + [-1] * 6) > 0.05 > analysis.tail([1] * 15 + [-1] * 5)
    assert sum(comb(20, i) * 0.8**i * 0.2 ** (20 - i) for i in range(15, 21)) == pytest.approx(0.80421, abs=0.00001)


@pytest.mark.parametrize("count,expected", [(100_000, 10_050_000), (100_001, 50_250_500)])
def test_actual_tariff_and_holds(count, expected):
    usage = dict(input_tokens=count, output_tokens=100, inference_geo="global")
    assert settings.price(usage) == expected
    assert settings.price(usage | dict(inference_geo="us")) == expected * 11 // 10
    assert settings.reserve(1000, 4096) > settings.price(usage | dict(input_tokens=120_000, output_tokens=4096))
    with pytest.raises(ValueError):
        settings.price(usage | dict(cache_read_input_tokens=2))


@pytest.mark.parametrize("count,output", [(0, 4096), (True, 4096), (50_001, 4096), (1, 4095), (1000, 4096.0)])
def test_unexpected_limits_stop_before_a_message(count, output):
    with pytest.raises(ValueError):
        settings.reserve(count, output)


def test_participant_is_restored_even_on_failure_and_cannot_reenter():
    before = (runner.schedule, study.inherited, wire.MODEL, ledger.MODEL, ledger.price, transport.reserve, runner.check)
    with pytest.raises(ArithmeticError), settings.participant(REG):
        assert runner.schedule is design.schedule
        assert wire.MODEL == ledger.MODEL == transport.MODEL == runner.MODEL == settings.PARTICIPANT
        with pytest.raises(RuntimeError), settings.participant(REG):
            raise AssertionError
        raise ArithmeticError
    assert before == (runner.schedule, study.inherited, wire.MODEL, ledger.MODEL, ledger.price, transport.reserve, runner.check)


def test_dedicated_external_directory_and_cumulative_limit_required(tmp_path: Path):
    with pytest.raises(ValueError), settings.participant(REG, settings.ROOT):
        raise AssertionError
    with settings.participant(REG, tmp_path):
        assert tmp_path == runner.trial.LIVE
        for stage in design.STAGES:
            example = runner.fake(REG, stage, "" if stage == "pilot" else "a" * 64)
            assert runner.authority(stage, REG, example, True) == settings.LIMIT[stage]
            with pytest.raises(ValueError):
                runner.authority(stage, REG, example | dict(cap_usd=example["cap_usd"] + 0.001), True)
            with pytest.raises(ValueError):
                runner.authority(stage, REG, example | dict(void="erase"), True)
        assert settings.projection(40_000_000, 77_264_000) == 1_997_264_000


def test_same_visible_inputs_no_treatment_label_and_native_haiku_output_contract():
    with settings.participant(REG):
        for c in design.systems("pilot"):
            p, m = design.inherited(c.key)
            for arm in ("tools", "python"):
                j = design.Session(c, 0, arm, 1)
                base = study.observation(j, m, [])
                other = study.observation(design.Session(c, 0, arm + "_advice", 2), m, study.recommendations(c, p, m))
                other["calls"][0]["recommendations"] = []
                assert other == base and c.key not in str(base)
                prompt = wire.request(base)
                assert prompt["model"] == settings.PARTICIPANT
                assert prompt["output_config"]["effort"] == "medium" and prompt["max_tokens"] == 4096
                assert prompt["thinking"] == {"type": "adaptive"}


def test_durable_interruption_reuses_receipt_and_fixture_cannot_enter_live_journal(tmp_path: Path):
    mock = Fixture("2")
    with (
        settings.participant(REG, tmp_path),
        provider.make_client(httpx2.MockTransport(mock), api_key="offline", base_url=provider.API_URL) as sdk,
    ):
        job = design.schedule("pilot")[0]
        with runner.opened(tmp_path, REG, write=True, initial=True, simulated=True) as j:
            runner.admit(j, "pilot", runner.fake(REG, "pilot"))
            tape = TimedTape(j, "pilot", sdk, fixture)
            tape.ask(
                job.key + "/1",
                study.observation(
                    job,
                    design.inherited(job.system.key)[1],
                    study.recommendations(job.system, *design.inherited(job.system.key)) if job.arm.endswith("_advice") else [],
                ),
            )
            assert j.book.paid == 150_000
        with pytest.raises(ValueError), runner.opened(tmp_path, REG, write=True, initial=True):
            raise AssertionError
        with runner.opened(tmp_path, REG, write=True, initial=False, simulated=True) as j:
            runner.admit(j, "pilot", runner.fake(REG, "pilot", name="resumed"))
            record = study.conduct(job, TimedTape(j, "pilot", sdk, fixture))
            assert record["timing"] == {"resumed": True}
            assert mock.calls == mock.counts == record["turns"]
            assert j.book.paid == mock.calls * 150_000
            summary = runner.report(j, "pilot")["summary"]
            assert summary["inference"] is None and not summary["complete"]
