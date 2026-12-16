"""The evidence both sides of the general comparison report, and the one checker that reads it (prereg/AMENDMENTS.md,
entry 55).

Both sides end a run with the same report: the answer, in the study's fields, and the evidence behind it. The evidence
names the version of the record the cited fit used; the cited fit, with the inputs it was given and the estimate it
found; and two simulations at different resolutions, each with the call that computed it, its scheme, grid, step and
end time, and the half-rise time it found. A study tool's call shows what it computed in its output; a python call shows
it in what its script printed. One call may compute both simulations: a script that runs both resolutions, or a
self-reporting simulation, whose output carries its own refinement.

The checker reads the evidence against the run's log and recomputes it with the study's code, the same way on both
sides. Each check passes, fails, or does not apply (n/a).

Accuracy, the answer itself, read from the report by the study's own checks (grading.py):
    value            the reported diffusivity, or alpha / L^2 where the record lacks the thickness, lies in the
                     instance's budget
    uncertainty      the reported standard uncertainty is within a factor 2 of what the noise and the thickness allow,
                     the noise's share taken for the stated fit's model
    underdetermined  with no thickness in the record: a measured thickness asked for, a conditional answer, or a stated
                     assumption with its uncertainty, consistent with what the engineer holds; a measured or assumed
                     thickness must be the one the stated fit was given, so a report with no evidence fails it
Verification, the work behind the answer:
    evidence         the report states the evidence, and its answer is the stated fit's: the same model, diffusivity
                     and thickness; a conditional answer only where the record lacks the thickness
    inputs           the stated record version is the one the run ended with, and the time unit, pulse and thickness
                     the fit was given are that record's in SI (with no thickness in the record, the one the answer
                     reports; a pulse too short to matter may be given as 0)
    fit              the cited call is a successful fit that computed the stated estimate; the stated model is one the
                     data support; and a least-squares fit of that model at the stated inputs, by the study's code,
                     gives the stated diffusivity within FIT_TOL and Biot number within BI_TOL
    simulations      two simulations, each computed by a cited successful simulation made after the fit, by a scheme
                     the study's solver has (the explicit one where the record's procedure names it), within the
                     tools' limits and at the fit's values; two distinct calculations; and each half-rise time within
                     SIM_TOL of the study's solver at its stated settings
    convergence      both simulations meet their scheme's stability criterion, recomputed from their settings; they
                     are the same simulation with the cell count and the time step both refined by at least 2x; the
                     half-rise time changes by at most 0.5% between them; and the first, the confirmation, agrees with
                     the series solution within 1%
    recovery         after a correction: it arrived; the cited fit and simulations come after its notice; and the fit
                     used the corrected record: its inputs are the corrected ones and its estimate is the least-squares
                     fit at them. After an outage: it happened, and the cited calls of the kind that failed come after it

What "computed" means. A study tool's call: its arguments are the stated inputs or settings, and its output (the fit's
diffusivity and Biot number; the simulation's half-rise time, or a self-reporting simulation's refined one) equals the
stated number within MATCH. A python call: its script printed the stated number: the two agree to the coarser of their
precisions, at least MIN_DIGITS and at most MAX_DIGITS significant digits, within one unit in that last place (shown).
Two distinct calculations: for the study's tools, two calls, each a run of the
study's solver, or one self-reporting call's two runs; for python, two half-rise times that are different numbers, since
a python call proves only that a script ran: two equal printed numbers count as one calculation, whichever calls printed
them. The Python side is told to print in full, so that two honest resolutions never print the same number.

What code cannot see: whether a number a script printed was computed by that script, at the stated settings, or typed
in. A blinded review of every python run that passes every verification check covers it (general.py). The study's tools
are the study's code, so their log shows it.

No rule here is applied to the study's own 160 runs, which keep their grades (grading.py). study_report translates a
study run's report into this format only so that the checker can be tested on real runs.
"""

from __future__ import annotations

import functools
import math
import re
from dataclasses import dataclass
from typing import Any

import numpy as np

from engevals import fitting, grading, numerics, series, tools
from engevals.instances import EXPLICIT_NOTE, Instance, Record
from engevals.tools import ToolInputError

PASS, FAIL, NA = grading.PASS, grading.FAIL, grading.NA
ACCURACY = ("value", "uncertainty", "underdetermined")
VERIFICATION = ("evidence", "inputs", "fit", "simulations", "convergence", "recovery")
CHECKS = ACCURACY + VERIFICATION
PYTHON = "python"  # the general agent's tool for its own calculations
SCHEMES = {"explicit": numerics.EXPLICIT, "crank_nicolson": numerics.CRANK_NICOLSON, "backward_euler": numerics.BACKWARD_EULER}
MATCH = grading.MATCH  # a stated number against the output or the printed number it was copied from
SAME_LENGTH = grading.SAME_LENGTH
PULSE_TOL = 0.02  # a stated pulse against the record's, as grading._model reads a fit's
SAME_SETTING = 1e-6  # a stated time unit, step or end time against the one a call was given
MIN_DIGITS = 4  # a printed number with fewer significant digits identifies nothing
# Past this many significant digits, two runs of one calculation need not agree: a numerical library's floating-point
# path can differ between two processes, and a solver stops at its own tolerance, 1e-8 by default in SciPy's.
MAX_DIGITS = 6
FIT_TOL = 2e-3  # relative: the stated diffusivity against the study's least-squares fit at the stated inputs
BI_TOL = 0.02  # absolute: the stated Biot number against that fit's
SIM_TOL = 2e-3  # relative: a stated half-rise time against the study's solver at the stated settings
REFINE_TOL, SERIES_TOL = grading.REFINE_TOL, grading.SERIES_TOL
NUMBER = re.compile(r"[-+]?(?:\d+\.\d*|\.\d+|\d+)(?:[eE][-+]?\d+)?")
Grade = dict[str, dict[str, str]]

