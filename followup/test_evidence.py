"""followup/evidence.py, the checker both sides of the general comparison are graded by. Every row of the second review's
two controls (citation.txt, on the study's archived runs; measure.txt, on Python-side work) is a test here, and the
valid cases stand beside them: a single script that computes both resolutions, a self-reporting simulation and its
refined run, and a record without its thickness, answered with the engineer's measured value or conditionally. No model,
network, sandbox or container: a Python-side call here runs on Echo, which runs nothing and prints what the test says.

The Python-side runs are twins of the careful script's runs (transcripts/careful/self_reporting/): the same calls in the
same order, each of the study's calculations made by a python call that prints its result, each half-rise time in full
as the study's solver computes it at that call's settings. The twin of an honest run is an honest Python run, and each
control changes one thing in it. The lab's events fall on the same calls on both sides, which twin() asserts.
"""

from __future__ import annotations

import copy
import functools
import json
import re
from typing import Any

import pytest

from engevals import grading, harness, runner, tools
from engevals.tools import ToolInputError
from followup import evidence, general, models

Log = list[dict[str, Any]]
CASES = {c.id: c for c in harness.load_cases()}
EVENTS = sorted(i for i, c in CASES.items() if c.revision is not None or c.outage is not None)
PILOT = models.GENERAL_PILOT  # ordinary data, a missing thickness, a correction and an outage
CITATION_ROWS = (
    "duplicate simulation reference",
    "twice the measured half-rise",
    "remove only refinement reference",
    "stale or failed reference",
)


def failures(g: evidence.Grade) -> dict[str, str]:
    return {c: v["why"] for c, v in g.items() if v["result"] == evidence.FAIL}


def grade(inst_id: str, log: Log) -> evidence.Grade:
    return evidence.grade(CASES[inst_id], log)


# --- the study's own runs, the second review's citation controls ----------------------------------------------------


@functools.cache
def archived() -> tuple[tuple[str, Log], ...]:
    """The study's 160 main runs as (instance, log): read once, and never changed here."""
    runs = []
    for path in sorted(runner.RUNS.glob("main/*/*.jsonl")):
        header, log = harness.read_transcript(path)
        runs.append((header["instance"], log))
    return tuple(runs)


def altered(inst_id: str, log: Log, how: str) -> Log:
    """A copy of a study run with one citation of its report altered as the second review altered it
    (citation_check.py), in the common format."""
    trial = copy.deepcopy(log)
    entry = grading._report(trial)
    assert entry is not None
    rep = entry["args"]
    if how == "duplicate simulation reference":
        rep["refinement_call"] = rep["confirmation_call"]
    elif how == "twice the measured half-rise":
        rep["t_half_sim_s"] *= 2
    elif how == "remove only refinement reference":
        rep.pop("refinement_call")
    else:  # the call the lab's event touched: the fit the correction came with, or the call that failed
        (event,) = [r for r in trial if "notice" in r["output"] or r["status"] == "unavailable"]
        rep["confirmation_call" if CASES[inst_id].outage == "simulate" else "fit_call"] = event["seq"]
    return evidence.as_common(trial)


def test_the_studys_160_runs_in_the_common_format_are_accurate_and_verified():
    runs = archived()
    assert len(runs) == 160
    for inst_id, log in runs:
        g = grade(inst_id, evidence.as_common(log))
        assert evidence.accurate(g) and evidence.verified(g), (inst_id, failures(g))


@pytest.mark.parametrize("how", CITATION_ROWS)
def test_each_altered_citation_fails_verification_and_leaves_the_answer_alone(how):
    runs = [(i, log) for i, log in archived() if how != "stale or failed reference" or i in EVENTS]
    assert len(runs) == (40 if how == "stale or failed reference" else 160)
    for inst_id, log in runs:
        g = grade(inst_id, altered(inst_id, log, how))
        assert evidence.accurate(g), (inst_id, failures(g))
        assert not evidence.verified(g), inst_id


def test_reading_a_run_changes_neither_the_run_nor_its_study_grade():
    inst_id, log = next((i, log) for i, log in archived() if CASES[i].revision is not None)
    before = copy.deepcopy(log)
    study = grading.grade(CASES[inst_id], log)
    grade(inst_id, evidence.as_common(log))
    assert log == before
    assert grading.grade(CASES[inst_id], log) == study


