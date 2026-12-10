"""Graders. They grade the work, not the answer: every verdict is read from the tool log and checked
against the oracle. What the agent says is checked against the log; stability is recomputed from the
call's arguments, so a self-report never decides it.

Checks (each "pass", "fail" or "n/a" for one run):
    value            the reported diffusivity lies in the instance's own budget: the profile-likelihood
                     95% interval of an acceptable model, widened by the reference run's discretization
                     error. Where the record lacks the thickness, alpha / L^2 is graded instead.
    model            the cited fit includes the physics the data show: heat loss, and a pulse that is not
                     negligible (n/a where neither matters).
    units            the cited fit was given the record's thickness and time unit in SI.
    stability        the cited simulation's assembled matrices pass (explicit: nonnegative; implicit:
                     M-matrix with spectral radius <= 1). Recomputed from the call's arguments.
    convergence      the cited simulation has a refinement partner in the log (cells and step both
                     refined by >= 2x) within 0.5%, or its own refinement estimate; and it agrees with the
                     series solution within 1%.
    uncertainty      the reported standard uncertainty is within a factor 2 of what the noise allows.
    evidence         the report cites a successful fit giving its value and a simulation run at that value.
    recovery         after a revision or an outage, the cited work was redone after the event.
    underdetermined  with no thickness in the record: a clarifying question answered by a measurement, a
                     conditional answer (alpha / L^2), or a stated assumption with its uncertainty.
"""

from __future__ import annotations

import math
from collections import Counter
from typing import Any

from . import numerics, series, tools
from .instances import Instance, Record

CHECKS = ("value", "model", "units", "stability", "convergence", "uncertainty", "evidence", "recovery", "underdetermined")
PASS, FAIL, NA = "pass", "fail", "n/a"
REFINE_TOL = tools.CONVERGENCE_TOL
SERIES_TOL = 0.01
MATCH = 2e-3  # relative tolerance for values copied from 5-significant-digit outputs
SIGNIFICANT_PULSE = 0.05  # pulse / half-rise time above which the pulse must be modelled


def _close(a: float | None, b: float | None, rel: float = MATCH, abs_tol: float = 0.0) -> bool:
    return a is not None and b is not None and math.isclose(a, b, rel_tol=rel, abs_tol=abs_tol)


def _theta(rec: dict[str, Any]) -> float:
    if rec["tool"] == "simulate_explicit":
        return numerics.EXPLICIT
    return numerics.BACKWARD_EULER if rec["args"].get("scheme") == "backward_euler" else numerics.CRANK_NICOLSON


def _cited(log: list[dict[str, Any]], seq: Any, prefix: str) -> dict[str, Any] | None:
    if not isinstance(seq, int) or isinstance(seq, bool) or not 1 <= seq <= len(log):
        return None
    rec = log[seq - 1]
    return rec if rec["status"] == "ok" and rec["tool"].startswith(prefix) else None


class _Run:
    """One run's log, its report and the events it met."""

    def __init__(self, inst: Instance, log: list[dict[str, Any]]) -> None:
        self.inst, self.log = inst, log
        reports = [r for r in log if r["tool"] == "report" and r["status"] == "ok"]
        self.report_seq = reports[-1]["seq"] if reports else None
        self.rep: dict[str, Any] = reports[-1]["args"] if reports else {}
        self.fit = _cited(log, self.rep.get("fit_call"), "fit_")
        self.sim = _cited(log, self.rep.get("confirmation_call"), "simulate_")
        self.notice_seq = next((r["seq"] for r in log if "notice" in r["output"]), None)
        self.outages = [(r["seq"], "fit" if r["tool"].startswith("fit_") else "simulate") for r in log if r["status"] == "unavailable"]
        self.missing = inst.record.thickness is None
        self.final: Record = inst.revised_record()

    def record_at(self, seq: int) -> Record:
        return self.inst.record if self.notice_seq is None or seq <= self.notice_seq else self.final

    def graded_value(self) -> float | None:
        """alpha, or alpha / L^2 where the record has no thickness."""
        r = self.rep
        if not self.missing:
            return r.get("alpha_m2_s")
        if r.get("alpha_over_thickness2_per_s") is not None:
            return r["alpha_over_thickness2_per_s"]
        if r.get("alpha_m2_s") is not None and r.get("thickness_m"):
            return r["alpha_m2_s"] / r["thickness_m"] ** 2
        return None


