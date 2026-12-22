"""Make it possible to audit the short public claims without a participant or a network."""

from __future__ import annotations

import csv
import io
import json
from collections import Counter
from decimal import Decimal
from pathlib import Path

import pytest

from . import recount, trace_advice

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def test_both_kinds_of_error_cannot_be_pooled():
    summary = recount.summarize(ROOT)
    assert json.loads(json.dumps(summary)) == json.loads((HERE / "recount.json").read_text(encoding="utf-8"))
    wells = {case["label"]: case["runs"] for case in summary["flow"]["matrix"]}
    assert len(wells) == 24
    assert summary["flow"]["counts"] == [70, 70, 69, 66, 61, 60, 59]
    assert wells["B5"][1]["reported"] < wells["B5"][1]["limit"] < wells["B5"][1]["reference"]
    assert wells["A4"][1]["missed"] == ["local"]
    assert summary["flow"]["only"] == {"revised": ["A1", "A5"], "none": ["B3"], "original": []}
    assert summary["flow"]["sensitivity"] == {1: 10, 1.5: 8, 2: 4}
    with (ROOT / "extension/data/2c-main-sessions.csv").open(newline="") as f:
        records = [r for r in csv.DictReader(f) if r["repeat"] == "0"]
    assert len(records) == 160
    assert len({r["system"] for r in records}) == 40
    counts: Counter[tuple[str, bool]] = Counter()
    for r in records:
        right = (Decimal(r["initial_visible_primary"]) <= Decimal(r["limit"])) == recount.truth(r["expected"])
        group = "sound" if int(r["initial_ok"]) else "right" if right else "wrong"
        counts[group, True] += int(r["complete"])
        counts[group, False] += 1
    assert counts == {
        ("sound", True): 31,
        ("sound", False): 32,
        ("right", True): 90,
        ("right", False): 92,
        ("wrong", True): 36,
        ("wrong", False): 36,
    }
    assert sum(int(r["supported"]) for r in records) == 158
    assert sum(int(r["correct"]) for r in records) == 160


def test_advice_does_not_receive_credit_for_first_call_when_the_same_repair_succeeded_unaided():
    trace = trace_advice.reproduce()
    assert trace == trace_advice.TABLE.read_text()
    rows = {r["well"]: r for r in csv.DictReader(io.StringIO(trace))}
    b5 = rows["B5"]
    assert b5["revised_action"] == b5["unadvised_action"] == "refine"
    assert b5["original_action"] == "rebuild"
    assert float(b5["pressure_gap_percent"]) > 0.5
    assert b5["intermediate_list_inside_revised_rule"] == b5["revised_advice"]
    changed = {name for name, r in rows.items() if r["intermediate_list_inside_revised_rule"] != r["revised_advice"]}
    assert changed == {f"A{k}" for k in range(1, 7)}
    assert float(rows["A5"]["pressure_gap_percent"]) < 0.5


def test_precision_and_efficiency_are_separate_outcomes():
    data = recount.matched(ROOT, {})
    assert data["faster"] == 69 and data["savings"] == 23.1
    assert [x[1:] for x in data["sweep"]] == [[32, 32], [32, 32], [32, 23], [31, 16], [28, 0], [21, 0]]


def test_same_number_of_misses_two_different_splits():
    values = recount.heat(ROOT, {})["haiku"]
    assert [v["original"] - v["cited"] for v in values.values()] == [8, 21]
    assert [sum(r[k] for r in values.values()) for k in ("other_grid", "neither")] == [21, 8]
    assert [v["strict"] for v in values.values()] == [56, 46]


def test_only_two_retrospective_rates_are_infeasible():
    cases = recount.boundary(ROOT, {})
    assert cases[2]["primary"] < cases[2]["check"] < cases[2]["limit"] < cases[2]["finer"] < cases[2]["reference"]
    assert cases[3]["primary"] < cases[3]["limit"] < cases[3]["check"] < cases[3]["reference"]


def test_unrecognized_historical_boolean_cannot_be_converted_to_a_pass():
    with pytest.raises(ValueError):
        recount.truth("yes")


def test_altered_reference_in_public_rows_is_detected(tmp_path: Path):
    src = ROOT / "results"
    target = tmp_path / "results"
    target.mkdir()
    (target / "choices.json").write_bytes((src / "choices.json").read_bytes())
    with (src / "2b-main-cases.csv").open(newline="") as f:
        rows = list(csv.DictReader(f))
    rows[0]["reference"] = "0"
    with (target / "2b-main-cases.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    with pytest.raises(ValueError, match="Case data"):
        recount.reservoirs(tmp_path, {})


def test_switching_off_the_trend_is_distinct_from_going_back_to_the_original_rule():
    data = recount.reservoirs(ROOT, {})["advice"]
    with trace_advice.TABLE.open(newline="") as f:
        trace = list(csv.DictReader(f))
    assert len(data) == len(trace) == 24
    for row in trace:
        observation = data[row["well"]]
        assert " / ".join(observation["before"]) == row["intermediate_list_inside_revised_rule"]
        assert " / ".join(observation["after"]) == row["revised_advice"]
        assert " / ".join(observation["original"]) == row["original_advice"]
    assert data["B5"]["original"] != data["B5"]["before"] == data["B5"]["after"]
    assert data["A5"]["original"] == data["A5"]["before"] != data["A5"]["after"]


def test_inconsistent_initial_measurements_cannot_be_used_to_explain_an_advice_change():
    with (ROOT / "results/2b-main-cases.csv").open(newline="") as f:
        rows = list(csv.DictReader(f))
    rows[0]["persistent"] = "0.999"
    with pytest.raises(ValueError, match="inputs"):
        recount.advice_comparison(rows)
