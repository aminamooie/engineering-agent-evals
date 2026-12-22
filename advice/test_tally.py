"""The standard-library recount should agree with the numerical replay and the three registered contrasts."""

from __future__ import annotations

import csv
from fractions import Fraction

import pytest

from . import tally
from .audit import read


def test_integer_convolution_includes_ties_and_both_tails():
    assert tally.exact([0, 0, -1, 1]) == 1
    assert tally.exact([2, 2, 0]) == Fraction(1, 2)
    with pytest.raises(ValueError):
        tally.exact([3])


def test_2d_report_checks_and_missing_actions_are_separate():
    rows = read("main", "sessions")
    out = tally.compare(rows, allowance=False)
    assert out["p"] == Fraction(1077001028369, 2199023255552)
    assert (out["added"], out["per_level"]) == (6, 240)
    arms = out["counts"]
    assert sum(a["correct"] for a in arms.values()) == 373
    assert sum(a["unsupported_correct"] for a in arms.values()) == 80
    assert sum(a["supported"] for a in arms.values()) == 293
    assert sum(a["extra"] for a in arms.values()) == 3
    assert arms["tools"]["complete"] + arms["tools_advice"]["complete"] == 181
    assert arms["python"]["complete"] + arms["python_advice"]["complete"] == 109
    assert arms["python"]["truncated"] + arms["python_advice"]["truncated"] == 85
    assert sum(a["truncated"] for a in arms.values()) == 91
    for i, rule in ((0, "submitted"), (3, "last_hidden_passed")):
        with pytest.raises(ValueError):
            tally.grade({**rows[i], rule: "0"})
    with pytest.raises(ValueError):
        tally.compare(rows[1:], allowance=False)


def test_quick_missing_answer_and_microunit_boundaries():
    r = next(x for x in read("main", "sessions") if x["first"] == "invalid")
    assert not tally.grade(r)["answered"]
    with pytest.raises(ValueError):
        tally.grade(dict(r, within_limit="False"))
    assert tally.needed(105, 5, 110, can_refine=True) == "allow"
    assert tally.needed(105, 5, 100, can_refine=True) == "refine"
    assert tally.needed(105, 5, 100, can_refine=False) == "withhold"
    assert tally.needed(105, 5, 99, can_refine=True) == "reject"


def test_signed_numbers_and_paths_follow_the_shared_data(capsys: pytest.CaptureFixture[str]):
    rows = list(csv.DictReader(tally.read("allowance/main-sessions.csv").decode().splitlines()))
    assert tally.compare(rows, allowance=True)["per_level"] == 80
    assert all(a["n"] == 96 for a in tally.paths().values())
    tally.main()
    text = capsys.readouterr().out
    assert "2D" in text and "2E" in text and "2F" in text and "2G" in text
    assert "+6/240" in text
