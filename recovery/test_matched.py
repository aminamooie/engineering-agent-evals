"""Paired summaries keep wins, losses, ties, budgets and unmatched records distinct."""

import csv
import json
from itertools import islice
from pathlib import Path

import pytest

from engjudgment.__main__ import main
from engjudgment.actors import defer_to_first
from engjudgment.batch import recheck, run_all
from engjudgment.paired import LABELS, matched, report, transition
from engrecovery.session import canonical

from .baselines import HERE


def test_bins_and_eligibility():
    data = transition([(True, True), (True, False), (False, True), (False, False), (None, None)])
    assert data == dict(eligible=4, raw=2, advice=2, both=1, raw_only=1, advice_only=1, neither=1)
    with pytest.raises(ValueError, match="eligibility"):
        transition([(True, None)])


def test_cli_verifies_both_sequences_and_never_compares_mismatched_inputs(tmp_path: Path, capsys):
    logs = {s: list(islice(run_all(lambda: defer_to_first, s), 3)) for s in ("plain", "advice")}
    files = [tmp_path / (s + ".jsonl") for s in logs]
    for f, side in zip(files, logs, strict=True):
        f.write_text("".join(canonical(lab) + "\n" for lab in logs[side]))
    plain = recheck(logs["plain"], "plain")
    advice = recheck(logs["advice"], "advice")
    data = matched(plain, advice)
    assert data["differences"]["groups"]["eligible"] == 0
    assert main(["compare", *map(str, files)]) == 0
    out = capsys.readouterr().out
    assert "Partial exercise" in out and out == report(data) + "\n"
    assert "p =" not in out and "—" in out
    with pytest.raises(ValueError, match="same cases"):
        matched(plain, advice[:-1])
    with pytest.raises(ValueError, match="raw records first"):
        matched(advice, plain)
    with pytest.raises(ValueError, match="same problem"):
        matched(plain, [advice[0] | {"available": []}, *advice[1:]])
    assert main(["compare", *map(str, files[::-1])]) == 2
    assert capsys.readouterr().out == ""
    files[1].write_text(canonical(logs["advice"][0]) + "\n")
    assert main(["compare", *map(str, files)]) == 2
    assert capsys.readouterr().out == ""


def test_paired_examples_match_individual_records_and_show_all_costs():
    stored = json.loads((HERE / "paired.json").read_text())
    aggregate = json.loads((HERE / "one-repair.json").read_text())
    with (HERE / "one-repair.csv").open() as f:
        table = list(csv.DictReader(f))
    assert set(stored) == set(aggregate)
    for k, s in stored.items():
        a, b = aggregate[k]["plain"], aggregate[k]["advice"]
        for label in LABELS:
            t = s["differences"][label]
            if label == "groups":
                assert (t["raw"], t["advice"], t["eligible"]) == (a["complete_groups"], b["complete_groups"], 32)
            else:
                assert (t["raw"], t["advice"], t["eligible"]) == (a[label]["yes"], b[label]["yes"], a[label]["eligible"])
            assert t["eligible"] == t["raw_only"] + t["advice_only"] + t["both"] + t["neither"]
        assert (s["raw_retries"], s["advice_retries"]) == (a["retries"], b["retries"])
        assert (s["n"], s["offered"], s["multiple"]) == (96, 64, 20)
        assert not s["changed_without_suggestion"]
        assert sum(v["advice"] for v in s["by_domain"].values()) == b["complete"]["yes"]
        rows = {r["key"]: r for r in table if r["control"] == k and r["side"] == "advice"}
        for change in s["changed"]:
            assert rows[change["key"]]["first"] == change["advice_action"]
    override = stored["override"]
    assert len(override["changed"]) == 4 and override["differences"]["complete"]["raw_only"] == 4
    assert {r["condition"] for r in override["changed"]} == {"short"}
    assert all(r["raw_action"] == "extend" and r["advice_action"] == "refine" for r in override["changed"])
    assert stored["follow"]["differences"]["supported"]["advice_only"] == 60
    assert stored["follow"]["differences"]["complete"]["advice_only"] == 0
    assert stored["examine"]["differences"]["complete"]["both"] == 96
