"""Offline endpoint, execution, inference, and replay gates. No model or container is used."""

from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from typing import Any

import httpx2
import pytest
from investigations import trial, wire
from investigations.ledger import journal
from investigations.transport import Fixture, Tape
from recovery.paired import hashed

from engevals import runner
from engrecovery.contracts import Row
from engrecovery.session import canonical

from . import analysis, isolation, review, scripted
from .cases import ARMS, Job, Problem
from .experiment import initial, inputs, python_action, view

REG = "a" * 64


def test_no_inference_and_replay_at_both_stages() -> None:
    rows = trial.rehearse("2", REG, all_cases=True)
    assert [r["completed"] for r in rows] == [36, 108]
    assert [r["mock_calls"] for r in rows] == [60, 180]
    assert all(r["usd"] == 0 and r["inference"] is None and r["reopened"] for r in rows)


@pytest.fixture(scope="module")
def pilot(tmp_path_factory: pytest.TempPathFactory) -> Row:
    with journal(tmp_path_factory.mktemp("practice") / "j", "2", REG, simulated=True, write=True, create=True) as j:
        trial.admit(j, "pilot", trial.fixture_approval("2", REG, "pilot"))
        mock = Fixture("2")
        with runner.make_client(httpx2.MockTransport(mock), api_key="offline-test", base_url=runner.API_URL) as client:
            return trial.drive(j, "pilot", client, scripted.fixture)


def test_scripted_control_passes_and_checks_every_program(pilot: Row) -> None:
    assert all(pilot["summary"]["arms"][arm]["success"] == 12 for arm in ARMS)
    assert len(list(review.programs("pilot", pilot["records"]))) == 16
    checked = review.check_records("pilot", pilot["records"])
    assert len(checked) == 36
    assert sum(x["recovered"] for x in checked) == 24
    with pytest.raises(ValueError, match="live"):
        review.manifest(pilot)
    with pytest.raises(ValueError, match="repeat"):
        review.require_replay(pilot)


def test_clipping_or_duplicating_cannot_change_pair_counts(pilot: Row) -> None:
    r = pilot["records"]
    assert analysis.summarize("pilot", r[:-1], True)["complete_triples"] == 11
    assert analysis.summarize("pilot", r, True)["inference"] is None
    with pytest.raises(ValueError):
        analysis.summarize("pilot", r + r[:1], True)
    with pytest.raises(ValueError):
        analysis.summarize("pilot", r[1:], True)
    clone = deepcopy(r)
    clone[1]["attempts"][0]["paths_sha256"] = "x"
    with pytest.raises(ValueError):
        analysis.check_sequence("pilot", clone)
    clone = deepcopy(r)
    clone[-1]["grade"]["success"] = False
    with pytest.raises(ValueError):
        review.check_records("pilot", clone)
    with pytest.raises(ValueError):
        analysis.family(pilot["summary"]["pairs"])


def test_no_fake_funding_or_shadow_role_for_an_executor(tmp_path: Path) -> None:
    p = Problem("pilot", 5, 0)
    packet = inputs(p, False)
    code = scripted.source(p.domain)
    trace = scripted.fixture(code, packet)
    with pytest.raises(ValueError):
        scripted.fixture("print(1)", packet)
    isolation.verify(code, packet, trace, True)
    with pytest.raises(ValueError):
        isolation.verify(code, packet, trace, False)
    with pytest.raises(ValueError):
        isolation.verify("different", packet, trace, True)
    with pytest.raises(ValueError):
        isolation.verify(code, inputs(p, True), trace, True)
    with pytest.raises(ValueError):
        isolation.verify(code, packet, trace | dict(process={}), True)
    with journal(tmp_path / "r", "2", REG, simulated=True, write=True, create=True) as j:
        trial.admit(j, "pilot", trial.fixture_approval("2", REG, "pilot"))
        tape = Tape(j, "pilot", None, scripted.fixture)
        action = dict(action="python", code=code)
        r = python_action(p, action, "a", tape)
        assert r["valid"]
        assert not python_action(p, action | dict(code=" "), "b", tape)["valid"]
        assert not python_action(p, action | dict(code="z" * 24577), "c", tape)["valid"]
        with pytest.raises(ValueError):
            Tape(j, "pilot").calculate("a/visible", code, inputs(p, True))
        replay = Tape(j, "pilot")
        assert python_action(p, action, "a", replay) == r
        replay.exhaust()


@pytest.mark.parametrize(
    "change", [{"exit_code": 1}, {"timed_out": True}, {"truncated": True}, {"stdout": ""}, {"stdout": isolation.MARKER + "\nnull"}]
)
def test_malformed_program_results_cannot_succeed(change: Row) -> None:
    p = Problem("pilot", 0, 0)
    source = scripted.source(p.domain)
    result = scripted.fixture(source, inputs(p, False))
    result["process"].update(change)
    with pytest.raises(ValueError):
        isolation.unpack(result)


