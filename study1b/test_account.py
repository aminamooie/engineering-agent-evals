"""Exercise the spend boundary and durability with no real message transport."""

from __future__ import annotations

import json
import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from recovery.paired import MODEL

from engrecovery.contracts import Row
from engrecovery.session import canonical

from .account import Account, answer, funding, hold, money, price, settlement, usd
from .journal import DB, LOCK, journal
from .trial import simulate_approval

NOW = datetime(2026, 12, 18, 2, tzinfo=UTC)
REG = "no-model-test"
PILOT = simulate_approval("pilot", REG, NOW)
FAKE_USAGE = dict(input_tokens=1000, output_tokens=100)
START = "k/inspect"


@pytest.mark.parametrize(
    "change",
    [
        dict(mode="live"),
        dict(approve_stage="main"),
        dict(registration="other"),
        dict(experiment="advice-v1"),
        dict(auto_reload=True),
        dict(other_billing=True),
        dict(other_billing=0),
        dict(credit_usd=1),
        dict(purchased_usd=0.01),
        dict(cap_usd=3.01),
        dict(credit_usd=float("inf")),
        dict(cap_usd=False),
        dict(purchased_usd=-0.01),
        dict(read_utc=NOW.replace(tzinfo=None).isoformat()),
        dict(read_utc=(NOW + timedelta(seconds=1)).isoformat()),
        dict(read_utc=(NOW - timedelta(seconds=3601)).isoformat()),
        dict(unexpected=1),
        dict(pilot_review_sha256="spoof"),
    ],
)
def test_only_the_named_stage_and_fresh_credit(change: Row) -> None:
    with pytest.raises(ValueError):
        funding("pilot", PILOT | change, NOW, 0, REG, simulated=True)


def test_main_does_not_receive_a_second_budget_or_an_automatic_promotion() -> None:
    budget = simulate_approval("main", REG, NOW, "pilot-digest") | dict(mode="live", credit_usd=48)
    assert funding("main", budget, NOW, money(2), REG, "pilot-digest", money(48)) == money(50)
    for patch, digest, projection in [
        ({"cap_usd": 51}, "pilot-digest", 48),
        ({}, "", 0),
        ({}, "other", 0),
        ({}, "pilot-digest", 48.01),
        ({"credit_usd": 47.99}, "pilot-digest", 40),
    ]:
        with pytest.raises(ValueError):
            funding("main", budget | patch, NOW, money(2), REG, digest, money(projection))
    with pytest.raises(ValueError):
        funding("pilot", PILOT, NOW, 0, REG)  # fixture approval cannot fund a live dispatch
    with pytest.raises(ValueError):
        funding("pilot", PILOT, NOW, 0, REG, last=NOW, simulated=True)
    with pytest.raises(ValueError):
        money(0.0000000001)
    assert usd(money(0.02)) == 0.02


def test_metering_and_malformed_answers() -> None:
    assert usd(price(FAKE_USAGE)) == 0.0066
    assert usd(price(FAKE_USAGE | {"inference_geo": "global"})) == 0.006
    for bad in (
        {"input_tokens": 0},
        {"input_tokens": True},
        {"output_tokens": 2049},
        {"output_tokens": -1},
        {"cache_creation_input_tokens": 1},
        {"cache_read_input_tokens": False},
        {"inference_geo": "elsewhere"},
        {"cache_creation": {"ephemeral_1h_input_tokens": 1}},
        {"server_tool_use": {"other": 1}},
        {"service_tier": "priority"},
    ):
        with pytest.raises(ValueError):
            price(FAKE_USAGE | bad)
    for text, stop in [
        ('{"x":1,"x":2}', "end_turn"),
        ("[]", "end_turn"),
        ("refused", "refusal"),
        ('{"a":1}', "max_tokens"),
        ("x", "end_turn"),
        ('{"b":NaN}', "end_turn"),
        ("[" * 1200, "end_turn"),
    ]:
        assert answer({"text": text, "stop": stop}) == {}
    for units in (False, 0, 100001):
        with pytest.raises(ValueError):
            hold("pilot", START, {}, units)


