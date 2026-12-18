"""Crash/replay, cap, mixed-stage, mispricing and tampering checks. Never contact a provider."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

import httpx2
import pytest

from engevals import runner
from engrecovery.session import canonical

from . import ledger, trial
from .transport import Fixture, Tape
from .wire import request

REG = "a" * 64
A = trial.fixture_approval("1a", REG, "pilot")
B = trial.fixture_approval("1b", REG, "pilot")


def open_test(root: Path, *, write: bool = True, study: str = "1a", create: bool = True) -> Any:
    return ledger.journal(root, study, REG, simulated=True, write=write, create=create)


def client(f: Any) -> Any:
    return runner.make_client(httpx2.MockTransport(f), api_key="offline-test", base_url=runner.API_URL)


@pytest.mark.parametrize("bad", [False, True, 0, -1, float("nan"), 1e-12, 2.01, 10])
def test_limit_rejected(bad: Any) -> None:
    with pytest.raises(ValueError):
        ledger.permissions("1a", "pilot", REG, True, A | {"cap_usd": bad})


@pytest.mark.parametrize(
    "field,value",
    [
        ("study", "1b"),
        ("stage", "main"),
        ("mode", "live"),
        ("registration", "wrong"),
        ("review", "x"),
        ("policy", "other"),
        ("admission_id", " "),
        ("unused", 1),
    ],
)
def test_permissions_cannot_be_transferred(field: str, value: Any) -> None:
    with pytest.raises(ValueError):
        ledger.permissions("1a", "pilot", REG, True, A | {field: value})


def test_amounts_and_pricing_are_checked() -> None:
    assert ledger.reserve(1000, 2048) == 51_106_000
    usage = dict(input_tokens=1000, output_tokens=100, inference_geo="global")
    assert ledger.price(usage) == 6_000_000
    assert ledger.price(usage | {"inference_geo": None}) == 6_600_000
    for changes in (
        dict(input_tokens=True),
        dict(output_tokens=-1),
        dict(service_tier="batch"),
        dict(cache_read_input_tokens=1),
        dict(server_tool_use={"search": 1}),
        dict(inference_geo="other"),
    ):
        with pytest.raises(ValueError):
            ledger.price(usage | changes)
    with pytest.raises(ValueError):
        ledger.reserve(2000, 4097)


def test_main_needs_actual_completed_pilot_and_cumulative_cap(tmp_path: Path) -> None:
    main = trial.fixture_approval("1a", REG, "main", "b" * 64)
    with pytest.raises(ValueError):
        ledger.permissions("1a", "main", REG, True, main | {"cap_usd": 10})
    with open_test(tmp_path / "r") as j:
        with pytest.raises(ValueError, match="pilot"):
            trial.admit(j, "main", main)
        trial.admit(j, "pilot", A)
        with pytest.raises(ValueError, match="duplicate"):
            trial.admit(j, "pilot", A)
        with client(Fixture("1a")) as conn:
            pilot = trial.drive(j, "pilot", conn)
        assert pilot["summary"]["inference"] is None
        with pytest.raises(ValueError, match="closed"):
            trial.admit(j, "pilot", A)
        with pytest.raises(ValueError, match="pilot"):
            trial.admit(j, "main", main)
        signed = main | dict(review=pilot["review_sha256"])
        with pytest.raises(ValueError, match="budget"):
            trial.admit(j, "main", signed | {"cap_usd": 0.25})
        trial.admit(j, "main", signed)
        assert trial.report(j, "pilot") == pilot
        assert not trial.report(j, "main")["summary"]["complete"]


@pytest.mark.parametrize("stop", ["free count", "low cap", "before reply", "after first reply"])
def test_reopen_including_original_zero_hold_regression(tmp_path: Path, stop: str) -> None:
    root = tmp_path / "runs"
    mock = Fixture("1a")

    def faulty(req: Any) -> Any:
        if stop == "free count" or (stop == "after first reply" and mock.calls == 1) or (stop == "before reply" and mock.counts == 1):
            raise RuntimeError("simulated loss of connection")
        return mock(req)

    with open_test(root) as j:
        trial.admit(j, "pilot", A | dict(cap_usd=0.001 if stop == "low cap" else 2))
        with client(faulty) as conn, pytest.raises(Exception) as failure:
            trial.drive(j, "pilot", conn)
        assert type(failure.value).__name__ in ("APIConnectionError", "RuntimeError", "ValueError")
        assert mock.calls == int(stop == "after first reply")
    with open_test(root, create=False) as j:
        assert not trial.report(j, "pilot")["summary"]["complete"]
        assert bool(j.book.pending) == (stop == "before reply")
        resolution = A | dict(admission_id="retry")
        if j.book.pending:
            with pytest.raises(ValueError, match="unresolved"):
                trial.admit(j, "pilot", resolution)
            resolution["void"] = j.book.pending  # fixture knows nothing was sent
        trial.admit(j, "pilot", resolution)
        fresh = Fixture("1a", mock.calls)
        with client(fresh) as conn:
            packet = trial.drive(j, "pilot", conn)
        assert packet["summary"]["complete"] and len(packet["messages"]) == mock.calls + fresh.calls == 14
        assert len(j.book.ids) == 14
    with open_test(root, write=False) as j:
        assert trial.report(j, "pilot") == packet
        assert j.book.committed == 14 * 6_000_000


@pytest.mark.parametrize("what", ["journal", "marker", "lock", "truncate", "alter", "registration", "fixture"])
def test_lost_or_changed_journal_cannot_be_silently_recreated(tmp_path: Path, what: str) -> None:
    root = tmp_path / "r"
    with open_test(root) as j:
        trial.admit(j, "pilot", A)
        with pytest.raises(BlockingIOError), open_test(root):
            pass
    db = root / "1a.sqlite3"
    if what == "journal":
        db.unlink()
    if what == "marker":
        (root / "1a.started").unlink()
    if what == "lock":
        (root / "operator.lock").unlink()
    if what in ("alter", "truncate"):
        con = sqlite3.connect(db)
        try:
            with con:
                con.execute("DELETE FROM events" if what == "truncate" else "UPDATE events SET data='{}'")
        finally:
            con.close()
    with (
        pytest.raises(ValueError),
        ledger.journal(root, "1a", "b" * 64 if what == "registration" else REG, simulated=what != "fixture", write=True, create=True),
    ):
        pass
    if what == "journal":
        assert not db.exists()


def test_tamper_with_both_request_and_chain_still_fails_observation_check(tmp_path: Path) -> None:
    with open_test(tmp_path / "r") as j:
        trial.admit(j, "pilot", A)
        req = request(trial.first_view("1a", "pilot"))
        req["messages"][0]["content"] = canonical({"different": True})
        c, arm = trial.plan("1a", "pilot")[0]
        j.append(
            dict(
                kind="hold",
                stage="pilot",
                turn=f"{c.key}/{arm}/1",
                request=req,
                count=1000,
                reserved=ledger.reserve(1000, req["max_tokens"]),
            )
        )
        with pytest.raises(ValueError, match="historical request"):
            trial.report(j, "pilot")
        with pytest.raises(ValueError):
            Tape(j, "pilot", object())
        with pytest.raises(ValueError):
            Tape(j, "pilot").calculate("ignored", "", {})


def test_bad_receipts_and_actual_overrun(tmp_path: Path) -> None:
    from recovery.paired import MODEL, hashed

    with open_test(tmp_path / "r") as j:
        trial.admit(j, "pilot", A)
        req = request(trial.first_view("1a", "pilot"))
        h = dict(kind="hold", stage="pilot", turn="t", request=req, count=1000, reserved=ledger.reserve(1000, req["max_tokens"]))
        j.append(h)
        usage = dict(input_tokens=20000, output_tokens=100, inference_geo="global")
        e = dict(
            kind="answer",
            stage="pilot",
            binding=hashed(h),
            id="mock-1",
            model=MODEL,
            text="{}",
            text_blocks=1,
            stop="end_turn",
            usage=usage,
            cost=ledger.price(usage),
        )
        for change in (dict(binding="no"), dict(id="live-1"), dict(cost=0), dict(model="unknown")):
            with pytest.raises(ValueError):
                j.append(e | change)
        with pytest.raises(ValueError, match="overrun"):
            j.append(e)
    with open_test(tmp_path / "r") as j:
        assert j.book.breached and j.book.paid == ledger.price(usage)
        with pytest.raises(ValueError):
            trial.admit(j, "pilot", A | dict(admission_id="next"))


def test_one_bad_initial_format_stops_main_even_with_remaining_budget(tmp_path: Path) -> None:
    fixture = Fixture("1b")

    def first_bad(r: Any) -> Any:
        answer = fixture(r)
        if fixture.calls == 1 and r.url.path == "/v1/messages":
            data = answer.json()
            data["content"][0]["text"] = "Here is the answer."
            return httpx2.Response(200, json=data)
        return answer

    with open_test(tmp_path / "r", study="1b") as j:
        trial.admit(j, "pilot", B)
        with client(first_bad) as conn:
            p = trial.drive(j, "pilot", conn)
        assert p["summary"]["formats"]["invalid JSON"] == 1
        assert p["summary"]["omissions"]["invalid_inspections"] == 1
        with pytest.raises(ValueError, match="format"):
            trial.admit(j, "main", trial.fixture_approval("1b", REG, "main", p["review_sha256"]))