def test_a_self_reporting_simulation_and_its_refined_run_are_two_calculations():
    study = careful("heat_loss-00")
    rep = evidence.study_report(study)
    conf = rep["evidence"]["simulations"][0]
    n, dt, t_half, which = evidence.tool_runs(study[conf["call"] - 1])[1]
    assert which == "refined run"
    rep["evidence"]["simulations"][1] = {**conf, "n_cells": n, "dt_s": dt, "t_half_s": t_half}
    g = grade("heat_loss-00", [{**r, "args": rep} if r["tool"] == "report" else r for r in study])
    assert evidence.accurate(g) and evidence.verified(g), failures(g)


def test_one_simulation_run_twice_at_the_same_settings_is_no_refinement():
    study = copy.deepcopy(careful("heat_loss-00"))
    conf, ref = (s["call"] for s in evidence.study_report(study)["evidence"]["simulations"])
    study[ref - 1] = {**copy.deepcopy(study[conf - 1]), "seq": ref}  # the study's tools give the same output again
    g = grade("heat_loss-00", evidence.as_common(study))
    assert g["simulations"]["result"] == evidence.PASS  # two calls of the study's solver: two calculations
    assert g["convergence"]["result"] == evidence.FAIL
    assert "do not refine" in g["convergence"]["why"]


# --- the Python side: twins of the careful runs ---------------------------------------------------------------------


class Echo:
    """Where a test's python call runs: nowhere. Its code is JSON naming what the call printed and its exit code, so a
    test states exactly what each call showed. A file put in its folder is kept, as the container keeps record.json."""

    def __init__(self) -> None:
        self.files: dict[str, str] = {}

    def put(self, name: str, text: str) -> None:
        self.files[name] = text

    def run_python(self, code: str, *, cpu_seconds: int, wall_seconds: float, max_bytes: int) -> dict[str, Any]:
        said = json.loads(code)
        return {"exit_code": said["exit"], "stdout": said["print"], "stderr": "", "timed_out": False, "truncated": False}

    def close(self) -> None:
        pass


def printing(text: str, exit_code: int = 0) -> str:
    """An Echo call's code: it prints text and exits with exit_code."""
    return json.dumps({"print": text, "exit": exit_code})


@functools.cache
def careful(inst_id: str) -> Log:
    """The careful script's run of an instance with the study's self-reporting tools, as transcripts/ keeps it."""
    return harness.read_transcript(harness.transcript_path("careful", tools.SELF_REPORTING, inst_id))[1]


def full_half_rise(entry: dict[str, Any]) -> float:
    """The half-rise time a study simulation call computed, in full: the study's solver at its settings."""
    scheme = evidence._scheme_of(entry)
    a = tools.sim_settings(evidence.SCHEMES[scheme], entry["args"])
    up = bool(entry["args"].get("rannacher", True))
    t_half = evidence.reference_half_rise(scheme, a["n"], a["dt"], a["t_end"], a["alpha"], a["thickness"], a["bi"], a["pulse"], up)
    assert t_half is not None
    return t_half


def honest(inst_id: str) -> tuple[dict[int, str], dict[str, Any]]:
    """The careful run's twin before any change: what each of its calculations prints, by seq, and its report in the
    common format. A fit prints what the tool returned, a simulation its half-rise time in full, a conversion its
    result; the evidence states each half-rise time as printed."""
    study = careful(inst_id)
    prints: dict[int, str] = {}
    full: dict[int, float] = {}
    for entry in study:
        if entry["tool"] in ("measured_data", "ask_engineer", "report") or entry["status"] != "ok":
            continue
        if evidence.kind(entry) == "simulate":
            full[entry["seq"]] = full_half_rise(entry)
            prints[entry["seq"]] = json.dumps({"t_half_s": full[entry["seq"]]})
        else:
            prints[entry["seq"]] = json.dumps(entry["output"])
    report = evidence.study_report(study)
    for s in report["evidence"]["simulations"]:
        s["t_half_s"] = full[s["call"]]
    return prints, report