def _book() -> Account:
    b = Account(REG, True)
    b.apply(b.approval_event("pilot", PILOT, NOW, ""))
    return b


def _message(key: str = "mock1b-1", **changes: Any) -> Row:
    return dict(id=key, stop_reason="end_turn", model=MODEL, usage=FAKE_USAGE, content=[dict(type="text", text="{}")]) | changes


def test_no_response_without_a_bound_request_or_valid_usage() -> None:
    book = _book()
    h = hold("pilot", START, {}, 1000)
    event = settlement(h, _message())
    for bad in (h | {"reserved": 1}, h | {"stage": "main"}, event):
        with pytest.raises(ValueError):
            book.apply(bad)
    book.apply(h)
    assert book.committed == h["reserved"]
    with pytest.raises(ValueError):
        settlement(h, _message(model="other"))
    with pytest.raises(ValueError):
        settlement(h, _message(content="not blocks"))
    for bad in (h, event | {"request": "other"}, event | {"message": "real-id"}, event | {"cost": 0}):
        with pytest.raises(ValueError):
            book.apply(bad)
    book.apply(event)
    assert book.committed == price(FAKE_USAGE)
    book.apply(h)
    with pytest.raises(ValueError, match="duplicate"):
        book.apply(event)
    assert book.pending


def test_no_two_operators_and_no_recreation(tmp_path: Path) -> None:
    root = tmp_path / "private"
    with pytest.raises(ValueError, match="no local"), journal(root, REG, simulated=True):
        pass
    assert not root.exists()
    with journal(root, REG, create=True, simulated=True) as j:
        with pytest.raises(ValueError, match="another"), journal(root, REG, simulated=True):
            pass
        j.append(j.book.approval_event("pilot", PILOT, NOW, ""))
    for reg, source in [(REG, False), ("another", True)]:
        with pytest.raises(ValueError, match="registration"), journal(root, reg, simulated=source):
            pass
    with journal(root, REG, simulated=True) as j:
        assert len(j.book.events) == 1
        assert j.book.committed == 0


@pytest.mark.parametrize("edit", ["remove", "lock", "empty", "change", "truncate", "anchor"])
def test_loss_of_spending_evidence_blocks_reopening(tmp_path: Path, edit: str) -> None:
    root = tmp_path / "private"
    with journal(root, REG, create=True, simulated=True) as j:
        j.append(j.book.approval_event("pilot", PILOT, NOW, ""))
        j.append(hold("pilot", START, {"a": 1}, 1000))
    if edit == "remove":
        (root / DB).unlink()
    elif edit == "empty":
        (root / DB).write_text("")
    elif edit == "lock":
        (root / LOCK).unlink()
    else:
        db = sqlite3.connect(root / DB)
        with db:
            if edit == "truncate":
                db.execute("DELETE FROM events WHERE n=2")
            elif edit == "anchor":
                db.execute("UPDATE anchor SET n=1")
            else:
                e = json.loads(db.execute("SELECT record FROM events WHERE n=2").fetchone()[0])
                e["count"] = 250
                db.execute("UPDATE events SET record=? WHERE n=2", (canonical(e),))
        db.close()
    with pytest.raises(ValueError), journal(root, REG, create=True, simulated=True):
        pass
    if edit == "remove":
        assert not (root / DB).exists()


def test_breach_is_recorded_in_full_and_persists_across_reopen(tmp_path: Path) -> None:
    root = tmp_path / "private"
    with journal(root, REG, create=True, simulated=True) as j:
        j.append(j.book.approval_event("pilot", PILOT, NOW, ""))
        h = hold("pilot", START, {}, 1)
        j.append(h)
        actual = settlement(h, _message(usage={"input_tokens": 20000, "output_tokens": 2048}))
        with pytest.raises(ValueError, match="exceeded"):
            j.append(actual)
    with journal(root, REG, simulated=True) as j:
        assert j.book.breach and j.book.paid == actual["cost"] > h["reserved"]
        with pytest.raises(ValueError, match="overrun"):
            j.append(h)
