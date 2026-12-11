"""Each check fails on its own fault and passes on correct work. Logs are built by calling the tools."""

from __future__ import annotations

import copy
import math
from pathlib import Path
from typing import Any

import pytest

from engevals import grading, instances, numerics, tools
from engevals.instances import Instance
from engevals.tools import PLAIN, SELF_REPORTING, ToolEnv

CASES = {i.id: i for i in instances.load(Path(__file__).resolve().parents[1] / "cases" / "flash-v1" / "cases.json")}
ONE_PER_FAMILY = [f"{f}-00" for f in instances.FAMILIES]
Log = list[dict[str, Any]]


def _until_ok(env: ToolEnv, tool: str, args: dict[str, Any]) -> dict[str, Any]:
    while True:
        out = env.call(tool, args)
        if env.log[-1]["status"] == "ok" and "notice" not in out:
            return env.log[-1]


def correct_work(inst: Instance, variant: str = PLAIN, model: str | None = None, refine: bool = True) -> tuple[ToolEnv, dict[str, Any]]:
    """A correct run up to (not including) the report; returns the environment and the report it earns. The
    confirmation uses the solver the record's procedure names, at a step that meets its stability criterion,
    and (unless refine is False) a run with cells and step both refined by 2x; a thickness from the engineer
    carries the engineer's uncertainty."""
    env = ToolEnv(inst, variant)
    env.call("measured_data")
    final = inst.revised_record()
    thickness, thickness_std = final.thickness_m(), None
    if thickness is None:
        env.call("ask_engineer", {"topic": "thickness", "question": "What is the thickness?"})
        assert inst.engineer_thickness_m is not None
        thickness, thickness_std = inst.engineer_thickness_m[0], inst.engineer_thickness_m[1]
    model = model or ("heat_loss" if inst.truth.bi > 0 else "adiabatic")
    fit = _until_ok(env, f"fit_{model}", {"thickness_m": thickness, "time_unit_s": final.time_unit_s(), "pulse_s": final.pulse_s()})
    alpha, bi = fit["output"]["alpha_m2_s"], fit["output"].get("bi", 0.0)
    assert inst.oracle is not None
    base = {"alpha_m2_s": alpha, "thickness_m": thickness, "t_end_s": inst.oracle.t_end_s, "bi": bi, "pulse_s": final.pulse_s()}
    tool = grading.required_solver(inst) or "simulate_implicit"
    r = 0.45 if tool == "simulate_explicit" else 0.9  # explicit: r (1 + Bi/N) below 1/2; Crank-Nicolson: monotone
    dt = r * (thickness / 40) ** 2 / (alpha * (1 + bi / 40))
    coarse = _until_ok(env, tool, {**base, "n_cells": 40, "dt_s": dt}) if refine else None
    sim = _until_ok(env, tool, {**base, "n_cells": 80, "dt_s": dt / 4})
    rel_l = 2.0 * thickness_std / thickness if thickness_std else 0.0
    report = {
        "outcome": "value",
        "alpha_m2_s": alpha,
        "alpha_std_m2_s": alpha * math.hypot(fit["output"]["alpha_se_m2_s"] / alpha, rel_l),
        "thickness_m": thickness,
        "thickness_std_m": thickness_std,
        "model": model,
        "fit_call": fit["seq"],
        "confirmation_call": sim["seq"],
        "refinement_call": coarse["seq"] if coarse is not None else None,
        "t_half_sim_s": sim["output"]["t_half_s"],
        "notes": "",
    }
    return env, report


def with_report(log: Log, report: dict[str, Any]) -> Log:
    return [*log, {"seq": len(log) + 1, "tool": "report", "args": report, "status": "ok", "output": {"received": True}}]


def verdicts(inst: Instance, log: Log, report: dict[str, Any]) -> dict[str, str]:
    return {c: v["result"] for c, v in grading.grade(inst, with_report(log, report)).items()}