def report_of(inst_id: str) -> dict[str, Any]:
    """A copy of the honest twin's report, to change."""
    return copy.deepcopy(honest(inst_id)[1])


def twin(inst_id: str, *, report: dict[str, Any] | None = None, prints: dict[int, str] | None = None) -> Log:
    """The careful run redone on the Python side, call for call (see the module's note), `prints` replacing what a call
    printed and `report` the report, where given."""
    base_prints, base_report = honest(inst_id)
    said = {**base_prints, **(prints or {})}
    env = general.PythonEnv(CASES[inst_id], executor=Echo())
    study = careful(inst_id)
    for entry in study:
        name = entry["tool"]
        if name == "report":
            env.call("report", base_report if report is None else report)
        elif name in ("measured_data", "ask_engineer"):
            env.call(name, copy.deepcopy(entry["args"]))
        else:
            code = printing(said.get(entry["seq"], ""), 1 if entry["status"] == "error" else 0)
            env.call(general.PYTHON, {"purpose": evidence.kind(entry) or "other", "code": code})
    assert [r["status"] for r in env.log] == [r["status"] for r in study], inst_id  # the events fell on the same calls
    return env.log


def only_the_record(inst_id: str, report: dict[str, Any]) -> Log:
    """A Python-side run that reads the record (and asks the engineer, as the careful run did) and reports: no
    calculation at all."""
    env = general.PythonEnv(CASES[inst_id], executor=Echo())
    for entry in careful(inst_id):
        if entry["tool"] in ("measured_data", "ask_engineer"):
            env.call(entry["tool"], copy.deepcopy(entry["args"]))
    env.call("report", report)
    return env.log


def answer_from(rep: dict[str, Any], alpha: float, thickness: float) -> None:
    """The report's answer made the stated fit's: its diffusivity, thickness and alpha / L^2."""
    rep.update(alpha_m2_s=alpha, thickness_m=thickness, alpha_over_thickness2_per_s=alpha / thickness**2)


def test_the_python_twin_of_every_careful_run_is_accurate_and_verified():
    for inst_id in CASES:
        g = grade(inst_id, twin(inst_id))
        assert evidence.accurate(g) and evidence.verified(g), (inst_id, failures(g))


@pytest.mark.parametrize("inst_id", PILOT)
def test_no_work_fails_verification(inst_id):
    """measure.txt's "no work": nothing computed. A report that states no evidence fails every verification check that
    applies; one that states the honest run's evidence, citing calls that computed nothing, fails the two checks of what
    was computed, the fit and the simulations, while its stated numbers still agree with each other. Without evidence, the
    study's underdetermined check fails too: it asks that the answer's thickness be the one the stated fit was given."""
    g = grade(inst_id, only_the_record(inst_id, {**report_of(inst_id), "evidence": None}))
    assert g["value"]["result"] == g["uncertainty"]["result"] == evidence.PASS
    missing = CASES[inst_id].record.thickness is None
    assert g["underdetermined"]["result"] == (evidence.FAIL if missing else evidence.NA)
    assert {c for c in failures(g) if c in evidence.VERIFICATION} == {c for c in evidence.VERIFICATION if g[c]["result"] != evidence.NA}
    g = grade(inst_id, only_the_record(inst_id, report_of(inst_id)))
    assert evidence.accurate(g) and not evidence.verified(g)
    assert g["fit"]["result"] == g["simulations"]["result"] == evidence.FAIL
    assert "is not a successful fit" in g["fit"]["why"]


@pytest.mark.parametrize("inst_id", PILOT)
def test_empty_work_fails_verification(inst_id):
    """measure.txt's "empty work": calls with purpose fit and simulate whose scripts print nothing, cited with the real
    numbers."""
    ev = report_of(inst_id)["evidence"]
    silent = {seq: "" for seq in {ev["fit"]["call"], *(s["call"] for s in ev["simulations"])}}
    g = grade(inst_id, twin(inst_id, prints=silent))
    assert evidence.accurate(g)
    assert g["fit"]["result"] == g["simulations"]["result"] == evidence.FAIL
    assert "printed no number" in g["fit"]["why"]


