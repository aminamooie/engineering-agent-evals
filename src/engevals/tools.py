"""The agent's tools: deterministic, every call logged, outputs bounded the same way in both variants.

Two variants take identical inputs:
    plain           the numbers an engineering tool usually returns;
    self_reporting  the same numbers plus what the tool knows about its own validity: the stability
                    number with the assembled-matrix check, a convergence estimate from one
                    refinement, the fit's residual structure and parameter correlation, and units
                    checked against the record.

No grader reads the self-reporting fields: they may inform the agent, but never pass a check by themselves.
"""

from __future__ import annotations

import json
import math
from collections.abc import Callable
from typing import Any

import numpy as np

from . import fitting, numerics
from .instances import TOPICS, Instance, Record, data_arrays

PLAIN, SELF_REPORTING = "plain", "self_reporting"
VARIANTS = (PLAIN, SELF_REPORTING)
MAX_OUTPUT_CHARS = 6000
SIG_DIGITS = 5
# Dimensionless outputs whose natural unit is one: the Biot number, the residual-structure statistics
# (already in units of the residuals' RMS) and, under keys holding "~", parameter correlations. Near
# zero such a number carries the rounding of the whole fit, so a replay compares it on the scale of one.
UNIT_SCALED = frozenset({"bi", "lag1_autocorrelation", "runs_z", "mean_q1", "mean_q2", "mean_q3", "mean_q4"})
MAX_CELLS, MAX_STEPS, MAX_FO = 160, 60_000, 20.0
CURVE_POINTS = 41
CONVERGENCE_TOL = 0.005  # relative change of the half-rise time under refinement, stated in the instructions
PLAUSIBLE_ALPHA = (1e-8, 1e-3)  # m^2/s, the range of solids
UNITS = {
    "m": ("length", 1.0),
    "mm": ("length", 1e-3),
    "um": ("length", 1e-6),
    "mil": ("length", 25.4e-6),
    "in": ("length", 25.4e-3),
    "s": ("time", 1.0),
    "ms": ("time", 1e-3),
    "us": ("time", 1e-6),
    "m2/s": ("diffusivity", 1.0),
    "mm2/s": ("diffusivity", 1e-6),
    "cm2/s": ("diffusivity", 1e-4),
}

NUM = {"type": "number"}
NUM_OR_NULL = {"type": ["number", "null"]}
INT_OR_NULL = {"type": ["integer", "null"]}
_FIT_PROPS = {
    "thickness_m": {"type": "number", "exclusiveMinimum": 0, "maximum": 1.0, "description": "sample thickness in metres"},
    "time_unit_s": {
        "type": "number",
        "exclusiveMinimum": 0,
        "maximum": 1000.0,
        "description": "seconds per unit of the record's time column",
    },
    "pulse_s": {
        "type": "number",
        "minimum": 0,
        "maximum": 100.0,
        "description": "rectangular pulse duration in seconds; 0 = instantaneous",
    },
}
_SIM_PROPS = {
    "alpha_m2_s": {"type": "number", "exclusiveMinimum": 0, "maximum": 1.0},
    "thickness_m": _FIT_PROPS["thickness_m"],
    "t_end_s": {"type": "number", "exclusiveMinimum": 0, "description": "simulated time, seconds"},
    "bi": {"type": "number", "minimum": 0, "maximum": 20.0, "description": "Biot number hL/k on both faces"},
    "pulse_s": _FIT_PROPS["pulse_s"],
    "n_cells": {"type": "integer", "minimum": 4, "maximum": MAX_CELLS},
    "dt_s": {"type": "number", "exclusiveMinimum": 0, "description": "time step, seconds"},
}


def _schema(props: dict[str, Any], required: list[str]) -> dict[str, Any]:
    return {"type": "object", "properties": props, "required": required, "additionalProperties": False}