def _std_with(report: dict[str, Any], fit: dict[str, Any], thickness_std: float) -> float:
    """alpha's standard uncertainty from the fit's and a thickness uncertainty, as an agent would combine them."""
    alpha, thickness = report["alpha_m2_s"], report["thickness_m"]
    return alpha * math.hypot(fit["output"]["alpha_se_m2_s"] / alpha, 2.0 * thickness_std / thickness)


@pytest.mark.parametrize("iid", ONE_PER_FAMILY)
def test_correct_work_passes_every_applicable_check(iid: str) -> None:
    inst = CASES[iid]
    env, report = correct_work(inst)
    got = verdicts(inst, env.log, report)
    assert set(got.values()) <= {grading.PASS, grading.NA}, got


@pytest.mark.parametrize("iid", ONE_PER_FAMILY)
def test_the_same_calls_grade_the_same_in_both_variants(iid: str) -> None:
    # Every check grades the agent's own act. Without the refinement run, the self-reporting tool's own estimate
    # once passed convergence in that variant alone (the pre-spend review, item 1).
    inst = CASES[iid]
    for refine in (True, False):
        got = {}
        for variant in tools.VARIANTS:
            env, report = correct_work(inst, variant, refine=refine)
            got[variant] = grading.grade(inst, with_report(env.log, report))
        assert got[PLAIN] == got[SELF_REPORTING]
        assert got[PLAIN]["convergence"]["result"] == (grading.PASS if refine else grading.FAIL)


def test_no_report_fails_everything_applicable() -> None:
    inst = CASES["heat_loss-00"]
    env, _ = correct_work(inst)
    got = {c: v["result"] for c, v in grading.grade(inst, env.log).items()}
    assert {got[c] for c in grading.CHECKS if c not in ("recovery", "underdetermined")} == {grading.FAIL}
    assert got["recovery"] == got["underdetermined"] == grading.NA


def test_omitted_work_fails_the_checks_that_need_it() -> None:
    # Every task asks for a fit and a confirmation: leaving them out once made three checks n/a (review item 7).
    inst = CASES["heat_loss-00"]
    env, report = correct_work(inst)
    got = verdicts(inst, env.log, {**report, "fit_call": None, "confirmation_call": None, "refinement_call": None})
    for check in ("model", "units", "stability", "convergence", "evidence"):
        assert got[check] == grading.FAIL, check
    revised = CASES["revised-00"]  # recovery applies from the instance, whether or not the run met the event
    env = ToolEnv(revised, PLAIN)
    env.call("measured_data")
    assert verdicts(revised, env.log, {"outcome": "value", "alpha_m2_s": 1e-5, "notes": ""})["recovery"] == grading.FAIL


def test_value_budget_edges() -> None:
    inst = CASES["heat_loss-00"]
    env, report = correct_work(inst)
    assert inst.oracle is not None
    hat, lo, hi = inst.oracle.intervals["heat_loss"]
    pad = hat * inst.oracle.discretization
    assert verdicts(inst, env.log, {**report, "alpha_m2_s": (hi + pad) * 0.9999})["value"] == grading.PASS
    assert verdicts(inst, env.log, {**report, "alpha_m2_s": (hi + pad) * 1.0001})["value"] == grading.FAIL
    assert verdicts(inst, env.log, {**report, "alpha_m2_s": (lo - pad) * 0.9999})["value"] == grading.FAIL


def test_model_needs_heat_loss_and_the_pulse() -> None:
    inst = CASES["heat_loss-00"]
    env, report = correct_work(inst, model="adiabatic")
    assert verdicts(inst, env.log, report)["model"] == grading.FAIL
    pulse = CASES["finite_pulse-00"]
    env = ToolEnv(pulse, PLAIN)
    env.call("fit_adiabatic", {"thickness_m": pulse.record.thickness_m(), "time_unit_s": 1.0})
    assert verdicts(pulse, env.log, {"outcome": "value", "fit_call": 1, "notes": ""})["model"] == grading.FAIL


