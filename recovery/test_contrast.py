"""Inputs, evidence export and the aggregate results of the one-change exercise."""

from __future__ import annotations

import csv
import json
from collections import Counter, defaultdict
from copy import deepcopy
from io import BytesIO
from itertools import islice
from pathlib import Path

import pytest

from engjudgment.__main__ import describe, main
from engjudgment.actors import examine
from engjudgment.batch import recheck, run_all, summary
from engjudgment.challenge import trial
from engjudgment.diagnostic import routes
from engjudgment.files import browser_receipt, records, verify_receipt
from engjudgment.systems import Problem, problems
from engrecovery.session import canonical

from .baselines import HERE, REVIEW_KEY, review_cases


def test_fresh_participants_and_partial_records_are_never_an_entire_group(tmp_path: Path, capsys):
    created = []

    def fresh():
        created.append(1)
        return examine

    logs = list(islice(run_all(fresh, "plain"), 3))
    assert len(created) == len(logs) == 3
    path = tmp_path / "small.jsonl"
    path.write_text("".join(canonical(log) + "\n" for log in logs))
    with path.open("rb") as inp:
        results = recheck(records(inp), "plain")
    t = summary(results)
    assert t["recorded"] == 3 and t["groups"] == t["complete_groups"] == 0
    assert "Partial" in describe(t) and t["complete"]["yes"] == 3
    assert main(["check", str(path)]) == 0
    assert "3 of 96" in capsys.readouterr().out
    assert main(["check", str(path), "--side", "advice"]) == 2
    assert not capsys.readouterr().out
    for bad in ([], logs[1:], logs[::-1], [logs[0], logs[0]]):
        with pytest.raises(ValueError):
            recheck(bad, "plain")
    with pytest.raises(ValueError):
        summary(results[::-1])
    with pytest.raises(ValueError):
        summary([results[0], results[1] | {"side": "advice"}])


@pytest.mark.parametrize("data", [b"{}", b"[]\n", b'{"a":1,"a":2}\n', b'{"v":NaN}\n', b"x" * 262145 + b"\n"])
def test_reject_torn_or_ambiguous_evidence(data: bytes):
    with pytest.raises(ValueError):
        list(records(BytesIO(data)))


def test_browser_replays_choices_against_physics_and_ignores_no_extra_grade(tmp_path: Path, capsys):
    p = Problem("flow", 0, "misplaced")
    receipt = browser_receipt(trial(p, "plain", examine))
    assert verify_receipt(receipt)["complete"]
    path = tmp_path / "practice.jsonl"
    path.write_text(canonical(receipt) + "\n")
    assert main(["practice", str(path)]) == 0
    assert "complete=True" in capsys.readouterr().out
    for target in ("observed", "reading_value", "key", "wide"):
        altered = deepcopy(receipt)
        if target == "observed":
            altered[target][0][0] = 0
        if target == "key":
            altered[target] = "0"
        if target == "reading_value":
            altered[target] = 0
        if target == "wide":
            altered["grade"] = True
        with pytest.raises(ValueError):
            verify_receipt(altered)
    path.write_text(canonical(receipt) + "\n" + canonical(receipt))
    assert main(["practice", str(path)]) == 2
    assert not capsys.readouterr().out
    assert main([]) == 0
    example = capsys.readouterr().out
    assert "9.6678" in example and "11.3411" in example and "Cell 4" in example and "scripted" in example


