"""Full data and dashboard agreement. All empirical checks use frozen local exports only."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from . import audit, context, effects, inspect_data, models, site
from .__main__ import run
from .models import DATA, TRIAL, read


@pytest.fixture(scope="module")
def main() -> list[TRIAL]:
    return audit.verify("main")


def test_complete_primary_and_controlled_repeats() -> None:
    packet = run()
    assert packet["verified_files"] == 14
    summary = packet["2c_main"]
    assert summary["requests"] == 343 and summary["programs"] == 76
    assert summary["physics"]["links"] == 768 and summary["physics"]["missing"] == 0
    assert summary["physics"]["max_deviation"] < 1e-8
    assert summary["timed"] == 191 and summary["prompts"]["common_screens"] == 40
    assert summary["cost_usd"] + packet["2c_pilot"]["cost_usd"] == pytest.approx(7.367956)
    primary = summary["statistics"]
    assert [primary["combined"]["arms"][a]["complete"] for a in audit.TOOLS] == [38, 40, 39, 40]
    assert [primary["combined"]["arms"][a]["correct"] for a in audit.TOOLS] == [40] * 4
    assert primary["inference"]["two_sided_p"] == 0.25
    assert primary["inference"]["advice_difference_points"] == 3.75
    assert all(primary["stability"][k] == 32 for k in ("same_action", "same_verdict", "same_grade"))
    assert primary["inference"]["delta_range_points"] == [1.25, 6.25]


def test_three_differences_include_one_identical_prompt(main: list[TRIAL]) -> None:
    info = context.supplemental(main, read("2c-main-messages.csv"))
    visible = info["exposure"]["offered"]
    silent = info["exposure"]["silent"]
    assert (visible["comparisons"], visible["advised"], visible["control"]) == (64, 64, 62)
    assert (silent["comparisons"], silent["advised"], silent["control"]) == (16, 16, 15)
    assert {q["case"] for q in visible["changes"]} == {"R4.4", "R4.8"}
    assert [q["case"] for q in silent["changes"]] == ["H1.3"]
    assert not visible["changed_cases_repeated"] and not silent["changed_cases_repeated"]
    assert info["specialist_first_listed"] == info["specialist_nonempty"] == 32
    assert info["specialist_multiple"] == 17
    dist = info["primary_distribution"]
    assert dist["minimum_two_sided"] == 0.25
    assert [r["count"] for r in dist["outcomes"]] == [1, 3, 3, 1]
    assert (dist["as_extreme"], dist["total"]) == (2, 8)


def test_exposure_does_not_count_a_replacement_as_evidence_of_an_offer(main: list[TRIAL]) -> None:
    messages = read("2c-main-messages.csv")
    key = next(r["session"] for r in main if inspect_data.identity(r) == "H1.3" and r["arm"] == "python")
    next(m for m in messages if m["session"] == key)["request_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="identical"):
        context.supplemental(main, messages)
    with pytest.raises(ValueError, match="full comparison"):
        context.supplemental(main[:160], messages)


def test_time_and_cost_summaries_do_not_fill_a_resumed_session(main: list[TRIAL]) -> None:
    stats = context.paired_workflows(main[:160])
    assert stats["timed_pairs"]["n"] == 79 and stats["timed_pairs"]["faster_tools"] == 69
    assert stats["complete_quartets"]["n"] == 39
    assert stats["cost_nano"]["tools"] == 2462808000
    assert stats["cost_nano"]["python"] == 3200640000
    assert not audit.seconds(main[67])
    assert int(main[67]["cost_nano"]) > 0 and main[67]["complete"] == "1"
    desc = inspect_data.describe(main[:160])
    assert desc["aggregate"]["times"]["n"] == 159 and len(desc["initial_flips"]) == 9
    assert [v["arms"]["python"]["n"] for v in desc["order_groups"]] == [10, 9, 10, 10]
    assert desc["sensitivity_pct"]["1.0"]["unsupported_correct"] == 2
    assert desc["sensitivity_pct"]["1.5"]["unsupported_correct"] == 0
    for arm in audit.TOOLS:
        assert desc["sensitivity_pct"]["1.0"]["complete"][arm] == sum(int(r["complete"]) for r in main[:160] if r["arm"] == arm)


def test_signed_balance_reveals_local_cancellation(main: list[TRIAL]) -> None:
    v = inspect_data.traces("main", main)
    q = next(x for x in main if inspect_data.identity(x) == "R4.4" and x["arm"] == "python_advice")
    first, last = (v[q[k + "_visible_digest"]]["cells"] for k in ["initial", "last"])
    assert first[0][0] < -1 and first[0][-1] > 1
    assert abs(sum(first[0])) < 1e-6
    assert all(abs(y) < 0.005 for grid in last for y in grid)


def test_cost_and_verdict_changes_on_repeats_are_described_separately(main: list[TRIAL]) -> None:
    rows = [r.copy() for r in main[160:]]
    rows[0]["complete"] = "0"
    stats = effects.summary([*main[:160], *rows], True)
    assert stats["stability"]["same_grade"] == 31
    assert stats["inference"] == effects.estimates(main[:160])


def test_model_reports_cover_all_submitted_measurements() -> None:
    trials = read("model-trials.csv")
    assert all(r["value_grade"] == "pass" for r in trials) and len(trials) == 480
    stats = models.summarize()
    for key, answers in {"opus": (160, 157, 160), "sonnet": (157, 156, 160), "haiku": (138, 102, 126)}.items():
        s = stats["models"][key]
        assert (s["registered"], s["strict"], s["exact"]) == answers
    assert stats["vs_opus"]["sonnet"]["holm"] == 0.25
    assert stats["vs_opus"]["haiku"]["holm"] == 2**-12


def test_dashboard_round_trip_and_changed_data_refusal(tmp_path: Path) -> None:
    f = tmp_path / "results.html"
    site.build(f)
    page = f.read_text()
    text = page.split('<script id="records" type="application/json">')[1].split("</script>")[0]
    data = json.loads(text)
    assert len(data["openings"]) == len(data["cases"]) == 192
    assert len(data["systems"]) == 40 and len(data["model_trials"]) == 480
    assert all(item["session"] in data["openings"] for item in data["cases"])
    assert "@@" not in page and (DATA / "2c-main-messages.csv").is_file()
    f.write_text("outdated")
    with pytest.raises(ValueError, match="rebuild"):
        site.build(f, True)
    assert f.read_text() == "outdated"