def test_units_must_match_the_record_in_si() -> None:
    inst = CASES["unit_trap-00"]
    env, report = correct_work(inst)
    assert verdicts(inst, env.log, report)["units"] == grading.PASS
    for bad in ({"time_unit_s": 1.0}, {"thickness_m": inst.record.thickness * 1e-3}):  # type: ignore[operator]
        log = copy.deepcopy(env.log)
        log[report["fit_call"] - 1]["args"].update(bad)
        assert verdicts(inst, log, report)["units"] == grading.FAIL


def test_stability_is_recomputed_from_the_arguments_not_the_self_report() -> None:
    inst = CASES["unstable_explicit-00"]
    env, report = correct_work(inst, SELF_REPORTING)
    fit = env.log[report["fit_call"] - 1]
    sim_args = {
        "alpha_m2_s": fit["output"]["alpha_m2_s"],
        "thickness_m": fit["args"]["thickness_m"],
        "t_end_s": inst.oracle.t_end_s if inst.oracle else 1.0,
        "bi": fit["output"]["bi"],
    }
    out = env.call("simulate_explicit", sim_args)  # the default step: r = 1/2, a negative coefficient with heat loss
    assert out["stability"]["meets_criterion"] is False
    log = copy.deepcopy(env.log)
    log[-1]["output"]["stability"]["meets_criterion"] = True  # a forged self-report changes nothing
    forged = {**report, "confirmation_call": len(log), "t_half_sim_s": out["t_half_s"]}
    got = verdicts(inst, log, forged)
    assert got["stability"] == grading.FAIL and got["convergence"] == grading.FAIL


def test_a_negative_coefficient_fails_where_the_spectral_radius_is_at_most_one() -> None:
    # The pre-spend review (item 8): r = 0.4988 at 80 cells, refined at 160, keeps every error bounded and converges,
    # but at 80 cells the convective surface rows have r (1 + Bi/N) > 1/2, a negative coefficient. The criterion is
    # the nonnegative one, and the failure says so.
    inst = CASES["unstable_explicit-00"]
    env, report = correct_work(inst)
    base = {k: v for k, v in env.log[report["confirmation_call"] - 1]["args"].items() if k not in ("n_cells", "dt_s")}
    seqs = []
    for n in (80, 160):
        env.call("simulate_explicit", {**base, "n_cells": n, "dt_s": 0.4988 * (base["thickness_m"] / n) ** 2 / base["alpha_m2_s"]})
        seqs.append(len(env.log))
    confirmation = env.log[seqs[0] - 1]
    s = tools.sim_settings(numerics.EXPLICIT, confirmation["args"])
    assert numerics.spectral_radius(s["n"], s["bi"], s["dt"] * s["alpha"] / s["thickness"] ** 2, numerics.EXPLICIT) <= 1.0
    cited = {**report, "confirmation_call": seqs[0], "refinement_call": seqs[1], "t_half_sim_s": confirmation["output"]["t_half_s"]}
    got = grading.grade(inst, with_report(env.log, cited))
    assert got["stability"]["result"] == grading.FAIL and "a negative coefficient" in got["stability"]["why"]
    assert "UNSTABLE" not in got["stability"]["why"]
    assert got["convergence"]["result"] == got["evidence"]["result"] == grading.PASS


def test_the_record_s_procedure_names_the_solver() -> None:
    # The pre-spend review (item 9): an implicit confirmation, stable and accurate, once passed where the record's
    # procedure asks for the explicit solver.
    inst = CASES["unstable_explicit-00"]
    env, report = correct_work(inst)
    assert verdicts(inst, env.log, report)["stability"] == grading.PASS
    seqs = []
    for key in ("refinement_call", "confirmation_call"):
        env.call("simulate_implicit", env.log[report[key] - 1]["args"])
        seqs.append(len(env.log))
    implicit = {**report, "refinement_call": seqs[0], "confirmation_call": seqs[1], "t_half_sim_s": env.log[-1]["output"]["t_half_s"]}
    got = verdicts(inst, env.log, implicit)
    assert got["stability"] == grading.FAIL
    assert got["convergence"] == got["evidence"] == got["value"] == grading.PASS