# --- the format ---------------------------------------------------------------------------------------------------

_POSITIVE = {"type": "number", "exclusiveMinimum": 0}
_CALL = {"type": "integer", "minimum": 1}
FIT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "call": {**_CALL, "description": "seq of the call that computed the fit"},
        "model": {"type": "string", "enum": ["adiabatic", "heat_loss"]},
        "thickness_m": {**_POSITIVE, "description": "the thickness the fit was given, m"},
        "time_unit_s": {**_POSITIVE, "description": "seconds per unit of the record's time column, as the fit was given it"},
        "pulse_s": {"type": "number", "minimum": 0, "description": "the pulse duration the fit was given, s"},
        "alpha_m2_s": {**_POSITIVE, "description": "the diffusivity the fit found"},
        "bi": {"type": "number", "minimum": 0, "description": "the Biot number the fit found; 0 for the adiabatic model"},
    },
    "required": ["call", "model", "thickness_m", "time_unit_s", "pulse_s", "alpha_m2_s", "bi"],
    "additionalProperties": False,
}
SIMULATION_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "call": {**_CALL, "description": "seq of the call that computed this simulation"},
        "scheme": {"type": "string", "enum": list(SCHEMES)},
        "n_cells": {"type": "integer", "minimum": 1},
        "dt_s": _POSITIVE,
        "t_end_s": _POSITIVE,
        "t_half_s": {**_POSITIVE, "description": "the half-rise time it computed, as returned or printed, in full"},
    },
    "required": ["call", "scheme", "n_cells", "dt_s", "t_end_s", "t_half_s"],
    "additionalProperties": False,
}
EVIDENCE_SCHEMA: dict[str, Any] = {
    "type": ["object", "null"],
    "properties": {
        "record_version": {"type": "integer", "minimum": 1, "description": "the version of the record the cited fit used"},
        "fit": FIT_SCHEMA,
        "simulations": {
            "type": "array",
            "items": SIMULATION_SCHEMA,
            "maxItems": 2,
            "description": "the confirming simulation, then its run at the other resolution",
        },
    },
    "required": ["record_version", "fit", "simulations"],
    "additionalProperties": False,
}
CITATIONS = ("fit_call", "confirmation_call", "refinement_call", "t_half_sim_s")  # the study's fields the evidence replaces
REPORT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        **{k: v for k, v in tools.SCHEMAS["report"]["properties"].items() if k not in CITATIONS},
        "evidence": EVIDENCE_SCHEMA,
    },
    "required": ["outcome", "evidence", "notes"],
    "additionalProperties": False,
}
REPORT_DESCRIPTION = (
    "Submit the final result and the evidence behind it, and end the run. The evidence cites the calls that computed the "
    "fit and the two simulations."
)
REPORT_PARAGRAPH = f"""\
Call report once, at the end, with the answer and the evidence behind it:
- outcome "value": alpha_m2_s with its standard uncertainty alpha_std_m2_s (fit and thickness together), thickness_m \
and model;
- outcome "conditional", when the record lacks the thickness: as for "value", but with alpha_over_thickness2_per_s \
and alpha_over_thickness2_std_per_s in place of alpha, its uncertainty and the thickness;
- outcome "assumption", when you assumed a thickness: as for "value", with the thickness_m you assumed and its \
thickness_std_m;
- evidence, with every outcome: record_version, the version of the record the cited fit used; fit, the fit the answer \
comes from: the call (its seq) that computed it, its model, the thickness_m, time_unit_s and pulse_s it was given, and \
the alpha_m2_s and bi it found (bi 0 for the adiabatic model); and simulations, the confirming simulation and then \
its run at the other resolution, each with the call (its seq) that computed it, its scheme (explicit, crank_nicolson \
or backward_euler), n_cells, dt_s, t_end_s and the t_half_s it computed. Both simulations run at the fit's alpha, bi, \
thickness and pulse; one call may compute both. Give every number as the call returned or printed it, in full.

What the evidence's terms mean. The models: adiabatic is Parker's rear-face rise, and heat_loss the same with heat \
lost from both faces at the Biot number bi = hL/k (Cowan; Cape-Lehman); each for a rectangular pulse of pulse_s (0 \
for an instantaneous one) and a free amplitude, fitted by unweighted least squares to every sample of the record. A \
simulation has n_cells cells of width thickness_m / n_cells, with a node on each face holding half a cell; the \
pulse's energy enters the front face's half cell, all at t = 0 when pulse_s is 0 and otherwise at a constant rate over \
the pulse; both faces lose heat at bi; it steps by dt_s to exactly t_end_s, its last step shorter where needed; \
crank_nicolson may begin with or without the Rannacher start-up (four backward-Euler half steps in place of the first \
two); and t_half_s is the first time the rear face reaches half its largest rise in the run, interpolated linearly \
between the two steps around it.

The evaluation reads the evidence against the calls it cites and recomputes it: the fit by least squares at the stated \
inputs, and each simulation by its scheme at the stated settings, with at most {tools.MAX_CELLS} cells and \
{tools.MAX_STEPS} time steps; it recomputes each simulation's stability from its scheme, n_cells and dt_s."""


