"""No live SDK route. Exercise durable restarts, stopped requests and exact serialization."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

import httpx2
import pytest
from environments.scripted import fixture
from investigations.ledger import UNIT
from investigations.transport import Fixture

from engevals import runner as provider
from engrecovery.contracts import Row
from engrecovery.session import canonical

from . import runner
from .design import NAME, schedule
from .study import conduct
from .timing import TimedTape

REG = "0" * 64


@pytest.mark.parametrize(
    "change",
    [
        dict(void="declared"),
        dict(cap_usd=1.51),
        dict(cap_usd=True),
        dict(study="1a"),
        dict(admission_id="old"),
        dict(mode="live"),
        dict(registration="elsewhere"),
    ],
)
def test_unrelated_authority_never_spends(change: Row) -> None:
    with pytest.raises(ValueError):
        runner.authority("pilot", REG, runner.fake(REG, "pilot") | change, True)


def test_cumulative_cap_never_resets_or_exceeds_owner_authority() -> None:
    live = runner.fake(REG, "main", "a" * 64) | dict(mode="live")
    assert runner.authority("main", REG, live, False) == 9.7 * UNIT
    with pytest.raises(ValueError):
        runner.authority("main", REG, live | dict(cap_usd=9.8), False)


def test_no_invented_pilot_review_or_reused_approval(tmp_path: Path) -> None:
    with runner.opened(tmp_path, REG, write=True, initial=True, simulated=True) as j:
        runner.admit(j, "pilot", runner.fake(REG, "pilot"))
        with pytest.raises(ValueError, match="reused"):
            runner.admit(j, "pilot", runner.fake(REG, "pilot"))
        with pytest.raises(ValueError, match="reviewed"):
            runner.admit(j, "main", runner.fake(REG, "main", "a" * 64))
        with pytest.raises(BlockingIOError), runner.opened(tmp_path, REG, write=True, initial=True, simulated=True):
            raise AssertionError("second writer admitted")


def client(mock: Any) -> Any:
    return provider.make_client(httpx2.MockTransport(mock), api_key="offline", base_url=provider.API_URL)


def test_interrupted_after_answer_resumes_without_rebill_or_manufactured_latency(tmp_path: Path) -> None:
    mock = Fixture("2")
    job = schedule("pilot")[0]
    with runner.opened(tmp_path, REG, write=True, initial=True, simulated=True) as j, client(mock) as sdk:
        runner.admit(j, "pilot", runner.fake(REG, "pilot"))
        t = TimedTape(j, "pilot", sdk, fixture)

        class Fault(Exception):
            pass

        def pause(key: str, result: Row) -> Row:
            raise Fault

        t.close_session = pause
        with pytest.raises(Fault):
            conduct(job, t)
        paid = j.book.committed
        assert paid > 0
        assert not runner.report(j, "pilot")["records"]
    count = mock.calls
    with runner.opened(tmp_path, REG, write=True, initial=False, simulated=True) as j, client(mock) as sdk:
        runner.admit(j, "pilot", runner.fake(REG, "pilot", name="next"))
        t = TimedTape(j, "pilot", sdk, fixture)
        r = conduct(job, t)
        assert r["timing"] == {"resumed": True} and j.book.paid == paid
        assert mock.calls == count and mock.calls == mock.counts
        assert canonical(runner.report(j, "pilot")["records"][0]) == canonical(r)


def test_ambiguous_transport_after_dispatch_preserves_pending_reservation(tmp_path: Path) -> None:
    mock = Fixture("2")

    def error(req: httpx2.Request) -> httpx2.Response:
        if req.url.path == "/v1/messages":
            raise httpx2.ReadTimeout("lost response")
        return mock(req)

    with runner.opened(tmp_path, REG, write=True, initial=True, simulated=True) as j, client(error) as sdk:
        runner.admit(j, "pilot", runner.fake(REG, "pilot"))
        import anthropic

        with pytest.raises(anthropic.APITimeoutError):
            conduct(schedule("pilot")[0], TimedTape(j, "pilot", sdk, fixture))
        assert mock.counts == 1 and mock.calls == 0
    with runner.opened(tmp_path, REG, write=True, initial=False, simulated=True) as j:
        assert runner.report(j, "pilot")["summary"]["usage"]["pending_nano"] == j.book.committed > 0
        with pytest.raises(ValueError, match="unresolved"):
            runner.admit(j, "pilot", runner.fake(REG, "pilot", name="retry"))


def test_failed_count_restarts_with_empty_ledger(tmp_path: Path) -> None:
    with runner.opened(tmp_path, REG, write=True, initial=True, simulated=True) as j:
        runner.admit(j, "pilot", runner.fake(REG, "pilot"))
        with client(lambda req: httpx2.Response(503, json={"error": "offline"})) as sdk, pytest.raises(provider.anthropic.APIStatusError):
            conduct(schedule("pilot")[0], TimedTape(j, "pilot", sdk, fixture))
        assert j.book.committed == 0 and not j.book.active
    with runner.opened(tmp_path, REG, write=True, initial=False, simulated=True) as j:
        runner.admit(j, "pilot", runner.fake(REG, "pilot", name="again"))
        assert len(j.book.used) == 2


def test_cannot_recreate_lost_database(tmp_path: Path) -> None:
    with runner.opened(tmp_path, REG, write=True, initial=True, simulated=True) as j:
        runner.admit(j, "pilot", runner.fake(REG, "pilot"))
    file = tmp_path / NAME / "2.sqlite3"
    file.unlink()
    with pytest.raises(ValueError, match="absent"), runner.opened(tmp_path, REG, write=True, initial=True, simulated=True):
        raise AssertionError("lost ledger reopened")
    assert not file.exists()


def test_timing_record_tamper_is_detected(tmp_path: Path) -> None:
    with runner.opened(tmp_path, REG, write=True, initial=True, simulated=True) as j, client(Fixture("2")) as sdk:
        runner.admit(j, "pilot", runner.fake(REG, "pilot"))
        r = conduct(schedule("pilot")[0], TimedTape(j, "pilot", sdk, fixture))
        assert r["timing"]["decision_ns"] > 0
    db = sqlite3.connect(tmp_path / NAME / "2.sqlite3")
    with db:
        db.execute("UPDATE events SET data=replace(data,'decision_ns','corruption') WHERE n=(select max(n) from events)")
    db.close()
    with pytest.raises(ValueError, match="integrity"), runner.opened(tmp_path, REG, write=False, initial=False, simulated=True):
        raise AssertionError("changed latency accepted")


def test_full_practice_replays_and_never_returns_inference() -> None:
    result = runner.practice(REG)
    assert [r["sessions"] for r in result] == [16, 192]
    assert all(r["replayed"] and r["formats"] == {"accepted": r["messages"]} for r in result)
