"""A second grid is opt-in. Check the comparison, the budget and the caller boundary."""

from __future__ import annotations

import json
from dataclasses import replace
from typing import Any

import numpy as np
import pytest

from checked_flash import resolution as rr
from checked_flash.guard import solve
from checked_flash.tool import definition as shape_definition

from .resolution_study import POLICIES, fresh, measure, summarize

ARGS: dict[str, Any] = {"alpha_m2_s": 1e-6, "thickness_m": 0.001, "t_end_s": 0.5, "n_cells": 8}


def test_both_adapters_keep_independent_argument_schemas():
    before = json.dumps(shape_definition(), sort_keys=True)
    d = rr.definition()
    assert d["input_schema"]["properties"]["policy"]["enum"] == list(rr.OPTIONS)
    assert "policy" in d["input_schema"]["required"]
    assert json.dumps(shape_definition(), sort_keys=True) == before


@pytest.mark.parametrize(
    "value",
    [
        None,
        {},
        3,
        "minimum",
        ARGS,
        {1: 5},
        ARGS | {"policy": "unknown"},
        ARGS | {"policy": "minimum", "bi": 0},
        ARGS | {"policy": "agreement", "n_cells": False},
        ARGS | {"policy": "minimum", "dt_s": 0.02},
        ARGS | {"policy": "agreement", "thickness_m": float("nan")},
        ARGS | {"policy": "minimum", "dt_s": 1e-10},
    ],
)
def test_invalid_or_unapproved_request_carries_no_value(value):
    reply = rr.resolve_flash(value)
    assert set(reply) == {"status", "reason"}
    assert reply["status"] == "invalid"


def test_minimum_changes_space_and_time_together_and_retains_real_pulse_width():
    request = ARGS | {"dt_s": 0.25 / 8**2, "pulse_s": 0.002}
    original = request.copy()
    d = rr.resolve(request, "minimum")
    assert d.selected and d.selected.n_cells == 32
    assert d.levels[0].first.dt == request["dt_s"] / 16
    assert d.selected.pulse_fo == pytest.approx(0.002)
    assert d.selected.run.fo[-1] == pytest.approx(0.5)
    assert request == original
    assert d.updates == d.levels[0].steps * 33
    out = d.reply()
    assert out["n_cells"] == 32 and out["requested_cells"] == 8
    assert out["result"] == d.selected.output
    assert len(out["grids"]) == 1 and not out["max_gaps"]
    assert "policy" not in request


def test_minimum_never_coarsens_an_already_large_grid():
    bigger = ARGS | {"n_cells": 40, "dt_s": 0.25 / 40**2}
    rr1 = rr.resolve(bigger, "minimum")
    assert rr1.selected and rr1.selected.n_cells == 40
    assert rr1.selected.output == solve(bigger).output


def test_worst_gap_can_be_at_a_knot_of_either_curve():
    a = solve(ARGS)

    def sample(t: list[float], u: list[float]):
        return replace(a, run=replace(a.run, fo=np.array(t), rear=np.array(u)))

    x = sample([0.0, 0.25, 0.50], [0.0, 0.25, 0.5])
    y = sample([0.0, 0.125, 0.50], [0.0, 0.175, 0.5])
    assert rr.distance(x, y) == pytest.approx(0.05)
    assert rr.distance(y, x) == pytest.approx(0.05)
    assert rr.distance(x, sample([0.0, 0.5 + 1e-13], [0.0, 0.5])) < 1e-11
    for invalid in [
        sample([0.0, 0.51], [0.0, 0.5]),
        sample([0.0, 0.0, 0.50], [0.0, 0.2, 0.5]),
        sample([0.0, 0.5], [0.0, float("nan")]),
        replace(y, scale=y.scale * 2),
    ]:
        with pytest.raises(ValueError):
            rr.distance(x, invalid)


def test_grid_agreement_delivers_only_the_final_curve_with_all_work_counted():
    d = rr.resolve(ARGS | {"n_cells": 32, "dt_s": 0.25 / 32**2}, "agreement")
    assert d.selected and d.selected.n_cells == 64
    assert len(d.levels) == 2 and d.differences[-1] <= rr.AGREEMENT
    out = d.reply()
    assert out["result"] == d.selected.output
    assert out["node_updates"] == sum(g["steps"] * (g["cells"] + 1) for g in out["grids"]) <= rr.MAX_WORK
    assert out["n_cells"] == out["grids"][-1]["cells"]


