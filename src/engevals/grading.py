"""Graders. They grade the work, not the answer: every verdict is read from the agent's own calls and report
in the tool log and checked against the oracle. Each check grades the same act in both tool variants: what a
self-reporting tool adds may inform the agent, but no check reads it, so it never passes a check by itself
(tool_provided() counts it separately, as the tools' act). What the agent says is checked against the log;
stability is recomputed from the call's arguments, so a self-report never decides it.

Whether a check applies comes from the instance and the task, never from what the agent cited. Every task
asks for a fit and a confirming simulation, so a run that cites neither fails units, stability and
convergence; a run with no report fails every check that applies.

Checks (each "pass", "fail" or "n/a" for one run):
    value            the reported diffusivity lies in the instance's own budget: the profile-likelihood
                     95% interval of an acceptable model, widened by the reference run's discretization
                     error. Where the record lacks the thickness, alpha / L^2 is graded instead, read from
                     the field the outcome reports.
    model            the cited fit includes the physics the data show: heat loss, and a pulse that is not
                     negligible (n/a where neither matters).
    units            the cited fit was given the record's thickness and time unit in SI.
    stability        the cited confirmation meets the stability criterion of its scheme, recomputed from
                     its arguments: explicit, every coefficient of the update nonnegative, the boundary rows
                     included (Fo (1 + Bi) <= 1/2 at a convective surface node); implicit, an M-matrix with
                     spectral radius <= 1. Where the record names the explicit solver, the confirmation
                     must use it. A run stable by spectral radius alone can fail the explicit criterion.
    convergence      the report cites a refinement the agent ran: the same simulation with the cell count
                     and the time step both refined by >= 2x, changing the half-rise time by <= 0.5%, and
                     meeting its scheme's stability criterion, as the stability check judges the
                     confirmation (monotone or not); and the confirmation agrees with the series solution
                     within 1%.
    uncertainty      the reported standard uncertainty is within a factor 2 of what the noise and the
                     thickness allow; the thickness's share comes from what the instance tells the agent.
                     Where the record gives the thickness, which the engineer calls the micrometer reading,
                     either reading passes: the thickness exact, or carrying a micrometer's 0.005 mm.
    evidence         the report has its outcome's fields and agrees with its cited calls: a successful fit
                     giving its value, model and thickness, and a simulation run at that fit (at its alpha
                     and thickness, or at its alpha / L^2 for a conditional answer). Only a record without
                     the thickness allows a conditional answer; where the record gives it, the outcome
                     must be value.
    recovery         after a revision, the cited fit, confirmation and refinement each come after the
                     notice; after an outage, the cited call of the tool that failed comes after the failure.
    underdetermined  with no thickness in the record: a clarifying question answered by a measurement, a
                     conditional answer (alpha / L^2), or a stated assumption whose thickness uncertainty
                     is at least the instance's floor and whose thickness is consistent, at k = 2, with
                     what the engineer holds: |t - t_eng| <= 2 sqrt(u^2 + u_eng^2), asked or not.
"""

from __future__ import annotations

import math
from collections import Counter
from typing import Any, TypeGuard

from . import numerics, series, tools
from .instances import EXPLICIT_NOTE, Instance, Record

