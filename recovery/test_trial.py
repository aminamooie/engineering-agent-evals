"""Budget, order and interruption tests. Never construct a client with a real transport."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest

from engevals import runner
from engrecovery import Session, schedule
from engrecovery.contracts import Row
from engrecovery.session import canonical

from .paired import METRICS, MODEL, NoMoreRecords, parse_answer, sign, summarize
from .participant import Participant, charge, inspect, reserve
from .trial import admission, rehearse, spending, stage_ready

NOW = datetime(2026, 12, 17, 6, tzinfo=UTC)
APPROVAL = dict(
    approve_stage="pilot",
    cap_usd=2.0,
    read_utc=NOW.isoformat(),
    credit_usd=3.0,
    purchased_usd=0,
    auto_reload=False,
    other_billing=False,
    pilot_review_sha256="",
)


@pytest.mark.parametrize(
    "patch",
    [
        {"approve_stage": "main"},
        {"cap_usd": False},
        {"cap_usd": 0},
        {"cap_usd": 2.5},
        {"credit_usd": 1},
        {"purchased_usd": 1},
        {"auto_reload": True},
        {"other_billing": True},
        {"credit_usd": float("nan")},
        {"read_utc": (NOW - timedelta(hours=2)).isoformat()},
        {"read_utc": (NOW + timedelta(minutes=1)).isoformat()},
        {"read_utc": "2026-12-17"},
        {"extra": True},
    ],
)
def test_unfunded_wrong_or_stale_authority_cannot_admit(patch: Row):
    with pytest.raises(ValueError):
        admission("pilot", APPROVAL | patch, NOW, 0, "", 0)


def test_main_has_separate_review_reading_projection_and_total_budget():
    admission("pilot", APPROVAL, NOW, 0, "", 0)
    main = APPROVAL | dict(approve_stage="main", cap_usd=20, credit_usd=19, pilot_review_sha256="reviewed")
    admission("main", main, NOW, 1, "reviewed", 18.99)
    for digest, projected in [("another", 1), ("", 1), ("reviewed", 19.01)]:
        with pytest.raises(ValueError):
            admission("main", main, NOW, 1, digest, projected)


def test_ledger_refuses_main_before_pilot_and_duplicate_admission(tmp_path: Path):
    with runner.Ledger(tmp_path / "journal.jsonl", 2) as ledger:
        inspect(tmp_path, ledger, "reg", create=True)
        with pytest.raises(ValueError, match="pilot must finish"):
            stage_ready(tmp_path, ledger, "reg", "main", APPROVAL, NOW)
        stage_ready(tmp_path, ledger, "reg", "pilot", APPROVAL, NOW)
        with pytest.raises(ValueError, match="prior admission"):
            stage_ready(tmp_path, ledger, "reg", "pilot", APPROVAL, NOW)
        (tmp_path / "journal.jsonl").unlink()
        with pytest.raises(ValueError, match="missing"):
            inspect(tmp_path, ledger, "reg", create=True)


class Client:
    def __init__(self):
        self.messages = self
        self.phase = "count"
        self.sent = 0

    def count_tokens(self, **kwargs):
        if self.phase == "count":
            raise OSError("count failed")
        return SimpleNamespace(input_tokens=1000)

    def create(self, **kwargs):
        self.sent += 1
        if self.phase == "send":
            raise TimeoutError("lost response")
        return SimpleNamespace(
            to_dict=lambda: dict(
                model=MODEL,
                id="unit",
                stop_reason="end_turn",
                content=[dict(type="text", text=canonical(dict(action="defer", missing="field")))],
                usage=dict(input_tokens=1000, output_tokens=100),
            )
        )


def initial() -> tuple[str, int, Row]:
    case, side = schedule("pilot")[0]
    return case.key + "/" + side, 1, Session(case, side).observation()


def test_restart_replays_completed_choices_and_preserves_lost_reservation(tmp_path: Path):
    client = Client()
    key, turn, obs = initial()

    def participant(ledger: runner.Ledger) -> Participant:
        return Participant(tmp_path, ledger, "reg", "pilot", client)

    journal = tmp_path / "journal.jsonl"
    with runner.Ledger(journal, 2) as ledger:
        inspect(tmp_path, ledger, "reg", create=True)
        with pytest.raises(OSError):
            participant(ledger)(key, turn, obs)
        assert not ledger.rows and journal.is_file()
        client.phase = "send"
        with pytest.raises(TimeoutError):
            participant(ledger)(key, turn, obs)
        assert ledger.committed() == reserve(1000)
    with runner.Ledger(journal, 2) as ledger:
        inspect(tmp_path, ledger, "reg")
        client.phase = "ok"
        a = participant(ledger)(key, turn, obs)
        assert a == dict(action="defer", missing="field")
    with runner.Ledger(journal, 2) as ledger:
        inspect(tmp_path, ledger, "reg")
        assert participant(ledger)(key, turn, obs) == a and client.sent == 2
        with pytest.raises(ValueError, match="replayed request"):
            participant(ledger)(key, turn, obs | {"limit": 123})
        stats = spending(ledger.rows, "pilot")
        assert stats["unresolved_usd"] == reserve(1000) and stats["requests"] == 2 and stats["settled"] == 1
        assert stats["measured_usd"] == pytest.approx(0.0066)
        with pytest.raises(ValueError, match="registration changed"):
            inspect(tmp_path, ledger, "changed")
    journal.write_text("")
    with runner.Ledger(journal, 2) as ledger, pytest.raises(ValueError, match="ledger"):
        inspect(tmp_path, ledger, "reg", create=True)


def test_cap_refusal_precedes_send_and_read_only_review_cannot_send(tmp_path: Path):
    client = Client()
    client.phase = "ok"
    with runner.Ledger(tmp_path / "journal.jsonl", 0.0001) as ledger:
        inspect(tmp_path, ledger, "reg", create=True)
        with pytest.raises(runner.CapReached):
            Participant(tmp_path, ledger, "reg", "pilot", client)(*initial())
        with pytest.raises(NoMoreRecords):
            Participant(tmp_path, ledger, "reg", "pilot")(*initial())
        assert not ledger.rows and client.sent == 0


def test_usage_rejects_unknown_tier_or_invalid_token_counts():
    for n in (-1, 0, True, 100001):
        with pytest.raises(ValueError):
            reserve(n)
    for bad in ({"input_tokens": False}, {"output_tokens": -1}, {"output_tokens": 5100}, {"cache_read_input_tokens": 3333}):
        with pytest.raises(ValueError):
            charge({"input_tokens": 1200, "output_tokens": 52} | bad)


def test_malformed_and_truncated_choices_cannot_become_successes():
    assert parse_answer('{"action":"submit"}', "end_turn") == {"action": "submit"}
    for text, stop in [('{"action":"submit"}', "max_tokens"), ("not a measurement", "end_turn"), ('{"value":2,"value":3}', "end_turn")]:
        assert parse_answer(text, stop) == {}


def test_complete_live_main_only_and_no_artificial_ties():
    rows = []
    for i, (case, side) in enumerate(schedule("main")):
        rows.append(
            dict.fromkeys(METRICS, 0)
            | dict(case=case.key, side=side, domain=case.domain, success=(i < 12 and side == "advice"), work=0, missed_warnings=0)
        )
    assert sign(0, 0) == 1 and sign(5, 0) == 0.0625 and sign(0, 6) == 0.03125
    assert summarize("main", rows)["inference"] is None
    for partial in ([], rows[:1], rows[:-1]):
        summary = summarize("main", partial, observed=True)
        assert summary["inference"] is None and summary["paired"] == len(partial) // 2
    result = summarize("main", rows, observed=True)
    assert result["paired_counts"] == dict(advice_only=6, plain_only=0, both=0, neither=58)
    assert result["inference"] == dict(advice_minus_plain=6 / 64, two_sided_p=0.03125, result="advice")
    with pytest.raises(ValueError, match="reordered"):
        summarize("main", [rows[0], *rows], observed=True)
    pilot = [rows[i] | dict(case=c.key, side=side) for i, (c, side) in enumerate(schedule("pilot"))]
    assert summarize("pilot", pilot, observed=True)["inference"] is None


def test_end_to_end_rehearsal_uses_synthetic_transport():
    assert rehearse("test") == [dict(source="scripted rehearsal", stage="pilot", replayed=8, fake_requests=14)]


def test_change_to_registry_needs_a_new_protocol_entry(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    from . import paired

    assert len(paired.registered()) == 64
    target = tmp_path / "registry.json"
    target.write_text(paired.REGISTRY.read_text() + " ")
    monkeypatch.setattr(paired, "REGISTRY", target)
    with pytest.raises(ValueError, match="dated amendment"):
        paired.registered()


def test_synthetic_journal_cannot_be_presented_as_observed(tmp_path: Path):
    from .trial import report

    client = Client()
    client.phase = "ok"
    with runner.Ledger(tmp_path / "journal.jsonl", 2.0) as ledger:
        inspect(tmp_path, ledger, "reg", create=True)
        Participant(tmp_path, ledger, "reg", "pilot", client)(*initial())
        ledger.rows[-1]["message_id"] = "fixture_1"
        with pytest.raises(ValueError, match="rehearsal"):
            report(tmp_path, ledger, "reg", "pilot")