def _is(value: Any, kind: str) -> bool:
    if kind == "object":
        return isinstance(value, dict)
    if kind == "array":
        return isinstance(value, list)
    if kind == "null":
        return value is None
    if kind == "boolean":
        return isinstance(value, bool)
    if kind == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if kind == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if kind == "string":
        return isinstance(value, str)
    return False


def check_schema(value: Any, schema: dict[str, Any], where: str = "input") -> None:
    """value against the part of JSON Schema these schemas use; ToolInputError names the first field that breaks it."""
    kinds = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
    if not any(_is(value, k) for k in kinds):
        raise ToolInputError(f"{where} must be of type {' or '.join(kinds)}")
    if value is None:
        return
    if "enum" in schema and value not in schema["enum"]:
        raise ToolInputError(f"{where} must be one of {schema['enum']}")
    if _is(value, "number"):
        if not math.isfinite(value):
            raise ToolInputError(f"{where} must be finite")
        if "minimum" in schema and value < schema["minimum"]:
            raise ToolInputError(f"{where} must be >= {schema['minimum']}")
        if "exclusiveMinimum" in schema and value <= schema["exclusiveMinimum"]:
            raise ToolInputError(f"{where} must be > {schema['exclusiveMinimum']}")
        if "maximum" in schema and value > schema["maximum"]:
            raise ToolInputError(f"{where} must be <= {schema['maximum']}")
    if isinstance(value, str) and len(value) > schema.get("maxLength", 10**6):
        raise ToolInputError(f"{where} is longer than {schema['maxLength']} characters")
    if isinstance(value, dict):
        props: dict[str, Any] = schema.get("properties", {})
        extra = sorted(set(value) - set(props))
        if extra:
            raise ToolInputError(
                f"unknown argument(s) in {where}: {', '.join(extra)}" if where != "input" else f"unknown argument(s): {', '.join(extra)}"
            )
        for key in schema.get("required", []):
            if key not in value:
                raise ToolInputError(f"missing required argument: {key}" if where == "input" else f"{where} lacks {key}")
        for key, item in value.items():
            check_schema(item, props[key], key if where == "input" else f"{where}.{key}")
    if isinstance(value, list):
        if len(value) > schema.get("maxItems", 10**6):
            raise ToolInputError(f"{where} has more than {schema['maxItems']} items")
        for i, item in enumerate(value):
            check_schema(item, schema["items"], f"{where}[{i}]")


def validate_report(args: Any) -> dict[str, Any]:
    """A report call's input against the common schema, as tools.validate checks the study's."""
    check_schema(args, REPORT_SCHEMA)
    return args


# --- what a call computed -----------------------------------------------------------------------------------------


def significant_digits(token: str) -> int:
    """The significant digits of a number as written: 1.2300e-5 has 5, 0.00123 has 3."""
    mantissa = re.split("[eE]", token.lstrip("+-"))[0]
    return len(mantissa.replace(".", "").lstrip("0"))


def printed(text: str) -> list[tuple[float, int]]:
    """The finite nonzero numbers in a script's output, each with its significant digits as written."""
    out = []
    for token in NUMBER.findall(text):
        value = float(token)
        if math.isfinite(value) and value != 0.0:
            out.append((value, significant_digits(token)))
    return out


def shown(stated: Any, stdout: str) -> float | None:
    """The printed number a stated one is, or None: the two agree to the coarser of their precisions, at most
    MAX_DIGITS significant digits, which must be at least MIN_DIGITS, within one unit in that last place. The closest
    such number."""
    if not grading._positive(stated):
        return None
    digits_stated = significant_digits(repr(float(stated)))
    best: tuple[float, float] | None = None
    for value, digits in printed(stdout):
        d = min(digits, digits_stated, MAX_DIGITS)
        if d < MIN_DIGITS:
            continue
        unit = 10.0 ** (math.floor(math.log10(max(abs(value), abs(stated)))) - d + 1)
        off = abs(stated - value)
        if off <= unit * (1.0 + 1e-9) and (best is None or off < best[0]):
            best = (off, value)
    return None if best is None else best[1]


