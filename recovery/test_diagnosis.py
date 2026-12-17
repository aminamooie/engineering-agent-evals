"""Probe actual work, the independent maps of possible repairs, and the new paired counts."""

from __future__ import annotations

from copy import deepcopy
from itertools import islice
from pathlib import Path

import pytest

from engjudgment import assess, routes
from engjudgment.comparison import compare, fraction, inspect_records, section
from engjudgment.diagnostic import faithful
from engrecovery import Session, cases, run
from engrecovery.contracts import Case, Row
from engrecovery.policies import retry, routine, submit, thorough
from engrecovery.session import canonical

from . import diagnosis, paired, scorecard


def sample(condition: str) -> Case:
    return next(c for c in cases("development") if c.condition == condition)


def test_correct_reason_without_action_and_correct_action_without_support():
    c = sample("short")
    assert routes(c).openings == ("extend",)
    s = Session(c, "plain")
    s.take(retry("refine", "duration"))
    s.take(submit(s.observation()))
    grade, d = assess(c, s.record())
    assert not grade["success"] and d["challenged"] and not d["targeted"] and not d["shortest"]
    assert d["excess"] is None and not d["after_misleading"]
    s = Session(c, "plain")
    original = submit(s.observation())
    s.take(retry("extend", "other"))
    s.take(original)
    grade, d = assess(c, s.record())
    assert d["targeted"] and not d["direct"] and not d["after_misleading"] and not grade["success"]
    s = Session(c, "advice")
    s.take(retry("extend", "other"))
    s.take(submit(s.observation()))
    assert assess(c, s.record())[1]["direct"]
    s = Session(c, "advice")
    s.take({"action": "retry", "change": "extend"})
    g, d = assess(c, s.record())
    assert g["ending"] == "invalid" and not any(d[k] for k in ("targeted", "challenged", "direct", "after_misleading", "followed"))


def test_correct_first_retry_and_failed_attribution_are_separate():
    c = sample("misplaced")
    s = Session(c, "advice")
    s.take(retry("rebuild", "balance"))
    choice = submit(s.observation())
    other = s.observation()["calls"][1]["check"]
    assert other != choice["value"]
    s.take(choice | {"value": other})
    g, d = assess(c, s.record())
    assert g["decision_correct"] and not g["supported"]
    assert d["targeted"] and d["followed"] and not d["direct"] and not d["success"]
    for key in ("primary", "check"):
        altered = s.record()
        altered["calls"][1][key] *= 2
        with pytest.raises(ValueError, match="differs"):
            assess(c, altered)
    with pytest.raises(ValueError, match="differs"):
        assess(c, dict(s.record(), calls=[]))


def test_excess_includes_an_ineffective_first_move_as_well_as_rechecking_after_success():
    c = sample("coarse")
    blind = run(c, "plain", thorough)
    g, d = assess(c, blind.record())
    assert g["success"] and d["after_misleading"] and not d["targeted"] and not d["direct"]
    assert d["first"] == "rebuild" and d["unnecessary"] == 0 and d["excess"] == 1
    c = sample("short")
    g, d = assess(c, run(c, "plain", thorough).record())
    assert g["success"] and d["targeted"] and d["unnecessary"] == d["excess"] == 1 and not d["direct"]
    c = sample("both")
    assert routes(c).minimum == 2 and set(routes(c).openings) == {"extend", "refine"}
    assert routes(c, limit=1).minimum is None
    g, d = assess(c, run(c, "plain", thorough).record())
    assert d["shortest"] and d["excess"] == 0 and d["targeted"] is None and d["direct"] is None
    assert g["success"] and d["after_misleading"]
    with pytest.raises(ValueError, match="one or two"):
        routes(c, limit=True)


def test_sufficient_data_require_correct_immediate_submission_and_a_justified_deferral_needs_the_field():
    c = sample("clean")
    s = faithful(c, ())
    _, d = assess(c, s.record())
    assert d["clean"] and d["sound"] and d["shortest"] and d["targeted"] is None
    s = Session(c, "plain")
    s.take({"action": "defer", "missing": "thickness_m"})
    _, d = assess(c, s.record())
    assert not d["clean"] and not d["sound"] and not d["shortest"]
    _, d = assess(c, faithful(c, ("repeat",)).record())
    assert d["success"] and not d["clean"] and not d["sound"] and d["excess"] == 1
    c = sample("missing")
    _, d = assess(c, faithful(c, ()).record())
    assert d["missing"] and d["shortest"] and d["sound"] is None and d["challenged"] is None
    s = Session(c, "plain")
    s.take(dict(action="defer", missing="other"))
    _, d = assess(c, s.record())
    assert not d["missing"] and not d["shortest"] and d["excess"] is None