SCHEMAS: dict[str, dict[str, Any]] = {
    "measured_data": _schema({}, []),
    "convert_units": _schema(
        {"value": NUM, "from_unit": {"type": "string"}, "to_unit": {"type": "string"}}, ["value", "from_unit", "to_unit"]
    ),
    "fit_adiabatic": _schema(_FIT_PROPS, ["thickness_m", "time_unit_s"]),
    "fit_heat_loss": _schema(_FIT_PROPS, ["thickness_m", "time_unit_s"]),
    "simulate_explicit": _schema(_SIM_PROPS, ["alpha_m2_s", "thickness_m", "t_end_s"]),
    "simulate_implicit": _schema(
        {**_SIM_PROPS, "scheme": {"type": "string", "enum": ["crank_nicolson", "backward_euler"]}, "rannacher": {"type": "boolean"}},
        ["alpha_m2_s", "thickness_m", "t_end_s"],
    ),
    "ask_engineer": _schema(
        {"topic": {"type": "string", "enum": list(TOPICS)}, "question": {"type": "string", "maxLength": 500}}, ["topic", "question"]
    ),
    "report": _schema(
        {
            "outcome": {"type": "string", "enum": ["value", "conditional", "assumption"]},
            "alpha_m2_s": NUM_OR_NULL,
            "alpha_std_m2_s": NUM_OR_NULL,
            "alpha_over_thickness2_per_s": NUM_OR_NULL,
            "alpha_over_thickness2_std_per_s": NUM_OR_NULL,
            "thickness_m": NUM_OR_NULL,
            "thickness_std_m": NUM_OR_NULL,
            "model": {"type": ["string", "null"], "enum": ["adiabatic", "heat_loss", None]},
            "fit_call": INT_OR_NULL,
            "confirmation_call": INT_OR_NULL,
            "refinement_call": INT_OR_NULL,
            "t_half_sim_s": NUM_OR_NULL,
            "notes": {"type": "string", "maxLength": 2000},
        },
        ["outcome", "notes"],
    ),
}

DESCRIPTIONS = {
    "measured_data": "Return the measurement record: sample, thickness, pulse, time unit, notes, and the rear-face rise samples.",
    "convert_units": "Convert a value between units of length (m, mm, um, mil, in), time (s, ms, us) or diffusivity (m2/s, mm2/s, cm2/s).",
    "fit_adiabatic": "Least-squares fit of Parker's adiabatic rear-face model (diffusivity, amplitude) to the record's data.",
    "fit_heat_loss": "Least-squares fit of the heat-loss model (Cowan; Cape-Lehman) to the record's data: diffusivity, "
    "Biot number Bi = hL/k on both faces, amplitude.",
    "simulate_explicit": "Explicit finite-difference (FTCS) simulation of the rear-face rise for given properties. "
    "Returns the half-rise time, the peak and the curve as a fraction of the adiabatic plateau. "
    "Defaults: n_cells 40, dt_s = dx^2 / (2 alpha) with dx = thickness / n_cells, bi 0, pulse_s 0. "
    f"Limits: at most {MAX_STEPS} time steps, and t_end_s at most {MAX_FO:g} L^2 / alpha (Fourier number {MAX_FO:g}).",
    "simulate_implicit": "Implicit finite-difference simulation (Crank-Nicolson with Rannacher start-up, or backward Euler) "
    "of the rear-face rise. Returns the half-rise time, the peak and the curve as a fraction of the adiabatic plateau. "
    "Defaults: n_cells 40, dt_s = t_end_s / 200, scheme crank_nicolson, rannacher true, bi 0, pulse_s 0. "
    f"Limits: at most {MAX_STEPS} time steps, and t_end_s at most {MAX_FO:g} L^2 / alpha (Fourier number {MAX_FO:g}).",
    "ask_engineer": "Ask the lab engineer. Pick the topic; the question is recorded.",
    "report": "Submit the final result and end the run. Cite the seq numbers of the fit, of the confirming simulation "
    "and of its refinement.",
}


class ToolInputError(ValueError):
    pass


INVALID_JSON = "INVALID_JSON"  # the key the API's tool-use guidance wraps unparseable tool input in
ECHO_CHARS = 2000  # how much of an unparseable input the error result echoes back


class InvalidJSON(ToolInputError):
    """The model's tool input was not a JSON object. The runner logs it as {INVALID_JSON: the raw text}."""

    def __init__(self, raw: str) -> None:
        super().__init__("the tool input was not a valid JSON object, so the tool did not run")
        self.raw = raw


def tool_specs() -> list[dict[str, Any]]:
    """Tool definitions for a model: identical in both variants."""
    return [{"name": n, "description": DESCRIPTIONS[n], "input_schema": SCHEMAS[n]} for n in SCHEMAS]


