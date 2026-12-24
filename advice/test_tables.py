"""The workflow tables retain unequal denominators and signed within-system differences."""

from itertools import pairwise

import pytest

from . import tables
from .__main__ import reproduce_all


def test_rectangular_rows_and_an_actual_denominator():
    assert tables.table("Sample|N", [["Pilot", 16]]).splitlines()[-1] == "| Pilot | 16 |"
    with pytest.raises(ValueError, match="columns"):
        tables.table("Sample|N", [["Pilot"]])
    with pytest.raises(ValueError, match="empty"):
        tables.table("Sample|N", [])


def test_a_tied_grade_can_have_a_missing_time():
    pair = {
        "n": 3,
        "wins": 0,
        "losses": 1,
        "ties": 2,
        "timing_n": 2,
        "faster": 1,
        "mean_difference_s": -1.25,
        "median_difference_s": -1.25,
    }
    assert "| Demo | 0 | 1 | 2 | 2 | 1 | -1.25 | -1.25 |" in tables.matched({"Demo": pair})
    with pytest.raises(ValueError, match="outcomes"):
        tables.matched({"Demo": {**pair, "wins": 1}})


def test_saved_cells_and_links_match_the_replayed_main_samples():
    results = reproduce_all()
    text = tables.render(results)
    assert text == (tables.HERE / "Tables.md").read_text(encoding="utf-8")
    # A reader skipping between headings can reach every section from the title.
    headings = [len(line.split()[0]) for line in text.splitlines() if line.startswith("#")]
    assert headings[0] == 1
    assert all(1 < level <= previous + 1 for previous, level in pairwise(headings))
    assert text.count("](precision.html#s") == 12
    assert "| Python | 120 | 78 | 77 | 23 | 54 | 0 | 54 |" in text
    assert "| Tools with advice | 96 | 83 | 73 | 52 | 37 | 0 | 0 |" in text
    results["2D"]["main"]["statistics"]["original"] += 32
    with pytest.raises(ValueError, match="main samples"):
        tables.render(results)


def test_precision_cannot_improve_as_the_tolerance_tightens():
    q = dict.fromkeys(("1%", "0.5%", "0.25%", "0.1%", "0.05%", "0.01%"), 3)
    q["0.1%"] = 4
    with pytest.raises(ValueError, match="quantity cuts"):
        tables.precision({"arms": {"python": {"precision": {"defective": 5, "visible_available": 4, "within": q}}}})


def test_repeat_table_keeps_direction_and_rejects_shifting_the_denominator():
    import copy

    from . import analysis, audit

    rows = audit.read("main", "sessions")
    s = analysis.analyze("main", rows)
    text = tables.by_start(s)
    assert "| Faulty, right answer | 66 | 18 | 21 | 45 | 43 |" in text
    assert "| Python with advice | 2 | 5 | 1 |" in text
    for kind, path in [
        ("unmatched subset", ("subsets", "wrong", "arms", "python", "n")),
        ("subset totals", ("subsets", "stratum/near", "arms", "python", "complete")),
        ("repeat agreement", ("stability", "same_grade")),
        ("repeat coverage", ("stability", "by_arm", "python", "wins")),
    ]:
        modified = copy.deepcopy(s)
        node = modified
        for key in path[:-1]:
            node = node[key]
        node[path[-1]] += 1
        with pytest.raises(ValueError, match=kind):
            tables.by_start(modified)