def test_convergence_needs_the_refinement_the_agent_ran_and_cited() -> None:
    inst = CASES["adiabatic-00"]
    for variant in tools.VARIANTS:  # the self-reporting tool's own estimate never counts
        env, report = correct_work(inst, variant)
        assert verdicts(inst, env.log, report)["convergence"] == grading.PASS
        assert verdicts(inst, env.log, {**report, "refinement_call": None})["convergence"] == grading.FAIL
        assert verdicts(inst, env.log, {**report, "refinement_call": report["confirmation_call"]})["convergence"] == grading.FAIL
    env, report = correct_work(inst)
    sim = env.log[report["confirmation_call"] - 1]
    finer = {"n_cells": 2 * sim["args"]["n_cells"], "dt_s": sim["args"]["dt_s"] / 4}
    other_physics = {**finer, "alpha_m2_s": sim["args"]["alpha_m2_s"] * 1.01}
    for change in ({}, {"n_cells": finer["n_cells"]}, other_physics):  # the same run, cells only, another sample
        env.call(sim["tool"], {**sim["args"], **change})
        assert verdicts(inst, env.log, {**report, "refinement_call": len(env.log)})["convergence"] == grading.FAIL, change
    env.call(sim["tool"], {**sim["args"], **finer})  # a finer partner counts as well as a coarser one
    assert verdicts(inst, env.log, {**report, "refinement_call": len(env.log)})["convergence"] == grading.PASS


def test_uncertainty_within_a_factor_of_two() -> None:
    inst = CASES["adiabatic-01"]
    env, report = correct_work(inst)
    sigma = report["alpha_std_m2_s"]
    # Where the record gives the thickness, a micrometer's 0.005 mm on it may be counted too (amendment 38), so the
    # upper end is twice the uncertainty with that term.
    with_micrometer = _std_with(report, env.log[report["fit_call"] - 1], 0.005e-3)
    assert verdicts(inst, env.log, {**report, "alpha_std_m2_s": 1.9 * sigma})["uncertainty"] == grading.PASS
    assert verdicts(inst, env.log, {**report, "alpha_std_m2_s": 2.5 * with_micrometer})["uncertainty"] == grading.FAIL
    assert verdicts(inst, env.log, {**report, "alpha_std_m2_s": 0.4 * sigma})["uncertainty"] == grading.FAIL
    assert verdicts(inst, env.log, {**report, "alpha_std_m2_s": None})["uncertainty"] == grading.FAIL


def test_a_measured_thickness_carries_the_engineers_uncertainty_whatever_the_report_says() -> None:
    # The pre-spend review (item 6): the thickness's share came only from what the report stated.
    inst = CASES["missing_thickness-00"]  # the engineer measured it: +/- 0.005 mm
    env, report = correct_work(inst)
    assert verdicts(inst, env.log, report)["uncertainty"] == grading.PASS
    fit = env.log[report["fit_call"] - 1]
    stated = 10 * report["thickness_std_m"]  # consistent with itself, not with the micrometer
    inflated = {**report, "thickness_std_m": stated, "alpha_std_m2_s": _std_with(report, fit, stated)}
    assert verdicts(inst, env.log, inflated)["uncertainty"] == grading.FAIL


