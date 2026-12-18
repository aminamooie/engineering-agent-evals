"""What can a participant see, earn and change?"""

from __future__ import annotations

import json
from collections import Counter
from copy import deepcopy

import pytest

from engrecovery import Session
from engrecovery.contracts import Row
from engrecovery.session import canonical

from . import independent, preflight
from .cases import NEEDED, STAGES, Task, max_requests, schedule
from .engine import Pending, replay, run_script, run_stage
from .policies import measure, override, prompted, settings, stock
from .protocol import assess, inspect, reconsider, valid


def start(t: Task) -> Row:
    return inspect(Session(t.case(), "advice", t.lab()))


def test_all_registered_screens_and_independent_reference() -> None:
    preflight.verify()
    independent.check()
    rows = [json.loads(line) for line in preflight.MATRIX.read_text().splitlines()]
    assert Counter((r["stage"], r["condition"]) for r in rows if r["condition"] == "sound") == {
        ("main", "sound"): 48,
        ("pilot", "sound"): 2,
    }
    assert len({r["initial_sha256"] for r in rows}) == 150
    assert set(Counter(r["nonresponse_sha256"] for r in rows).values()) == {3}
    assert [max_requests(s) for s in STAGES] == [34, 816]


@pytest.mark.parametrize(
    "field", ["primary", "check", "pressure", "reading", "offer", "reference", "best", "supported", "side", "warning", "shape"]
)
def test_second_solver_detects_altered_records(field: str) -> None:
    data = [json.loads(s) for s in preflight.MATRIX.read_text().splitlines()]
    heat = field not in ("pressure", "reading")
    r = next(r for r in data if r["condition"] == ("short" if heat else "misplaced"))
    a = r["decisions"]["accept"]
    if field in ("primary", "check"):
        a[field] *= 1.002
    elif field == "pressure":
        a["readings"]["primary"]["storage_change_m3"][0] += 1
    elif field == "reading":
        a["readings"]["check"]["face_volume_m3"].pop()
    elif field == "offer":
        r["display"]["opposite"].reverse()
    elif field == "reference":
        r["truth"] *= 1.01
    elif field == "best":
        r["best"] = "accept"
    elif field == "side":
        a["right_side"] = not a["right_side"]
    elif field == "supported":
        a["supported"] = not a["supported"]
    elif field == "warning":
        r["original"] = []
    else:
        a["readings"]["primary"]["peak"] += 0.03
    with pytest.raises(ValueError):
        independent.verify(r)


@pytest.mark.parametrize(("domain", "cond"), [("heat", "short"), ("heat", "oscillation"), ("flow", "coarse"), ("flow", "misplaced")])
def test_citation_is_an_observation_before_the_action(domain: str, cond: str) -> None:
    t = Task("pilot", domain, 0, cond)
    view = start(t)
    good = measure(view)
    assert assess(t, view, good)["judgment"]
    assert good["action"] == NEEDED[cond]
    other = next(a for a in view["actions"] if a != good["action"])
    assert not assess(t, view, good | {"action": other})["judgment"]
    for change in (
        {"value": None},
        {"value": True},
        {"value": -good["value"]},
        {"unit": "percent"},
        {"reading": "none"},
        {"value": good["value"] + 0.0001},
        {"value": float("nan")},
        {"action": "retry"},
        {"guess": 0},
        {"value": [1]},
        {"reading": []},
        {"finding": "sound"},
        {"action": None},
        {"unit": {}},
    ):
        assert not assess(t, view, good | change)["judgment"]
    assert assess(t, view, good | {"value": round(good["value"], 5)})["judgment"]
    assert not valid(view, {})
    if domain == "flow" and cond == "misplaced":
        assert good["value"] < 0
        assert not assess(t, view, good | {"reading": "primary.cell.7", "value": -good["value"]})["judgment"]
    assert "recommendations" not in view
    assert not any(k in canonical(view) for k in ("diffusion_number", "end_s", '"steps"', t.key, t.group))
    copy = reconsider(view, good, ("refine",))
    copy["preliminary"]["action"] = "accept"
    assert good["action"] != "accept"


