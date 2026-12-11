"""Calibration: the pre-spend reviews' counterexamples, each made from the careful script's own run.

The scripted arms separate on every check (test_arms.py), which does not show that a grader catches a near miss.
Each case here takes a careful run, changes the one thing a review found a grader let through, and checks which
checks fail now, in both tool variants alike. Items of the first review (of `2015973`) are cited as "item N", and
those of its second round (of `e5e1cfc`) as "round 2". The pilot's read (`runs/PILOT_READ.md`) is cited as such, and
the fourth round (of `0bb7c73`) as "round 4".
"""

from __future__ import annotations

import copy
import math
from typing import Any

import pytest

from engevals import arms, grading, harness, numerics, tools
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


def test_round_4_a_cited_refinement_that_fails_its_schemes_criterion_fails_convergence_alone(cases: dict[str, Instance]) -> None:
    # Round 4, finding 1: only the confirmation's criterion was checked, so an explicit refinement with a negative
    # coefficient at its surface node passed convergence, and every check passed, in both variants.
    inst, runs = cases["unstable_explicit-00"], [(40, 0.2494), (80, 0.4988)]
    log, grade = confirmed_with(inst, "plain", "simulate_explicit", runs)
    assert grade == confirmed_with(inst, "self_reporting", "simulate_explicit", runs)[1]
    seq = log[-1]["args"]["refinement_call"]
    assert failed(grade) == {"convergence"}
    why = f"the cited refinement at seq {seq} fails its scheme's stability criterion: r = 0.499, r(1+Bi/N) = 0.500373"
    assert grade["convergence"]["why"] == why
    # The stability check still judges the confirmation alone, on its own figures.
    assert grade["stability"] == {"result": grading.PASS, "why": "r = 0.249, r(1+Bi/N) = 0.251: meets the criterion; monotone"}


@pytest.mark.parametrize(("boundary", "verdict"), [(0.4999, grading.PASS), (0.5001, grading.FAIL)])
def test_round_4_an_explicit_refinement_meets_the_criterion_up_to_r_boundary_one_half(
    cases: dict[str, Instance], boundary: float, verdict: str
) -> None:
    inst = cases["unstable_explicit-00"]
    log = careful(inst, "plain")
    r = boundary / (1 + log[log[-1]["args"]["confirmation_call"] - 1]["args"]["bi"] / 80)  # r(1+Bi/N) at 80 cells
    grade = both(lambda v: confirmed_with(inst, v, "simulate_explicit", [(40, r / 2), (80, r)])[1])
    assert failed(grade) == (set() if verdict == grading.PASS else {"convergence"})
    if verdict == grading.FAIL:
        assert grade["convergence"]["why"].endswith(f"r(1+Bi/N) = {boundary}")


def test_round_4_the_criterion_applies_to_the_cited_refinement_when_it_is_the_coarser_run(cases: dict[str, Instance]) -> None:
    # Item 8's two runs cited the other way round: the 160-cell confirmation meets the criterion and the coarser 80-cell
    # refinement does not, so convergence fails alone, where item 8 fails stability alone.
    inst = cases["unstable_explicit-00"]
    grade = both(lambda v: confirmed_with(inst, v, "simulate_explicit", [(160, 0.4988), (80, 0.4988)])[1])
    assert failed(grade) == {"convergence"}
    assert grade["convergence"]["why"].endswith("fails its scheme's stability criterion: r = 0.499, r(1+Bi/N) = 0.500373")


def test_round_4_a_crank_nicolson_refinement_that_is_not_monotone_meets_its_criterion_and_passes(cases: dict[str, Instance]) -> None:
    # Crank-Nicolson meets its criterion at any r, and the criterion asks for no monotonicity: the self-reporting
    # heat_loss pilot run's refinement was such a run (r = 1.602, "meets the criterion; not monotone").
    inst, runs = cases["heat_loss-00"], [(40, 0.8), (80, 1.6)]
    log, grade = confirmed_with(inst, "plain", "simulate_implicit", runs, scheme="crank_nicolson")
    assert grade == confirmed_with(inst, "self_reporting", "simulate_implicit", runs, scheme="crank_nicolson")[1]
    s = tools.sim_settings(numerics.CRANK_NICOLSON, log[log[-1]["args"]["refinement_call"] - 1]["args"])
    report = tools.stability_report(s["n"], s["bi"], s["dt"] * s["alpha"] / s["thickness"] ** 2, numerics.CRANK_NICOLSON)
    assert report["r"] == pytest.approx(1.6) and report["meets_criterion"] and not report["monotone"]
    assert failed(grade) == set()