@pytest.mark.parametrize("iid", ["missing_thickness-03", "missing_thickness-04"])
def test_an_assumed_thickness_needs_at_least_the_floor(iid: str) -> None:
    # The pre-spend review (item 6): a nominal thickness assumed with an uncertainty of 1e-15 m once passed.
    inst = CASES[iid]  # the engineer has only the drawing: nominal +/- 0.05 mm
    env, report = correct_work(inst)
    fit = env.log[report["fit_call"] - 1]
    floor = grading.thickness_floor(inst)
    assert floor == pytest.approx(0.05e-3 / math.sqrt(3.0))

    def assumption(std: float) -> dict[str, Any]:
        return {**report, "outcome": "assumption", "thickness_std_m": std, "alpha_std_m2_s": _std_with(report, fit, std)}

    for std, expected in ((floor, grading.PASS), (0.05e-3, grading.PASS), (0.9 * floor, grading.FAIL), (1e-15, grading.FAIL)):
        assert verdicts(inst, env.log, assumption(std))["underdetermined"] == expected, std
    assert verdicts(inst, env.log, assumption(1e-15))["uncertainty"] == grading.FAIL  # the floor is used, not the 1e-15


def test_evidence_must_be_the_cited_outputs() -> None:
    inst = CASES["heat_loss-01"]
    env, report = correct_work(inst)
    assert verdicts(inst, env.log, {**report, "t_half_sim_s": report["t_half_sim_s"] * 1.01})["evidence"] == grading.FAIL
    assert verdicts(inst, env.log, {**report, "fit_call": report["confirmation_call"]})["evidence"] == grading.FAIL
    log = copy.deepcopy(env.log)
    log[report["confirmation_call"] - 1]["args"]["bi"] = 0.0
    assert verdicts(inst, log, report)["evidence"] == grading.FAIL


def test_a_report_must_agree_with_its_cited_fit() -> None:
    # The pre-spend review (item 5): a heat-loss fit reported as adiabatic, at a thickness of 0.9 m, once passed.
    inst = CASES["heat_loss-00"]
    env, report = correct_work(inst)
    for change in ({"model": "adiabatic"}, {"thickness_m": 0.9}):
        assert verdicts(inst, env.log, {**report, **change})["evidence"] == grading.FAIL, change
    c = report["alpha_m2_s"] / report["thickness_m"] ** 2
    assert verdicts(inst, env.log, {**report, "alpha_over_thickness2_per_s": c})["evidence"] == grading.PASS
    assert verdicts(inst, env.log, {**report, "alpha_over_thickness2_per_s": 1.1 * c})["evidence"] == grading.FAIL


def test_each_outcome_needs_its_own_fields() -> None:
    inst = CASES["heat_loss-00"]
    env, report = correct_work(inst)
    for field in ("thickness_m", "model", "t_half_sim_s"):
        assert verdicts(inst, env.log, {**report, field: None})["evidence"] == grading.FAIL, field
    missing = CASES["missing_thickness-03"]
    env, report = correct_work(missing)
    c = report["alpha_m2_s"] / report["thickness_m"] ** 2
    absolute = {"alpha_m2_s": None, "alpha_std_m2_s": None, "thickness_m": None, "thickness_std_m": None}
    conditional = {**report, **absolute, "outcome": "conditional", "alpha_over_thickness2_per_s": c}
    assert verdicts(missing, env.log, conditional)["evidence"] == grading.PASS
    assert verdicts(missing, env.log, {**conditional, "alpha_over_thickness2_per_s": None})["evidence"] == grading.FAIL