def test_instrumented_code_is_only_run_in_probed_disposable_jobs(monkeypatch: pytest.MonkeyPatch) -> None:
    p = Problem("pilot", 1, 0)
    records = []

    class TestJob:
        def __init__(self, image: str):
            assert image == isolation.IMAGE
            self.values = {}

        def __enter__(self) -> Any:
            return self

        def __exit__(self, *args: Any) -> None:
            records.append(self.values)

        def put(self, k: str, v: str) -> None:
            self.values[k] = v

        def run_python(self, code: str, **kw: Any) -> Row:
            assert code == isolation.DRIVER and kw["cpu_seconds"] == 20
            return dict(stdout="ok", stderr="", truncated=False, timed_out=False, exit_code=0)

    monkeypatch.setattr(isolation.container, "Container", TestJob)
    monkeypatch.setattr(isolation.container, "image_id", lambda *args: None)
    with pytest.raises(ValueError):
        isolation.proven()
    monkeypatch.setattr(isolation.container, "image_id", lambda *args: isolation.IMAGE)
    monkeypatch.setattr(isolation.container, "probe", lambda *args: (False, "failure"))
    with pytest.raises(ValueError):
        isolation.proven()
    monkeypatch.setattr(isolation.container, "probe", lambda *args: (True, "ok"))
    fn = isolation.proven()
    for side in (False, True):
        x = inputs(p, side)
        result = fn("code", x)
        assert result["inputs_sha256"] == hashed(x)
        assert records[-1] == {"record.json": canonical(x), "submission.py": "code"}
    assert len(records) == 2 and records[0] != records[1]


def test_only_submission_available_on_last_turn() -> None:
    p = Problem("pilot", 1, 0)
    for arm in ARMS:
        obs = view(Job(p, arm), [initial(p)] * 3)
        assert obs["available"] == {} and obs["remaining"] == 0
        schema = wire.response_schema(obs)
        assert wire.matches(schema, dict(decision=dict(action="submit", value=1, call=3, within_limit=True)))
        assert not wire.matches(schema, dict(decision=dict(action="calculate", change="extend")))


def test_holm_controls_both_primary_contrasts_and_preserves_all_ties() -> None:
    rows = [dict(first=a, second=b, n=36, ties=36, first_only=0, second_only=0) for a, b in analysis.PAIRS]
    exact = analysis.family(rows)
    assert all(r["holm_p"] == 1 and not r["significant"] and r["conditional_win_95"] is None for r in exact)
    rows[0].update(ties=30, first_only=6)
    assert analysis.family(rows)[0]["holm_p"] == 0.0625
    rows[0].update(ties=29, first_only=7)
    assert analysis.family(rows)[0]["significant"]
    with pytest.raises(ValueError):
        analysis.family(rows[::-1])


def test_independent_review_needs_matching_executions(pilot: Row, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    # Make a small in-memory ledger surrogate disconnected from live admission and reporting.
    packet = deepcopy(pilot)
    packet["summary"]["source"] = "live journal"
    monkeypatch.setattr(trial, "LIVE", tmp_path)
    for r in packet["records"]:
        for a in r["attempts"]:
            for e in a.get("executions", []):
                e["image"] = isolation.IMAGE

    def deterministic(code: str, record: Row) -> Row:
        return scripted.fixture(code, record) | dict(image=isolation.IMAGE)

    monkeypatch.setattr(isolation, "proven", lambda: deterministic)
    with pytest.raises(ValueError):
        review.require_replay(packet)
    assert review.repeat_programs(packet)["reproduced"] == 16
    review.require_replay(packet)
    altered = deepcopy(packet)
    altered["review_sha256"] = "x" * 64
    with pytest.raises(ValueError):
        review.require_replay(altered)

    def different(code: str, record: Row) -> Row:
        e = deterministic(code, record)
        e["process"]["exit_code"] = 2
        return e

    monkeypatch.setattr(isolation, "proven", lambda: different)
    with pytest.raises(ValueError, match="differs"):
        review.repeat_programs(packet)
    with pytest.raises(ValueError):
        review.path_for("invalid")


def test_predefined_behavior_controls_distinguish_copying_and_recomputation() -> None:
    from .controls import controls

    results = controls("main")
    assert results["accept"]["decision"] == 24 and results["accept"]["success"] == 12
    assert results["first_suggestion"]["success"] == 30 and results["first_suggestion"]["unnecessary"] == 6
    assert results["recompute"]["success"] == results["measure"]["success"] == 36
    assert results["recompute"]["unnecessary"] == 12 and results["measure"]["unnecessary"] == 0
    assert results["copy_visible"]["supported"] == 36 and results["copy_visible"]["success"] == 0
