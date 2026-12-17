"""Exercise both schedules with a private fake pilot and no network or containers."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

pytest.importorskip("anthropic")

from engevals import runner

from . import general, models, test_general
from .models import GENERAL, HAIKU, SONNET
from .test_general import SidesAPI, boxes, common_report  # noqa: F401
from .test_models import (
    FakeAPI,
    client_for,
    model_folders,  # noqa: F401
    no_network,  # noqa: F401
    no_sleep,
    read_table,
    record_console,
    snapshot,
    stop_for_good,
    unreachable,
)

HP = f"before {HAIKU.id} pilot"
HM = f"before {HAIKU.id} main"
HA = f"after {HAIKU.id}"
SP = f"before {SONNET.id} pilot"
SM = f"before {SONNET.id} main"
SA = f"after {SONNET.id}"
GP, GM, GA = "before general pilot", "before general main", "after general"


@pytest.fixture
def reviewed() -> Path:
    record_console(HP)
    fake = FakeAPI(counted=1000, input_tokens=1000)
    lines = models.stage("pilot", HAIKU.id, 0.5, client_for(fake), no_sleep)
    assert any(line.startswith("pilot complete:") for line in lines)
    root = models.folder(HAIKU.id)
    (root / "PILOT_READ.md").write_text(read_table())
    assert not models.validate(HAIKU.id)
    return root


def test_default_and_dry_check_preserve_every_byte(reviewed: Path, tmp_path: Path) -> None:
    before = snapshot(models.MODELS_ROOT)
    assert models.points() == [HP, HM, HA, SP, SM, SA, GP, GM, GA]
    assert models.gate(GENERAL, "pilot") and models.gate(HAIKU.id, "main")
    assert models.main(["python-first"]) == 0
    assert snapshot(models.MODELS_ROOT) == before
    assert models.execution_order() == models.ORDER
    assert models.main(["python-first", "--select"]) == 0
    assert set(snapshot(models.MODELS_ROOT)) - set(before) == {models.order_file().name}
    assert all(snapshot(models.MODELS_ROOT)[p] == digest for p, digest in before.items())
    assert models.points() == [HP, GP, GM, GA, HM, HA, SP, SM, SA]
    assert models.execution_order() == (GENERAL, HAIKU.id, SONNET.id)
    assert models.main(["python-first", "--select"]) != 0
    assert models.main(["python-first"]) == 0
    assert models.status()[0].startswith("general: waiting")
    assert not models.problems_before_report()
    assert models.report(out=tmp_path) == 0
    assert "Console fall is omitted" in (tmp_path / "models.md").read_text()
    assert models.report(out=tmp_path, check=True) == 0
    assert all(snapshot(models.MODELS_ROOT)[p] == digest for p, digest in before.items())


def test_no_pilot_or_wrong_cli_cannot_make_a_choice():
    assert models.main(["python-first", "--select"]) != 0
    for args in (["status", "--select"], ["python-first", "--cap", "1"], ["python-first", "--model", HAIKU.id]):
        with pytest.raises(SystemExit):
            models.main(args)
    assert not models.order_file().exists()


@pytest.mark.parametrize(
    "change", ["future", "foreign", "unreviewed", "main", "open", "missing", "torn", "charge", "wrong_read", "bad_code"]
)
def test_wrong_time_or_incomplete_review_refuses_choice(reviewed: Path, change: str, monkeypatch: pytest.MonkeyPatch):
    journal = reviewed / "journal.jsonl"
    if change == "future":
        record_console(HP, HM)
    elif change == "foreign":
        root = models.batch_folder(GENERAL)
        root.mkdir()
        (root / "journal.jsonl").touch()
    elif change == "unreviewed":
        (reviewed / "PILOT_READ.md").write_text("")
    elif change == "main":
        (reviewed / "main").mkdir()
    elif change == "open":
        journal.write_text("\n".join(journal.read_text().splitlines()[:-1]) + "\n")
    elif change == "missing":
        journal.unlink()
    elif change == "torn":
        (reviewed / "stages.jsonl").write_text("{")
    elif change == "charge":
        rows = [json.loads(s) for s in journal.read_text().splitlines()]
        rows[0]["amount"] = 1e-12
        journal.write_text("".join(json.dumps(r) + "\n" for r in rows))
    elif change == "wrong_read":
        record_console(HP, credit="$200")
    else:
        monkeypatch.setattr(models, "registered", lambda: ["wrong code"])
    assert models.main(["python-first", "--select"]) == 2
    assert not models.order_file().exists()


@pytest.mark.parametrize("target", ["reader", "transcript", "order", "reading", "missing-selection", "missing-journal"])
def test_a_change_after_selection_stops_both_execution_and_reporting(reviewed: Path, target: str) -> None:
    models.choose_python_first(select=True)
    record_console(HP, GP)
    assert models.admission(GENERAL, "pilot", 10.0)[0] == 10.0
    assert models.order_problem() is None
    if target == "reader":
        read = reviewed / "PILOT_READ.md"
        read.write_text(read.read_text() + "\nAn unreviewed change.\n")
    elif target == "transcript":
        log = next((reviewed / "pilot").glob("*/*.jsonl"))
        log.write_text(log.read_text() + " ")
    elif target == "order":
        models.order_file().write_text("{}")
    elif target == "reading":
        record_console(HP, GP, credit="$99")
    elif target == "missing-selection":
        models.order_file().unlink()
    else:
        (reviewed / "journal.jsonl").unlink()
    assert models.order_problem()
    assert models.gate(GENERAL, "pilot")
    assert models.problems_before_report()


def test_no_money_or_container_authority_from_selecting_a_schedule(reviewed: Path, monkeypatch: pytest.MonkeyPatch):
    models.choose_python_first(select=True)
    never = client_for(unreachable)
    assert "before general pilot" in str(models.gate(GENERAL, "pilot"))
    assert "general's batch comes first" in str(models.gate(HAIKU.id, "main"))
    assert "general's batch comes first" in str(models.gate(SONNET.id, "pilot"))
    record_console(HP, GP)
    assert models.gate(GENERAL, "pilot") is None
    monkeypatch.setattr(general, "isolation", lambda: (False, "unavailable"))
    assert "does not hold" in general.stage("pilot", 10.0, never, no_sleep)[0]
    assert "cap" in str(models.admission(GENERAL, "pilot", 10.1)[1])
    record_console(HP, GP, GM)
    assert "not the latest" in models.admission(GENERAL, "pilot", 10)[1]
    assert not models.batch_folder(GENERAL).exists()
    assert not (reviewed / "main").exists()


def test_stopped_general_requires_closeout_then_separate_haiku_reading_before_sonnet(
    reviewed: Path, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
):
    models.choose_python_first(select=True)
    stop_for_good(GENERAL, monkeypatch, tmp_path)
    assert "after general" in str(models.gate(HAIKU.id, "main"))
    record_console(HP, GA)
    assert HM in str(models.gate(HAIKU.id, "main"))
    record_console(HP, GA, HM)
    assert models.gate(HAIKU.id, "main") is None
    assert models.admission(HAIKU.id, "main", 5)[0] == 5
    assert models.stage_records(HAIKU.id)[-1]["order"] == "python-first"
    assert not models.order_problem()
    assert HAIKU.id in str(models.gate(SONNET.id, "pilot"))
    with runner.Ledger(reviewed / "journal.jsonl", 5) as ledger:
        ledger.hold(models.plan_of(HAIKU.id, "main")[0][0], 0.01, model=HAIKU.id, effort=HAIKU.effort)
    assert not models.order_problem()
    assert models.gate(HAIKU.id, "main") is None
    assert models.committed(HAIKU.id) > 0.01
    stop_for_good(HAIKU.id, monkeypatch, tmp_path, number=61)
    assert HA in str(models.gate(SONNET.id, "pilot"))
    record_console(HP, GA, HM, HA, SP)
    assert models.gate(SONNET.id, "pilot") is None
    readings, problems = models.console()
    assert not problems
    assert models.console_fall(HAIKU.id, "pilot", readings) is None
    assert models.console_fall(HAIKU.id, "main", readings) == 0.0


@pytest.mark.usefixtures("boxes", "common_report")
def test_general_pilot_through_fake_transport_retains_an_unmodified_haiku_pilot(reviewed: Path):
    saved = snapshot(reviewed)
    models.choose_python_first(select=True)
    record_console(HP, GP)
    fake = SidesAPI(counted=3000, input_tokens=3000)
    lines = general.stage("pilot", 10.0, client_for(fake), no_sleep)
    assert any(line.startswith("pilot complete:") for line in lines)
    assert sum("max_tokens" in b for b in fake.bodies) == 8  # token counts are separate
    assert snapshot(reviewed) == saved
    root = models.batch_folder(GENERAL)
    (root / "PILOT_READ.md").write_text(test_general.read_table())
    assert GM in str(models.gate(GENERAL, "main"))
    assert "general's batch comes first" in str(models.gate(HAIKU.id, "main"))
    record_console(HP, GP, GM)
    assert models.gate(GENERAL, "main") is None
    assert models.problems_before_report() == []