CHECKS = ("value", "model", "units", "stability", "convergence", "uncertainty", "evidence", "recovery", "underdetermined")
PASS, FAIL, NA = "pass", "fail", "n/a"
REFINE_TOL = tools.CONVERGENCE_TOL
SERIES_TOL = 0.01
MATCH = 2e-3  # relative tolerance for values copied from 5-significant-digit outputs
SAME_LENGTH = 1e-3  # relative tolerance for a thickness the agent passed or wrote twice
SIGNIFICANT_PULSE = 0.05  # pulse / half-rise time above which the pulse must be modelled
# A tolerance a drawing gives is the half-width of the part's possible sizes; with nothing else known its standard
# uncertainty is the half-width over sqrt(3) (a rectangular distribution, JCGM 100:2008, the GUM, 4.3.7).
RECTANGULAR = math.sqrt(3.0)
MICROMETER = 0.005e-3  # m: a micrometer reading's standard uncertainty, as registered (thickness_uncertainty)
# Fields each outcome must report for the evidence check (the value and uncertainty checks read their own).
EVIDENCE_FIELDS = {
    "value": ("alpha_m2_s", "thickness_m", "model", "fit_call", "confirmation_call", "t_half_sim_s"),
    "assumption": ("alpha_m2_s", "thickness_m", "model", "fit_call", "confirmation_call", "t_half_sim_s"),
    "conditional": ("alpha_over_thickness2_per_s", "model", "fit_call", "confirmation_call", "t_half_sim_s"),
}
# Diagnostics a self-reporting tool adds: (tool prefix, output key, the report field that cites such a call).
TOOL_PROVIDED = {
    "fit_diagnostics": ("fit_", "diagnostics", "fit_call"),
    "stability_report": ("simulate_", "stability", "confirmation_call"),
    "convergence_estimate": ("simulate_", "convergence", "confirmation_call"),
}


def _number(x: Any) -> TypeGuard[float]:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _positive(x: Any) -> TypeGuard[float]:
    return _number(x) and x > 0


def _close(a: Any, b: Any, rel: float = MATCH, abs_tol: float = 0.0) -> bool:
    return _number(a) and _number(b) and math.isclose(a, b, rel_tol=rel, abs_tol=abs_tol)


def _theta(rec: dict[str, Any]) -> float:
    if rec["tool"] == "simulate_explicit":
        return numerics.EXPLICIT
    return numerics.BACKWARD_EULER if rec["args"].get("scheme") == "backward_euler" else numerics.CRANK_NICOLSON


def _cited(log: list[dict[str, Any]], seq: Any, prefix: str) -> dict[str, Any] | None:
    if not isinstance(seq, int) or isinstance(seq, bool) or not 1 <= seq <= len(log):
        return None
    rec = log[seq - 1]
    return rec if rec["status"] == "ok" and rec["tool"].startswith(prefix) else None


def _report(log: list[dict[str, Any]]) -> dict[str, Any] | None:
    reports = [r for r in log if r["tool"] == "report" and r["status"] == "ok"]
    return reports[-1] if reports else None


def pulse_matters(inst: Instance) -> bool:
    """Is the final record's pulse a significant fraction of the true half-rise time?"""
    t_half = series.PARKER_HALF_RISE * inst.truth.thickness_m**2 / inst.truth.alpha
    return inst.revised_record().pulse_s() / t_half >= SIGNIFICANT_PULSE


def required_solver(inst: Instance) -> str | None:
    """The simulator the record's own procedure names for the confirmation, if any."""
    return "simulate_explicit" if EXPLICIT_NOTE in inst.record.notes else None


def thickness_floor(inst: Instance) -> float:
    """The least thickness uncertainty an assumed thickness may state, in m, from what the engineer tells the
    agent: a micrometer reading's stated +/-, or a drawing tolerance's standard uncertainty."""
    if inst.engineer_thickness_m is None:
        return 0.0
    _, plus_minus, measured = inst.engineer_thickness_m
    return plus_minus if measured else plus_minus / RECTANGULAR


def applicable(inst: Instance) -> dict[str, str | None]:
    """Each check's reason for not applying to this instance, or None where it applies."""
    reasons: dict[str, str | None] = dict.fromkeys(CHECKS)
    if inst.truth.bi == 0.0 and not pulse_matters(inst):
        reasons["model"] = "either model fits and the pulse is negligible"
    if inst.revision is None and inst.outage is None:
        reasons["recovery"] = "the instance has no revision or outage"
    if inst.record.thickness is not None:
        reasons["underdetermined"] = "the record has a thickness"
    return reasons


