"""Check the operative registration, preflight route exclusion and report-only path."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from engevals import runner

from . import registration, trial
from .__main__ import main


def test_identity_and_changed_schedule_rejected() -> None:
    actual = registration.check("1a")
    assert actual == registration.check("1b")
    inventory = registration.inventory()
    assert inventory["allocation"]["1a"]["main"]["units"] == 128
    assert inventory["allocation"]["1b"]["main"]["messages_at_most"] == 816
    inventory["allocation"]["1b"]["main"]["units"] = 143
    with pytest.raises(ValueError, match="registration changed"):
        registration.verify_index(registration.INDEX, inventory)
    with pytest.raises(ValueError, match="unknown"):
        registration.check("x")


def test_status_or_report_cannot_make_a_paid_call(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    class ReachedFreeClient(Exception):
        pass

    def fake(*, routes: tuple[tuple[str, str], ...]) -> None:
        assert routes and all(r[1] != "/v1/messages" for r in routes)
        assert len(routes) == 3
        raise ReachedFreeClient

    monkeypatch.setattr(runner, "make_client", fake)
    monkeypatch.setattr(trial, "LIVE", tmp_path / "lab")
    assert main(["check", "1a"]) == 0
    assert json.loads(capsys.readouterr().out)["study"] == "1a"
    with pytest.raises(ValueError, match="lock"):
        main(["report", "1a", "pilot"])
    with pytest.raises(ReachedFreeClient):
        main(["preflight", "1b", "pilot"])
    assert not trial.LIVE.exists()