def test_different_prompts_only_where_the_list_is_shown() -> None:
    for t in schedule("pilot"):
        out = run_script(t, measure)
        assert replay(t, out) == out
        assert all(b["complete"] for b in out["branches"])
        second = [e["observation"] for e in out["events"] if e["turn"].endswith("reconsider")]
        assert len({canonical(p | dict(recommendations=[])) for p in second}) == 1
        assert all(p["preliminary"] == out["events"][0]["response"] for p in second)
        assert len({canonical(p) for p in second}) == 1 + t.count_offers
        assert len({canonical(e["observation"]) for e in out["events"] if e["turn"].endswith("report")}) == 1
        assert all("recommendations" not in e["observation"] for e in out["events"] if e["turn"].endswith("report"))
        assert all(len(lab["calls"]) == 1 + int(t.start != "sound") for lab in out["labs"])


def test_order_changes_one_rule_and_a_warning_can_spoil_a_sound_start() -> None:
    for t in schedule("pilot"):
        b = run_script(t, override)["branches"]
        if t.dual:
            other = [x for x in b if x["arm"] != "control"]
            assert other[0]["offers"] == other[1]["offers"][::-1]
            assert sum(x["complete"] for x in other) == 1
            assert all(x["final"]["diagnosis"] for x in other)
        if t.start == "sound" and t.warn_sound:
            assert sum(x["unnecessary"] for x in b) == 1
        p = run_script(t, prompted)["branches"]
        assert all(x["complete"] for x in p if x["arm"] == "advice")
        assert all(x["prior"]["correct"] == (t.start == "sound") for x in p)
        if t.start != "sound":
            for rule in (settings, stock):
                assert not any(x["complete"] for x in run_script(t, rule)["branches"])


@pytest.mark.parametrize("failure", ["inspect", "reconsider", "report", "wrong_number", "stale", "extra", "hidden"])
def test_no_stale_evidence_or_extra_work(failure: str) -> None:
    def actor(view: Row) -> Row:
        if view["stage"] == failure:
            return {}
        good = measure(view)
        if failure == "wrong_number" and view["stage"] == "reconsider":
            return good | {"value": 0.777}
        if failure == "hidden" and view["stage"] == "inspect":
            view["measurement"]["primary"] = 0
            view["actions"]["sneak"] = "hidden"
        if view["stage"] == "report":
            if failure == "extra":
                return {"action": "retry", "change": "refine", "reason": "other"}
            if failure == "stale":
                return good | {"call": 1}
        return good

    t = Task("pilot", "flow", 0, "misplaced")
    record = run_script(t, actor)
    assert replay(t, record) == record
    for b in record["branches"]:
        assert b["complete"] == (failure == "hidden")
        assert b["executed"] == int(failure not in ("inspect", "reconsider"))
        assert b["supported"] == (failure in ("wrong_number", "hidden"))
    if failure == "inspect":
        assert len(record["events"]) == 1
    if failure == "hidden":
        assert "sneak" not in canonical(record)


def test_replay_checks_every_choice_and_every_eligible_call() -> None:
    task = Task("pilot", "heat", 0, "short")
    record = run_script(task, measure)
    for k in ("observation", "response", "turn", "lab", "order", "grade", "missing", "extra", "foreign"):
        r = deepcopy(record)
        e = r["events"][1]
        if k == "observation":
            e[k]["preliminary"]["value"] = 0
        elif k == "response":
            e[k]["action"] = "accept"
        elif k == "turn":
            e[k] = "someone-else"
        elif k == "lab":
            r["labs"][0]["calls"][-1]["primary"] = 1
        elif k == "order":
            e["observation"]["recommendations"].reverse()
        elif k == "grade":
            r["branches"][0]["complete"] = False
        elif k == "missing":
            r["events"].pop()
        elif k == "extra":
            r["events"].append(e)
        else:
            r["key"] = "unknown"
        with pytest.raises(ValueError):
            replay(task, r)


def test_unknown_schedule_and_incomplete_replay_stop() -> None:
    for args in [
        ("other", "heat", 0, "short"),
        ("main", "flow", 24, "sound"),
        ("main", "heat", False, "sound"),
        ("main", "flow", 1, "short"),
    ]:
        with pytest.raises(ValueError):
            Task(*args)
    with pytest.raises(ValueError):
        schedule("draft")

    def interrupted(_key: str, _view: Row) -> Row:
        raise Pending

    assert run_stage("main", interrupted, review=True) == []
    with pytest.raises(Pending):
        run_stage("pilot", interrupted)