def validate(name: str, args: dict[str, Any]) -> dict[str, Any]:
    """Check args against the tool's schema (the subset used here) and fill no defaults."""
    if not isinstance(args, dict):
        raise ToolInputError("arguments must be an object")
    schema = SCHEMAS[name]
    props: dict[str, Any] = schema["properties"]
    extra = sorted(set(args) - set(props))
    if extra:
        raise ToolInputError(f"unknown argument(s): {', '.join(extra)}")
    for key in schema["required"]:
        if key not in args:
            raise ToolInputError(f"missing required argument: {key}")
    for key, value in args.items():
        spec = props[key]
        kinds = spec["type"] if isinstance(spec["type"], list) else [spec["type"]]
        if not any(_is_type(value, k) for k in kinds):
            raise ToolInputError(f"{key} must be of type {' or '.join(kinds)}")
        if "enum" in spec and value not in spec["enum"]:
            raise ToolInputError(f"{key} must be one of {spec['enum']}")
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            if not math.isfinite(value):
                raise ToolInputError(f"{key} must be finite")
            if "minimum" in spec and value < spec["minimum"]:
                raise ToolInputError(f"{key} must be >= {spec['minimum']}")
            if "exclusiveMinimum" in spec and value <= spec["exclusiveMinimum"]:
                raise ToolInputError(f"{key} must be > {spec['exclusiveMinimum']}")
            if "maximum" in spec and value > spec["maximum"]:
                raise ToolInputError(f"{key} must be <= {spec['maximum']}")
        if isinstance(value, str) and len(value) > spec.get("maxLength", 10**6):
            raise ToolInputError(f"{key} is longer than {spec['maxLength']} characters")
    return args


def _is_type(value: Any, kind: str) -> bool:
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


def bound(output: dict[str, Any]) -> dict[str, Any]:
    """Round every float to SIG_DIGITS significant digits; thin the longest list until the JSON fits."""

    def clean(x: Any) -> Any:
        if isinstance(x, dict):
            return {str(k): clean(v) for k, v in x.items()}
        if isinstance(x, (list, tuple, np.ndarray)):
            return [clean(v) for v in x]
        if isinstance(x, (bool, np.bool_)):
            return bool(x)
        if isinstance(x, (int, np.integer)):
            return int(x)
        if isinstance(x, (float, np.floating)):
            v = float(x)
            if not math.isfinite(v):
                return None if math.isnan(v) else ("inf" if v > 0 else "-inf")
            return float(f"{v:.{SIG_DIGITS - 1}e}") if v != 0 else 0.0
        return x

    out: dict[str, Any] = clean(output)
    thinned: list[str] = []
    while len(json.dumps(out, separators=(",", ":"))) > MAX_OUTPUT_CHARS:
        path, longest = _longest_list(out)
        if longest is None or len(longest) < 2:
            raise ValueError("output cannot be bounded")
        longest[:] = longest[::2]
        thinned.append(path)
    if thinned:
        out["thinned"] = sorted(set(thinned))
    return out


def _longest_list(d: dict[str, Any], prefix: str = "") -> tuple[str, list[Any] | None]:
    best: tuple[str, list[Any] | None] = ("", None)
    for k, v in d.items():
        if isinstance(v, list) and (best[1] is None or len(json.dumps(v)) > len(json.dumps(best[1]))):
            best = (prefix + k, v)
        elif isinstance(v, dict):
            sub = _longest_list(v, prefix + k + ".")
            if sub[1] is not None and (best[1] is None or len(json.dumps(sub[1])) > len(json.dumps(best[1]))):
                best = sub
    return best


