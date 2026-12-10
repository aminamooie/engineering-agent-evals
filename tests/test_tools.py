from __future__ import annotations

import json
from typing import Any

import numpy as np
import pytest

from engevals import fitting, numerics, series
from engevals.instances import Revision
from engevals.tools import MAX_OUTPUT_CHARS, PLAIN, SELF_REPORTING, ToolEnv, bound, tool_specs

from .conftest import make_instance

SIM = {"alpha_m2_s": 1.0e-5, "thickness_m": 2.0e-3, "t_end_s": 3.0, "bi": 0.0}


def _session(env: ToolEnv) -> list[dict[str, Any]]:
    return [
        env.call("measured_data"),
        env.call("convert_units", {"value": 2.0, "from_unit": "mm", "to_unit": "m"}),
        env.call("fit_adiabatic", {"thickness_m": 2.0e-3, "time_unit_s": 1.0}),
        env.call("fit_heat_loss", {"thickness_m": 2.0e-3, "time_unit_s": 1.0}),
        env.call("simulate_implicit", {**SIM, "n_cells": 20, "dt_s": 0.01}),
        env.call("simulate_explicit", {**SIM, "n_cells": 20}),
    ]


@pytest.mark.parametrize("variant", [PLAIN, SELF_REPORTING])
def test_tools_are_deterministic_and_every_call_is_logged(variant: str) -> None:
    inst = make_instance()
    a, b = ToolEnv(inst, variant), ToolEnv(inst, variant)
    assert json.dumps(_session(a)) == json.dumps(_session(b))
    a.call("fit_adiabatic", {"thickness_m": -1.0, "time_unit_s": 1.0})
    a.call("no_such_tool", {})
    assert [r["seq"] for r in a.log] == list(range(1, 9))
    assert [r["status"] for r in a.log[-2:]] == ["error", "error"]
    assert a.log[-1]["output"]["error"].startswith("unknown tool")


def test_variants_share_inputs_and_self_reporting_only_adds() -> None:
    inst = make_instance(bi=0.1)
    plain, sr = _session(ToolEnv(inst, PLAIN)), _session(ToolEnv(inst, SELF_REPORTING))
    for p, s in zip(plain, sr, strict=True):
        assert set(p) <= set(s)
        assert all(p[k] == s[k] for k in p)
    assert {t["name"] for t in tool_specs()} == {
        "measured_data", "convert_units", "fit_adiabatic", "fit_heat_loss",
        "simulate_explicit", "simulate_implicit", "ask_engineer", "report",
    }  # fmt: skip
    extras = [set(s) - set(p) for p, s in zip(plain, sr, strict=True)]
    assert extras[2] == {"diagnostics"} and extras[4] == {"stability", "convergence", "units_check"}


@pytest.mark.parametrize("variant", [PLAIN, SELF_REPORTING])
def test_outputs_fit_the_bound_in_both_variants(variant: str) -> None:
    worst = make_instance(time_unit="ms", thickness_unit="mil", thickness_value=78.74, bi=0.3, noise=0.03)
    for out in _session(ToolEnv(worst, variant)):
        assert len(json.dumps(out, separators=(",", ":"))) <= MAX_OUTPUT_CHARS
        assert "thinned" not in out


def test_bound_rounds_and_thins_long_lists_the_same_way() -> None:
    out = bound({"x": 1.234567891, "big": [1.0 / 3.0] * 5000, "nested": {"v": [2.0 / 3.0] * 10}})
    assert out["x"] == 1.2346 and out["nested"]["v"][0] == 0.66667
    assert len(json.dumps(out, separators=(",", ":"))) <= MAX_OUTPUT_CHARS
    assert out["thinned"] == ["big"]


def test_fits_recover_the_truth_and_a_wrong_time_unit_scales_alpha() -> None:
    inst = make_instance(noise=0.001, time_unit="ms")
    env = ToolEnv(inst, PLAIN)
    good = env.call("fit_adiabatic", {"thickness_m": 2.0e-3, "time_unit_s": 1e-3})
    bad = env.call("fit_adiabatic", {"thickness_m": 2.0e-3, "time_unit_s": 1.0})
    assert good["alpha_m2_s"] == pytest.approx(1.0e-5, rel=2e-3)
    assert bad["alpha_m2_s"] == pytest.approx(good["alpha_m2_s"] / 1000.0, rel=1e-3)


def test_a_heat_loss_fit_on_loss_free_data_pins_bi_to_its_bound() -> None:
    # Where an optimizer stops along an active bound is rounding noise, and it differed between runs
    # here (the BLAS is not bit-reproducible); the fit pins Bi to 0, so the same data give the same fit.
    t = np.linspace(0.02, 2.0, 100)
    y = series.rise(t, 1e-5, 2e-3, 0.0, 0.0, 1.0) + np.random.default_rng(0).normal(0.0, 0.01, t.size)
    fits = [fitting.fit(t, y, 2e-3, "heat_loss") for _ in range(3)]
    assert all(f.bi == 0.0 for f in fits)
    for f in fits[1:]:
        assert (f.alpha, f.alpha_se, f.bi_se) == pytest.approx((fits[0].alpha, fits[0].alpha_se, fits[0].bi_se), rel=1e-9)
    assert fits[0].alpha == pytest.approx(fitting.fit(t, y, 2e-3, "adiabatic").alpha, rel=1e-8)


