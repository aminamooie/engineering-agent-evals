"""The presentation must not change the evidence or infer a result from a partial sample."""

from __future__ import annotations

import io
import json
from copy import deepcopy
from itertools import islice
from pathlib import Path

import pytest

from engrecovery.policies import routine
from engrecovery.session import canonical

from . import scorecard as card
from .paired import experiment, summarize


def test_public_summary_rebuilds_from_decisions_and_the_cli_keeps_external_evidence_separate(tmp_path: Path, capsys):
    out = tmp_path / "runs.jsonl"
    assert card.main(["example", "--save", str(out)]) == 0
    sample = capsys.readouterr().out
    assert sample == Path(__file__).with_name("SCORECARD.md").read_text()
    assert "| 13 | 0 | 51 | 0 |" in sample
    assert "wrong decision became a supported correct decision in 2 cases" in sample
    assert "| Additional requests for a calculation pair | 32 | 52 |" in sample
    assert card.main(["check", str(out)]) == 0
    external = capsys.readouterr().out
    assert card.SOURCES["external"] in external
    assert sample.replace(card.SOURCES["example"], card.SOURCES["external"]) == external
    assert "p =" not in external and "live journal" not in external


def test_fresh_participants_prefix_count_and_reordered_or_fabricated_work():
    created = []

    def factory():
        created.append(True)
        return routine

    prefix = list(islice(card.collect(factory), 3))
    assert len(created) == 3
    grades = card.development(prefix)
    assert len(card.paired(grades)) == 1
    report = card.render(grades, origin="external")
    assert "Incomplete" in report and "3 of 128" in report and "p =" not in report
    assert "no completed pair" in card.render(grades[:1], origin="external")
    with pytest.raises(ValueError, match="no recorded"):
        card.development([])
    for changed in ([prefix[1]], [prefix[0], prefix[0]], [prefix[0], prefix[2]]):
        with pytest.raises(ValueError, match="must be"):
            card.development(changed)
    with pytest.raises(ValueError, match="different problems"):
        card.paired([grades[0], grades[2]])
    modified = deepcopy(prefix)
    modified[0]["calls"][0]["status"] = "error"
    with pytest.raises(ValueError, match="recorded result differs"):
        card.development(modified)


def test_change_from_right_to_wrong_and_extra_work_are_visible():
    grades = card.development(list(islice(card.collect(lambda: routine), 2)))
    a, b = card.paired(grades)[0]
    assert a["success"] and b["success"] and b["answered"]
    b["success"] = b["decision_correct"] = False
    text = "\n".join(card.table(grades))
    assert "| 0 | 1 | 0 | 0 |" in text and "Wrong decision" in text and "reverse happened in 1" in text


@pytest.mark.parametrize("content", [b"{}", b"[]\n", b'{"case":"red","case":"green"}\n', b"x" * 262145 + b"\n", b"\n"])
def test_ambiguous_torn_or_oversize_record_is_not_a_result(content: bytes):
    with pytest.raises(ValueError):
        list(card.read(io.BytesIO(content)))


def test_one_valid_record_and_then_a_torn_line_is_refused(tmp_path: Path, capsys):
    first = next(card.collect(lambda: routine))
    path = tmp_path / "runs.jsonl"
    path.write_text(canonical(first) + "\n" + json.dumps(first))
    assert card.main(["check", str(path)]) == 2
    output = capsys.readouterr()
    assert not output.out and "newline" in output.err


def test_partial_or_unreconciled_study_yields_no_inference_or_projection():
    _, grades = experiment("pilot", lambda k, t, obs: routine(obs))
    summary = summarize("pilot", grades, observed=True)
    summary.update(spending=dict(measured_usd=0.2, unresolved_usd=0.1), cumulative_commitment_usd=0.3)
    study = dict(summary=summary, grades=grades, review_sha256="fixture")
    text = card.render(grades, origin="journal", study=study)
    assert "p =" not in text and "projected" not in text and "Outstanding reservations" in text
    summary["spending"]["unresolved_usd"] = 0
    summary["projected_main_usd"] = 1.5
    assert "$1.50" in card.render(grades, origin="journal", study=study)
    summary["inference"] = {"result": "advice"}
    with pytest.raises(ValueError, match="no inference"):
        card.render(grades, origin="journal", study=study)
    with pytest.raises(ValueError, match="no study claims"):
        card.render(grades, origin="external", study=study)
    with pytest.raises(ValueError, match="checked local"):
        card.render(grades, origin="journal")
    summary["complete"] = False
    with pytest.raises(ValueError, match="session count"):
        card.render(grades, origin="journal", study=study)


def test_never_turn_a_tie_into_an_equivalence_claim():
    _, grades = experiment("main", lambda k, t, obs: {"action": "defer", "missing": "unknown"})
    s = summarize("main", grades, observed=True)
    s.update(spending=dict(measured_usd=0, unresolved_usd=0), cumulative_commitment_usd=0)
    study = dict(summary=s, grades=grades, review_sha256="fixture")
    text = card.render(grades, origin="journal", study=study)
    assert "could not distinguish" in text and "cannot establish equivalence" in text
    assert "p = 1." in text
    s["spending"]["unresolved_usd"] = 0.05
    with pytest.raises(ValueError, match="no inference"):
        card.render(grades, origin="journal", study=study)


def test_review_command_without_a_journal_has_no_live_path(tmp_path: Path, monkeypatch, capsys):
    from . import trial

    monkeypatch.setattr(trial, "LIVE", tmp_path / "empty")

    def refuse():
        raise AssertionError("a read cannot create a client")

    monkeypatch.setattr(trial.runner, "make_client", refuse)
    assert card.main(["review", "pilot"]) == 2
    captured = capsys.readouterr()
    assert not captured.out and "no local journal" in captured.err
    assert not trial.LIVE.exists()
