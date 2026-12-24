"""Checks on the post-study system counts, action paths and scripted limits."""

import csv
import gzip
import io
import json
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

import pytest

from . import limits


@pytest.fixture(scope="module")
def exports() -> dict[str, str]:
    return limits.generate()


def test_systems_are_counted_once_and_the_support_filter_precedes_restraint(exports: dict[str, str]) -> None:
    counts = json.loads(exports["limits.json"])["2G"]
    assert counts == dict(
        systems=120,
        all_four_correct=103,
        all_four_supported=62,
        all_four_complete=58,
        supported_out_of_four_given_four_correct=[0, 5, 17, 19, 62],
        at_least_one_unsupported_given_four_correct=41,
    )
    records = list(csv.DictReader(io.StringIO(exports["systems-2g.csv"])))
    assert len(records) == len({r["system"] for r in records}) == 120
    assert sum(bool(r["unsupported_when_four_correct"]) for r in records) == 103
    assert sum(int(r["unsupported_when_four_correct"] or 0) for r in records) == 68


def test_threshold_is_not_identifiable_even_with_both_displays(exports: dict[str, str]) -> None:
    counts = json.loads(exports["limits.json"])["2F"]
    assert counts["original_limits"] == counts["scripted_limits"] == 96 and counts["recorded_sessions"] == 192
    assert Fraction(counts["max_distance_in_radii_for_refine_or_withhold"]) == Fraction(2, 3)
    assert Fraction(counts["min_distance_in_radii_for_binary_verdict"]) == Fraction(9077, 8252)
    table = {int(r["radius_percent"]): int(r["original_paths_matched"]) for r in csv.DictReader(io.StringIO(exports["multipliers-2f.csv"]))}
    assert [pct for pct, n in table.items() if n == 96] == list(range(67, 110))
    assert counts["scripted_matches"] == {"75": 48, "100": 96, "109": 48}
    rows = list(csv.DictReader(io.StringIO(exports["controls-2f.csv"])))
    assert len({(r["system"], r["limit_microbar"]) for r in rows}) == 96
    for r in rows:
        assert (r["path_75"] != r["path_100"]) == (abs(float(r["offset_radii"])) == 0.9)
        assert (r["path_109"] != r["path_100"]) == (abs(float(r["offset_radii"])) == 1.05)


def test_closer_questions_leave_a_narrower_range_and_haiku_changed_its_answer_between_090_and_105(exports: dict[str, str]) -> None:
    counts = json.loads(exports["limits.json"])["2H"]
    assert counts["limits"] == 96 and counts["recorded_sessions"] == 192
    assert counts["whole_percentages_that_match_every_question"] == [91, 104]
    assert Fraction(9, 10) < Fraction(counts["max_distance_in_radii_for_refine_or_withhold"]) == Fraction(1022, 1135) < Fraction(91, 100)
    assert Fraction(104, 100) < Fraction(counts["min_distance_in_radii_for_binary_verdict"]) == Fraction(2067, 1969) < Fraction(105, 100)
    rows = list(csv.DictReader(io.StringIO(exports["distances.csv"])))
    seen = {(r["study"], r["distance_in_bounds"]): (int(r["estimates_seen"]), int(r["haiku_answered"])) for r in rows}
    assert seen == {
        ("2F", "up to 0.67"): (192, 0),
        ("2F", "1.10"): (48, 48),
        ("2F", "more than 3"): (96, 96),
        ("2H", "up to 0.67"): (96, 0),
        ("2H", "0.90"): (96, 0),
        ("2H", "1.05"): (96, 96),
        ("2H", "more than 3"): (48, 48),
    }
    assert all((r["rule"] == "answer") == (r["haiku_answered"] != "0") for r in rows)
    page = exports["limits.html"]
    assert page.count('<th scope="row">') == 5 and page.count("<td>not tested</td>") == 3
    assert "<td>0 of 96</td>" in page and "<td>96 of 96</td>" in page