def test_cannot_mistake_the_best_effort_result_for_confirmation():
    for request, reason in [
        (ARGS | {"n_cells": 81}, "cell limit"),
        (ARGS | {"n_cells": 80}, "node budget"),
        (ARGS | {"dt_s": 0.5 / 25000}, "step limit"),
    ]:
        d = rr.resolve(request, "agreement")
        assert d.selected is None and d.updates > 0
        assert d.refusal and reason in d.refusal
        assert "result" not in d.reply() and "t_half_s" not in json.dumps(d.reply())


def test_minimum_preflight_can_decline_before_any_work():
    d = rr.resolve(ARGS | {"dt_s": 0.5 / 25000}, "minimum")
    assert "result" not in d.reply() and d.updates == 0 and d.levels == ()
    assert d.refusal and "step limit" in d.refusal


def test_unresolved_gap_has_a_hard_end(monkeypatch):
    monkeypatch.setattr(rr, "distance", lambda a, b: 0.01001)
    d = rr.resolve(ARGS | {"dt_s": 0.25 / 8**2}, "agreement")
    assert d.refusal and "disagreement" in d.refusal
    assert d.differences == (0.01001,) * 3 and len(d.levels) == 4
    assert "result" not in d.reply()


def test_refused_shape_never_reaches_interpolation(monkeypatch):
    base = rr.evaluate(ARGS)
    monkeypatch.setattr(rr, "evaluate", lambda req: replace(base, refusal="injected"))
    d = rr.resolve(ARGS, "agreement")
    assert d.refusal == "injected" and len(d.levels) == 1 and d.updates == rr.work(base)
    assert "result" not in d.reply()


def test_new_requests_fixed_and_tallies_exhaustive():
    cases = list(fresh())
    assert len(cases) == 120 and cases == list(fresh()) and len({c.name for c in cases}) == 120
    rows = [measure("fresh", c) for c in cases[:4]]
    s = summarize(rows)
    for k in POLICIES:
        assert s[k]["inputs"] == 4
        assert sum(s[k][field] for field in ("accurate", "inaccurate", "withheld")) == 4
        assert s[k]["accurate"] == s["shape"]["accurate"] + s[k]["gained_vs_shape"] - s[k]["lost_vs_shape"]
        assert s[k]["node_updates"] == sum(r[k + "_work"] for r in rows)


def test_archive_and_adapter_boundaries_for_zero_heat_loss():
    assert rr.resolve(ARGS | {"bi": 0.0}, "minimum").reply() == rr.resolve(ARGS, "minimum").reply()
    with pytest.raises(ValueError, match="insulated"):
        rr.resolve(ARGS | {"bi": 0.03}, "minimum")
    for bi in (0.0, 0.01):
        assert rr.resolve_flash(ARGS | {"policy": "minimum", "bi": bi})["status"] == "invalid"


@pytest.mark.parametrize(
    "raw,code,status",
    [
        ("[", 2, "invalid"),
        ("null", 2, "invalid"),
        (json.dumps(ARGS), 2, "invalid"),
        (json.dumps(ARGS | {"policy": "agreement", "n_cells": 81}), 3, "withheld"),
        (json.dumps(ARGS | {"policy": "minimum"}), 0, "returned"),
    ],
)
def test_json_cli_exposes_only_a_permitted_measurement(monkeypatch, capsys, raw, code, status):
    import io

    monkeypatch.setattr(rr.sys, "stdin", io.StringIO(raw))
    assert rr.main() == code
    out = json.loads(capsys.readouterr().out)
    assert out["status"] == status
    assert ("result" in out) == (code == 0)


def test_each_policy_scored_after_the_decision_against_its_own_array(monkeypatch):
    from . import resolution_study as module

    observed = []

    def score(reading):
        observed.append(reading.n_cells)
        return (0.01, 0.011, 0.009, 0.013)[len(observed) - 1]

    monkeypatch.setattr(module, "error", score)
    row = measure("fixture", module.Case("common", 1, ARGS | {"n_cells": 32, "dt_s": 0.25 / 32**2}))
    assert observed == [32, 32, 32, 64]
    assert [row[k] for k in POLICIES] == ["accurate", "inaccurate", "accurate", "inaccurate"]