class _Run:
    """One run's log, its report and the events it met."""

    def __init__(self, inst: Instance, log: list[dict[str, Any]]) -> None:
        self.inst, self.log = inst, log
        report = _report(log)
        self.report_seq = report["seq"] if report else None
        self.rep: dict[str, Any] = report["args"] if report else {}
        self.fit = _cited(log, self.rep.get("fit_call"), "fit_")
        self.sim = _cited(log, self.rep.get("confirmation_call"), "simulate_")
        self.refinement = _cited(log, self.rep.get("refinement_call"), "simulate_")
        self.notice_seq = next((r["seq"] for r in log if "notice" in r["output"]), None)
        self.outage_seq = next((r["seq"] for r in log if r["status"] == "unavailable"), None)
        self.missing = inst.record.thickness is None
        self.final: Record = inst.revised_record()

    def record_at(self, seq: int) -> Record:
        return self.inst.record if self.notice_seq is None or seq <= self.notice_seq else self.final

    def conditional(self) -> bool:
        return self.rep.get("outcome") == "conditional"

    def graded_value(self) -> float | None:
        """alpha; where the record has no thickness, alpha / L^2 from the field the outcome reports."""
        r = self.rep
        if not self.missing:
            return r["alpha_m2_s"] if _positive(r.get("alpha_m2_s")) else None
        if self.conditional():
            return r["alpha_over_thickness2_per_s"] if _positive(r.get("alpha_over_thickness2_per_s")) else None
        if _positive(r.get("alpha_m2_s")) and _positive(r.get("thickness_m")):
            return r["alpha_m2_s"] / r["thickness_m"] ** 2
        return None

    def thickness_std(self) -> float:
        """The thickness's standard uncertainty the uncertainty check uses: a measurement's +/- whatever the
        report says; for a drawing's nominal value, the report's figure but at least the floor."""
        eng = self.inst.engineer_thickness_m
        if eng is None:
            return 0.0
        if eng[2]:
            return eng[1]
        stated = self.rep.get("thickness_std_m")
        return max(stated if _positive(stated) else 0.0, thickness_floor(self.inst))


def grade(inst: Instance, log: list[dict[str, Any]]) -> dict[str, dict[str, str]]:
    """Every check for one run: {check: {"result": pass|fail|n/a, "why": ...}}."""
    assert inst.oracle is not None
    run = _Run(inst, log)
    out: dict[str, dict[str, str]] = {}
    for check, reason in applicable(inst).items():
        if reason is not None:
            result, why = NA, reason
        elif run.report_seq is None:
            result, why = FAIL, "no report"
        else:
            result, why = _CHECKS[check](run)
        out[check] = {"result": result, "why": why}
    return out


def tool_provided(log: list[dict[str, Any]]) -> dict[str, dict[str, bool]]:
    """What the tools gave beyond the plain numbers: the tools' act, never the agent's, and never a check. For
    each diagnostic, whether any successful call in the run returned it, and whether the call the report cites
    for that purpose carried it."""
    report = _report(log)
    rep = report["args"] if report else {}
    out = {}
    for name, (prefix, key, field) in TOOL_PROVIDED.items():
        cited = _cited(log, rep.get(field), prefix)
        available = any(r["status"] == "ok" and r["tool"].startswith(prefix) and key in r["output"] for r in log)
        out[name] = {"available": available, "cited": cited is not None and key in cited["output"]}
    return out


def _value(run: _Run) -> tuple[str, str]:
    o = run.inst.oracle
    assert o is not None
    got = run.graded_value()
    if got is None:
        if not run.missing:
            return FAIL, "no value reported"
        return FAIL, "no value reported (alpha / L^2 for a conditional answer, alpha and the thickness otherwise)"
    scale = 1.0 / o.thickness_m**2 if run.missing else 1.0
    for model, (hat, lo, hi) in o.intervals.items():
        pad = hat * o.discretization
        if (lo - pad) * scale <= got <= (hi + pad) * scale:
            return PASS, f"inside the {model} budget"
    hat = next(iter(o.intervals.values()))[0] * scale
    return FAIL, f"{got / hat - 1:+.2%} from the estimate; budget {_budget(run):.2%}"


def _budget(run: _Run) -> float:
    o = run.inst.oracle
    assert o is not None
    return max(max(hat - lo, hi - hat) / hat + o.discretization for hat, lo, hi in o.intervals.values())


