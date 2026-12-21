"""Check the offline alternatives independently of the model actions that prompted this analysis."""

from __future__ import annotations

import json

import pytest
from triage.cases import candidate

from . import choices


def test_replay_requires_no_access_to_new_or_historical_transcripts(monkeypatch: pytest.MonkeyPatch):
    # These 24 handoffs and the optional actions are all pre-enrollment inputs.
    monkeypatch.setattr(choices, "check", lambda: "unregistered")
    with pytest.raises(ValueError, match="registration"):
        choices.dataset()


@pytest.mark.parametrize(("advise", "first"), [([], "keep"), (["rebuild", "refine"], "rebuild"), (["refine", "rebuild"], "refine")])
def test_action_is_fixed_before_evaluating_outcome(advise: list[str], first: str):
    assert choices.first_option(advise) == first


@pytest.mark.parametrize("bad", [["garbage"], ["keep"], ["refine", "refine"]])
def test_invalid_lists_fail_closed(bad: list[str]):
    with pytest.raises(ValueError):
        choices.first_option(bad)


def test_pilot_is_excluded_before_choosing():
    with pytest.raises(ValueError, match="excludes pilots"):
        choices.explore(candidate("pilot", "small_gap", 0, 0))


def test_a_correct_side_alone_is_insufficient():
    rows = json.loads(choices.FILE.read_bytes())["cases"]
    r = rows["6dbed1148b88599f3773"]
    assert all(x["correct"] for x in r["paths"].values())
    assert [k for k, x in r["paths"].items() if x["complete"]] == ["refine"]
    assert r["policies"] == {"original": "rebuild", "revised": "refine"}
    assert r["paths"]["rebuild"]["unchanged"] and not r["paths"]["refine"]["unchanged"]


def test_complete_requires_restraint_even_when_a_change_would_improve_accuracy():
    rows = json.loads(choices.FILE.read_bytes())["cases"]
    good = [r for r in rows.values() if r["paths"]["keep"]["supported"]]
    assert len(good) == 6
    for r in good:
        for action, result in r["paths"].items():
            assert result["supported"]
            assert result["complete"] is (action == "keep")
    assert any(
        abs(row["reference"] - row["paths"]["refine"]["drawdown"]) < abs(row["reference"] - row["paths"]["keep"]["drawdown"])
        for row in good
    )


def test_counts_use_the_prescribed_automatic_citation_for_all_strategies():
    saved = json.loads(choices.FILE.read_bytes())
    assert len(saved["cases"]) == 24
    counts = choices.counts(saved["cases"])
    assert counts == saved["counts"]
    assert counts["original"] == dict(correct=22, supported=12, extra=3, complete=9)
    assert counts["revised"] == dict(correct=24, supported=24, extra=0, complete=24)
    assert counts["repeat"]["complete"] == 0
    assert counts["refine"]["complete"] == 12
    assert counts["keep"]["correct"] == 19


def test_all_combinations_are_distinct_paths_even_when_values_coincide():
    saved = json.loads(choices.FILE.read_bytes())
    for row in saved["cases"].values():
        paths = row["paths"]
        assert set(paths) == {"keep", "rebuild", "refine", "repeat"}
        assert paths["keep"]["drawdown"] == paths["repeat"]["drawdown"]
        assert all(x["unchanged"] for k, x in paths.items() if k in ("keep", "repeat"))
        assert sum(path["complete"] for path in paths.values()) == 1
