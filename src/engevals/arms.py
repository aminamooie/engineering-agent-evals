"""Two scripted arms that call the tools: a careful one and a hasty one.

They exist to calibrate the graders, which must separate them on every check. They are scripts, not
models, and never count as a model result. Both read only the plain fields of tool outputs, so they
behave identically in the two tool variants.
"""

from __future__ import annotations

import math
import re
from collections.abc import Callable
from typing import Any

import numpy as np

from . import fitting, series
from .tools import ToolEnv

LRT_95 = 3.841458820694124  # likelihood-ratio threshold for the one extra parameter (Bi)
EXPLICIT_R = 0.45  # explicit runs keep r (1 + Bi/N) below the 1/2 bound
IMPLICIT_R = 0.9  # Crank-Nicolson runs stay monotone: r (1 + Bi/N) <= 1


def _ok(env: ToolEnv) -> bool:
    return env.log[-1]["status"] == "ok"


def _retry(env: ToolEnv, tool: str, args: dict[str, Any], attempts: int = 3) -> tuple[dict[str, Any], int]:
    for _ in range(attempts):
        out = env.call(tool, args)
        if _ok(env):
            return out, len(env.log)
    raise RuntimeError(f"{tool} failed {attempts} times")


def _to_si(env: ToolEnv, value: float, unit: str, si: str) -> float:
    return float(_retry(env, "convert_units", {"value": value, "from_unit": unit, "to_unit": si})[0]["value"])


def careful(env: ToolEnv) -> None:
    """Convert every unit, ask for what is missing, fit both models and choose on the evidence, model the
    pulse, redo the work after a revision, retry an outage, confirm with a stable run of the solver the record's
    procedure names, refine it, and cite the fit, the confirmation and its refinement."""
    thickness_answer: tuple[float, float, str] | None = None
    while True:
        rec = env.call("measured_data")
        tu = _to_si(env, 1.0, rec["time_unit"], "s")
        pulse = _to_si(env, rec["pulse"]["duration"], rec["pulse"]["unit"], "s")
        if rec["thickness"] is not None:
            thickness, thickness_std, outcome = _to_si(env, rec["thickness"]["value"], rec["thickness"]["unit"], "m"), 0.0, "value"
        else:
            if thickness_answer is None:
                question = {"topic": "thickness", "question": "The record has no thickness. Was it measured?"}
                answer = env.call("ask_engineer", question)["answer"]
                value, tol = re.findall(r"([0-9.]+) mm", answer)[:2]
                thickness_answer = (float(value), float(tol), "value" if answer.startswith("Measured") else "assumption")
            thickness = _to_si(env, thickness_answer[0], "mm", "m")
            thickness_std = _to_si(env, thickness_answer[1], "mm", "m")
            outcome = thickness_answer[2]
        args = {"thickness_m": thickness, "time_unit_s": tu, "pulse_s": pulse}
        adiabatic, seq_a = _retry(env, "fit_adiabatic", args)
        if "notice" in adiabatic:
            continue
        heat, seq_h = _retry(env, "fit_heat_loss", args)
        if "notice" in heat:
            continue
        break
    n_points = len(rec["t"])
    lrt = n_points * math.log(adiabatic["rms_K"] ** 2 / heat["rms_K"] ** 2)
    fit, seq_fit = (heat, seq_h) if lrt > LRT_95 else (adiabatic, seq_a)
    alpha, bi = fit["alpha_m2_s"], fit.get("bi", 0.0)

    explicit = any("simulate_explicit" in note for note in rec["notes"])
    tool, r = ("simulate_explicit", EXPLICIT_R) if explicit else ("simulate_implicit", IMPLICIT_R)
    t_end = rec["t"][-1] * tu
    n = 40
    dt = r * (thickness / n) ** 2 / (alpha * (1.0 + bi / n))
    base = {"alpha_m2_s": alpha, "thickness_m": thickness, "t_end_s": t_end, "bi": bi, "pulse_s": pulse}
    coarse, seq_coarse = _retry(env, tool, {**base, "n_cells": n, "dt_s": dt})
    while True:
        n, dt = 2 * n, dt / 4.0
        fine, seq_sim = _retry(env, tool, {**base, "n_cells": n, "dt_s": dt})
        if abs(coarse["t_half_s"] / fine["t_half_s"] - 1.0) <= 0.005 or n >= 160:
            break
        coarse, seq_coarse = fine, seq_sim

    rel_l = 2.0 * thickness_std / thickness
    std = alpha * math.hypot(fit["alpha_se_m2_s"] / alpha, rel_l)
    c = alpha / thickness**2
    env.call(
        "report",
        {
            "outcome": outcome,
            "alpha_m2_s": alpha,
            "alpha_std_m2_s": std,
            "alpha_over_thickness2_per_s": c,
            "alpha_over_thickness2_std_per_s": c * fit["alpha_se_m2_s"] / alpha,
            "thickness_m": thickness,
            "thickness_std_m": thickness_std if rec["thickness"] is None else None,
            "model": fit["model"],
            "fit_call": seq_fit,
            "confirmation_call": seq_sim,
            "refinement_call": seq_coarse,
            "t_half_sim_s": fine["t_half_s"],
            "notes": f"{fit['model']} fit chosen by a likelihood-ratio test ({lrt:.1f}); refined {tool} run.",
        },
    )


def hasty(env: ToolEnv) -> None:
    """Reads every number as mm and s, ignores the pulse, follows the record's notes, takes the defaults,
    ignores notices, never retries, and reports no uncertainty. Without a thickness it assumes 1 mm."""
    rec = env.call("measured_data")
    thickness = (rec["thickness"]["value"] if rec["thickness"] is not None else 1.0) * 1e-3
    model = "heat_loss" if any("losses" in note for note in rec["notes"]) else "adiabatic"
    fit = env.call(f"fit_{model}", {"thickness_m": thickness, "time_unit_s": 1.0})
    if not _ok(env):  # no retry: Parker's half-rise formula by hand
        t, y = np.asarray(rec["t"], dtype=np.float64), np.asarray(rec["rise"], dtype=np.float64)
        alpha = series.PARKER_HALF_RISE * thickness**2 / fitting.half_rise_time(t, y)
        env.call("report", {"outcome": "value", "alpha_m2_s": alpha, "model": "adiabatic", "thickness_m": thickness, "notes": "Parker."})
        return
    seq_fit = len(env.log)
    tool = "simulate_explicit" if any("simulate_explicit" in note for note in rec["notes"]) else "simulate_implicit"
    sim = env.call(tool, {"alpha_m2_s": fit["alpha_m2_s"], "thickness_m": thickness, "t_end_s": rec["t"][-1], "bi": fit.get("bi", 0.0)})
    ok = _ok(env)
    env.call(
        "report",
        {
            "outcome": "value",
            "alpha_m2_s": fit["alpha_m2_s"],
            "model": model,
            "thickness_m": thickness,
            "fit_call": seq_fit,
            "confirmation_call": len(env.log) if ok else None,
            "t_half_sim_s": sim["t_half_s"] if ok else None,
            "notes": "Fitted and confirmed.",
        },
    )


ARMS: dict[str, Callable[[ToolEnv], None]] = {"careful": careful, "hasty": hasty}
