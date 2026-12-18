"""Restart and response-order tests, including interruption between two branches."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from recovery.paired import MODEL

from engrecovery.contracts import Row
from engrecovery.session import canonical, decode

from .account import hold, money
from .cases import max_requests, schedule
from .engine import Pending
from .journal import journal
from .policies import measure
from .transport import Tape
from .trial import admit, execute, rehearse, review, simulate_approval

REG = "unit-tests"
NOW = datetime(2026, 12, 18, 2, tzinfo=UTC)
AFTER = NOW + timedelta(hours=1)
FIRST = simulate_approval("pilot", REG, NOW)
SECOND = simulate_approval("pilot", REG, AFTER)


class Offline:
    """An injected, stateful, no-network endpoint. Ordinary prices use artificial usage."""

    def __init__(self, *, interrupt: int = 0, timeout: bool = False, refuse: bool = False):
        self.messages = self
        self.interrupt = interrupt
        self.timeout = timeout
        self.refuse = refuse
        self.total = 0
        self.calls: list[Row] = []

    def count_tokens(self, **kw: Any) -> SimpleNamespace:
        self.total += 1
        if self.total == self.interrupt and not self.timeout:
            raise RuntimeError("count interrupted")
        return SimpleNamespace(input_tokens=100)

    def create(self, **kw: Any) -> SimpleNamespace:
        if self.total == self.interrupt and self.timeout:
            raise RuntimeError("connection dropped")
        obs = decode(kw["messages"][0]["content"])
        self.calls.append(obs)
        r = dict(
            model=MODEL,
            id="mock1b-" + str(self.total),
            stop_reason="refusal" if self.refuse else "end_turn",
            content=[{"type": "text", "text": "declined" if self.refuse else canonical(measure(obs))}],
            usage={"input_tokens": 100, "output_tokens": 50},
        )
        return SimpleNamespace(to_dict=lambda: r)


def test_sdk_rehearsal_reopens_all_pilot_records() -> None:
    got = rehearse("fixture-tests")
    assert got == [
        dict(
            stage="pilot",
            source="offline SDK rehearsal",
            cases=6,
            systems=2,
            branches=14,
            mock_messages=34,
            replay_after_restart=True,
            real_spend_usd=0,
            inference=None,
        )
    ]


@pytest.mark.parametrize("interrupt", [1, 2, 4, 7, 8])
def test_interruption_reuses_initial_diagnosis_and_every_saved_reply(tmp_path: Path, interrupt: int) -> None:
    client = Offline(interrupt=interrupt)
    root = tmp_path / "journal"
    with journal(root, REG, simulated=True, create=True) as j:
        admit(j, "pilot", FIRST, NOW)
        with pytest.raises(RuntimeError, match="count interrupted"):
            execute(j, "pilot", client)
    with journal(root, REG, simulated=True) as j:
        view = review(j, "pilot")["summary"]
        assert view["spending"]["settled"] == interrupt - 1
        assert not view["spending"]["pending_digest"] and not view["complete"]
        if interrupt in (2, 4, 7):
            assert view["saved_answers_in_partial_case"] == interrupt - 1
        with pytest.raises(ValueError):
            admit(j, "pilot", FIRST, NOW)
        with pytest.raises(ValueError, match="finish"):
            admit(j, "main", simulate_approval("main", REG, AFTER, "x"), AFTER)
        admit(j, "pilot", SECOND, AFTER)
        result = execute(j, "pilot", client)
        assert result["summary"]["complete"] and len(client.calls) == 34
        assert sum(m["stage"] == "inspect" for m in client.calls) == 6
        assert [e["observation"] for r in result["records"] for e in r["events"]] == client.calls
        assert result["summary"]["spending"]["settled"] == 34
        assert result == review(j, "pilot")


def test_timeout_does_not_authorize_an_automatic_retry(tmp_path: Path) -> None:
    client = Offline(interrupt=2, timeout=True)
    root = tmp_path / "journal"
    with journal(root, REG, simulated=True, create=True) as j:
        admit(j, "pilot", FIRST, NOW)
        with pytest.raises(RuntimeError, match="dropped"):
            execute(j, "pilot", client)
    with journal(root, REG, simulated=True) as j:
        partial = review(j, "pilot")["summary"]
        digest = partial["spending"]["pending_digest"]
        assert digest and partial["spending"]["pending_usd"] > 0
        assert partial["cases"] == 0 and partial["saved_answers_in_partial_case"] == 1
        for extra in ({}, {"confirmed_no_completion_or_charge": "wrong"}):
            with pytest.raises(ValueError):
                admit(j, "pilot", SECOND | extra, AFTER)
        with pytest.raises(ValueError, match="admission"):
            execute(j, "pilot", client)
        assert client.total == 2 and j.book.pending == digest
        admit(j, "pilot", SECOND | {"confirmed_no_completion_or_charge": digest}, AFTER)
        final = execute(j, "pilot", client)
        assert final["summary"]["spending"]["confirmed_void"] == 1
        assert len(client.calls) == 34 and not j.book.pending
    with journal(root, REG, simulated=True) as j:
        assert review(j, "pilot") == final


def test_small_cap_stops_before_dispatch_and_resume_checks_the_review(tmp_path: Path) -> None:
    root = tmp_path / "journal"
    client = Offline()
    with journal(root, REG, simulated=True, create=True) as j:
        admit(j, "pilot", FIRST | {"cap_usd": 0.001}, NOW)
        with pytest.raises(ValueError, match="approved cap"):
            execute(j, "pilot", client)
        assert j.book.committed == 0 and not client.calls
    with journal(root, REG, simulated=True) as j:
        admit(j, "pilot", SECOND, AFTER)
        pilot = execute(j, "pilot", client)
        assert pilot["summary"]["arms"]["control"]["complete"] == 6
        now = AFTER + timedelta(seconds=60)
        approval = simulate_approval("main", REG, now, pilot["review_sha256"])
        for patch in ({"pilot_review_sha256": "bad"}, {"cap_usd": 0.2}, {"credit_usd": 0.5}, {"read_utc": NOW.isoformat()}):
            with pytest.raises(ValueError):
                admit(j, "main", approval | patch, now)
        with pytest.raises(ValueError, match="closed"):
            admit(j, "pilot", FIRST, NOW)
        projection = money(pilot["summary"]["projected_main_usd_at_pilot_close"])
        assert projection == money(0.00154) * max_requests("main")
        admit(j, "main", approval, now)
        assert review(j, "main")["summary"]["cases"] == 0
        assert review(j, "pilot")["review_sha256"] == pilot["review_sha256"]
        with pytest.raises(ValueError):
            admit(j, "pilot", FIRST, NOW)
    with journal(root, REG, simulated=True) as j:
        assert not review(j, "main")["summary"]["complete"]


def test_refusals_are_failed_cases_not_disappearances(tmp_path: Path) -> None:
    client = Offline(refuse=True)
    with journal(tmp_path / "journal", REG, simulated=True, create=True) as j:
        admit(j, "pilot", FIRST, NOW)
        results = execute(j, "pilot", client)
        s = results["summary"]
        assert len(client.calls) == 6 and s["complete"] and s["invalid_preliminary"] == 6
        assert s["paired"]["neither"] == 6
        assert s["order"]["both_choices_present"] == 0
        assert s["inference"] is None


def test_wrong_request_is_rejected_even_if_sealed_in_the_ledger(tmp_path: Path) -> None:
    with journal(tmp_path / "journal", REG, simulated=True, create=True) as j:
        admit(j, "pilot", FIRST, NOW)
        j.append(hold("pilot", schedule("pilot")[0].key + "/inspect", {"extra": "case-name"}, 5))
        with pytest.raises(ValueError, match="saved request"):
            review(j, "pilot")
        t = Tape(j, "pilot")
        with pytest.raises(ValueError, match="extra response"):
            t.exhausted()
        with pytest.raises(Pending):
            Tape(j, "main")("new", {})