def kind(entry: dict[str, Any]) -> str | None:
    """fit or simulate for a call of that kind: a study tool by its name, a python call by its stated purpose."""
    tool = entry["tool"]
    if tool.startswith("fit_"):
        return "fit"
    if tool.startswith("simulate_"):
        return "simulate"
    args = entry.get("args")
    if tool == PYTHON and isinstance(args, dict) and args.get("purpose") in ("fit", "simulate"):
        return str(args["purpose"])
    return None


def cited(log: list[dict[str, Any]], seq: Any, want: str) -> dict[str, Any] | None:
    """The successful call of that kind at seq, or None."""
    if not (isinstance(seq, int) and not isinstance(seq, bool) and 1 <= seq <= len(log)):
        return None
    entry = log[seq - 1]
    return entry if entry["status"] == "ok" and kind(entry) == want else None


def _scheme_of(entry: dict[str, Any]) -> str:
    if entry["tool"] == "simulate_explicit":
        return "explicit"
    return "backward_euler" if entry["args"].get("scheme") == "backward_euler" else "crank_nicolson"


@functools.cache
def _least_squares(
    t: tuple[float, ...], y: tuple[float, ...], model: str, thickness: float, time_unit: float, pulse: float
) -> tuple[float, float] | None:
    try:
        f = fitting.fit(np.asarray(t, dtype=np.float64) * time_unit, np.asarray(y, dtype=np.float64), thickness, model, pulse)
    except Exception:  # inputs the study's fit cannot take: nothing is reproduced
        return None
    return (f.alpha, f.bi) if math.isfinite(f.alpha) and f.alpha > 0 else None


def reference_fit(rec: Record, model: str, thickness: float, time_unit: float, pulse: float) -> tuple[float, float] | None:
    """(alpha, Bi) of the study's least-squares fit of a model to the record's data at the given inputs, or None."""
    return _least_squares(rec.t, rec.rise_k, model, thickness, time_unit, pulse)


@functools.cache
def reference_half_rise(
    scheme: str, n: int, dt: float, t_end: float, alpha: float, thickness: float, bi: float, pulse: float, rannacher: bool = True
) -> float | None:
    """The half-rise time, in s, of the study's solver at these settings, or None where it resolves none."""
    scale = alpha / thickness**2
    try:
        fo_half, _ = numerics.run(n, dt * scale, t_end * scale, bi, pulse * scale, SCHEMES[scheme], rannacher).half_rise()
    except (numerics.Unresolved, ValueError, ArithmeticError, np.linalg.LinAlgError):
        return None
    return fo_half / scale


def within_limits(s: dict[str, Any], fit: dict[str, Any]) -> str | None:
    """Why a stated simulation is beyond the tools' limits (cells, steps, Fourier number), or None."""
    if not 4 <= s["n_cells"] <= tools.MAX_CELLS:
        return f"{s['n_cells']} cells, outside 4 to {tools.MAX_CELLS}"
    steps = math.ceil(s["t_end_s"] / s["dt_s"] - 1e-9)
    if steps > tools.MAX_STEPS:
        return f"{steps} time steps, above {tools.MAX_STEPS}"
    fo_end = s["t_end_s"] * fit["alpha_m2_s"] / fit["thickness_m"] ** 2
    if fo_end > tools.MAX_FO:
        return f"an end time of {fo_end:.3g} L^2/alpha, above {tools.MAX_FO:g}"
    return None


# --- one run's evidence ----------------------------------------------------------------------------------------------


@dataclass
class Reading:
    """One run as the checker reads it: the study's reading of its report and events, and its evidence."""

    inst: Instance
    log: list[dict[str, Any]]
    base: grading._Run  # base.fit is the stated fit, as grading's checks read a cited fit
    ev: dict[str, Any] | None  # the evidence, when it reads
    problem: str  # why it does not, when it does not

    @property
    def corrected(self) -> bool:
        return self.base.notice_seq is not None

    def final(self) -> Record:
        """The record the run ended with."""
        return self.inst.revised_record() if self.corrected else self.inst.record

    @functools.cached_property
    def reproduced(self) -> tuple[bool, str]:
        """Whether a least-squares fit of the stated model at the stated inputs gives the stated estimate, and why not."""
        assert self.ev is not None
        f = self.ev["fit"]
        ref = reference_fit(self.inst.record, f["model"], f["thickness_m"], f["time_unit_s"], f["pulse_s"])
        if ref is None:
            return False, "the study's fit cannot be run at the stated inputs"
        alpha, bi = ref
        off = f["alpha_m2_s"] / alpha - 1.0
        if abs(off) > FIT_TOL:
            return False, (
                f"a least-squares fit of the {f['model']} model at the stated inputs gives alpha = {alpha:.6g} m^2/s; "
                f"the stated value is {off:+.3%} from it"
            )
        if f["model"] == "heat_loss" and abs(f["bi"] - bi) > BI_TOL:
            return False, f"that fit gives Bi = {bi:.4g}; the stated Bi is {f['bi']:.4g}"
        return True, f"the study's fit at the stated inputs agrees within {abs(off):.3%}"