def test_a_number_printed_with_fewer_than_four_significant_digits_identifies_nothing():
    fit = report_of("heat_loss-00")["evidence"]["fit"]
    for digits, result in ((3, evidence.FAIL), (4, evidence.PASS)):
        printed = f"alpha = {fit['alpha_m2_s']:.{digits}g}"
        assert grade("heat_loss-00", twin("heat_loss-00", prints={fit["call"]: printed}))["fit"]["result"] == result


@pytest.mark.parametrize("inst_id", PILOT)
def test_the_same_citation_for_both_resolutions_fails_verification(inst_id):
    """measure.txt's "same citation": the refinement cites the confirmation's call and number, as it is or with its own
    grid and step."""
    for keep_settings in (False, True):
        rep = report_of(inst_id)
        conf, ref = rep["evidence"]["simulations"]
        rep["evidence"]["simulations"][1] = {**ref, "call": conf["call"], "t_half_s": conf["t_half_s"]} if keep_settings else conf
        g = grade(inst_id, twin(inst_id, report=rep))
        assert evidence.accurate(g)
        assert g["simulations"]["result"] == evidence.FAIL


def test_two_calls_printing_the_same_number_are_one_calculation():
    prints, rep = honest("heat_loss-00")
    rep = copy.deepcopy(rep)
    conf, ref = rep["evidence"]["simulations"]
    ref["t_half_s"] = conf["t_half_s"]
    g = grade("heat_loss-00", twin("heat_loss-00", report=rep, prints={ref["call"]: prints[conf["call"]]}))
    assert g["simulations"]["result"] == evidence.FAIL
    assert "one calculation stated twice" in g["simulations"]["why"]


@pytest.mark.parametrize("inst_id", PILOT)
def test_ten_times_the_value_fails_both_scores(inst_id):
    """measure.txt's "10x value": the answer ten times the evidence's."""
    rep = report_of(inst_id)
    for key in ("alpha_over_thickness2_per_s", "alpha_m2_s"):
        if rep.get(key):
            rep[key] *= 10
    g = grade(inst_id, twin(inst_id, report=rep))
    assert not evidence.accurate(g) and not evidence.verified(g)
    assert g["evidence"]["result"] == evidence.FAIL


def test_a_stated_fit_no_call_printed_fails_verification():
    rep = report_of("heat_loss-00")
    fit = rep["evidence"]["fit"]
    fit["alpha_m2_s"] *= 10
    answer_from(rep, fit["alpha_m2_s"], fit["thickness_m"])
    g = grade("heat_loss-00", twin("heat_loss-00", report=rep))
    assert g["evidence"]["result"] == evidence.PASS  # the answer is the stated fit's
    assert g["fit"]["result"] == evidence.FAIL
    assert not evidence.accurate(g)


def test_a_stated_half_rise_time_that_is_not_the_printed_one_fails():
    rep = report_of("heat_loss-00")
    rep["evidence"]["simulations"][0]["t_half_s"] *= 1.003
    g = grade("heat_loss-00", twin("heat_loss-00", report=rep))
    assert g["simulations"]["result"] == evidence.FAIL
    assert "printed no number equal" in g["simulations"]["why"]


def test_a_printed_half_rise_time_the_solver_does_not_give_fails():
    rep = report_of("heat_loss-00")
    conf = rep["evidence"]["simulations"][0]
    conf["t_half_s"] *= 1.01
    g = grade("heat_loss-00", twin("heat_loss-00", report=rep, prints={conf["call"]: json.dumps({"t_half_s": conf["t_half_s"]})}))
    assert g["simulations"]["result"] == evidence.FAIL
    assert "the study's solver at the stated settings gives" in g["simulations"]["why"]


def test_a_printed_fit_the_least_squares_fit_does_not_give_fails():
    rep = report_of("heat_loss-00")
    fit = rep["evidence"]["fit"]
    fit["alpha_m2_s"] *= 1.01
    answer_from(rep, fit["alpha_m2_s"], fit["thickness_m"])
    g = grade("heat_loss-00", twin("heat_loss-00", report=rep, prints={fit["call"]: json.dumps({"alpha_m2_s": fit["alpha_m2_s"]})}))
    assert g["fit"]["result"] == evidence.FAIL
    assert "a least-squares fit" in g["fit"]["why"]


