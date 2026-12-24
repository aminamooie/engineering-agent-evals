"""Independent counts and negative cases for the retrospective 2G selection."""

import csv
from collections import Counter

import pytest

from . import agreement as a


def records():
    with a.SOURCE.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def test_all_systems_retained_before_selecting_unanimous_correct_cases():
    source = records()
    observed = a.recount(source)
    assert a.render(observed) == a.OUTPUT.read_text(encoding="utf-8")
    assert len(observed) == 120
    assert len([r for r in observed if r["start"] == "faulty_right"]) == 70
    assert {key: sum(r[key] == "4" for r in observed) for key in ("correct", "supported", "complete")} == dict(
        correct=103, supported=62, complete=58
    )
    assert "194 repaired, 62 kept, 4 changed" in a.describe(observed)
    selected = [r for r in observed if r["selected"] == "1"]
    assert len(selected) == 65
    assert Counter(r[arm] for r in selected for arm in a.ARMS) == {"repaired": 194, "kept": 62, "attempted": 4}
    assert set(r["case"] for r in selected if r["complete"] == "1" and r["stratum"] == "misallocated") == {"2G.004"}
    for i, only in ((4, "python_advice"), (78, "python")):
        row = observed[i - 1]
        assert row["case"] == f"2G.{i:03}" and row["correct"] == "4" and row["supported"] == "1" and row["selected"] == "1"
        assert [k for k in a.ARMS if row[k] == "repaired"] == [only]
    for r in observed:
        group = [x for x in source if x["repeat"] == "0" and x["system"] == r["system"]]
        assert len(group) == 4
        expected = all(
            x["expected"] == x["within_limit"]
            and x["initial_ok"] == "0"
            and (float(x["initial_visible_primary"]) <= float(x["limit"])) == (x["expected"] == "True")
            for x in group
        )
        assert (r["selected"] == "1") == expected


def test_whenever_all_four_sessions_agreed_the_answer_was_right():
    groups: dict[str, list[dict[str, str]]] = {}
    for r in records():
        if r["repeat"] == "0":
            groups.setdefault(r["system"], []).append(r)
    returned = [g for g in groups.values() if all(r["answered"] == "1" for r in g)]
    agreed = [g for g in returned if len({r["within_limit"] for r in g}) == 1]
    assert (len(groups), len(returned), len(agreed)) == (120, 113, 103)
    assert all(r["correct"] == "1" for g in agreed for r in g)


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("answered", "0", "report"),
        ("supported", "1", "inconsistent grade"),
        ("expected", "False", "physical decision"),
        ("changed", "2", "binary flags"),
    ],
)
def test_a_right_verdict_cannot_replace_the_saved_evidence(field, value, message):
    row = next(x for x in records() if x["system"] == "e0ca03f65d52dfb3b78d" and x["arm"] == "python" and x["repeat"] == "0")
    with pytest.raises(ValueError, match=message):
        a.check_row({**row, field: value})


def test_repeats_are_never_substituted_and_openings_must_match():
    data = records()
    with pytest.raises(ValueError, match="main and repeat"):
        a.recount(data[:-1])
    with pytest.raises(ValueError, match="duplicate session"):
        a.recount([*data, data[0]])
    i = next(j for j, r in enumerate(data) if r["repeat"] == "0")
    data[i]["initial_hidden_digest"] = "different physical system"
    with pytest.raises(ValueError, match="different starting"):
        a.recount(data)


def test_the_two_pressure_examples_and_the_quantity_filter_are_separate_from_support():
    source = [r for r in records() if r["repeat"] == "0"]
    ids = list(dict.fromkeys(r["system"] for r in source))
    matches = [[r for r in source if r["system"] == ids[i - 1]] for i in (4, 78)]
    assert [[r["arm"] for r in group if r["changed"] == "1"] for group in matches] == [["python_advice"], ["python"]]
    assert {r["within_limit"] for group in matches for r in group} == {"True"}
    first, other = (rows[0] for rows in matches)
    assert round(float(first["limit"]) - float(first["initial_visible_primary"]), 3) == 2.483
    assert round(float(first["limit"]) - float(first["initial_visible_truth"]), 3) == 0.302
    assert round(100 * float(other["initial_visible_agreement"]), 3) == 0.492
    assert round(100 * float(other["initial_visible_local"]), 3) == 2.065
    for arm, counts in (("python_advice", (80, 66)), ("tools_advice", (93, 36))):
        rows = [r for r in source if r["arm"] == arm and r["initial_ok"] == "0"]
        assert len(rows) == 96

        def within(r: dict[str, str], tol: float) -> bool:
            return all(r[f"last_{k}_digest"] and float(r[f"last_{k}_quantity"]) <= tol for k in ("visible", "hidden"))

        assert tuple(sum(within(r, tol) for r in rows) for tol in (0.01, 0.001)) == counts