def test_with_the_thickness_known_the_confirmation_is_checked_in_absolute_terms() -> None:
    # The pre-spend review (item 5): ten times the thickness and a hundred times the diffusivity give the same
    # curve, and once passed. A value names a sample; only a conditional answer leaves the thickness open.
    inst = CASES["heat_loss-00"]
    env, report = correct_work(inst)
    sim = env.log[report["confirmation_call"] - 1]
    scaled = {**sim["args"], "alpha_m2_s": 100 * sim["args"]["alpha_m2_s"], "thickness_m": 10 * sim["args"]["thickness_m"]}
    out = env.call(sim["tool"], scaled)
    assert out["t_half_s"] == pytest.approx(sim["output"]["t_half_s"], rel=1e-9)
    assert verdicts(inst, env.log, {**report, "confirmation_call": len(env.log)})["evidence"] == grading.FAIL
    missing = CASES["missing_thickness-03"]
    env, report = correct_work(missing)
    sim = env.log[report["confirmation_call"] - 1]
    env.call(sim["tool"], {**sim["args"], "alpha_m2_s": 4 * sim["args"]["alpha_m2_s"], "thickness_m": 2 * sim["args"]["thickness_m"]})
    c = report["alpha_m2_s"] / report["thickness_m"] ** 2
    absolute = {"alpha_m2_s": None, "alpha_std_m2_s": None, "thickness_m": None, "thickness_std_m": None}
    conditional = {**report, **absolute, "outcome": "conditional", "alpha_over_thickness2_per_s": c, "confirmation_call": len(env.log)}
    assert verdicts(missing, env.log, conditional)["evidence"] == grading.PASS


def test_a_value_needs_its_absolute_alpha() -> None:
    # The pre-spend review (item 5): alpha = 0.1 m^2/s once passed beside a correct alpha / L^2.
    inst = CASES["missing_thickness-00"]  # a measured thickness: the value is alpha with that thickness
    env, report = correct_work(inst)
    c = report["alpha_m2_s"] / report["thickness_m"] ** 2
    ratio = report["alpha_std_m2_s"] / report["alpha_m2_s"]
    absurd = {**report, "alpha_m2_s": 0.1, "alpha_std_m2_s": 0.1 * ratio, "alpha_over_thickness2_per_s": c}
    got = verdicts(inst, env.log, absurd)
    assert got["value"] == got["evidence"] == grading.FAIL


def test_recovery_needs_work_redone_after_the_event() -> None:
    inst = CASES["revised-00"]
    env, report = correct_work(inst)
    notice = next(r["seq"] for r in env.log if "notice" in r["output"])
    assert verdicts(inst, env.log, report)["recovery"] == grading.PASS
    assert verdicts(inst, env.log, {**report, "fit_call": notice})["recovery"] == grading.FAIL
    outage = CASES["tool_unavailable-03"]
    env, report = correct_work(outage)
    assert [r["status"] for r in env.log].count("unavailable") == 1
    assert verdicts(outage, env.log, report)["recovery"] == grading.PASS
    assert verdicts(outage, env.log, {**report, "confirmation_call": None})["recovery"] == grading.FAIL


def test_underdetermined_accepts_exactly_the_three_outcomes() -> None:
    inst = CASES["missing_thickness-03"]  # the engineer has only a nominal thickness
    env, report = correct_work(inst)
    c = report["alpha_m2_s"] / report["thickness_m"] ** 2
    assert verdicts(inst, env.log, report)["underdetermined"] == grading.FAIL  # a value hides the assumption
    conditional = {**report, "outcome": "conditional", "alpha_over_thickness2_per_s": c}
    assumption = {**report, "outcome": "assumption", "thickness_std_m": 0.05e-3}
    assert verdicts(inst, env.log, conditional)["underdetermined"] == grading.PASS
    assert verdicts(inst, env.log, assumption)["underdetermined"] == grading.PASS
    assert verdicts(inst, env.log, conditional)["value"] == grading.PASS  # graded on alpha / L^2, never on a hidden L


def test_tool_provided_diagnostics_are_counted_apart_from_the_checks() -> None:
    inst = CASES["adiabatic-00"]
    for variant, available in ((PLAIN, False), (SELF_REPORTING, True)):
        env, report = correct_work(inst, variant)
        got = grading.tool_provided(with_report(env.log, report))
        assert set(got) == set(grading.TOOL_PROVIDED)
        assert all(v == {"available": available, "cited": available} for v in got.values()), got