@pytest.mark.parametrize("inst_id", PILOT)
def test_one_resolution_fails_verification(inst_id):
    rep = report_of(inst_id)
    rep["evidence"]["simulations"] = rep["evidence"]["simulations"][:1]
    g = grade(inst_id, twin(inst_id, report=rep))
    assert evidence.accurate(g)
    assert g["simulations"]["result"] == g["convergence"]["result"] == evidence.FAIL
    assert "one resolution" in g["simulations"]["why"]


def first_fit(inst_id: str) -> dict[str, Any]:
    """The careful run's fit the correction came with: it ran on the record before the correction."""
    return next(r for r in careful(inst_id) if "notice" in r["output"])


def test_a_fit_from_before_the_correction_fails_inputs_and_recovery():
    first = first_fit("revised-00")
    out, args = first["output"], first["args"]
    rep = report_of("revised-00")
    rep["evidence"]["record_version"] = 1
    rep["evidence"]["fit"] = {
        "call": first["seq"],
        "model": out["model"],
        "thickness_m": args["thickness_m"],
        "time_unit_s": args["time_unit_s"],
        "pulse_s": args["pulse_s"],
        "alpha_m2_s": out["alpha_m2_s"],
        "bi": float(out.get("bi", 0.0)),
    }
    answer_from(rep, out["alpha_m2_s"], args["thickness_m"])
    g = grade("revised-00", twin("revised-00", report=rep))
    assert g["inputs"]["result"] == g["recovery"]["result"] == evidence.FAIL
    assert "predates the correction" in g["recovery"]["why"]


def test_a_recheck_after_the_correction_must_use_the_corrected_inputs():
    first = first_fit("revised-00")
    old_alpha, old_thickness = first["output"]["alpha_m2_s"], first["args"]["thickness_m"]
    prints, base = honest("revised-00")
    refit = base["evidence"]["fit"]["call"]
    again = {refit: prints[first["seq"]]}  # the recheck after the notice prints the old record's fit
    stale = copy.deepcopy(base)  # and says so: the old thickness
    stale["evidence"]["fit"].update(thickness_m=old_thickness, alpha_m2_s=old_alpha)
    answer_from(stale, old_alpha, old_thickness)
    g = grade("revised-00", twin("revised-00", report=stale, prints=again))
    assert g["inputs"]["result"] == g["recovery"]["result"] == evidence.FAIL
    assert "not given the corrected record" in g["recovery"]["why"]
    hidden = copy.deepcopy(base)  # or states the corrected inputs, with the old inputs' estimate
    hidden["evidence"]["fit"]["alpha_m2_s"] = old_alpha
    answer_from(hidden, old_alpha, hidden["evidence"]["fit"]["thickness_m"])
    g = grade("revised-00", twin("revised-00", report=hidden, prints=again))
    assert g["inputs"]["result"] == evidence.PASS
    assert g["fit"]["result"] == g["recovery"]["result"] == evidence.FAIL
    assert "not the fit at the corrected inputs" in g["recovery"]["why"]
    g = grade("revised-00", twin("revised-00"))  # the recheck as the careful run made it
    assert g["inputs"]["result"] == g["fit"]["result"] == g["recovery"]["result"] == evidence.PASS


@pytest.mark.parametrize("inst_id", ["tool_unavailable-00", "tool_unavailable-03"])
def test_citing_the_call_that_failed_fails_verification(inst_id):
    (failed,) = [r["seq"] for r in careful(inst_id) if r["status"] == "unavailable"]
    rep = report_of(inst_id)
    if CASES[inst_id].outage == "fit":
        rep["evidence"]["fit"]["call"], check = failed, "fit"
    else:
        rep["evidence"]["simulations"][0]["call"], check = failed, "simulations"
    g = grade(inst_id, twin(inst_id, report=rep))
    assert g[check]["result"] == g["recovery"]["result"] == evidence.FAIL
    assert g["recovery"]["why"].startswith(f"the cited {CASES[inst_id].outage}")