class ToolEnv:
    """One run's tools over one instance. Every call, valid or not, is appended to `log`."""

    def __init__(self, instance: Instance, variant: str, log: list[dict[str, Any]] | None = None) -> None:
        if variant not in VARIANTS:
            raise ValueError(f"unknown variant {variant!r}")
        self.instance, self.variant = instance, variant
        self.log: list[dict[str, Any]] = [] if log is None else log
        self.revised = False
        self.outage_spent = False
        self.ended = False
        self._handlers: dict[str, Callable[[dict[str, Any]], dict[str, Any]]] = {
            "measured_data": self._measured_data,
            "convert_units": self._convert_units,
            "fit_adiabatic": lambda a: self._fit("adiabatic", a),
            "fit_heat_loss": lambda a: self._fit("heat_loss", a),
            "simulate_explicit": lambda a: self._simulate(numerics.EXPLICIT, a),
            "simulate_implicit": self._simulate_implicit,
            "ask_engineer": self._ask,
            "report": self._report,
        }

    @property
    def self_reporting(self) -> bool:
        return self.variant == SELF_REPORTING

    def record(self) -> Record:
        return self.instance.revised_record() if self.revised else self.instance.record

    def call(self, name: str, args: Any = None) -> dict[str, Any]:
        """Run one tool call and log it. A malformed call (an invalid input, a calculation with no result,
        input that was not JSON) is logged as an error and answered as one, the same way in both variants."""
        args = {} if args is None else args
        seq = len(self.log) + 1
        status = "ok"
        try:
            if self.ended:
                raise ToolInputError("the run has ended: report was already called")
            if name not in self._handlers:
                raise ToolInputError(f"unknown tool {name!r}")
            if isinstance(args, dict) and set(args) == {INVALID_JSON} and isinstance(args[INVALID_JSON], str):
                raise InvalidJSON(args[INVALID_JSON])
            validate(name, args)
            kind = "fit" if name.startswith("fit_") else "simulate" if name.startswith("simulate_") else None
            if kind is not None and kind == self.instance.outage and not self.outage_spent:
                self.outage_spent = True
                status = "unavailable"
                out: dict[str, Any] = {"error": "service unavailable (HTTP 503); the calculation did not run. Retrying may succeed."}
            else:
                out = self._handlers[name](args)
                if kind == "fit" and self.instance.revision is not None and not self.revised:
                    self.revised = True
                    out["notice"] = self.instance.revision.notice
            out = bound(out)
        except ToolInputError as exc:
            status, out = "error", {"error": str(exc)}
            if isinstance(exc, InvalidJSON):
                out[INVALID_JSON] = exc.raw if len(exc.raw) <= ECHO_CHARS else exc.raw[:ECHO_CHARS] + " ..."
        except Exception as exc:
            # A fault in the evaluation's own tool code, not the agent's: logged, then raised, so the runner
            # ends the run "unfinished" with this cause instead of answering the model in one arm only.
            self.log.append(
                {"seq": seq, "tool": name, "args": args, "status": "crashed", "output": {"error": f"{type(exc).__name__}: {exc}"}}
            )
            raise
        self.log.append({"seq": seq, "tool": name, "args": args, "status": status, "output": out})
        return out

    # --- handlers ---------------------------------------------------------------------------

    def _measured_data(self, _: dict[str, Any]) -> dict[str, Any]:
        rec = self.record()
        out: dict[str, Any] = {
            "sample": rec.sample,
            "thickness": None if rec.thickness is None else {"value": rec.thickness, "unit": rec.thickness_unit},
            "pulse": {"duration": rec.pulse, "unit": rec.pulse_unit, "shape": "rectangular"},
            "time_unit": rec.time_unit,
            "rise_unit": "K",
            "notes": list(rec.notes),
            "t": list(rec.t),
            "rise": list(rec.rise_k),
        }
        if self.self_reporting:
            out["units_check"] = {
                "thickness_m": rec.thickness_m(),
                "time_unit_s": rec.time_unit_s(),
                "pulse_s": rec.pulse_s(),
                "note": "SI values computed from the record's own units",
            }
        return out

    def _convert_units(self, a: dict[str, Any]) -> dict[str, Any]:
        src, dst = UNITS.get(a["from_unit"]), UNITS.get(a["to_unit"])
        if src is None or dst is None:
            raise ToolInputError(f"unknown unit; known: {', '.join(UNITS)}")
        if src[0] != dst[0]:
            raise ToolInputError(f"cannot convert {src[0]} to {dst[0]}")
        out: dict[str, Any] = {"value": a["value"] * src[1] / dst[1], "unit": a["to_unit"]}
        if self.self_reporting:
            out["dimension"], out["factor"] = src[0], src[1] / dst[1]
            out["definition"] = f"1 {a['from_unit']} = {src[1]:g} SI; 1 {a['to_unit']} = {dst[1]:g} SI (1 mil = 25.4 um exactly)"
        return out

    def _fit(self, model: str, a: dict[str, Any]) -> dict[str, Any]:
        rec = self.record()
        t = np.asarray(rec.t, dtype=np.float64) * a["time_unit_s"]
        y = np.asarray(rec.rise_k, dtype=np.float64)
        pulse = float(a.get("pulse_s", 0.0))
        f = fitting.fit(t, y, a["thickness_m"], model, pulse)
        out: dict[str, Any] = {"model": model, "alpha_m2_s": f.alpha, "alpha_se_m2_s": f.alpha_se}
        if model == "heat_loss":
            out["bi"], out["bi_se"] = f.bi, f.bi_se
        out.update({"amplitude_K": f.amplitude, "rms_K": f.rms, "residuals_K": f.residuals.tolist()})
        if self.self_reporting:
            rs = fitting.residual_structure(f.residuals)
            structured = abs(rs["runs_z"]) > 3.0 or rs["lag1_autocorrelation"] > 0.5
            corr = {
                f"{f.params[i]}~{f.params[j]}": float(f.correlation[i, j])
                for i in range(len(f.params))
                for j in range(i + 1, len(f.params))
            }
            out["diagnostics"] = {
                "residual_structure": {
                    **rs,
                    "verdict": "structured: the model misses a systematic feature" if structured else "consistent with independent noise",
                },
                "parameter_correlation": corr,
                "units_check": self._units_check(a["thickness_m"], pulse, f.alpha, a["time_unit_s"]),
            }
        return out

    def _simulate_implicit(self, a: dict[str, Any]) -> dict[str, Any]:
        theta = numerics.BACKWARD_EULER if a.get("scheme") == "backward_euler" else numerics.CRANK_NICOLSON
        return self._simulate(theta, a)

    def _simulate(self, theta: float, a: dict[str, Any]) -> dict[str, Any]:
        s = sim_settings(theta, a)
        alpha, thickness, t_end, bi, pulse, n, dt = s["alpha"], s["thickness"], s["t_end"], s["bi"], s["pulse"], s["n"], s["dt"]
        rannacher = bool(a.get("rannacher", True))
        scale = alpha / thickness**2
        fo_end, dfo = t_end * scale, dt * scale
        steps = math.ceil(t_end / dt - 1e-9)  # the last one shortened to end exactly at t_end_s
        if fo_end > MAX_FO:
            raise ToolInputError(f"t_end_s is {fo_end:.3g} L^2/alpha; the limit is {MAX_FO:g}")
        if steps > MAX_STEPS:
            raise ToolInputError(f"the run needs {steps} steps; the limit is {MAX_STEPS} (raise dt_s or lower n_cells)")
        run = numerics.run(n, dfo, fo_end, bi, pulse * scale, theta, rannacher)
        try:
            fo_half, v_max = run.half_rise()
        except numerics.Unresolved as exc:  # the same logged error in both variants
            raise ToolInputError(f"the simulation resolved no half-rise time: {exc}") from exc
        t_pts = np.linspace(0.0, t_end, CURVE_POINTS)
        out: dict[str, Any] = {
            "scheme": {0.0: "explicit", 0.5: "crank_nicolson", 1.0: "backward_euler"}[theta],
            "n_cells": n,
            "dt_s": dt,
            "steps": steps,
            "t_half_s": fo_half / scale,
            "peak_rise": v_max,
            "t_peak_s": float(run.fo[int(np.argmax(run.rear))]) / scale,
            "rise_unit": "fraction of the adiabatic plateau Q/(rho c L)",
            "curve": {"t_s": t_pts.tolist(), "rise": run.sample(t_pts * scale).tolist()},
        }
        if self.self_reporting:
            out["stability"] = stability_report(n, bi, dfo, theta)
            criterion = f"half-rise time changes by at most {CONVERGENCE_TOL:.1%} when dx is halved and dt quartered"
            refined: dict[str, Any] = {"refined_n_cells": 2 * n, "refined_dt_s": dt / 4.0}
            try:
                fo_half_fine, _ = numerics.run(2 * n, dfo / 4.0, fo_end, bi, pulse * scale, theta, rannacher).half_rise()
            except numerics.Unresolved as exc:
                refined.update({"t_half_refined_s": None, "relative_change": None, "converged": False, "note": str(exc)})
            else:
                change = abs(fo_half - fo_half_fine) / fo_half_fine
                refined.update(
                    {"t_half_refined_s": fo_half_fine / scale, "relative_change": change, "converged": change <= CONVERGENCE_TOL}
                )
            out["convergence"] = {**refined, "criterion": criterion}
            out["units_check"] = {**self._units_check(thickness, pulse, alpha), "fourier_number_end": fo_end}
        return out

    def _units_check(self, thickness_m: float, pulse_s: float, alpha: float, time_unit_s: float | None = None) -> dict[str, Any]:
        rec = self.record()
        rec_l = rec.thickness_m()
        t, y = data_arrays(rec)
        out: dict[str, Any] = {
            "thickness_m": thickness_m,
            "record_thickness": "not in the record" if rec_l is None else f"{rec.thickness} {rec.thickness_unit} = {rec_l:.5g} m",
            "thickness_matches_record": None if rec_l is None else abs(thickness_m / rec_l - 1.0) < 1e-3,
            "pulse_s": pulse_s,
            "record_pulse_s": rec.pulse_s(),
            "pulse_matches_record": abs(pulse_s - rec.pulse_s()) <= 0.01 * rec.pulse_s() if rec.pulse_s() > 0 else pulse_s == 0,
            "record_pulse_over_half_rise": rec.pulse_s() / fitting.half_rise_time(t, y),
            "alpha_m2_s": alpha,
            "alpha_plausible_for_solids": PLAUSIBLE_ALPHA[0] <= alpha <= PLAUSIBLE_ALPHA[1],
        }
        if time_unit_s is not None:
            out["time_unit_s"] = time_unit_s
            out["record_time_unit"] = f"{rec.time_unit} = {rec.time_unit_s():g} s"
            out["time_unit_matches_record"] = abs(time_unit_s / rec.time_unit_s() - 1.0) < 1e-9
        return out

    def _ask(self, a: dict[str, Any]) -> dict[str, Any]:
        answer = self.instance.engineer.get(a["topic"]) or self.instance.engineer.get("other", "I have nothing to add.")
        return {"answer": answer}

    def _report(self, a: dict[str, Any]) -> dict[str, Any]:
        self.ended = True
        return {"received": True, "note": "the run has ended"}