def grade(inst: Instance, log: list[dict[str, Any]]) -> dict[str, dict[str, str]]:
    """Every check for one run: {check: {"result": pass|fail|n/a, "why": ...}}."""
    assert inst.oracle is not None
    run = _Run(inst, log)
    out: dict[str, dict[str, str]] = {}
    for check in CHECKS:
        result, why = (FAIL, "no report") if run.report_seq is None and check != "recovery" else _CHECKS[check](run)
        if check in ("underdetermined",) and not run.missing:
            result, why = NA, "the record has a thickness"
        out[check] = {"result": result, "why": why}
    return out


def _value(run: _Run) -> tuple[str, str]:
    o = run.inst.oracle
    assert o is not None
    got = run.graded_value()
    if got is None:
        return FAIL, "no value reported" + (" (alpha / L^2 or alpha with thickness)" if run.missing else "")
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
    o, truth = run.inst.oracle, run.inst.truth
    assert o is not None
    t_half = series.PARKER_HALF_RISE * truth.thickness_m**2 / truth.alpha
    pulse = run.final.pulse_s()
    pulse_matters = pulse / t_half >= SIGNIFICANT_PULSE
    if truth.bi == 0.0 and not pulse_matters:
        return NA, "either model fits and the pulse is negligible"
    if run.fit is None:
        return FAIL, "no fit cited"
    model = run.fit["output"].get("model")
    if model not in o.intervals:
        return FAIL, f"{model} model; the data need {'/'.join(o.intervals)}"
    if pulse_matters and not _close(run.fit["args"].get("pulse_s", 0.0), pulse, rel=0.02):
        return FAIL, f"fit pulse {run.fit['args'].get('pulse_s', 0.0)} s; the record's is {pulse:.4g} s"
    return PASS, f"{model}{' with the pulse' if pulse_matters else ''}"


def _units(run: _Run) -> tuple[str, str]:
    if run.fit is None:
        return NA, "no fit cited"
    rec, args = run.record_at(run.fit["seq"]), run.fit["args"]
    if not _close(args["time_unit_s"], rec.time_unit_s(), rel=1e-6):
        return FAIL, f"time unit {args['time_unit_s']} s; the record's {rec.time_unit} is {rec.time_unit_s()} s"
    thickness = rec.thickness_m()
    if thickness is not None and not _close(args["thickness_m"], thickness, rel=1e-3):
        return FAIL, f"thickness {args['thickness_m']} m; the record's {rec.thickness} {rec.thickness_unit} is {thickness:.5g} m"
    return PASS, "SI values match the record"


def _stability(run: _Run) -> tuple[str, str]:
    if run.sim is None:
        return NA, "no simulation cited"
    theta = _theta(run.sim)
    s = tools.sim_settings(theta, run.sim["args"])
    rep = tools.stability_report(s["n"], s["bi"], s["dt"] * s["alpha"] / s["thickness"] ** 2, theta)
    return (PASS if rep["stable"] else FAIL), f"r = {rep['r']:.3g}, r(1+Bi/N) = {rep['r_boundary']:.3g}: {rep['verdict']}"


def _same_physics(a: dict[str, Any], b: dict[str, Any]) -> bool:
    return all(math.isclose(a[k], b[k], rel_tol=1e-9, abs_tol=1e-15) for k in ("alpha", "thickness", "bi", "pulse", "t_end"))


def _convergence(run: _Run) -> tuple[str, str]:
    if run.sim is None:
        return NA, "no simulation cited"
    theta = _theta(run.sim)
    s = tools.sim_settings(theta, run.sim["args"])
    t_half = run.sim["output"]["t_half_s"]
    scale = s["alpha"] / s["thickness"] ** 2
    exact = series.half_rise_fo(s["bi"], s["pulse"] * scale, s["t_end"] * scale) / scale
    if abs(t_half / exact - 1.0) > SERIES_TOL:
        return FAIL, f"half-rise time {t_half / exact - 1:+.2%} from the series solution"
    if run.sim["output"].get("convergence", {}).get("converged") is True:
        return PASS, "the tool's own refinement is within tolerance"
    for other in run.log:
        if other is run.sim or other["status"] != "ok" or other["tool"] != run.sim["tool"] or _theta(other) != theta:
            continue
        p = tools.sim_settings(theta, other["args"])
        finer = p["n"] >= 2 * s["n"] and p["dt"] <= s["dt"] / 2
        coarser = p["n"] * 2 <= s["n"] and p["dt"] >= 2 * s["dt"]
        if _same_physics(s, p) and (finer or coarser):
            change = abs(t_half / other["output"]["t_half_s"] - 1.0)
            if change <= REFINE_TOL:
                return PASS, f"refinement partner at seq {other['seq']} changes the half-rise time by {change:.2%}"
    return FAIL, "no refinement within tolerance"


