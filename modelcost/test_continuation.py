"""Offline checks of the continuing queue. Network calls always go to an in-memory SDK transport."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx2
import pytest
from followup import models as m
from followup.test_models import MAKE_CLIENT, FakeAPI, opus_settings, read_table

from engevals import harness, runner
from engrecovery.contracts import Row

from . import analysis
from . import authority as a


def request(key: str = a.S, stage: str = "pilot", **kwargs: Any) -> Row:
    return {
        **dict(
            policy=a.POLICY,
            model=key,
            stage=stage,
            mode="live",
            registration="f" * 64,
            admission_id="stage-1",
            cap_usd=2,
            review="e" * 64 if stage == "main" else "",
        ),
        **kwargs,
    }


def save(tmp_path: Path, data: Row) -> Path:
    p = tmp_path / "a.json"
    p.write_text(json.dumps(data))
    return p


@pytest.fixture
def fake(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> FakeAPI:
    monkeypatch.setattr(m, "MODELS_ROOT", tmp_path / "runs" / "models")
    monkeypatch.setattr(a, "LIVE", tmp_path)
    (tmp_path / "operator.lock").touch()
    monkeypatch.setattr(a, "check", lambda: "f" * 64)
    monkeypatch.setattr(a, "original", lambda: None)
    monkeypatch.setattr(runner, "oracle_problems", lambda: ())
    real = m.state
    monkeypatch.setattr(m, "state", lambda k: "finished" if k == a.H else real(k))
    api = FakeAPI(counted=1000, input_tokens=1000)

    def test_client(**kw: Any) -> Any:
        return MAKE_CLIENT(httpx2.MockTransport(api), api_key="offline", base_url=runner.API_URL, **kw)

    monkeypatch.setattr(runner, "make_client", test_client)
    return api


def test_frozen_model_and_operational_sources_match_registration() -> None:
    assert len(a.check()) == 64
    assert all(0 < limit < 10 for limit in a.LIMITS.values())
    assert [m.MODELS[k].effort for k in (a.H, a.S)] == ["medium", "high"]


@pytest.mark.parametrize(
    "key,stage,amount",
    [
        (a.S, "pilot", 2.01),
        (a.H, "main", 5.01),
        (a.S, "main", 9.81),
        (a.H, "pilot", 0.1),
        (a.S, "main", True),
        (a.S, "main", 0),
        (a.S, "main", float("nan")),
        (a.S, "main", float("inf")),
    ],
)
def test_cap_never_reopens_the_past_pilot_or_transfers_between_models(key: str, stage: str, amount: Any) -> None:
    with pytest.raises(ValueError):
        a.validate_authority(request(key, stage, cap_usd=amount), key, stage, "f" * 64)


@pytest.mark.parametrize(
    "change",
    [
        dict(mode="replay"),
        dict(policy="old"),
        dict(registration="0" * 64),
        dict(admission_id="  "),
        dict(review="abc"),
        dict(unregistered=True),
        dict(model="other"),
    ],
)
def test_no_charge_for_wrong_authority(change: Row, tmp_path: Path, fake: FakeAPI) -> None:
    with pytest.raises(ValueError):
        a.run(a.S, "pilot", save(tmp_path, request(**change)))
    assert fake.routes == [] and not m.started(a.S)


def test_no_live_transport_before_queue_predecessor_is_final(monkeypatch: pytest.MonkeyPatch, fake: FakeAPI, tmp_path: Path) -> None:
    monkeypatch.setattr(m, "state", lambda k: "waiting")
    with pytest.raises(ValueError, match="earlier"):
        a.run(a.S, "pilot", save(tmp_path, request()))
    assert fake.routes == []


def test_preflight_has_no_authority_to_pay_for_another_model(tmp_path: Path, fake: FakeAPI) -> None:
    fake.model_id = a.H
    with pytest.raises(ValueError, match="identity"):
        a.run(a.S, "pilot", save(tmp_path, request()))
    assert not m.started(a.S)
    assert "POST /v1/messages" not in fake.routes


def test_real_runner_in_memory_and_manual_pilot_review(tmp_path: Path, fake: FakeAPI) -> None:
    result = a.run(a.S, "pilot", save(tmp_path, request()))
    assert result["graded"] == 4 and result["state"] == "waiting"
    rendered = (m.folder(a.S) / "PILOT.md").read_text()
    assert "Standing policy" in rendered and "credit" not in rendered and "9.80" in rendered
    assert set(fake.named) == {(a.S, "high")}
    assert fake.routes.count("POST /v1/messages") == 4
    assert not m.console_file().exists() and opus_settings()
    assert a.verify_admissions("f" * 64) == {"stage-1"}
    assert not m.validate(a.S)
    packet = analysis.stage_report(a.S, "pilot")
    assert packet["replayed"] == 4 and packet["totals"]["passes"] == 0
    assert packet["totals"]["physics_assessable"] == 0 and packet["spending"]["calls"] == 4
    assert abs(packet["spending"]["usage_usd"] - result["committed"]) < 1e-10
    with pytest.raises(ValueError, match="previously used"):
        a.run(a.S, "pilot", save(tmp_path, request()))
    with pytest.raises(ValueError, match="closed"):
        a.run(a.S, "pilot", save(tmp_path, request(admission_id="again")))
    with pytest.raises(ValueError, match="pilot review"):
        a.run(a.S, "main", save(tmp_path, request(a.S, "main", admission_id="main")))
    read = m.folder(a.S) / "PILOT_READ.md"
    read.write_text(read_table())
    identity = a.review_id(a.S)
    approved = request(a.S, "main", admission_id="main", review=identity, cap_usd=9.8)
    stage = a.readiness(a.S, "main", "f" * 64, approved)
    assert stage["committed_at_start"] == result["committed"] and stage["journal_lines"] == 8
    assert not stage["points"] and stage["cap"] == 9.8
    with pytest.raises(ValueError, match="cannot fit"):
        a.readiness(a.S, "main", "f" * 64, {**approved, "cap_usd": result["committed"] + 0.01})
    read.write_text(read_table() + "Review amended.\n")
    with pytest.raises(ValueError, match="review changed"):
        a.readiness(a.S, "main", "f" * 64, approved)
    assert fake.routes.count("POST /v1/messages") == 4


def test_completed_fake_main_all_replayed_no_duplicate_spending(tmp_path: Path, fake: FakeAPI) -> None:
    a.run(a.S, "pilot", save(tmp_path, request()))
    root = m.folder(a.S)
    (root / "PILOT_READ.md").write_text(read_table())
    receipt = a.review_id(a.S)
    approval = request(a.S, "main", admission_id="new", review=receipt, cap_usd=9.8)
    result = a.run(a.S, "main", save(tmp_path, approval))
    assert result["graded"] == 160 and result["state"] == "finished"
    assert fake.routes.count("POST /v1/messages") == 164
    assert a.review_id(a.S) == receipt
    assert a.verify_admissions("f" * 64) == {"stage-1", "new"}
    with pytest.raises(ValueError, match="closed"):
        a.readiness(a.S, "main", "f" * 64, {**approval, "admission_id": "another"})
    packet = analysis.stage_report(a.S, "main")
    assert packet["replayed"] == 160 and packet["totals"]["graded"] == 160 and packet["totals"]["passes"] == 0
    assert 0 < packet["spending"]["usage_usd"] < result["committed"] < 9.8
    # The prefix used at promotion to main must still match after all 160 calls.
    path = root / "journal.jsonl"
    lines = path.read_text().splitlines()
    lines[0] = json.dumps({**json.loads(lines[0]), "counted_input_tokens": 999})
    path.write_text("\n".join(lines) + "\n")
    with pytest.raises(ValueError, match="history changed"):
        a.verify_admissions("f" * 64)


def test_lost_journal_cannot_be_replaced_even_after_empty_admission(tmp_path: Path, fake: FakeAPI) -> None:
    stage = a.readiness(a.S, "pilot", "f" * 64, request())
    a.admit(stage)
    path = m.folder(a.S) / "journal.jsonl"
    assert path.read_bytes() == b""
    with pytest.raises(ValueError, match="previously used"):
        a.readiness(a.S, "pilot", "f" * 64, request())
    a.readiness(a.S, "pilot", "f" * 64, request(admission_id="different"))
    path.unlink()
    with pytest.raises(ValueError, match="missing"):
        a.ledger_problems(a.S)
    with pytest.raises(ValueError, match="recreate"):
        a.admit(stage)
    assert not path.exists() and fake.routes == []


def test_spending_between_preview_and_append_or_unpriced_attempt_blocks_retry(fake: FakeAPI) -> None:
    stage = a.readiness(a.S, "pilot", "f" * 64, request())
    a.admit(stage)
    path = m.folder(a.S) / "journal.jsonl"
    run = m.plan_of(a.S, "pilot")[0][0]
    with runner.Ledger(path, 2) as ledger:
        ledger.hold(run, 0.05, model=a.S, effort="high")
    with pytest.raises(ValueError, match="changed"):
        a.admit(stage)
    with pytest.raises(ValueError, match="unresolved"):
        a.ledger_problems(a.S)
    assert fake.routes == []


def test_mutual_exclusion_even_when_two_studies_differ(fake: FakeAPI) -> None:
    with a.exclusive(), pytest.raises(BlockingIOError), a.exclusive():
        raise AssertionError("second operator admitted")


def test_malformed_or_repeated_citations_get_no_supplementary_credit() -> None:
    base = {"tool": "simulate_implicit", "status": "ok"}
    args = {"confirmation_call": 1, "refinement_call": 2, "t_half_sim_s": 0.3}
    log = [dict(base, seq=1), dict(base, seq=2), {"seq": 3, "tool": "report", "status": "ok", "args": args}]
    assert analysis.cited_pair(log)
    for field, bad in [
        ("confirmation_call", True),
        ("refinement_call", 1),
        ("refinement_call", 0),
        ("confirmation_call", 3),
        ("t_half_sim_s", None),
    ]:
        assert analysis.cited_pair([*log[:2], {**log[-1], "args": {**args, field: bad}}]) is None
    assert analysis.cited_pair([]) is None
    assert analysis.cited_pair([{**log[0], "status": "unavailable"}, *log[1:]]) is None


def test_historical_score_preserved_when_short_window_is_detected() -> None:
    path = m.opus_record() / "main/self_reporting/finite_pulse-03-r1.jsonl"
    result = analysis.read_one(path, {case.id: case for case in harness.load_cases()})
    assert result["passed"] and result["source"] == "confirmation" and result["evidence"]["window_flag"]
    totals = analysis.aggregate([result])
    assert totals["passes"] == totals["exact_confirmation"] == 1
    assert totals["stricter_pass"] == 0 and totals["short_window"] == 1


def test_cannot_remove_admission_but_retain_its_calls(tmp_path: Path, fake: FakeAPI) -> None:
    a.run(a.S, "pilot", save(tmp_path, request()))
    (m.folder(a.S) / "stages.jsonl").unlink()
    with pytest.raises(ValueError, match="without a stage"):
        a.verify_admissions("f" * 64)
    with pytest.raises(ValueError, match="unadmitted"):
        a.ledger_problems(a.S)


def authorized() -> Row:
    return request(a.S, "main", policy=a.S72, review=a.S72_REVIEW, registration=a.STUDY, cap_usd=13, amendment=a.shared.sha(a.EXTENSION))


def test_sonnet_specific_limit_is_cumulative_and_does_not_alter_pilot() -> None:
    assert a.check() == a.STUDY
    assert a.validate_authority(authorized(), a.S, "main", a.STUDY) == 13
    assert a.LIMITS[a.S, "main"] == 9.8
    assert a.LIMITS[a.S, "pilot"] == 2
    assert a.LIMITS[a.H, "main"] == 5


@pytest.mark.parametrize(
    "change",
    [
        dict(cap_usd=13.00001),
        dict(cap_usd=float("nan")),
        dict(cap_usd=True),
        dict(model=a.H),
        dict(stage="pilot", review="", cap_usd=2),
        dict(registration="0" * 64),
        dict(policy=a.POLICY),
        dict(review="e" * 64),
        dict(amendment="a" * 64),
        dict(admission_id=""),
    ],
)
def test_sonnet_extension_is_not_transferable(change: Row, fake: FakeAPI, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(a, "check", lambda: a.STUDY)
    item = {**authorized(), **change}
    with pytest.raises(ValueError):
        a.run(item["model"], item["stage"], save(tmp_path, item))
    assert fake.routes == []


def test_sonnet_extension_detects_changes_outside_admission_files(monkeypatch: pytest.MonkeyPatch) -> None:
    data = a.inventory()
    data["files"]["modelcost/analysis.py"] = "0" * 64
    monkeypatch.setattr(a, "inventory", lambda: data)
    with pytest.raises(ValueError, match="funding amendment"):
        a.check()