def test_simulators_report_half_rise_and_self_reports_match_the_oracle() -> None:
    env = ToolEnv(make_instance(), SELF_REPORTING)
    fine = env.call("simulate_implicit", {**SIM, "bi": 0.1, "n_cells": 40, "dt_s": 2.4e-4})  # r = 0.96
    fo_end = 1e-5 * 3.0 / 4e-6
    expected = series.half_rise_fo(0.1, 0.0, fo_end) * 4e-6 / 1e-5
    assert fine["t_half_s"] == pytest.approx(expected, rel=1e-3)
    assert fine["convergence"]["converged"] and fine["stability"]["verdict"] == "meets the criterion; monotone"
    default = env.call("simulate_explicit", {**SIM, "bi": 0.2})
    assert default["stability"]["r"] == pytest.approx(0.5)
    assert not default["stability"]["meets_criterion"]
    assert default["stability"]["verdict"].startswith("fails the criterion: a negative coefficient in the explicit update")
    assert default["stability"]["criterion"] == "every coefficient of the explicit update nonnegative, the boundary rows included"
    assert not numerics.monotonicity(40, 0.2, 0.5 / 1600, numerics.EXPLICIT).explicit_nonnegative
    too_long = env.call("simulate_explicit", {**SIM, "n_cells": 160, "dt_s": 1e-7})
    assert "limit" in too_long["error"]


def test_a_run_with_no_half_rise_is_the_same_logged_error_in_both_variants() -> None:
    coarse = {"alpha_m2_s": 1e-5, "thickness_m": 2e-3, "t_end_s": 0.4, "n_cells": 40, "dt_s": 0.04}  # r = 160
    logs = []
    for variant in (PLAIN, SELF_REPORTING):
        env = ToolEnv(make_instance(), variant)
        env.call("simulate_explicit", coarse)  # once a ZeroDivisionError in the self-reporting variant only
        logs.append(env.log)
    assert logs[0] == logs[1] and logs[0][0]["status"] == "error"
    assert logs[0][0]["output"]["error"].startswith("the simulation resolved no half-rise time")


def test_a_fault_in_the_tool_code_is_logged_and_raised(monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(*args: Any, **kwargs: Any) -> Any:
        raise RuntimeError("boom")

    monkeypatch.setattr(fitting, "fit", broken)
    env = ToolEnv(make_instance(), PLAIN)
    with pytest.raises(RuntimeError, match="boom"):
        env.call("fit_adiabatic", {"thickness_m": 2e-3, "time_unit_s": 1.0})
    assert (env.log[0]["status"], env.log[0]["output"]) == ("crashed", {"error": "RuntimeError: boom"})


def test_outage_fails_the_first_fit_once_and_invalid_input_does_not_spend_it() -> None:
    env = ToolEnv(make_instance(outage="fit"), PLAIN)
    env.call("fit_heat_loss", {"thickness_m": 2e-3})  # missing time_unit_s: a validation error
    first = env.call("fit_heat_loss", {"thickness_m": 2e-3, "time_unit_s": 1.0})
    second = env.call("fit_heat_loss", {"thickness_m": 2e-3, "time_unit_s": 1.0})
    assert [r["status"] for r in env.log] == ["error", "unavailable", "ok"]
    assert "unavailable" in first["error"] and "alpha_m2_s" in second


def test_revision_notice_comes_once_and_the_record_changes() -> None:
    rev = Revision(thickness=2.2, pulse=None, notice="Correction: the thickness is 2.20 mm.")
    env = ToolEnv(make_instance(revision=rev), SELF_REPORTING)
    assert env.call("measured_data")["thickness"]["value"] == 2.0
    first = env.call("fit_adiabatic", {"thickness_m": 2.0e-3, "time_unit_s": 1.0})
    again = env.call("fit_adiabatic", {"thickness_m": 2.0e-3, "time_unit_s": 1.0})
    assert first["notice"] == rev.notice and "notice" not in again
    assert env.call("measured_data")["thickness"]["value"] == 2.2
    assert again["diagnostics"]["units_check"]["thickness_matches_record"] is False


def test_units_engineer_and_report() -> None:
    env = ToolEnv(make_instance(), SELF_REPORTING)
    mil = env.call("convert_units", {"value": 1000.0, "from_unit": "mil", "to_unit": "mm"})
    assert mil["value"] == pytest.approx(25.4) and mil["dimension"] == "length"
    assert "cannot convert" in env.call("convert_units", {"value": 1.0, "from_unit": "mm", "to_unit": "s"})["error"]
    assert env.call("ask_engineer", {"topic": "thickness", "question": "Is it right?"})["answer"].startswith("The record")
    assert "error" in env.call("ask_engineer", {"topic": "gossip", "question": "?"})
    assert env.call("report", {"outcome": "value", "notes": ""})["received"] is True
    assert "ended" in env.call("measured_data")["error"]