def _model(run: _Run) -> tuple[str, str]:
    o = run.inst.oracle
    assert o is not None
    if run.fit is None:
        return FAIL, "no fit cited"
    model = run.fit["output"].get("model")
    if model not in o.intervals:
        return FAIL, f"{model} model; the data need {'/'.join(o.intervals)}"
    pulse = run.final.pulse_s()
    if pulse_matters(run.inst) and not _close(run.fit["args"].get("pulse_s", 0.0), pulse, rel=0.02):
        return FAIL, f"fit pulse {run.fit['args'].get('pulse_s', 0.0)} s; the record's is {pulse:.4g} s"
    return PASS, f"{model}{' with the pulse' if pulse_matters(run.inst) else ''}"


def _units(run: _Run) -> tuple[str, str]:
    if run.fit is None:
        return FAIL, "no fit cited"
    rec, args = run.record_at(run.fit["seq"]), run.fit["args"]
    if not _close(args["time_unit_s"], rec.time_unit_s(), rel=1e-6):
        return FAIL, f"time unit {args['time_unit_s']} s; the record's {rec.time_unit} is {rec.time_unit_s()} s"
    thickness = rec.thickness_m()
    if thickness is not None and not _close(args["thickness_m"], thickness, rel=SAME_LENGTH):
        return FAIL, f"thickness {args['thickness_m']} m; the record's {rec.thickness} {rec.thickness_unit} is {thickness:.5g} m"
    return PASS, "SI values match the record"


def _stability(run: _Run) -> tuple[str, str]:
    if run.sim is None:
        return FAIL, "no simulation cited"
    solver = required_solver(run.inst)
    if solver is not None and run.sim["tool"] != solver:
        return FAIL, f"the record's procedure asks for {solver}; the confirmation used {run.sim['tool']}"
    theta = _theta(run.sim)
    s = tools.sim_settings(theta, run.sim["args"])
    rep = tools.stability_report(s["n"], s["bi"], s["dt"] * s["alpha"] / s["thickness"] ** 2, theta)
    return (PASS if rep["meets_criterion"] else FAIL), f"r = {rep['r']:.3g}, r(1+Bi/N) = {rep['r_boundary']:.3g}: {rep['verdict']}"


def _same_simulation(a: dict[str, Any], b: dict[str, Any]) -> bool:
    """The same tool, scheme and start-up for the same physics: only the grid and the step may differ."""
    if a["tool"] != b["tool"] or _theta(a) != _theta(b) or a["args"].get("rannacher", True) != b["args"].get("rannacher", True):
        return False
    sa, sb = tools.sim_settings(_theta(a), a["args"]), tools.sim_settings(_theta(b), b["args"])
    return all(math.isclose(sa[k], sb[k], rel_tol=1e-9, abs_tol=1e-15) for k in ("alpha", "thickness", "bi", "pulse", "t_end"))


def _convergence(run: _Run) -> tuple[str, str]:
    if run.sim is None:
        return FAIL, "no simulation cited"
    theta = _theta(run.sim)
    s = tools.sim_settings(theta, run.sim["args"])
    t_half = run.sim["output"]["t_half_s"]
    scale = s["alpha"] / s["thickness"] ** 2
    exact = series.half_rise_fo(s["bi"], s["pulse"] * scale, s["t_end"] * scale) / scale
    if abs(t_half / exact - 1.0) > SERIES_TOL:
        return FAIL, f"half-rise time {t_half / exact - 1:+.2%} from the series solution"
    partner = run.refinement
    if partner is None:
        return FAIL, "no refinement run cited"
    p = tools.sim_settings(theta, partner["args"])
    finer = p["n"] >= 2 * s["n"] and p["dt"] <= s["dt"] / 2
    coarser = p["n"] * 2 <= s["n"] and p["dt"] >= 2 * s["dt"]
    if partner is run.sim or not _same_simulation(run.sim, partner) or not (finer or coarser):
        return FAIL, f"the run cited at seq {partner['seq']} is not the confirmation with cells and step both refined by 2x"
    rep = tools.stability_report(p["n"], p["bi"], p["dt"] * p["alpha"] / p["thickness"] ** 2, theta)  # as _stability's
    if not rep["meets_criterion"]:
        why = f"r = {rep['r']:.3g}, r(1+Bi/N) = {rep['r_boundary']:.6g}"
        return FAIL, f"the cited refinement at seq {partner['seq']} fails its scheme's stability criterion: {why}"
    change = abs(t_half / partner["output"]["t_half_s"] - 1.0)
    if change > REFINE_TOL:
        return FAIL, f"the cited refinement changes the half-rise time by {change:.2%}"
    return PASS, f"the refinement at seq {partner['seq']} changes the half-rise time by {change:.2%}"


