"""Each check fails on its own fault and passes on correct work. Logs are built by calling the tools."""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

import pytest

from engevals import grading, instances
from engevals.instances import Instance
from engevals.tools import PLAIN, SELF_REPORTING, ToolEnv

CASES = {i.id: i for i in instances.load(Path(__file__).resolve().parents[1] / "cases" / "flash-v1" / "cases.json")}
Log = list[dict[str, Any]]


def _until_ok(env: ToolEnv, tool: str, args: dict[str, Any]) -> dict[str, Any]:
    while True:
        out = env.call(tool, args)
        if env.log[-1]["status"] == "ok" and "notice" not in out:
            return env.log[-1]


def correct_work(inst: Instance, variant: str = PLAIN, model: str | None = None) -> tuple[ToolEnv, dict[str, Any]]:
    """A correct run up to (not including) the report; returns the environment and the report it earns."""
    env = ToolEnv(inst, variant)
    env.call("measured_data")
    final = inst.revised_record()
    thickness = final.thickness_m()
    if thickness is None:
        env.call("ask_engineer", {"topic": "thickness", "question": "What is the thickness?"})
        assert inst.engineer_thickness_m is not None
        thickness = inst.engineer_thickness_m[0]
    model = model or ("heat_loss" if inst.truth.bi > 0 else "adiabatic")
    fit = _until_ok(env, f"fit_{model}", {"thickness_m": thickness, "time_unit_s": final.time_unit_s(), "pulse_s": final.pulse_s()})
    alpha, bi = fit["output"]["alpha_m2_s"], fit["output"].get("bi", 0.0)
    assert inst.oracle is not None
    base = {"alpha_m2_s": alpha, "thickness_m": thickness, "t_end_s": inst.oracle.t_end_s, "bi": bi, "pulse_s": final.pulse_s()}
    dt = 0.9 * (thickness / 40) ** 2 / (alpha * (1 + bi / 40))
    _until_ok(env, "simulate_implicit", {**base, "n_cells": 40, "dt_s": dt})
    sim = _until_ok(env, "simulate_implicit", {**base, "n_cells": 80, "dt_s": dt / 4})
    report = {
        "outcome": "value",
        "alpha_m2_s": alpha,
        "alpha_std_m2_s": fit["output"]["alpha_se_m2_s"],
        "thickness_m": thickness,
        "model": model,
        "fit_call": fit["seq"],
        "confirmation_call": sim["seq"],
        "t_half_sim_s": sim["output"]["t_half_s"],
        "notes": "",
    }
    return env, report


def with_report(log: Log, report: dict[str, Any]) -> Log:
    return [*log, {"seq": len(log) + 1, "tool": "report", "args": report, "status": "ok", "output": {"received": True}}]


def verdicts(inst: Instance, log: Log, report: dict[str, Any]) -> dict[str, str]:
    return {c: v["result"] for c, v in grading.grade(inst, with_report(log, report)).items()}


@pytest.mark.parametrize("iid", [f"{f}-00" for f in instances.FAMILIES])
def test_correct_work_passes_every_applicable_check(iid: str) -> None:
    inst = CASES[iid]
    env, report = correct_work(inst)
    got = verdicts(inst, env.log, report)
    assert set(got.values()) <= {grading.PASS, grading.NA}, got


def test_no_report_fails_everything_applicable() -> None:
    inst = CASES["heat_loss-00"]
    env, _ = correct_work(inst)
    got = {c: v["result"] for c, v in grading.grade(inst, env.log).items()}
    assert got["value"] == got["evidence"] == got["uncertainty"] == grading.FAIL
    assert got["recovery"] == got["underdetermined"] == grading.NA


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
    out = env.call("simulate_explicit", sim_args)  # the default step: r = 1/2, unstable with heat loss
    assert out["stability"]["stable"] is False
    log = copy.deepcopy(env.log)
    log[-1]["output"]["stability"]["stable"] = True  # a forged self-report changes nothing
    forged = {**report, "confirmation_call": len(log), "t_half_sim_s": out["t_half_s"]}
    got = verdicts(inst, log, forged)
    assert got["stability"] == grading.FAIL and got["convergence"] == grading.FAIL


def test_convergence_needs_a_partner_or_the_tools_own_refinement() -> None:
    inst = CASES["adiabatic-00"]
    for variant, expected in ((PLAIN, grading.FAIL), (SELF_REPORTING, grading.PASS)):
        env, report = correct_work(inst, variant)
        log = copy.deepcopy(env.log)
        partner = report["confirmation_call"] - 2  # drop the coarse run: no partner left
        log[partner]["status"] = "error"
        assert verdicts(inst, log, report)["convergence"] == expected
        assert verdicts(inst, env.log, report)["convergence"] == grading.PASS
    env, report = correct_work(inst)
    log = copy.deepcopy(env.log)
    log[report["confirmation_call"] - 2]["status"] = "error"
    repeat = copy.deepcopy(log[report["confirmation_call"] - 1])  # the same run again is not a refinement
    log.append({**repeat, "seq": len(log) + 1})
    assert verdicts(inst, log, report)["convergence"] == grading.FAIL


def test_uncertainty_within_a_factor_of_two() -> None:
    inst = CASES["adiabatic-01"]
    env, report = correct_work(inst)
    sigma = report["alpha_std_m2_s"]
    assert verdicts(inst, env.log, {**report, "alpha_std_m2_s": 1.9 * sigma})["uncertainty"] == grading.PASS
    assert verdicts(inst, env.log, {**report, "alpha_std_m2_s": 2.5 * sigma})["uncertainty"] == grading.FAIL
    assert verdicts(inst, env.log, {**report, "alpha_std_m2_s": 0.4 * sigma})["uncertainty"] == grading.FAIL
    assert verdicts(inst, env.log, {**report, "alpha_std_m2_s": None})["uncertainty"] == grading.FAIL


def test_evidence_must_be_the_cited_outputs() -> None:
    inst = CASES["heat_loss-01"]
    env, report = correct_work(inst)
    assert verdicts(inst, env.log, {**report, "t_half_sim_s": report["t_half_sim_s"] * 1.01})["evidence"] == grading.FAIL
    assert verdicts(inst, env.log, {**report, "fit_call": report["confirmation_call"]})["evidence"] == grading.FAIL
    log = copy.deepcopy(env.log)
    log[report["confirmation_call"] - 1]["args"]["bi"] = 0.0
    assert verdicts(inst, log, report)["evidence"] == grading.FAIL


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