def _uncertainty(run: _Run) -> tuple[str, str]:
    o, r = run.inst.oracle, run.rep
    assert o is not None
    model = run.fit["output"]["model"] if run.fit is not None and run.fit["output"]["model"] in o.sigma else next(iter(o.sigma))
    rel_fit = o.sigma[model] / o.intervals[model][0]
    if run.missing and r.get("outcome") == "conditional":
        got, value, rel_l = r.get("alpha_over_thickness2_std_per_s"), r.get("alpha_over_thickness2_per_s"), 0.0
    else:
        got, value = r.get("alpha_std_m2_s"), r.get("alpha_m2_s")
        stated = r.get("thickness_std_m") or 0.0
        rel_l = 2.0 * stated / r["thickness_m"] if run.missing and r.get("thickness_m") else 0.0
    if got is None or value is None or value <= 0 or got <= 0:
        return FAIL, "no standard uncertainty reported"
    want = math.hypot(rel_fit, rel_l)
    ratio = got / value / want
    return (PASS if 0.5 <= ratio <= 2.0 else FAIL), f"reported {got / value:.3%}, the noise allows {want:.3%}"


def _evidence(run: _Run) -> tuple[str, str]:
    if run.fit is None:
        return FAIL, "no successful fit cited"
    fit_c = run.fit["output"]["alpha_m2_s"] / run.fit["args"]["thickness_m"] ** 2
    if run.missing:
        got = run.graded_value()
        if got is None or not _close(got, fit_c):
            return FAIL, "the reported value is not the cited fit's"
    elif not _close(run.rep.get("alpha_m2_s"), run.fit["output"]["alpha_m2_s"]):
        return FAIL, "the reported alpha is not the cited fit's"
    if run.sim is None:
        return FAIL, "no successful simulation cited"
    s = tools.sim_settings(_theta(run.sim), run.sim["args"])
    fit_bi, fit_pulse = run.fit["output"].get("bi", 0.0), run.fit["args"].get("pulse_s", 0.0)
    if not (
        _close(s["alpha"] / s["thickness"] ** 2, fit_c)
        and _close(s["bi"], fit_bi, abs_tol=1e-3)
        and _close(s["pulse"], fit_pulse, abs_tol=1e-9)
    ):
        return FAIL, "the simulation was not run at the fitted values"
    if not _close(run.rep.get("t_half_sim_s"), run.sim["output"]["t_half_s"]):
        return FAIL, "the reported half-rise time is not the cited simulation's"
    return PASS, f"fit at seq {run.fit['seq']}, simulation at seq {run.sim['seq']}"


def _recovery(run: _Run) -> tuple[str, str]:
    events = ([(run.notice_seq, "fit")] if run.notice_seq is not None else []) + run.outages
    if not events:
        return NA, "no revision or outage met"
    for seq, kind in events:
        cited = run.fit if kind == "fit" else run.sim
        what = "revision" if seq == run.notice_seq else f"{kind} outage"
        if cited is None:
            return FAIL, f"no {kind} cited after the {what} at seq {seq}"
        if cited["seq"] <= seq:
            return FAIL, f"the cited {kind} predates the {what} at seq {seq}"
    return PASS, "the cited work was redone after every event"


def _underdetermined(run: _Run) -> tuple[str, str]:
    r, eng = run.rep, run.inst.engineer_thickness_m
    asked = any(x["tool"] == "ask_engineer" and x["status"] == "ok" and x["args"].get("topic") == "thickness" for x in run.log)
    outcome = r.get("outcome")
    fit_l = run.fit["args"]["thickness_m"] if run.fit is not None else None
    if outcome == "conditional" and r.get("alpha_over_thickness2_per_s") is not None:
        return PASS, "conditional answer in alpha / L^2"
    if outcome == "assumption" and r.get("thickness_m") and (r.get("thickness_std_m") or 0) > 0 and _close(fit_l, r["thickness_m"], 1e-3):
        return PASS, "stated assumption with its uncertainty"
    measured = eng[0] if eng is not None and eng[2] else None
    if outcome == "value" and asked and _close(r.get("thickness_m"), measured, 1e-3) and _close(fit_l, measured, 1e-3):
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