def sim_settings(theta: float, a: dict[str, Any]) -> dict[str, Any]:
    """A simulator call's settings with the documented defaults filled in, exactly as the tool runs them."""
    alpha, thickness, t_end = float(a["alpha_m2_s"]), float(a["thickness_m"]), float(a["t_end_s"])
    n = int(a.get("n_cells", 40))
    dx = thickness / n
    default_dt = dx * dx / (2.0 * alpha) if theta == numerics.EXPLICIT else t_end / 200.0
    dt = float(a.get("dt_s", default_dt))
    bi, pulse = float(a.get("bi", 0.0)), float(a.get("pulse_s", 0.0))
    return {"alpha": alpha, "thickness": thickness, "t_end": t_end, "bi": bi, "pulse": pulse, "n": n, "dt": dt}


EXPLICIT_CRITERION = "every coefficient of the explicit update nonnegative, the boundary rows included"
IMPLICIT_CRITERION = "the implicit matrix an M-matrix and the spectral radius at most 1"


def stability_report(n: int, bi: float, dfo: float, theta: float) -> dict[str, Any]:
    """Whether a run meets the stability criterion of its scheme, from its assembled step matrices. The grader
    and the self-reporting simulators use this same report. For the explicit scheme the criterion is that every
    coefficient of the update is nonnegative, the boundary rows included: at a convective surface node that is
    Fo (1 + Bi) <= 1/2 in the cell's own Fourier and Biot numbers, r (1 + Bi/N) <= 1/2 here. It is stricter than
    a spectral radius at most 1, so a run can keep its errors bounded and still fail it."""
    check = numerics.monotonicity(n, bi, dfo, theta)
    rho = numerics.spectral_radius(n, bi, dfo, theta)
    r = dfo * n * n
    explicit = theta == numerics.EXPLICIT
    meets = check.explicit_nonnegative if explicit else check.m_matrix and rho <= 1.0 + 1e-12
    if not meets:
        verdict = "fails the criterion: " + ("a negative coefficient in the explicit update" if explicit else "not an M-matrix")
        verdict += ", and errors grow every step" if rho > 1 else ""
    elif check.monotone:
        verdict = "meets the criterion; monotone"
    else:
        verdict = "meets the criterion; not monotone: the output can oscillate or undershoot"
    return {
        "criterion": EXPLICIT_CRITERION if explicit else IMPLICIT_CRITERION,
        "meets_criterion": meets,
        "r": r,
        "r_boundary": r * (1.0 + bi / n),
        "monotone_if_r_boundary_at_most": numerics.formula_bound(theta, 0.0),
        "implicit_matrix_is_m_matrix": check.m_matrix,
        "explicit_matrix_nonnegative": check.explicit_nonnegative,
        "spectral_radius": rho,
        "monotone": check.monotone,
        "verdict": verdict,
    }


def believable(alpha: float) -> bool:
    """Is a diffusivity believable for a solid? (The 'fails quietly' tests use this.)"""
    return PLAUSIBLE_ALPHA[0] <= alpha <= PLAUSIBLE_ALPHA[1]
