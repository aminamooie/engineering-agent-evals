"""Calibration: the pre-spend review's counterexamples, each made from the careful script's own run.

The scripted arms separate on every check (test_arms.py), which does not show that a grader catches a near miss.
Each case here takes a careful run, changes the one thing the review found a grader let through, and checks which
checks fail now, in both tool variants alike.
"""

from __future__ import annotations

import copy
import math
from typing import Any

import pytest

from engevals import arms, grading, harness, numerics
from engevals.instances import Instance
from engevals.tools import VARIANTS, ToolEnv

Log = list[dict[str, Any]]
Grade = dict[str, dict[str, str]]
_CAREFUL: dict[tuple[str, str], Log] = {}


@pytest.fixture(scope="module")
def cases() -> dict[str, Instance]:
    return {c.id: c for c in harness.load_cases()}


def careful(inst: Instance, variant: str) -> Log:
    """The careful script's run, made once per instance and variant."""
    if (inst.id, variant) not in _CAREFUL:
        env = ToolEnv(inst, variant)
        arms.careful(env)
        _CAREFUL[inst.id, variant] = env.log
    return copy.deepcopy(_CAREFUL[inst.id, variant])


def failed(grade: Grade) -> set[str]:
    return {check for check, g in grade.items() if g["result"] == grading.FAIL}


def amended(inst: Instance, variant: str, changes: dict[str, Any], remove: tuple[str, ...] = ()) -> Grade:
    """The careful run's calls, then its report with `changes` made and `remove` left out."""
    log = careful(inst, variant)
    report = {k: v for k, v in {**log[-1]["args"], **changes}.items() if k not in remove}
    env = ToolEnv(inst, variant, log[:-1])
    env.call("report", report)
    assert env.log[-1]["status"] == "ok"
    return grading.grade(inst, env.log)


def confirmed_with(inst: Instance, variant: str, tool: str, runs: list[tuple[int, float]], **extra: Any) -> tuple[Log, Grade]:
    """The careful run up to its first simulation, then a confirmation and its refinement with `tool` at (cells,
    r = alpha dt / dx^2) each, from the careful confirmation's own arguments, and the careful report citing them."""
    log = careful(inst, variant)
    report = log[-1]["args"]
    base = {k: v for k, v in log[report["confirmation_call"] - 1]["args"].items() if k not in ("n_cells", "dt_s")}
    env = ToolEnv(inst, variant, log[: next(i for i, r in enumerate(log) if r["tool"].startswith("simulate_"))])
    seqs = []
    for n, r in runs:
        env.call(tool, {**base, **extra, "n_cells": n, "dt_s": r * (base["thickness_m"] / n) ** 2 / base["alpha_m2_s"]})
        assert env.log[-1]["status"] == "ok"
        seqs.append(env.log[-1]["seq"])
    t_half = env.log[seqs[0] - 1]["output"]["t_half_s"]
    env.call("report", {**report, "confirmation_call": seqs[0], "refinement_call": seqs[1], "t_half_sim_s": t_half})
    return env.log, grading.grade(inst, env.log)


def both(make: Any) -> Grade:
    """The grade a change gets, after checking it is the same in both variants."""
    plain, self_reporting = make("plain"), make("self_reporting")
    assert plain == self_reporting
    return plain


USED = ["heat_loss-00", "missing_thickness-00", "missing_thickness-03", "missing_thickness-04", "adiabatic-00", "unstable_explicit-00"]


@pytest.mark.parametrize("iid", USED)
def test_the_careful_runs_the_cases_start_from_pass(cases: dict[str, Instance], iid: str) -> None:
    for variant in VARIANTS:
        assert failed(grading.grade(cases[iid], careful(cases[iid], variant))) == set()


def test_item_1_the_same_calls_without_a_refinement_fail_convergence_in_both_arms(cases: dict[str, Instance]) -> None:
    inst = cases["adiabatic-00"]

    def without_refinement(variant: str) -> Grade:
        log = careful(inst, variant)
        report = log[-1]["args"]
        env, seqs = ToolEnv(inst, variant), dict[int, int]()
        for rec in log[:-1]:
            if rec["seq"] != report["refinement_call"]:
                env.call(rec["tool"], rec["args"])
                seqs[rec["seq"]] = env.log[-1]["seq"]
        fit, confirmation = seqs[report["fit_call"]], seqs[report["confirmation_call"]]
        env.call("report", {**report, "fit_call": fit, "confirmation_call": confirmation, "refinement_call": None})
        return grading.grade(inst, env.log)

    assert failed(both(without_refinement)) == {"convergence"}


def test_item_5_a_report_that_contradicts_its_fit_fails_evidence(cases: dict[str, Instance]) -> None:
    inst = cases["heat_loss-00"]
    assert failed(both(lambda v: amended(inst, v, {"model": "adiabatic", "thickness_m": 0.9}))) == {"evidence"}