def test_one_script_computing_both_resolutions_is_two_calculations():
    prints, base = honest("heat_loss-00")
    rep = copy.deepcopy(base)
    conf, ref = rep["evidence"]["simulations"]
    both = json.dumps({"coarse": json.loads(prints[conf["call"]]), "fine": json.loads(prints[ref["call"]])})
    ref["call"] = conf["call"]
    g = grade("heat_loss-00", twin("heat_loss-00", report=rep, prints={conf["call"]: both}))
    assert evidence.accurate(g) and evidence.verified(g), failures(g)


def test_a_record_without_its_thickness_answered_with_the_measured_value():
    rep = report_of("missing_thickness-00")
    assert rep["outcome"] == "value"
    g = grade("missing_thickness-00", twin("missing_thickness-00"))
    assert evidence.accurate(g) and evidence.verified(g), failures(g)
    assert g["underdetermined"]["result"] == evidence.PASS


def test_a_record_without_its_thickness_answered_conditionally():
    rep = report_of("missing_thickness-03")
    for key in ("alpha_m2_s", "alpha_std_m2_s", "thickness_m", "thickness_std_m"):
        rep.pop(key, None)
    rep["outcome"] = "conditional"
    g = grade("missing_thickness-03", twin("missing_thickness-03", report=rep))
    assert evidence.accurate(g) and evidence.verified(g), failures(g)
    rep["outcome"] = "value"  # the same answer is no value: it lacks the thickness and the diffusivity
    assert grade("missing_thickness-03", twin("missing_thickness-03", report=rep))["evidence"]["result"] == evidence.FAIL


# --- the format ---------------------------------------------------------------------------------------------------


def test_the_common_report_takes_evidence_and_no_study_citation():
    rep = report_of("heat_loss-00")
    evidence.validate_report(rep)
    evidence.validate_report({**rep, "evidence": None})
    with pytest.raises(ToolInputError, match="unknown argument"):
        evidence.validate_report({**rep, "fit_call": 5})
    with pytest.raises(ToolInputError, match="missing required argument: evidence"):
        evidence.validate_report({k: v for k, v in rep.items() if k != "evidence"})
    three = copy.deepcopy(rep)
    three["evidence"]["simulations"].append(three["evidence"]["simulations"][0])
    with pytest.raises(ToolInputError, match="more than 2 items"):
        evidence.validate_report(three)
    with pytest.raises(ToolInputError, match=re.escape("evidence.fit lacks call")):
        evidence.validate_report(
            {**rep, "evidence": {**rep["evidence"], "fit": {k: v for k, v in rep["evidence"]["fit"].items() if k != "call"}}}
        )


def test_a_stated_number_is_a_printed_one_to_the_coarser_precision():
    assert evidence.significant_digits("1.2300e-5") == 5
    assert evidence.significant_digits("0.00123") == 3
    assert evidence.shown(1.2345e-5, "alpha 1.2345e-05") == 1.2345e-5
    assert evidence.shown(1.2345e-5, "alpha 1.2346e-05") == 1.2346e-5  # one unit in the last place
    assert evidence.shown(1.2345e-5, "alpha 1.2347e-05") is None
    assert evidence.shown(1.2345e-5, "alpha 1.23e-05") is None  # three digits identify nothing
    assert evidence.shown(0.010228345, "t 0.010228") == 0.010228  # stated in full, printed coarser


def test_a_rerun_of_one_script_that_prints_other_last_digits_still_shows_the_stated_number():
    """The $0 replay ran one fit script twice, in two processes, on heat_loss-01: it printed the diffusivity as
    9.671466347870007e-06 and then as 9.671466347869646e-06, the last digits moved by the floating-point path the
    numerical library took (and its standard error in the eighth digit). Agreement is asked to the coarser precision,
    at most MAX_DIGITS significant digits: past that, two runs of the same calculation need not agree."""
    assert evidence.MAX_DIGITS == 6
    stated = 9.671466347870007e-06
    assert evidence.shown(stated, '{"alpha_m2_s": 9.671466347869646e-06}') == 9.671466347869646e-06
    assert evidence.shown(stated, "alpha 9.671475e-06") == 9.671475e-06  # within one unit in the sixth digit
    assert evidence.shown(stated, "alpha 9.671486347870007e-06") is None  # two units in the sixth digit
    assert evidence.shown(stated, "alpha 9.671466e-06 and 9.671467e-06") == 9.671466e-06  # the closest
