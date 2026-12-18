"""Claims depend on physical systems, never on a pile of calls."""

from __future__ import annotations

import json
from copy import deepcopy

import pytest

from engrecovery.contracts import Row

from .analysis import contrast, ordering, sensitivity, summarize
from .cases import ARMS, NEEDED, schedule
from .controls import HERE
from .engine import run_script
from .policies import measure, override


def test_planning_scenario_and_exact_sign_test() -> None:
    assert sensitivity(48, 0.4, 0.1) == pytest.approx(0.8237, abs=0.0001)
    assert contrast(6, 0, 42, 6)["p"] == 0.03125
    assert contrast(5, 0, 43, 5)["interpretation"] == "inconclusive"
    assert contrast(6, 0, 42, 6)["conditional_exact_95"][0] > 0.5
    assert contrast(0, 6, 42, -6)["p"] == 0.03125
    empty = contrast(0, 0, 48, 0)
    assert empty["conditional_exact_95"] is None and empty["p"] == 1
    for args in [(5, 3, 1, 0), (2, 0, 46, 0), (1, 2, 45, -9), (-1, 2, 47, -1)]:
        with pytest.raises(ValueError):
            contrast(*args)
    for i, a, b in ((0, 0.1, 0.2), (20, 0.6, 0.6), (20, -0.1, 0.2)):
        with pytest.raises(ValueError):
            sensitivity(i, a, b)


def test_scripted_tallies_and_unequal_first_replies() -> None:
    runs = [run_script(t, override) for t in schedule("pilot")]
    p = summarize("pilot", runs, live=True, settled=True)
    assert p["complete"] and p["inference"] is None
    assert p["systems"] == 2 and p["cases"] == 6
    assert p["order"]["followed_first_in_both"] == 2 and p["order"]["switches"] == 2
    assert p["warned_sound"]["advice"]["unnecessary"] == 1
    assert p["paired"]["advice_only_loss"] == 2
    assert p["arms"]["advice"]["action_transitions"]["lost"] == 2
    assert p["arms"]["advice"]["judgment_transitions"]["lost"] == 2
    first = deepcopy(runs[0])
    first["branches"][0]["prior"] = {}
    for bad in ([first], runs[:1] * 2, runs[::-1]):
        with pytest.raises(ValueError):
            summarize("pilot", bad)
    assert summarize("pilot", runs[:1])["systems"] == 0
    p = summarize("pilot", [run_script(t, lambda _: {}) for t in schedule("pilot")])
    assert p["arms"]["control"]["action_transitions"]["absent"] == 6
    assert p["invalid_preliminary"] == 6
    assert p["order"]["both_choices_present"] == 0
    assert p["arms"]["advice"]["presented_suggestions"] == 0


def test_group_and_inference_accounting_on_constructed_scores() -> None:
    # Unit-test the arithmetic in isolation. The command-line runner takes only journal data.
    base = run_script(schedule("pilot")[0], measure)["branches"][0]
    rows: list[Row] = []
    for t in schedule("main"):
        branches = []
        canonical = ("refine", "extend") if t.dual else ("refine",) if t.count_offers else ()
        for a in t.arms:
            b = base | dict(
                condition=t.start,
                domain=t.domain,
                group=t.group,
                key=t.key,
                arm=a,
                offers=list(t.display(a, canonical)),
                required=NEEDED[t.start],
                complete=(a != "control" or t.i >= 4),
            )
            branches.append(b)
        rows.append(dict(key=t.key, branches=branches))
    assert summarize("main", rows)["inference"] is None
    assert summarize("main", rows, live=True)["inference"] is None
    assert summarize("main", rows[:-1], live=True, settled=True)["inference"] is None
    result = summarize("main", rows, live=True, settled=True)
    assert (result["wins"], result["losses"], result["ties"], result["delta"]) == (8, 0, 40, 24)
    assert result["inference"]["completion_difference"] == pytest.approx(1 / 6)
    assert result["triple_passes"] == dict(control=40, advice=48)
    assert result["order"]["planned_pairs"] == 48
    assert result["inference"]["p"] == 2**-7
    assert set(result["arms"]) == set(ARMS)
    example = next(p for p in rows if len(p["branches"]) == 3)
    pair = {b["arm"]: b for b in example["branches"]}
    pair["advice"]["offers"].reverse()
    with pytest.raises(ValueError):
        ordering([pair])


def test_reference_controls_expose_action_and_order_effects() -> None:
    scripts = json.loads((HERE / "controls.json").read_text())["rules"]
    assert all(r["inference"] is None for r in scripts.values())
    assert scripts["measure"]["triple_passes"] == dict(control=48, advice=48)
    assert scripts["settings"]["arms"]["advice"]["correct_first_intention"] == 48
    assert scripts["settings"]["triple_passes"] == dict(control=0, advice=0)
    assert scripts["stock"]["arms"]["advice"]["complete"] == 0
    assert scripts["override"]["order"]["effective_first"]["complete"] == 48
    assert scripts["override"]["order"]["ineffective_first"]["complete"] == 0
    assert scripts["override"]["paired"]["advice_only_loss"] == 48
    assert scripts["prompted"]["paired"]["advice_only_rescue"] == 96