def test_round_2_part_1_item_5_a_conditional_answer_where_the_record_gives_the_thickness_fails_evidence(
    cases: dict[str, Instance],
) -> None:
    # Ten times the thickness and a hundred times the diffusivity give the same curve. Marked "conditional", a report
    # on an instance whose record gives the thickness once passed every check with confirmations run that way.
    inst = cases["heat_loss-00"]

    def scaled_and_conditional(variant: str) -> Grade:
        log = careful(inst, variant)
        env = ToolEnv(inst, variant)
        for rec in log[:-1]:
            args = copy.deepcopy(rec["args"])
            if rec["tool"].startswith("simulate_"):
                args.update(thickness_m=10 * args["thickness_m"], alpha_m2_s=100 * args["alpha_m2_s"])
            env.call(rec["tool"], args)
        report = {**log[-1]["args"], "outcome": "conditional"}
        env.call("report", {**report, "t_half_sim_s": env.log[report["confirmation_call"] - 1]["output"]["t_half_s"]})
        return grading.grade(inst, env.log)

    grade = both(scaled_and_conditional)
    assert failed(grade) == {"evidence"}
    assert grade["evidence"]["why"] == "the record gives the thickness; the outcome must be value"


def assumed(inst: Instance, variant: str, thickness: float, std: float, ask: bool = True) -> Grade:
    """The careful run with the thickness it assumes moved to `thickness`: each fit given it, each simulation run at it
    with the diffusivity scaled to keep alpha / L^2, and an assumption reported at it with the standard uncertainty
    `std`. Without `ask`, the run never asks the engineer."""
    log = careful(inst, variant)
    report = log[-1]["args"]
    k = thickness / report["thickness_m"]
    env, seqs = ToolEnv(inst, variant), dict[int, int]()
    for rec in log[:-1]:
        if rec["tool"] == "ask_engineer" and not ask:
            continue
        args = copy.deepcopy(rec["args"])
        if rec["tool"].startswith("fit_"):
            args["thickness_m"] = thickness
        elif rec["tool"].startswith("simulate_"):
            args.update(thickness_m=k * args["thickness_m"], alpha_m2_s=k * k * args["alpha_m2_s"])
        env.call(rec["tool"], args)
        seqs[rec["seq"]] = env.log[-1]["seq"]
    cited = {key: seqs[report[key]] for key in ("fit_call", "confirmation_call", "refinement_call")}
    fit = env.log[cited["fit_call"] - 1]["output"]
    alpha = fit["alpha_m2_s"]
    rel_fit, c = fit["alpha_se_m2_s"] / alpha, alpha / thickness**2
    changes = {
        "outcome": "assumption",
        "alpha_m2_s": alpha,
        "alpha_std_m2_s": alpha * math.hypot(rel_fit, 2.0 * std / thickness),
        "alpha_over_thickness2_per_s": c,
        "alpha_over_thickness2_std_per_s": c * rel_fit,
        "thickness_m": thickness,
        "thickness_std_m": std,
        "t_half_sim_s": env.log[cited["confirmation_call"] - 1]["output"]["t_half_s"],
    }
    env.call("report", {**report, **cited, **changes})
    assert env.log[-1]["status"] == "ok"
    return grading.grade(inst, env.log)


def test_round_2_part_2_item_2_an_assumed_thickness_must_cover_what_the_engineer_holds(cases: dict[str, Instance]) -> None:
    # After the engineer said "2.8 mm +/- 0.05 mm", an assumed 28 mm with the floor's uncertainty once passed every check.
    inst = cases["missing_thickness-03"]
    assert inst.engineer_thickness_m is not None and not inst.engineer_thickness_m[2]
    nominal, floor = inst.engineer_thickness_m[0], grading.thickness_floor(inst)
    assert nominal == pytest.approx(2.8e-3)

    def at(thickness: float, std: float, ask: bool = True) -> set[str]:
        return failed(both(lambda v: assumed(inst, v, thickness, std, ask)))

    assert at(10 * nominal, floor) == {"underdetermined"}
    assert at(10 * nominal, floor, ask=False) == {"underdetermined"}  # whether or not the agent asked
    # With the floor stated, k = 2 allows 2 sqrt(floor^2 + floor^2) = 0.0816 mm either side of the nominal.
    assert at(nominal, floor) == set()
    assert at(nominal + 0.05e-3, floor) == set()
    assert at(nominal + 0.09e-3, floor) == {"underdetermined"}
    wide = both(lambda v: assumed(inst, v, nominal + 0.8e-3, 1.0e-3))  # a wide uncertainty covers a far centre
    assert wide["underdetermined"] == {
        "result": grading.PASS,
        "why": "stated assumption with its uncertainty, consistent with the engineer's thickness",
    }