def test_a_changed_answer_in_the_closer_questions_is_noticed(tmp_path: Path) -> None:
    first = limits.load(limits.DATA / "decision/main.json.gz")
    controls, sweep, _ = limits.threshold(limits.DATA / "decision/main.json.gz")
    changed = json.loads(gzip.decompress(limits.CLOSER.read_bytes()))
    question = changed["records"][0]["system"], changed["records"][0]["limit"]
    both = [r for r in changed["records"] if (r["system"], r["limit"]) == question]
    assert len(both) == 2
    for record in both:
        last = record["calls"][-1]["answer"]
        last["action"] = "allow" if last["action"] != "allow" else "reject"
    (tmp_path / "changed.json.gz").write_bytes(gzip.compress(json.dumps(changed).encode()))
    with pytest.raises(ValueError, match="differ from the rule"):
        limits.closer_questions(tmp_path / "changed.json.gz", limits.observations(first)[0], controls, sweep)


def test_upper_endpoint_is_inclusive_but_lower_endpoint_does_not_justify_rejection() -> None:
    levels = ((100, 10), (100, 1))
    assert limits.action_path(levels, 110, Fraction(1)) == ("allow",)
    assert limits.action_path(levels, 90, Fraction(1)) == ("refine", "reject")
    assert limits.action_path(levels, 99, Fraction(1)) == ("refine", "withhold")
    with pytest.raises(ValueError, match="positive"):
        limits.action_path(levels, 100, Fraction(0))


def test_repeated_workflow_is_not_a_new_system(tmp_path: Path) -> None:
    src = limits.DATA / "confirmation/main-sessions.csv"
    lines = src.read_text().splitlines()
    (tmp_path / "sample.csv").write_text("\n".join([*lines, lines[1]]) + "\n")
    with pytest.raises(ValueError, match="duplicate"):
        limits.count_systems(tmp_path / "sample.csv")


def test_wrong_radius_is_not_accepted_when_the_action_is_right() -> None:
    record = json.loads(gzip.decompress((limits.DATA / "decision/main.json.gz").read_bytes()), parse_float=Decimal)
    record["records"][0]["calls"][0]["answer"]["radius_bar"] += Decimal("0.000001")
    with pytest.raises(ValueError, match="citation"):
        limits.observations(record)


def test_reproduction_catches_modified_controls(tmp_path: Path, exports: dict[str, str]) -> None:
    limits.save_or_check(exports, limits.HERE, True)
    limits.save_or_check(exports, tmp_path, False)
    (tmp_path / "controls-2f.csv").write_text("changed")
    with pytest.raises(ValueError, match="controls-2f"):
        limits.save_or_check(exports, tmp_path, True)


def test_exhibit_includes_every_session_group_and_every_scripted_setting(exports: dict[str, str]) -> None:
    page = exports["limits.html"]
    assert "__LIMITS__" not in page
    payload = json.loads(page.split('id="evidence" type="application/json">')[1].split("</script>")[0])
    assert [r["case"] for r in payload["rows"]] == [f"2G.{i:03d}" for i in range(1, 121)]
    assert len(payload["sweep"]) == 76
    assert payload["sweep"][25] == payload["sweep"][59] == [96, 48]
    assert payload["rows"][0]["values"] == [["1/0/0", "kept"], ["1/0/0", "attempted"], ["1/0/0", "kept"], ["1/1/1", "repaired"]]


def test_exhibit_rejects_a_mislabeled_workflow(tmp_path: Path) -> None:
    rows, _ = limits.count_systems(limits.DATA / "confirmation/main-sessions.csv")
    catalog = (limits.DATA.parent / "agreement.csv").read_text()
    moved = tmp_path / "moved.csv"
    moved.write_text(catalog.replace("2G.001", "2G.003", 1))
    with pytest.raises(ValueError, match="case label"):
        limits.exhibit(rows, [], moved)
    moved.write_text(catalog.replace("kept", "repaired", 1))
    with pytest.raises(ValueError, match="outcome disagreement"):
        limits.exhibit(rows, [], moved)
