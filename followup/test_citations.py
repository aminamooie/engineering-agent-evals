"""Exercise the grader against real recoveries and an isolated citation change."""

from __future__ import annotations

import csv
import json
from collections import Counter
from dataclasses import replace

import pytest

from engevals import harness

from . import citations as cc
from .compare import HERE, MAIN


def sample():
    path = MAIN / "plain/revised-00-r0.jsonl"
    head, log = harness.read_transcript(path)
    inst = next(c for c in harness.load_cases() if c.id == head["instance"])
    return head, inst, log, json.loads(path.with_suffix(".messages.json").read_bytes())


def test_edit_only_the_reference_never_the_answer_or_the_saved_run():
    _, _, log, _ = sample()
    original = json.dumps(log)
    changed = cc.substitute(log, "fit_call", 2)
    assert changed[:-1] == log[:-1]
    assert changed[-1]["args"]["fit_call"] == 2
    assert log[-1]["args"]["fit_call"] == 5
    changed[-1]["args"]["fit_call"] = 5
    assert json.dumps(changed) == original == json.dumps(log)


@pytest.mark.parametrize(("field", "seq"), [("alpha_m2_s", 2), ("fit_call", 5), ("fit_call", 0), ("fit_call", 11)])
def test_reject_changes_to_numbers_no_ops_and_invalid_positions(field, seq):
    with pytest.raises(ValueError):
        cc.substitute(sample()[2], field, seq)


def test_two_requests_in_one_turn_are_distinct_from_ignoring_a_notice():
    head, inst, log, msg = sample()
    row = cc.audit(head["run"], inst, log, msg)
    assert (row.same_turn_stale, row.later_turn_stale) == (1, 0)
    assert (row.event_turn, row.cited_turn) == (2, 3)
    assert (row.old_setting, row.new_setting) == (0.001437, 0.001356)
    assert (row.event_alpha_m2_s, row.reported_alpha_m2_s) == (1.0289e-5, 9.1622e-6)
    assert (row.fit, row.confirmation, row.refinement) == (5, 10, 9)
    assert not row.original_failures and row.control_failures == "evidence recovery"
    # Move a request to a later assistant turn in a synthetic batch sequence.
    later = [{"role": "assistant", "content": [{"type": "tool_use", "name": r["tool"], "input": r["args"]}]} for r in log]
    other = cc.audit(head["run"], inst, log, later)
    assert (other.same_turn_stale, other.later_turn_stale) == (0, 1)


def test_reject_a_batch_that_disagrees_with_the_tool_log():
    _, _, log, msg = sample()
    log[1]["args"]["thickness_m"] = 0.001356
    with pytest.raises(ValueError, match="disagree"):
        cc.batch_numbers(msg, log)


def test_control_needs_one_event():
    head, inst, log, msg = sample()
    log[1]["output"].pop("notice")
    with pytest.raises(ValueError, match="exactly one"):
        cc.audit(head["run"], inst, log, msg)


def test_all_messages_and_reports_agree_with_the_control_tables_and_viewer():
    rows = cc.pairs()
    assert len(rows) == len({p.run for p in rows}) == 40
    assert all(p.cited_turn > p.event_turn and p.cited_tool == p.event_tool for p in rows)
    assert all(not p.original_failures for p in rows)
    assert all({"recovery", "evidence"} <= set(p.control_failures.split()) for p in rows)
    assert all(p.same_turn_stale == int(p.event == "correction") and p.later_turn_stale == 0 for p in rows)
    assert Counter(p.cited_tool for p in rows if p.event == "outage") == {
        "fit_heat_loss": 12,
        "simulate_implicit": 7,
        "simulate_explicit": 1,
    }
    assert all(p.old_setting != p.new_setting for p in rows if p.event == "correction")
    for r in cc.totals(rows):
        assert r["reports"] == r["value_pass"] == 20
        assert r["recovery_alone_decisive"] == 0
        assert r["recovery_pass"] == r["pass_all"] == r["pass_without_recovery"] == (20 if r["citation"] == "original" else 0)
    for name, text in cc.render_citations().items():
        assert (HERE / name).read_bytes() == text.encode()
    viewer = json.loads((HERE / "citation-data.js").read_text().removeprefix("const citationPairs = ").rstrip(";\n"))
    disk = list(csv.DictReader((HERE / "citations.csv").read_text().splitlines()))
    assert len(viewer) == 40
    assert [{k: str(v) if v is not None else "" for k, v in row.items()} for row in viewer] == disk


def test_recovery_would_count_as_decisive_if_it_were_the_only_failure():
    head, inst, log, msg = sample()
    row = cc.audit(head["run"], inst, log, msg)
    altered = replace(row, control_failures="recovery")
    counts = cc.totals([row, altered])[1]
    assert counts["recovery_alone_decisive"] == counts["pass_without_recovery"] == 1
    assert counts["pass_all"] == 0


def test_cli_checks_drift_without_overwriting(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(cc, "HERE", tmp_path)
    monkeypatch.setattr(cc, "render_citations", lambda: {"citation-totals.csv": "first\n"})
    assert cc.main([]) == 0 and not list(tmp_path.iterdir())
    assert cc.main(["--check"]) == 1
    assert cc.main(["--write"]) == 0 and cc.main(["--check"]) == 0
    file = tmp_path / "citation-totals.csv"
    file.write_text("different\n")
    assert cc.main(["--check"]) == 1 and file.read_text() == "different\n"
    assert "Missing or different" in capsys.readouterr().out