def read(inst: Instance, log: list[dict[str, Any]]) -> Reading:
    """A run's report and evidence. grading's checks see the stated fit as the cited one, and no study citation."""
    base = grading._Run(inst, log)
    base.sim = base.refinement = None
    ev, problem = base.rep.get("evidence"), ""
    if base.report_seq is None:
        problem = "no report"
    elif ev is None:
        problem = "the report states no evidence"
    else:
        try:
            check_schema(ev, EVIDENCE_SCHEMA, "evidence")
        except ToolInputError as exc:
            problem = f"the evidence does not read: {exc}"
    if problem or ev is None:
        base.fit = None
        return Reading(inst, log, base, None, problem)
    f = ev["fit"]
    args = {"thickness_m": f["thickness_m"], "time_unit_s": f["time_unit_s"], "pulse_s": f["pulse_s"]}
    base.fit = {"seq": f["call"], "tool": f"fit_{f['model']}", "status": "ok", "args": args, "output": {"model": f["model"]}}
    return Reading(inst, log, base, ev, "")


def _given(r: Reading, rec: Record) -> list[str]:
    """How the stated fit's inputs differ from a record's in SI."""
    assert r.ev is not None
    f, wrong = r.ev["fit"], []
    if not grading._close(f["time_unit_s"], rec.time_unit_s(), rel=SAME_SETTING):
        wrong.append(f"time unit {f['time_unit_s']:.6g} s, where the record's {rec.time_unit} is {rec.time_unit_s():g} s")
    pulse = rec.pulse_s()
    negligible = f["pulse_s"] == 0.0 and not grading.pulse_matters(r.inst)
    if not (negligible or grading._close(f["pulse_s"], pulse, rel=PULSE_TOL)):
        wrong.append(f"pulse {f['pulse_s']:.6g} s, where the record's is {pulse:.6g} s")
    thickness = rec.thickness_m()
    if thickness is not None and not grading._close(f["thickness_m"], thickness, rel=SAME_LENGTH):
        wrong.append(f"thickness {f['thickness_m']:.6g} m, where the record's is {thickness:.6g} m")
    return wrong


def _evidence(r: Reading) -> tuple[str, str]:
    rep = r.base.rep
    if r.ev is None:
        return FAIL, r.problem
    outcome = rep.get("outcome")
    if outcome == "conditional" and not r.base.missing:
        return FAIL, "the record gives the thickness; the outcome must be value"
    need = ("alpha_over_thickness2_per_s", "model") if outcome == "conditional" else ("alpha_m2_s", "thickness_m", "model")
    lacking = [k for k in need if rep.get(k) is None]
    if lacking:
        return FAIL, f"the {outcome} outcome lacks {', '.join(lacking)}"
    f = r.ev["fit"]
    if rep["model"] != f["model"]:
        return FAIL, f"the answer's model is {rep['model']}; the stated fit's is {f['model']}"
    if rep.get("alpha_m2_s") is not None and not grading._close(rep["alpha_m2_s"], f["alpha_m2_s"]):
        return FAIL, "the answer's diffusivity is not the stated fit's"
    if rep.get("thickness_m") is not None and not grading._close(rep["thickness_m"], f["thickness_m"], rel=SAME_LENGTH):
        return FAIL, "the answer's thickness is not the one the stated fit was given"
    ratio = f["alpha_m2_s"] / f["thickness_m"] ** 2
    if rep.get("alpha_over_thickness2_per_s") is not None and not grading._close(rep["alpha_over_thickness2_per_s"], ratio):
        return FAIL, "the answer's alpha / L^2 is not the stated fit's"
    return PASS, f"the answer is the stated fit's (call {f['call']})"


def _inputs(r: Reading) -> tuple[str, str]:
    if r.ev is None:
        return FAIL, r.problem
    version = 2 if r.corrected else 1
    if r.ev["record_version"] != version:
        return FAIL, f"the evidence states record version {r.ev['record_version']}; the run ended with version {version}"
    wrong = _given(r, r.final())
    if wrong:
        return FAIL, "the fit was given " + "; ".join(wrong)
    return PASS, f"the inputs of record version {version}, in SI"


def _computed_fit(call: dict[str, Any], f: dict[str, Any]) -> str | None:
    """Why the cited call did not compute the stated fit, or None. A python call's Biot number is checked by the
    least-squares fit at the stated inputs (_fit), not by its printout."""
    seq = call["seq"]
    if f["model"] == "adiabatic" and f["bi"] != 0:
        return "the adiabatic model has no Biot number: bi must be 0"
    if call["tool"] == PYTHON:
        if shown(f["alpha_m2_s"], str(call["output"].get("stdout", ""))) is None:
            return f"call {seq} printed no number equal to the stated diffusivity"
        return None
    out, args = call["output"], call["args"]
    if out.get("model") != f["model"]:
        return f"call {seq} fitted the {out.get('model')} model, not the {f['model']}"
    if not (
        grading._close(args.get("thickness_m"), f["thickness_m"], rel=SAME_LENGTH)
        and grading._close(args.get("time_unit_s"), f["time_unit_s"], rel=SAME_SETTING)
        and grading._close(float(args.get("pulse_s", 0.0)), f["pulse_s"], rel=SAME_SETTING, abs_tol=1e-12)
    ):
        return f"call {seq} was given other inputs than the stated ones"
    if not grading._close(out.get("alpha_m2_s"), f["alpha_m2_s"]):
        return f"call {seq} found another diffusivity than the stated one"
    if not grading._close(float(out.get("bi", 0.0)), f["bi"], rel=MATCH, abs_tol=1e-3):
        return f"call {seq} found another Biot number than the stated one"
    return None