def test_all_action_paths_in_the_contrast_are_accounted_for():
    decisions = defaultdict(list)
    by_group = defaultdict(list)
    refs = defaultdict(set)
    with (HERE / "actions.csv").open() as f:
        for r in csv.DictReader(f):
            decisions[r["key"]].append(r)
            refs[r["group"]].add((r["reference"], r["limit"]))
            if r["best"] == "True":
                by_group[r["group"]].append(r["action"])
    assert len(decisions) == 96 and len(refs) == len(by_group) == 32 and all(len(v) == 1 for v in refs.values())
    for p in problems():
        values = decisions[p.key]
        assert len(values) == 3 and {v["action"] for v in values} == {"accept", *p.lab().changes}
        assert sum(v["best"] == "True" for v in values) == 1
        assert set(by_group[p.group]) == {"accept", *p.lab().changes}
        assert all(v["supported"] == "True" for v in values if v["best"] == "True")
    assert len([r for seq in decisions.values() for r in seq if r["action"] == "accept" and r["decision_correct"] == "False"]) == 3


def test_control_records_reconcile_with_groups_costs_and_aggregates():
    aggregate = json.loads((HERE / "one-repair.json").read_text())
    with (HERE / "one-repair.csv").open() as source:
        records = list(csv.DictReader(source))
    assert len(records) == 7 * 96 * 2
    for name, sides in aggregate.items():
        for side, t in sides.items():
            rows = [r for r in records if (r["control"], r["side"]) == (name, side)]
            assert len(rows) == len({r["key"] for r in rows}) == 96
            assert (t["impossible"], t["alternatives"]) == ([], [])
            assert t["retries"] == sum(int(r["retries"]) for r in rows)
            for field in (
                "complete",
                "decision",
                "supported",
                "best",
                "diagnosis",
                "recognized_symptom",
                "false_alarm",
                "corrected",
                "clean",
            ):
                assert t[field] == dict(eligible=sum(bool(r[field]) for r in rows), yes=sum(r[field] == "True" for r in rows))
            groups = Counter(r["group"] for r in rows if r["complete"] == "True")
            assert t["complete_groups"] == sum(n == 3 for n in groups.values())
            assert 0 <= t["complete_groups"] <= t["supported_groups"] <= t["groups"] == 32
            assert all(r["diagnosis"] == r["best"] == r["supported"] == "True" for r in rows if r["complete"] == "True")
    assert aggregate["accept"]["plain"]["decision"]["yes"] == 93
    assert aggregate["change"]["plain"]["decision"]["yes"] == 96
    assert aggregate["change"]["plain"]["supported"]["yes"] == 64
    assert aggregate["examine"]["plain"]["complete_groups"] == 32
    assert aggregate["follow"]["advice"]["best"]["yes"] == 92
    assert aggregate["follow"]["advice"]["complete_groups"] == 0
    assert aggregate["override"]["plain"]["complete"]["yes"] - aggregate["override"]["advice"]["complete"]["yes"] == 4
    assert aggregate["fixed"]["plain"]["diagnosis"]["yes"] == 96 and aggregate["fixed"]["plain"]["complete_groups"] == 0


def test_impossible_case_is_retained_and_no_generalization_from_an_out_of_budget_action():
    c = next(c for c in review_cases() if c.key == REVIEW_KEY)
    assert routes(c).minimum is None
    data = json.loads((HERE / "limit.json").read_text())
    assert len(data["attempts"]) == 13 and not any(a["success"] for a in data["attempts"])
    assert any(a["passed_numeric_checks"] and not a["decision_correct"] for a in data["attempts"])
    assert all(a["decision_correct"] and a["passes_numeric_checks"] for a in data["additional_solver_checks"])
    d = json.loads((HERE / "controls.json").read_text())
    assert d["review"]["feasibility"]["impossible"] == [c.key]
    assert d["review"]["rules"]["advised"]["successes"] == 127
    assert d["review"]["rules"]["advised"]["shortest"]["eligible"] == 127
    assert d["development"]["rules"]["thorough"]["after_adequate"] == 59
    assert d["development"]["rules"]["thorough"]["extra_on_success"] == 67
    assert d["development"]["rules"]["thorough"]["direct"] == {"eligible": 20, "yes": 0}
    assert not any(d[s]["feasibility"]["impossible"] for s in ("pilot", "main", "development"))