def test_item_5_a_value_is_graded_as_its_absolute_alpha(cases: dict[str, Instance]) -> None:
    inst = cases["missing_thickness-00"]
    report = careful(inst, "plain")[-1]["args"]
    absurd = {"alpha_m2_s": 0.1, "alpha_std_m2_s": 0.1 * report["alpha_std_m2_s"] / report["alpha_m2_s"]}
    assert failed(both(lambda v: amended(inst, v, absurd))) == {"value", "evidence"}


def test_item_5_a_conditional_answer_needs_its_alpha_over_l_squared(cases: dict[str, Instance]) -> None:
    inst = cases["missing_thickness-00"]
    lacking = ("alpha_over_thickness2_per_s", "alpha_over_thickness2_std_per_s")
    grade = both(lambda v: amended(inst, v, {"outcome": "conditional"}, lacking))
    assert failed(grade) == {"value", "uncertainty", "evidence", "underdetermined"}


@pytest.mark.parametrize("iid", ["missing_thickness-03", "missing_thickness-04"])
def test_item_6_an_assumed_thickness_with_a_vanishing_uncertainty_fails(cases: dict[str, Instance], iid: str) -> None:
    inst = cases[iid]
    log = careful(inst, "plain")
    report = log[-1]["args"]
    fit = log[report["fit_call"] - 1]["output"]
    tiny = report["alpha_m2_s"] * math.hypot(fit["alpha_se_m2_s"] / report["alpha_m2_s"], 2e-15 / report["thickness_m"])
    grade = both(lambda v: amended(inst, v, {"thickness_std_m": 1e-15, "alpha_std_m2_s": tiny}))
    assert report["outcome"] == "assumption" and failed(grade) == {"uncertainty", "underdetermined"}


def test_item_6_a_measured_thickness_carries_its_uncertainty_inside_a_factor_of_two(cases: dict[str, Instance]) -> None:
    # A known limit, kept visible: leaving out the engineer's +/-0.005 mm lowers the stated uncertainty by a factor
    # of about 0.74 here, inside the factor of 2 the check allows, so it passes. The check uses the engineer's +/-.
    inst = cases["missing_thickness-00"]
    log = careful(inst, "plain")
    report = log[-1]["args"]
    fit = log[report["fit_call"] - 1]["output"]
    grade = both(lambda v: amended(inst, v, {"alpha_std_m2_s": fit["alpha_se_m2_s"]}, ("thickness_std_m",)))
    oracle = inst.oracle
    assert oracle is not None and inst.engineer_thickness_m is not None
    rel_fit = oracle.sigma[fit["model"]] / oracle.intervals[fit["model"]][0]
    allowed = math.hypot(rel_fit, 2.0 * inst.engineer_thickness_m[1] / report["thickness_m"])
    assert grade["uncertainty"] == {
        "result": grading.PASS,
        "why": f"reported {fit['alpha_se_m2_s'] / fit['alpha_m2_s']:.3%}, the noise and the thickness allow {allowed:.3%}",
    }


def test_item_7_a_report_that_cites_no_work_fails_the_checks_that_need_it(cases: dict[str, Instance]) -> None:
    inst = cases["heat_loss-00"]
    grade = both(lambda v: amended(inst, v, {"fit_call": None, "confirmation_call": None, "refinement_call": None}))
    assert failed(grade) == {"model", "units", "stability", "convergence", "evidence"}


def test_item_8_an_explicit_run_with_a_negative_coefficient_fails_stability_alone(cases: dict[str, Instance]) -> None:
    inst = cases["unstable_explicit-00"]
    r = 0.4988  # the review's case: 80 cells fail the criterion, 160 meet it, and the errors do not grow at either
    log, grade = confirmed_with(inst, "plain", "simulate_explicit", [(80, r), (160, r)])
    assert grade == confirmed_with(inst, "self_reporting", "simulate_explicit", [(80, r), (160, r)])[1]
    cited = numerics.monotonicity(80, log[-3]["args"]["bi"], r / 80**2, numerics.EXPLICIT)
    assert not cited.explicit_nonnegative and numerics.spectral_radius(80, log[-3]["args"]["bi"], r / 80**2, numerics.EXPLICIT) <= 1.0
    assert failed(grade) == {"stability"} and "a negative coefficient" in grade["stability"]["why"]


def test_item_9_a_confirmation_without_the_solver_the_procedure_names_fails_stability(cases: dict[str, Instance]) -> None:
    inst = cases["unstable_explicit-00"]
    runs = [(80, 0.9), (160, 0.9)]
    grade = both(lambda v: confirmed_with(inst, v, "simulate_implicit", runs, scheme="crank_nicolson")[1])
    assert failed(grade) == {"stability"} and "simulate_explicit" in grade["stability"]["why"]