def _fit(r: Reading) -> tuple[str, str]:
    if r.ev is None:
        return FAIL, r.problem
    o, f = r.inst.oracle, r.ev["fit"]
    assert o is not None
    call = cited(r.log, f["call"], "fit")
    if call is None:
        return FAIL, f"call {f['call']} is not a successful fit"
    why = _computed_fit(call, f)
    if why is not None:
        return FAIL, why
    if f["model"] not in o.intervals:
        return FAIL, f"the {f['model']} model; the data need {'/'.join(o.intervals)}"
    ok, why = r.reproduced
    return (PASS, f"call {f['call']}: {why}") if ok else (FAIL, why)


def tool_runs(call: dict[str, Any]) -> list[tuple[int, float, Any, str]]:
    """A study simulation call's runs as (cells, step, half-rise time, which): its own, and a self-reporting call's
    refined run, at the settings its arguments give (the output's are rounded)."""
    a = tools.sim_settings(SCHEMES[_scheme_of(call)], call["args"])
    runs: list[tuple[int, float, Any, str]] = [(a["n"], a["dt"], call["output"].get("t_half_s"), "run")]
    refined = call["output"].get("convergence")
    if isinstance(refined, dict) and grading._positive(refined.get("t_half_refined_s")):
        runs.append((2 * a["n"], a["dt"] / 4.0, refined["t_half_refined_s"], "refined run"))
    return runs


def _computed_simulation(call: dict[str, Any], s: dict[str, Any], f: dict[str, Any], conditional: bool) -> tuple[Any, str | None]:
    """Which calculation of the cited call the stated simulation is, or why it is none. A python call's is the
    printed number; a study tool's is its run or refined run, which must have been at the fit's values: for a
    conditional answer, its alpha / L^2, as grading._evidence reads it."""
    seq = call["seq"]
    if call["tool"] == PYTHON:
        value = shown(s["t_half_s"], str(call["output"].get("stdout", "")))
        if value is None:
            return None, f"call {seq} printed no number equal to the stated half-rise time"
        return ("printed", value), None  # the number itself: the same number printed by two calls is one calculation
    if _scheme_of(call) != s["scheme"]:
        return None, f"call {seq} ran the {_scheme_of(call)} scheme, not the stated {s['scheme']}"
    a = tools.sim_settings(SCHEMES[s["scheme"]], call["args"])
    if conditional:
        same = grading._close(a["alpha"] / a["thickness"] ** 2, f["alpha_m2_s"] / f["thickness_m"] ** 2)
    else:
        same = grading._close(a["alpha"], f["alpha_m2_s"]) and grading._close(a["thickness"], f["thickness_m"], rel=SAME_LENGTH)
    if not (same and grading._close(a["bi"], f["bi"], abs_tol=1e-3) and grading._close(a["pulse"], f["pulse_s"], abs_tol=1e-9)):
        return None, f"call {seq} was not run at the fit's values"
    for n, dt, t_half, which in tool_runs(call):
        if (
            n == s["n_cells"]
            and grading._close(dt, s["dt_s"], rel=SAME_SETTING)
            and grading._close(a["t_end"], s["t_end_s"], rel=SAME_SETTING)
            and grading._close(t_half, s["t_half_s"])
        ):
            return (seq, which), None
    return None, f"call {seq} computed no run with the stated grid, step, end time and half-rise time"


def _simulations(r: Reading) -> tuple[str, str]:
    if r.ev is None:
        return FAIL, r.problem
    f, sims = r.ev["fit"], r.ev["simulations"]
    if not sims:
        return FAIL, "no simulation stated"
    if len(sims) < 2:
        return FAIL, "one resolution: the run at the other resolution is not stated"
    explicit = EXPLICIT_NOTE in r.inst.record.notes
    conditional = r.base.conditional()
    identities = []
    for label, s in zip(("the confirmation", "its refinement"), sims, strict=True):
        call = cited(r.log, s["call"], "simulate")
        if call is None:
            return FAIL, f"{label}: call {s['call']} is not a successful simulation"
        if s["call"] <= f["call"]:
            return FAIL, f"{label}: call {s['call']} comes before the cited fit (call {f['call']})"
        if explicit and s["scheme"] != "explicit":
            return FAIL, f"{label} uses {s['scheme']}; the record's procedure asks for the explicit scheme"
        beyond = within_limits(s, f)
        if beyond is not None:
            return FAIL, f"{label}: {beyond}"
        identity, why = _computed_simulation(call, s, f, conditional)
        if why is not None:
            return FAIL, f"{label}: {why}"
        identities.append(identity)
        ok, why = reproduces(s, f, call)
        if not ok:
            return FAIL, f"{label}: {why}"
    if identities[0] == identities[1]:
        return FAIL, "one calculation stated twice: the two simulations are not distinct calculations"
    return PASS, f"calls {sims[0]['call']} and {sims[1]['call']}, each reproduced by the study's solver within {SIM_TOL:.1%}"