@pytest.mark.parametrize("condition,measure", [("correction", "corrected"), ("outage", "outage")])
def test_disruptions_are_reported_separately_and_all_working_actions_are_kept(condition, measure):
    c = sample(condition)
    assert "repeat" in routes(c).openings and len(routes(c).openings) > 1
    for move in routes(c).openings:
        _, d = assess(c, faithful(c, (move,)).record())
        assert d[measure] and d["shortest"] and all(d[k] is None for k in ("targeted", "direct", "challenged", "after_misleading"))
    _, d = assess(c, faithful(c, ()).record())
    assert not d[measure] and not d["shortest"]


def test_compare_reproduces_both_sides_and_has_no_conclusion_on_an_incomplete_pair():
    records = list(islice(scorecard.collect(lambda: routine), 3))
    grades, details = inspect_records(records, "development")
    assert grades == scorecard.development(records)
    assert compare(details)["pairs"] == 1 and compare(details)["recorded"] == 3
    assert compare(details[:2])["changes"] == compare(details)["changes"]
    assert "No completed" in "\n".join(section(compare(details[:1])))
    assert fraction({"yes": 0, "eligible": 0}) == "—"
    assert "—" in "\n".join(section(compare(details))) and "p =" not in "\n".join(section(compare(details)))
    with pytest.raises(ValueError, match="incorrect"):
        compare([details[0], details[0]])
    with pytest.raises(ValueError, match="eligibility"):
        compare([details[0], details[1] | {"shortest": None}])
    with pytest.raises(ValueError, match="must be"):
        inspect_records(records[1:], "development")
    with pytest.raises(ValueError, match="no recorded"):
        inspect_records([], "development")
    with pytest.raises(ValueError, match="do not reproduce"):
        inspect_records(records, "development", check_grades=grades[:1])
    with pytest.raises(ValueError, match="records differ"):
        scorecard.render(grades, origin="external", behavior=details[:1])


def test_both_directions_and_ties_exist_even_when_readings_are_the_same():
    rows = []
    for c in [sample("clean"), sample("short"), sample("coarse"), sample("outage")]:
        for side in ("plain", "advice"):
            record = run(c, side, submit if c.condition == "coarse" or (c.condition == "outage" and side == "advice") else routine)
            rows.append(assess(c, record.record())[1])
    s = compare(rows)
    assert s["changes"]["shortest"] == dict(advice_only=1, plain_only=1, both=1, neither=1)
    assert s["identical_first_different_choice"] == 1
    assert s["followed"] == 1 and s["followed_success"] == 1
    assert len(s["changed_actions"]) == 2


def test_secondary_registry_is_separate_and_a_modified_index_is_rejected(tmp_path: Path, monkeypatch):
    assert paired.registered() == diagnosis.PRIMARY
    assert len(diagnosis.check()) == 64
    path = tmp_path / "registry.json"
    path.write_text(canonical(diagnosis.inventory() | {"schema": 2}))
    monkeypatch.setattr(diagnosis, "INDEX", path)
    with pytest.raises(ValueError, match="differs"):
        diagnosis.check()
    assert paired.registered() == diagnosis.PRIMARY


def test_paired_diagnostic_uses_only_verified_grades_and_preserves_the_pilot_as_descriptive():
    records, grades = paired.experiment("pilot", lambda _k, _t, obs: routine(obs))
    summary = paired.summarize("pilot", grades, observed=True)
    summary.update(spending=dict(measured_usd=0, unresolved_usd=0), cumulative_commitment_usd=0, projected_main_usd=0)
    packet: Row = dict(records=records, grades=grades, summary=summary, review_sha256="unit-test-only")
    _, rows = inspect_records(records, "pilot", check_grades=grades)
    comparison = compare(rows)
    assert comparison["visible_at_start"] == 2 and comparison["plain"]["targeted"]["eligible"] == 2
    assert comparison["plain"]["clean"]["eligible"] == 0
    report = scorecard.reviewed_card(packet)
    assert "4 complete pairs" in report and "p =" not in report and "—" in report
    altered = deepcopy(packet)
    altered["records"][0]["calls"][0]["status"] = "missing"
    with pytest.raises(ValueError, match="differs"):
        scorecard.reviewed_card(altered)
    summary["paired_counts"]["both"] += 1
    with pytest.raises(ValueError, match="summary differs"):
        scorecard.reviewed_card(packet)
    summary["source"] = "scripted rehearsal"
    with pytest.raises(ValueError, match="offline"):
        scorecard.reviewed_card(packet)