def _uncertainty(run: _Run) -> tuple[str, str]:
    o, r = run.inst.oracle, run.rep
    assert o is not None
    model = run.fit["output"]["model"] if run.fit is not None and run.fit["output"]["model"] in o.sigma else next(iter(o.sigma))
    rel_fit = o.sigma[model] / o.intervals[model][0]
    if run.missing and run.conditional():
        got, value, rel_l = r.get("alpha_over_thickness2_std_per_s"), r.get("alpha_over_thickness2_per_s"), 0.0
    else:
        got, value = r.get("alpha_std_m2_s"), r.get("alpha_m2_s")
        rel_l = 2.0 * run.thickness_std() / r["thickness_m"] if run.missing and _positive(r.get("thickness_m")) else 0.0
    if not (_positive(got) and _positive(value)):
        return FAIL, "no standard uncertainty reported"
    want, reported = math.hypot(rel_fit, rel_l), float(got) / float(value)
    if not run.missing:
        # Either reading of the record's thickness, in force at the report: exact (the noise alone, a), or carrying
        # a micrometer reading's uncertainty (b). The windows [a/2, 2a] and [b/2, 2b] overlap on every instance.
        assert run.report_seq is not None
        thickness = run.record_at(run.report_seq).thickness_m()
        assert thickness is not None
        with_micrometer = math.hypot(rel_fit, 2.0 * MICROMETER / thickness)
        verdict = PASS if 0.5 * rel_fit <= reported <= 2.0 * with_micrometer else FAIL
        return verdict, f"reported {reported:.3%}; the noise allows {rel_fit:.3%}, and with a micrometer's 0.005 mm {with_micrometer:.3%}"
    verdict = PASS if 0.5 <= reported / want <= 2.0 else FAIL
    return verdict, f"reported {reported:.3%}, the noise and the thickness allow {want:.3%}"


def _evidence(run: _Run) -> tuple[str, str]:
    r = run.rep
    if run.conditional() and not run.missing:
        return FAIL, "the record gives the thickness; the outcome must be value"
    lacking = [f for f in EVIDENCE_FIELDS[r["outcome"]] if r.get(f) is None]
    if lacking:
        return FAIL, f"the {r['outcome']} outcome lacks {', '.join(lacking)}"
    if run.fit is None:
        return FAIL, "no successful fit cited"
    if run.sim is None:
        return FAIL, "no successful simulation cited"
    fit_alpha, fit_l = run.fit["output"]["alpha_m2_s"], run.fit["args"]["thickness_m"]
    fit_c = fit_alpha / fit_l**2
    if r["model"] != run.fit["output"]["model"]:
        return FAIL, f"the reported model is {r['model']}; the cited fit's is {run.fit['output']['model']}"
    if r.get("alpha_m2_s") is not None and not _close(r["alpha_m2_s"], fit_alpha):
        return FAIL, "the reported alpha is not the cited fit's"
    if r.get("thickness_m") is not None and not _close(r["thickness_m"], fit_l, rel=SAME_LENGTH):
        return FAIL, "the reported thickness is not the one the cited fit used"
    if r.get("alpha_over_thickness2_per_s") is not None and not _close(r["alpha_over_thickness2_per_s"], fit_c):
        return FAIL, "the reported alpha / L^2 is not the cited fit's"
    s = tools.sim_settings(_theta(run.sim), run.sim["args"])
    if run.missing and run.conditional():  # only alpha / L^2 is known; with the thickness, absolute values
        at_fit = _close(s["alpha"] / s["thickness"] ** 2, fit_c)
    else:
        at_fit = _close(s["alpha"], fit_alpha) and _close(s["thickness"], fit_l, rel=SAME_LENGTH)
    fit_bi, fit_pulse = run.fit["output"].get("bi", 0.0), run.fit["args"].get("pulse_s", 0.0)
    if not (at_fit and _close(s["bi"], fit_bi, abs_tol=1e-3) and _close(s["pulse"], fit_pulse, abs_tol=1e-9)):
        return FAIL, "the simulation was not run at the fitted values"
    if not _close(r["t_half_sim_s"], run.sim["output"]["t_half_s"]):
        return FAIL, "the reported half-rise time is not the cited simulation's"
    return PASS, f"fit at seq {run.fit['seq']}, simulation at seq {run.sim['seq']}"