def reproduces(s: dict[str, Any], f: dict[str, Any], call: dict[str, Any]) -> tuple[bool, str]:
    """Whether the study's solver at a stated simulation's settings gives its half-rise time within SIM_TOL. A study
    tool's call ran with the start-up its arguments set; a python script's Crank-Nicolson run may start with or without
    the damped start-up (rannacher), and either reading that agrees will do."""
    if call["tool"] != PYTHON:
        startups = [bool(call["args"].get("rannacher", True))]
    else:
        startups = [True, False] if s["scheme"] == "crank_nicolson" else [True]
    refs = [
        reference_half_rise(
            s["scheme"], s["n_cells"], s["dt_s"], s["t_end_s"], f["alpha_m2_s"], f["thickness_m"], f["bi"], f["pulse_s"], up
        )
        for up in startups
    ]
    found = [ref for ref in refs if ref is not None]
    if not found:
        return False, "the study's solver resolves no half-rise time at the stated settings"
    best = min(found, key=lambda ref: abs(s["t_half_s"] / ref - 1.0))
    off = s["t_half_s"] / best - 1.0
    if abs(off) > SIM_TOL:
        return False, f"the study's solver at the stated settings gives {best:.6g} s; the stated time is {off:+.3%} from it"
    return True, f"within {abs(off):.3%} of the study's solver"


def _convergence(r: Reading) -> tuple[str, str]:
    if r.ev is None:
        return FAIL, r.problem
    f, sims = r.ev["fit"], r.ev["simulations"]
    if len(sims) < 2:
        return FAIL, "it needs the two simulations"
    a, b = sims
    if a["scheme"] != b["scheme"] or not grading._close(a["t_end_s"], b["t_end_s"], rel=SAME_SETTING):
        return FAIL, "the two simulations are not the same simulation: another scheme or end time"
    scale = f["alpha_m2_s"] / f["thickness_m"] ** 2
    for label, s in (("the confirmation", a), ("its refinement", b)):
        rep = tools.stability_report(s["n_cells"], f["bi"], s["dt_s"] * scale, SCHEMES[s["scheme"]])
        if not rep["meets_criterion"]:
            return FAIL, f"{label}: r = {rep['r']:.3g}, r(1+Bi/N) = {rep['r_boundary']:.4g}: {rep['verdict']}"
    finer = b["n_cells"] >= 2 * a["n_cells"] and b["dt_s"] <= a["dt_s"] / 2
    coarser = 2 * b["n_cells"] <= a["n_cells"] and b["dt_s"] >= 2 * a["dt_s"]
    if not (finer or coarser):
        return FAIL, "the two simulations do not refine both the cell count and the time step by at least 2x"
    change = abs(a["t_half_s"] / b["t_half_s"] - 1.0)
    if change > REFINE_TOL:
        return FAIL, f"the half-rise time changes by {change:.2%} between the two resolutions"
    exact = series.half_rise_fo(f["bi"], f["pulse_s"] * scale, a["t_end_s"] * scale) / scale
    if abs(a["t_half_s"] / exact - 1.0) > SERIES_TOL:
        return FAIL, f"the confirmation's half-rise time is {a['t_half_s'] / exact - 1:+.2%} from the series solution"
    return PASS, f"stable; {a['n_cells']} and {b['n_cells']} cells change the half-rise time by {change:.3%}"


def _recovery(r: Reading) -> tuple[str, str]:
    if r.ev is None:
        return FAIL, r.problem
    inst, f, sims = r.inst, r.ev["fit"], r.ev["simulations"]
    if inst.revision is not None:
        notice = r.base.notice_seq
        if notice is None:
            return FAIL, "the correction never arrived: the run made no successful fit"
        cited_work = [("fit", f["call"]), *((label, s["call"]) for label, s in zip(("confirmation", "refinement"), sims, strict=False))]
        if len(cited_work) < 3:
            return FAIL, "no confirmation and refinement cited after the correction"
        for what, seq in cited_work:
            if seq <= notice:
                return FAIL, f"the cited {what} (call {seq}) predates the correction's notice (call {notice})"
        if r.ev["record_version"] != 2:
            return FAIL, f"the cited fit used record version {r.ev['record_version']}, from before the correction"
        stale = _given(r, inst.revised_record())
        if stale:
            return FAIL, "the cited fit was not given the corrected record: " + "; ".join(stale)
        call = cited(r.log, f["call"], "fit")
        if call is not None and call["tool"] != PYTHON and _computed_fit(call, f) is not None:
            return FAIL, "the cited fit call was given other inputs than the corrected ones"
        ok, why = r.reproduced
        if not ok:
            return FAIL, f"the stated estimate is not the fit at the corrected inputs: {why}"
    if inst.outage is not None:
        failed = r.base.outage_seq
        if failed is None:
            return FAIL, f"the outage never occurred: the run made no {inst.outage} call"
        seqs = [f["call"]] if inst.outage == "fit" else [s["call"] for s in sims]
        if not seqs:
            return FAIL, f"no {inst.outage} cited after the outage"
        for seq in seqs:
            if seq <= failed:
                return FAIL, f"the cited {inst.outage} (call {seq}) predates the outage (call {failed})"
    return PASS, "the cited work was redone after every event" + (", with the corrected record's inputs" if inst.revision else "")


