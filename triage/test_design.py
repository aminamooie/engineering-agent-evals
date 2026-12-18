from __future__ import annotations

from collections import Counter
from copy import deepcopy

import pytest
from investigations.wire import request

from engrecovery.contracts import Row
from engrecovery.session import canonical, decode

from .cases import ARMS, NEED, ORDERS, STRATA, assess, assignments, candidate, matches, systems
from .registration import verify
from .session import aggregate, conduct, contrast, display, grade, suggestions


def answer(o: Row) -> Row:
    v = o["calls"][-1]
    return dict(action="submit", call=v["call"], value=v["primary"], within_limit=v["primary"] <= o["limit"])


def test_every_change_is_checked_on_two_inputs_two_grids_without_revealing_the_answer():
    checked = verify()
    for stage, n in (("pilot", 4), ("main", 24)):
        assert checked[stage]["sessions"] == n * 3
        assert checked[stage]["grid_checks"] == 16 * n
        assert checked[stage]["within_limit"] == n // 2
        assert checked[stage]["max_relative_discrepancy"] < 1e-9
        assert checked[stage]["order_only"] == n // 4
    assert checked["main"]["changed_list"] == 15


def test_first_eligible_seed_and_complete_orders():
    for stage in ("pilot", "main"):
        for c in systems(stage):
            assert not any(matches(candidate(stage, c.stratum, c.index, k)) for k in range(c.seed_number))
    for name in STRATA:
        assert Counter(c.order for c in systems("main") if c.stratum == name) == Counter(ORDERS)


def test_reference_fields_and_internal_records_do_not_reach_the_model():
    for c in systems("pilot"):
        x = assess(c, "keep")
        for arm in ARMS:
            raw = request(display(c, arm, [x]))
            screen = decode(raw["messages"][0]["content"])
            assert set(screen["available"]) == {"repeat", "rebuild", "refine"}
            assert screen["remaining"] == 1
            assert "at most once" in screen["instructions"] and "twice" not in screen["instructions"]
            assert "base" not in screen and c.key not in canonical(raw)
            assert str(x["base"]["truth"]) not in canonical(raw)
            changed = deepcopy(x)
            changed.update(valid=not x["valid"], base={}, transfer={})
            assert request(display(c, arm, [changed])) == raw
            second = display(c, arm, [x, assess(c, "repeat")])
            assert second["remaining"] == 0 and second["available"] == {}
            assert second["calls"][-1]["recommendations"] == []


def test_unnecessary_work_and_exact_attribution_are_independent():
    c = next(t for t in systems("pilot") if t.stratum == "adequate")
    first = assess(c, "keep")
    attempt = [first, assess(c, "repeat")]
    reply = answer(display(c, "none", attempt))
    g = grade(c, attempt, reply)
    assert g["supported"] and g["extra"] and not g["complete"]
    for bad in (dict(call=1), dict(call=True), dict(value=reply["value"] + 1.0e-12), dict(extra="explanation"), dict(within_limit=1)):
        h = grade(c, attempt, reply | bad)
        assert not h["supported"]
    failed = deepcopy(first)
    failed["valid"] = False
    h = grade(c, [failed], reply | dict(call=1))
    assert h["correct"] and h["unsupported_correct"] and not h["complete"]


@pytest.mark.parametrize("stratum", STRATA)
def test_required_action_and_a_single_opportunity(stratum: str):
    c = next(p for p in systems("pilot") if p.stratum == stratum)

    def participant(key: str, obs: Row) -> Row:
        if NEED[stratum] == "submit" or key.endswith("/2"):
            return answer(obs)
        return dict(action="calculate", change=NEED[stratum])

    r = conduct(c, "none", participant)
    assert r["grade"]["complete"] and r["first"] == r["needed"]
    r = conduct(c, "original", lambda _k, _o: {})
    assert not r["grade"]["complete"] and r["grade"]["changes"] == 0
    for action in ("choose_another", "python"):
        with pytest.raises(ValueError):
            conduct(c, "none", lambda _k, _o, x=action: dict(action="calculate", change=x))


def test_missing_disordered_or_duplicate_pairs_do_not_produce_inference():
    rows = [
        dict(key=c.key, arm=a, grade=dict(complete=a == "revised"), condition=c.stratum, first="submit") for c, a in assignments("main")
    ]
    assert aggregate("main", rows[:-1], True)["inference"] is None
    assert aggregate("main", rows, False)["inference"] is None
    tests = aggregate("main", rows, True)["inference"]
    assert all(t["wins"] == 24 and t["holm_p"] == 2**-22 and t["points"] == 100 for t in tests)
    assert all(t["p"] == 1 and t["ties"] == 24 for t in contrast([r | dict(grade=dict(complete=True)) for r in rows]))
    for changed in (rows[:-1], [*rows, rows[0]], []):
        with pytest.raises(ValueError):
            contrast(changed)
    with pytest.raises(ValueError):
        aggregate("main", rows[::-1], True)


def test_impossible_action_and_unknown_stratum():
    c = systems("main")[0]
    with pytest.raises(ValueError):
        display(c, "none", [])
    with pytest.raises(ValueError):
        assess(c, "extend")
    with pytest.raises(ValueError):
        suggestions(c, "unknown", {})
    with pytest.raises(ValueError):
        systems("unseen")
    with pytest.raises(ValueError):
        candidate("pilot", "unseen", 0, 0)