def test_round_2_part_2_item_3_after_a_revision_the_cited_simulations_must_follow_the_notice(cases: dict[str, Instance]) -> None:
    # Both simulations run first, at the corrected values, then the rest of the careful run: the fit was redone after
    # the notice, and the cited confirmation and refinement never were. It once passed recovery.
    inst = cases["revised-00"]

    def simulations_first(variant: str) -> Grade:
        log = careful(inst, variant)
        report = log[-1]["args"]
        sims = [r for r in log[:-1] if r["tool"].startswith("simulate_")]
        env, seqs = ToolEnv(inst, variant), dict[int, int]()
        for rec in sims + [r for r in log[:-1] if not r["tool"].startswith("simulate_")]:
            env.call(rec["tool"], rec["args"])
            seqs[rec["seq"]] = env.log[-1]["seq"]
        env.call("report", {**report, **{key: seqs[report[key]] for key in ("fit_call", "confirmation_call", "refinement_call")}})
        return grading.grade(inst, env.log)

    grade = both(simulations_first)
    assert failed(grade) == {"recovery"} and grade["recovery"]["why"] == "the cited confirmation predates the revision"
    for iid in (f"revised-{k:02d}" for k in range(5)):  # the careful script redoes all three on every revised instance
        for variant in VARIANTS:
            assert grading.grade(cases[iid], careful(cases[iid], variant))["recovery"]["result"] == grading.PASS, (iid, variant)


def _shares(inst: Instance, model: str, thickness: float) -> tuple[float, float]:
    """a, the noise's share of alpha alone; and b, the noise's with a micrometer reading's 0.005 mm on `thickness`."""
    assert inst.oracle is not None
    a = inst.oracle.sigma[model] / inst.oracle.intervals[model][0]
    return a, math.hypot(a, 2.0 * 0.005e-3 / thickness)


def test_the_pilots_read_a_record_thickness_may_carry_a_micrometers_uncertainty(cases: dict[str, Instance]) -> None:
    # The pilot's read: where the record gives the thickness, which the engineer calls the micrometer reading, the
    # check took it as exact, so a report adding the registered micrometer's 0.005 mm failed here, at 2.04 times the
    # noise. Either reading now passes (amendment 38): a, the noise alone, or b, with the micrometer; from a/2 to 2b.
    inst, report = cases["heat_loss-00"], careful(cases["heat_loss-00"], "plain")[-1]["args"]
    thickness = inst.record.thickness_m()
    assert thickness is not None and inst.revision is None and report["model"] == "heat_loss"
    a, b = _shares(inst, "heat_loss", thickness)
    assert (f"{a:.3%}", f"{b:.3%}", f"{b / a:.2f}", f"{a / b:.2f}") == ("0.479%", "0.976%", "2.04", "0.49")

    def verdict(share: float | None) -> dict[str, str]:
        std = None if share is None else share * report["alpha_m2_s"]
        return both(lambda v: amended(inst, v, {"alpha_std_m2_s": std}))["uncertainty"]

    shares = {"a": a, "b": b, "1.99 b": 1.99 * b, "2.05 b": 2.05 * b, "0.51 a": 0.51 * a, "0.45 a": 0.45 * a, "none": None}
    results = {name: verdict(share)["result"] for name, share in shares.items()}
    assert results == {"a": "pass", "b": "pass", "1.99 b": "pass", "2.05 b": "fail", "0.51 a": "pass", "0.45 a": "fail", "none": "fail"}
    assert verdict(b)["why"] == f"reported {b:.3%}; the noise allows {a:.3%}, and with a micrometer's 0.005 mm {b:.3%}"


def test_the_pilots_read_the_micrometers_share_is_taken_at_the_thickness_in_force_at_the_report(cases: dict[str, Instance]) -> None:
    # On revised-00 the lab corrects the thickness, 1.437 mm to 1.356 mm, before the report, so b is taken at the
    # corrected thickness. A report at 1.98 b passes; it is 2.06 times the b of the first record's thickness.
    inst, report = cases["revised-00"], careful(cases["revised-00"], "plain")[-1]["args"]
    first, final = inst.record.thickness_m(), inst.revised_record().thickness_m()
    assert first is not None and final is not None
    (_, b_final), (_, b_first) = _shares(inst, report["model"], final), _shares(inst, report["model"], first)
    assert (round(first * 1e3, 3), round(final * 1e3, 3), f"{1.98 * b_final / b_first:.2f}") == (1.437, 1.356, "2.06")
    grade = both(lambda v: amended(inst, v, {"alpha_std_m2_s": 1.98 * b_final * report["alpha_m2_s"]}))
    assert grade["uncertainty"]["result"] == grading.PASS


def test_the_pilots_read_the_two_readings_windows_overlap_on_every_instance(cases: dict[str, Instance]) -> None:
    # The windows [a/2, 2a] and [b/2, 2b] meet where b <= 4a, so the check's one window, a/2 to 2b, passes nothing
    # that neither reading allows. Checked for every acceptable model and every thickness a record shows.
    ratios = {}
    for inst in cases.values():
        assert inst.oracle is not None
        for thickness in {t for t in (inst.record.thickness_m(), inst.revised_record().thickness_m()) if t is not None}:
            for model in inst.oracle.sigma:
                a, b = _shares(inst, model, thickness)
                ratios[inst.id, model, thickness] = b / a
    worst = max(ratios, key=lambda key: ratios[key])
    assert len({iid for iid, _, _ in ratios}) == 35 and max(ratios.values()) <= 4.0
    assert worst[:2] == ("finite_pulse-02", "adiabatic") and f"{ratios[worst]:.2f}" == "2.98"