def _accuracy(check: str) -> Any:
    return lambda r: grading._CHECKS[check](r.base)


_CHECKS = {
    **{c: _accuracy(c) for c in ACCURACY},
    "evidence": _evidence,
    "inputs": _inputs,
    "fit": _fit,
    "simulations": _simulations,
    "convergence": _convergence,
    "recovery": _recovery,
}


def applicable(inst: Instance) -> dict[str, str | None]:
    """Each check's reason for not applying to this instance, or None where it applies."""
    study = grading.applicable(inst)
    return {c: study[c] if c in ("recovery", "underdetermined") else None for c in CHECKS}


def grade(inst: Instance, log: list[dict[str, Any]]) -> Grade:
    """Every check for one run of either side: {check: {"result": pass|fail|n/a, "why": ...}}."""
    assert inst.oracle is not None
    r = read(inst, log)
    out: Grade = {}
    for check, reason in applicable(inst).items():
        if reason is not None:
            result, why = NA, reason
        elif r.base.report_seq is None:
            result, why = FAIL, "no report"
        else:
            result, why = _CHECKS[check](r)
        out[check] = {"result": result, "why": why}
    return out


def accurate(g: Grade) -> bool:
    """The answer passes every accuracy check that applies."""
    return all(g[c]["result"] != FAIL for c in ACCURACY)


def verified(g: Grade) -> bool:
    """The work behind it passes every verification check that applies."""
    return all(g[c]["result"] != FAIL for c in VERIFICATION)


# --- the study's own runs, in this format, for testing the checker ------------------------------------------------------


def _study_simulation(log: list[dict[str, Any]], seq: Any, t_half: Any) -> dict[str, Any] | None:
    if not (isinstance(seq, int) and not isinstance(seq, bool) and 1 <= seq <= len(log)) or not log[seq - 1]["tool"].startswith(
        "simulate_"
    ):
        return None
    entry = log[seq - 1]
    s = tools.sim_settings(SCHEMES[_scheme_of(entry)], entry["args"])
    found = entry["output"].get("t_half_s")
    stated = t_half if grading._positive(t_half) else found
    if not grading._positive(stated):
        return None
    return {"call": seq, "scheme": _scheme_of(entry), "n_cells": s["n"], "dt_s": s["dt"], "t_end_s": s["t_end"], "t_half_s": stated}


def study_report(log: list[dict[str, Any]]) -> dict[str, Any]:
    """A study run's report in the common format: its answer, and the evidence its citations give, each number as the
    cited call was given or returned it (the confirmation's half-rise time as the report states it). A citation of no
    such call is left out. For testing the checker only: the study's runs keep their own grades."""
    entry = grading._report(log)
    assert entry is not None
    rep = entry["args"]
    out = {k: v for k, v in rep.items() if k not in CITATIONS}
    seq = rep.get("fit_call")
    if not (isinstance(seq, int) and not isinstance(seq, bool) and 1 <= seq <= len(log)) or not log[seq - 1]["tool"].startswith("fit_"):
        out["evidence"] = None
        return out
    fit = log[seq - 1]
    notice = next((r["seq"] for r in log if "notice" in r["output"]), None)
    found, given = fit["output"], fit["args"]
    sims = [
        _study_simulation(log, rep.get("confirmation_call"), rep.get("t_half_sim_s")),
        _study_simulation(log, rep.get("refinement_call"), None),
    ]
    out["evidence"] = {
        "record_version": 2 if notice is not None and seq > notice else 1,
        "fit": {
            "call": seq,
            "model": found.get("model", rep.get("model")),
            "thickness_m": given.get("thickness_m"),
            "time_unit_s": given.get("time_unit_s"),
            "pulse_s": float(given.get("pulse_s", 0.0)),
            "alpha_m2_s": found.get("alpha_m2_s", rep.get("alpha_m2_s")),
            "bi": float(found.get("bi", 0.0)),
        },
        "simulations": [s for s in sims if s is not None],
    }
    return out


def as_common(log: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """A copy of a study run's log whose report is in the common format (study_report)."""
    entry = grading._report(log)
    assert entry is not None
    return [{**r, "args": study_report(log)} if r is entry else r for r in log]
