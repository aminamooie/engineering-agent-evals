"""Registration, practice data and CLI safety. No default provider or account is used."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from recovery import diagnosis
from recovery.paired import registered

from engevals import runner
from engrecovery.session import decode

from . import page, registration, trial
from .__main__ import main
from .cases import STAGES
from .journal import journal
from .test_transport import FIRST, REG


def test_the_three_registrations_are_distinct_and_in_force() -> None:
    digest = registration.check()
    data = decode(registration.INDEX.read_text())
    assert len({digest, registered(), diagnosis.check()}) == 3
    assert data["earlier"] == registration.EARLIER
    assert {stage: data["allocation"][stage]["max_messages"] for stage in STAGES} == {"pilot": 34, "main": 816}
    for path in (
        "protocol.py",
        "cases.py",
        "engine.py",
        "analysis.py",
        "account.py",
        "transport.py",
        "journal.py",
        "trial.py",
        "independent.py",
        "binding.py",
        "reporting.py",
        "__main__.py",
        "controls.json",
        "calculations.jsonl",
        "README.md",
        "DESIGN.md",
        "decision.html",
        "decision.html.in",
        "decisions.svg",
        "A-second-opinion.pdf",
        "test_release.py",
        "registration.py",
    ):
        assert "study1b/" + path in data["files"]


def test_inventory_change_or_fake_anchor_stops_review(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    real = registration.INDEX.read_text()
    p = tmp_path / "registry.json"
    p.write_text(real + " ")
    monkeypatch.setattr(registration, "INDEX", p)
    with pytest.raises(ValueError, match="amendment"):
        registration.check()
    p.write_text(real)
    monkeypatch.setattr(registration, "inventory_text", lambda: real.replace("model", "different"))
    with pytest.raises(ValueError, match="changed"):
        registration.check()
    monkeypatch.setattr(registration, "EARLIER", "other")
    with pytest.raises(ValueError, match="prior"):
        registration.inventory()


def test_offline_screen_uses_the_exact_computed_readings(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    page.check()
    html = page.PAGE.read_text()
    payload = decode(html.split('<script type="application/json" id="data">')[1].split("</script>")[0])
    assert len(payload["cases"]) == 144
    tour = payload["cases"][:6]
    assert sum(c["truth"] <= c["limit"] for c in tour) == 3
    for domain in ("flow", "heat"):
        assert {c["truth"] <= c["limit"] for c in tour if c["domain"] == domain} == {False, True}
    # The heat example with oscillation should need a repair even when the verdict is already right.
    fourth = tour[3]
    assert fourth["best"] == "refine" and fourth["paths"]["extend"]["right_side"] and not fourth["paths"]["extend"]["supported"]
    assert {t["best"] for t in payload["cases"]} == {"accept", "extend", "refine", "rebuild"}
    assert sum(len(t["offers"]) for t in payload["cases"]) == 336
    assert "https:" not in html and "fetch(" not in html and "localStorage" not in html
    for c in payload["cases"]:
        assert not {"steps", "cells", "end_s", "diffusion_number"} & c["inputs"].keys()
        assert "steps" not in c["first"]["readings"]["primary"]
        assert all(k in c["values"] for q in c["qualified"].values() for k in q)
        assert c["paths"][c["best"]]["supported"]
    assert payload["controls"]["override"]["decision"] == 135 and payload["controls"]["override"]["change"] == 39
    broken = tmp_path / "changed.html"
    broken.write_text(html.replace("135", "110"))
    monkeypatch.setattr(page, "PAGE", broken)
    with pytest.raises(ValueError, match="practice"):
        page.check()


def test_commands_cannot_create_a_live_client_from_an_example_or_the_wrong_stage(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    hits = []

    def trap(*args: Any, **kw: Any) -> None:
        hits.append("unexpected client")
        raise AssertionError

    monkeypatch.setattr(runner, "make_client", trap)
    monkeypatch.setattr(registration, "check", lambda: REG)
    monkeypatch.setattr(trial, "LIVE", tmp_path / "user")
    reading = tmp_path / "offline.json"
    reading.write_text(json.dumps(FIRST))
    for command in (["live", "pilot", "--approval", str(reading)], ["live", "main", "--approval", str(reading)], ["report", "pilot"]):
        assert main(command) == 2
        assert "Study stopped" in capsys.readouterr().err
    with pytest.raises(SystemExit):
        main(["live", "pilot"])
    with pytest.raises(SystemExit):
        main([])
    assert not trial.LIVE.exists() and not hits
    assert main(["example", "--json"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["summary"]["source"] == "scripted control · override" and result["summary"]["inference"] is None
    with journal(trial.LIVE, REG, simulated=True, create=True):
        pass
    assert main(["report", "pilot"]) == 2
    assert "rehearsal marker" in capsys.readouterr().err
    assert not hits