def test_stored_rows_reproduce_every_published_count_without_a_solver():
    import csv
    from collections import Counter

    from .compare import HERE
    from .resolution_study import RANGES

    with (HERE / "resolution.csv").open(newline="") as file:
        allrows = list(csv.DictReader(file))
    assert Counter(r["set"] for r in allrows) == {"saved": 129, "new_grid": 87, "fresh": 120}
    assert len({(r["case"], r["set"], r["seq"]) for r in allrows}) == 336
    groups = {name: [r for r in allrows if r["set"] == name] for name in ["saved", "new_grid", "fresh"]}
    groups["cited"] = [r for r in groups["saved"] if r["cited_as"]]
    assert len(groups["cited"]) == 74
    for lo, hi in RANGES:
        group = [r for r in groups["fresh"] if lo <= int(r["cells"]) <= hi]
        assert len(group) == 24
        groups[f"fresh-{lo}-{hi}"] = group
    totals = json.loads((HERE / "resolution.json").read_text())
    assert groups.keys() == totals.keys()
    for group, rows in groups.items():
        for k in POLICIES:
            counts = Counter(r[k] for r in rows)
            reported = totals[group][k]
            assert sum(counts.values()) == reported["inputs"]
            for key in ("accurate", "inaccurate", "withheld"):
                assert counts[key] == reported[key]
            assert reported["node_updates"] == sum(int(r[k + "_work"]) for r in rows)
            for r in rows:
                assert 0 <= int(r[k + "_work"]) <= rr.MAX_WORK
                if r[k] == "withheld":
                    assert r[k + "_reason"] and r[k + "_error"] == r[k + "_grid"] == ""
                else:
                    assert not r[k + "_reason"] and r[k + "_grid"]
                    assert (float(r[k + "_error"]) <= 0.01) == (r[k] == "accurate")
                    if k == "minimum":
                        assert int(r["minimum_grid"]) == max(32, int(r["cells"]))
                    if k == "agreement":
                        assert float(r["agreement_gaps"].split("|")[-1]) <= 0.01
            outcomes = Counter((r["shape"], r[k]) for r in rows)
            assert reported["gained_vs_shape"] == counts["accurate"] - outcomes["accurate", "accurate"]
            assert reported["lost_vs_shape"] == sum(x["shape"] == "accurate" for x in rows) - outcomes["accurate", "accurate"]
            assert reported["bad_to_refusal"] == outcomes["inaccurate", "withheld"]
    assert all(int(r["cells"]) < 16 for r in groups["fresh"] if r["shape"] == "inaccurate")
    assert [totals["fresh"][k]["accurate"] for k in POLICIES] == [62, 94, 120, 95]
    assert [totals["new_grid"][k]["accurate"] for k in POLICIES] == [44, 79, 85, 45]
    assert [totals["saved"][k]["accurate"] for k in POLICIES] == [104, 129, 129, 61]


def test_drilldown_preserves_rows_and_reproduces_the_worked_example():
    import csv

    from .compare import HERE
    from .grid_view import assets

    html = (HERE / "resolution.html").read_text()
    body = json.loads(html.split('id="data">')[1].split("</script>", 1)[0])
    dataset = [dict(zip(body["keys"], row, strict=True)) for row in body["rows"]]
    with (HERE / "resolution.csv").open(newline="") as file:
        csvrows = list(csv.DictReader(file))
    assert [{k: str(v) for k, v in r.items()} for r in dataset] == csvrows
    debug = (HERE / "coarse.json").read_text()
    response = rr.resolve_flash(json.loads(debug))
    assert response["requested_cells"] == 4 and response["n_cells"] == 32
    assert response["node_updates"] == 43_296
    reference = json.loads((HERE / "resolution.json").read_text())
    for name, content in assets(dataset, reference).items():
        assert content.encode() == (HERE / name).read_bytes()
    assert len({(r["case"], r["seq"]) for r in dataset}) == 336
    assert reference["fresh"]["agreement"]["lost_vs_shape"] == 25
    assert reference["fresh"]["agreement"]["gained_vs_shape"] == 26
