from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx2
import pytest
from investigations.transport import Fixture
from investigations.trial import fixture_approval

from engevals import runner as provider
from engrecovery.contracts import Row

from . import registration, runner

REG = "test-2b"
PILOT = fixture_approval("2", REG, "pilot") | dict(cap_usd=1)


def client(f: Callable[..., Any]) -> Any:
    return provider.make_client(httpx2.MockTransport(f), api_key="offline", base_url=provider.API_URL)


def open_practice(path: Path, initial: bool = True) -> Any:
    return runner.opened(path, REG, write=True, initial=initial, simulated=True)


def test_rehearsal_including_reopens_matches_every_assignment():
    p, m = runner.practice(REG)
    assert p["sessions"] == 12 and m["sessions"] == 72
    assert all(r["reopened"] and r["mock_calls"] == r["count_checks"] == r["accepted"]["accepted"] for r in (p, m))


@pytest.mark.parametrize("what", ["anchor", "ledger", "tag", "directory"])
def test_lost_or_replaced_record_fails_closed(tmp_path: Path, what: str):
    with open_practice(tmp_path) as j:
        runner.admit(j, "pilot", PILOT)
    base = tmp_path / "triage-69"
    p = {"anchor": tmp_path / "triage-69.started", "ledger": base / "2.sqlite3", "tag": base / "2.started", "directory": base}[what]
    p.rename(p.with_suffix(".missing"))
    with pytest.raises(ValueError), open_practice(tmp_path):
        pass
    assert not p.exists()


@pytest.mark.parametrize(
    "bad",
    [
        dict(cap_usd=1.01),
        dict(cap_usd=0),
        dict(study="1a"),
        dict(registration=registration.PARENT),
        dict(void="fake"),
        dict(mode="live"),
        dict(review="unrelated"),
        dict(cap_usd=10),
    ],
)
def test_no_wrong_approval(tmp_path: Path, bad: Row):
    with open_practice(tmp_path) as j:
        with pytest.raises(ValueError):
            runner.admit(j, "pilot", PILOT | bad)
        assert not j.book.events


@pytest.mark.parametrize("stop", ["free", "charged", "ambiguous", "cap"])
def test_interruption_on_first_case_never_double_dispatches(tmp_path: Path, stop: str):
    mock = Fixture("2")

    def interrupt(req: Any) -> Any:
        if stop == "free" or (stop == "charged" and mock.calls == 1) or (stop == "ambiguous" and mock.counts == 1):
            raise RuntimeError("disconnected")
        return mock(req)

    with open_practice(tmp_path) as j:
        runner.admit(j, "pilot", PILOT | dict(cap_usd=0.001 if stop == "cap" else 1))
        with client(interrupt) as c, pytest.raises(Exception) as error:
            runner.drive(j, "pilot", c)
        assert type(error.value).__name__ in ("APIConnectionError", "RuntimeError", "ValueError")
    with open_practice(tmp_path, False) as j:
        assert bool(j.book.pending) == (stop == "ambiguous")
        assert not runner.report(j, "pilot")["summary"]["complete"]
        a = PILOT | dict(admission_id="resume")
        if j.book.pending:
            for void in ("", j.book.pending):
                with pytest.raises(ValueError, match="pending"):
                    runner.admit(j, "pilot", a | dict(void=void))
            return
        runner.admit(j, "pilot", a)
        second = Fixture("2", mock.calls)
        with client(second) as c:
            closed = runner.drive(j, "pilot", c)
        assert mock.calls + second.calls == len(closed["messages"]) == len(j.book.ids) == 18
        assert j.book.paid == 18 * 6_000_000
        assert closed["summary"]["spending"]["pending_usd"] == 0
        with pytest.raises(ValueError, match="stage closed"):
            runner.admit(j, "pilot", a | dict(admission_id="again"))


def test_reconciled_pilot_bound_to_main_and_total(tmp_path: Path):
    with open_practice(tmp_path) as j:
        main = fixture_approval("2", REG, "main", "a" * 64) | dict(cap_usd=4.25)
        with pytest.raises(ValueError, match="pilot"):
            runner.admit(j, "main", main)
        runner.admit(j, "pilot", PILOT)
        with client(Fixture("2")) as c:
            completed = runner.drive(j, "pilot", c)
        with pytest.raises(ValueError, match="pilot"):
            runner.admit(j, "main", main)
        a = main | dict(review=completed["review_sha256"])
        for invalid in (4.250001, 0.62):
            with pytest.raises(ValueError, match=r"limit|budget"):
                runner.admit(j, "main", a | dict(cap_usd=invalid))
        assert completed["summary"]["forecast"]["fits"]
        runner.admit(j, "main", a)
        assert j.book.cap == 4_250_000_000
        with pytest.raises(ValueError, match="original workflow"):
            runner.prior(j)


def test_changed_registrations_and_unexpected_child_authority(tmp_path: Path):
    with open_practice(tmp_path) as j:
        runner.admit(j, "pilot", PILOT)
        j.book.events[0]["authority"]["cap_usd"] = 4.9
        with pytest.raises(ValueError, match="authority"):
            runner.report(j, "pilot")
    with pytest.raises(ValueError), runner.opened(tmp_path, "new", write=True, initial=True, simulated=True):
        pass


def test_check_registration_with_no_live_calls():
    assert len(registration.check()) == 64


def test_unused_operation_cannot_start_without_original_workflow(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(runner.trial, "LIVE", tmp_path)
    monkeypatch.setattr(runner, "check", lambda: REG)
    with pytest.raises(ValueError, match="missing suite lock"):
        runner.operate("pilot")
    assert not list(tmp_path.iterdir())