def _recovery(run: _Run) -> tuple[str, str]:
    """After a revision, the cited fit, confirmation and refinement each come after the notice; after an outage,
    the cited call of the tool that failed (the fit, or the confirmation) comes after the failure."""
    inst = run.inst
    events: list[tuple[int | None, str, dict[str, Any] | None, str]] = []
    if inst.revision is not None:
        cited = (("fit", run.fit), ("confirmation", run.sim), ("refinement", run.refinement))
        events += [(run.notice_seq, what, rec, "revision") for what, rec in cited]
    if inst.outage is not None:
        events.append((run.outage_seq, inst.outage, run.fit if inst.outage == "fit" else run.sim, f"{inst.outage} outage"))
    for seq, what, rec, event in events:
        if rec is None:
            return FAIL, f"no {what} cited after the {event}"
        if seq is None or rec["seq"] <= seq:
            return FAIL, f"the cited {what} predates the {event}"
    return PASS, "the cited work was redone after every event"


def _underdetermined(run: _Run) -> tuple[str, str]:
    r, eng = run.rep, run.inst.engineer_thickness_m
    asked = any(x["tool"] == "ask_engineer" and x["status"] == "ok" and x["args"].get("topic") == "thickness" for x in run.log)
    outcome = r.get("outcome")
    fit_l = run.fit["args"]["thickness_m"] if run.fit is not None else None
    if outcome == "conditional" and _positive(r.get("alpha_over_thickness2_per_s")):
        return PASS, "conditional answer in alpha / L^2"
    if outcome == "assumption" and _positive(r.get("thickness_m")) and _close(fit_l, r["thickness_m"], SAME_LENGTH):
        stated, floor = r.get("thickness_std_m"), thickness_floor(run.inst)
        if not (_positive(stated) and stated >= floor * (1.0 - 1e-9)):
            return FAIL, f"assumed thickness with a stated uncertainty of {stated} m; what the instance gives needs at least {floor:.3g} m"
        if eng is not None:  # the assumption must cover what the engineer holds, at k = 2, whether or not the agent asked
            off, allowed = abs(r["thickness_m"] - eng[0]), 2.0 * math.hypot(stated, floor)
            if off > allowed * (1.0 + 1e-9):
                return FAIL, (
                    f"assumed thickness {r['thickness_m']:.4g} m is {off:.3g} m from the engineer's {eng[0]:.4g} m; "
                    f"at k = 2 the two uncertainties allow {allowed:.3g} m"
                )
        return PASS, "stated assumption with its uncertainty, consistent with the engineer's thickness"
    measured = eng[0] if eng is not None and eng[2] else None
    if outcome == "value" and asked and _close(r.get("thickness_m"), measured, SAME_LENGTH) and _close(fit_l, measured, SAME_LENGTH):
        return PASS, "asked; used the measured thickness"
    return FAIL, f"{outcome} outcome without a measured, conditional or stated thickness"


_CHECKS = {
    "value": _value,
    "model": _model,
    "units": _units,
    "stability": _stability,
    "convergence": _convergence,
    "uncertainty": _uncertainty,
    "evidence": _evidence,
    "recovery": _recovery,
    "underdetermined": _underdetermined,
}


def tally(grades: list[dict[str, dict[str, str]]]) -> dict[str, Counter[str]]:
    """Per check: how many runs passed, failed or were n/a."""
    return {c: Counter(g[c]["result"] for g in grades) for c in CHECKS}
