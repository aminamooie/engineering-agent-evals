"""The one-cent administrative change cannot be transferred or reset a journal."""

from __future__ import annotations

import pytest

from . import ledger, registration
from .trial import fixture_approval


def authorized() -> dict:
    return fixture_approval("1b", ledger.STUDY_ID, "main", ledger.B65_PILOT) | dict(mode="live", policy=ledger.B65, cap_usd=9.71)


def test_admin_addendum_preserves_schedule_and_journal_identity() -> None:
    data = registration.administrative_inventory()
    assert data["original"] == ledger.STUDY_ID
    assert set(data["files"]) == registration.UPDATED
    assert data["applies"]["cumulative_usd"] == 9.71
    assert registration.verify_index(registration.OPERATIONS, data)
    assert ledger.permissions("1b", "main", ledger.STUDY_ID, False, authorized()) == ledger.B65_MAX
    assert ledger.B65_MAX >= 352_072_000 + 9_353_275_800
    assert ledger.B65_MAX + 249_352_000 < 10 * ledger.UNIT
    assert ledger.OWNER_MAX == 9_700_000_000


@pytest.mark.parametrize(
    "change",
    [
        dict(study="1a"),
        dict(study="2"),
        dict(stage="pilot", review=""),
        dict(mode="fixture"),
        dict(policy=ledger.POLICY),
        dict(registration="x" * 64),
        dict(review="0" * 64),
        dict(cap_usd=9.710000001),
    ],
)
def test_amendment_65_applies_only_to_one_resolved_pilot(change: dict) -> None:
    a = authorized() | change
    with pytest.raises(ValueError):
        ledger.permissions(a["study"], a["stage"], a["registration"], a["mode"] == "fixture", a)


def test_financial_change_cannot_hide_changes_to_another_file(monkeypatch: pytest.MonkeyPatch) -> None:
    new = registration.inventory()
    new["files"]["investigations/wire.py"] = "0" * 64
    monkeypatch.setattr(registration, "inventory", lambda: new)
    with pytest.raises(ValueError, match="protocol"):
        registration.administrative_inventory()
