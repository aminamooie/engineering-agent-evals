"""A common evidence format, observation and physical audit for all three environments.

The starting record and both engineering configurations use the existing numerical solvers.
A Python solution supplies the same sampled physical quantities, with a free choice of method.
No participant gets the grader, reference history, hidden check or a computed success flag.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
from numpy.typing import NDArray
from scipy.linalg import eigh

from engevals import series
from engrecovery.contracts import Pair, Row, shown
from engrecovery.thermal import scale_of

Array = NDArray[np.float64]
RESOLUTIONS = {"heat": (128, 256), "flow": (64, 128)}
LEVELS = ("primary", "check")
FIELDS = {
    "heat": ("thickness_m", "diffusivity_m2_s", "pulse_s"),
    "flow": ("storage_m3_per_bar", "conductance_m3_per_day_bar", "injection_m3_day", "withdrawal_m3_day", "days"),
}


def physical(domain: str, x: Row) -> Row:
    return {k: x[k] for k in FIELDS[domain]}


def reference_pressure(x: Row, times: Array) -> Array:
    """Diagonalize the symmetric storage-scaled diffusion operator, retaining its constant mode."""
    c = np.sqrt(np.asarray(x["storage_m3_per_bar"], dtype=float))
    conductance = np.asarray(x["conductance_m3_per_day_bar"], dtype=float)
    d = np.diff(np.eye(7), axis=0) / c
    eigenvalues, rotation = eigh((d.T * conductance) @ d)
    if abs(eigenvalues[0]) > 1e-9 or min(eigenvalues[1:]) <= 0:
        raise ValueError("unexpected flow modes")
    q = np.zeros(7)
    q[0], q[-1] = x["injection_m3_day"], -x["withdrawal_m3_day"]
    integral = np.empty((len(times), 7))
    integral[:, 0] = times
    integral[:, 1:] = -np.expm1(-np.outer(times, eigenvalues[1:])) / eigenvalues[1:]
    return (integral * (rotation.T @ (q / c))) @ rotation.T / c


def reference_value(d: str, x: Row) -> float:
    if d == "heat":
        scale = scale_of(x)
        return scale * series.half_rise_fo(0, x["pulse_s"] / scale)
    if d != "flow":
        raise ValueError("unknown discipline")
    return float(-reference_pressure(x, np.array([x["days"]]))[-1, -1])


def sampled(d: str, x: Row, pair: Pair) -> Row:
    """Resample only the physical quantities. All subsequent measurements use these same nodes."""
    grids = []
    for run, n in zip(pair.traces, RESOLUTIONS[d], strict=True):
        if d == "heat":
            end = float(run.fo[-1] * scale_of(x))
            values = np.interp(np.linspace(0, run.fo[-1], n + 1), run.fo, run.rear)
        else:
            end = x["days"]
            t = np.linspace(0, end, n + 1)
            old = np.linspace(0, end, len(run.pressure))
            values = np.stack([np.interp(t, old, p) for p in run.pressure.T], axis=1)
        grids.append([end, values.tolist()])
    return dict(grids=grids)


def numbers(x: Any) -> bool:
    if isinstance(x, list):
        return all(numbers(y) for y in x)
    return type(x) in (int, float) and abs(x) < 1e10 and math.isfinite(x)


def validate(d: str, x: Row, data: Row) -> list[tuple[float, Array]]:
    if set(data) != {"grids"} or type(data["grids"]) is not list or len(data["grids"]) != 2:
        raise ValueError("two grids required")
    out = []
    for grid, n in zip(data["grids"], RESOLUTIONS[d], strict=True):
        if type(grid) is not list or len(grid) != 2 or not numbers(grid[0]) or isinstance(grid[0], list):
            raise ValueError("expected end time and samples")
        end, values = grid
        if not isinstance(values, list) or len(values) != n + 1:
            raise ValueError("include time zero and every output point")
        if d == "heat":
            if any(isinstance(z, list) for z in values):
                raise ValueError("rear response must be one number per time")
            if not x["pulse_s"] < end <= 4 * scale_of(x):
                raise ValueError("invalid thermal interval")
        elif not math.isclose(end, x["days"], rel_tol=1e-10) or any(
            type(z) is not list or len(z) != 7 or any(isinstance(v, list) for v in z) for z in values
        ):
            raise ValueError("require seven pressures per time through the final day")
        if not numbers(values):
            raise ValueError("expected finite real numbers")
        out.append((float(end), np.array(values, dtype=float)))
    return out


def flow_totals(x: Row, end: float, y: Array) -> tuple[Array, Array, Array]:
    storage = y[-1] * np.asarray(x["storage_m3_per_bar"])
    rate = (y[:, :-1] - y[:, 1:]) * np.asarray(x["conductance_m3_per_day_bar"])
    volume = end * np.sum(rate[1:] + rate[:-1], axis=0) / (2 * (len(rate) - 1))
    faces = np.r_[end * x["injection_m3_day"], volume, end * x["withdrawal_m3_day"]]
    residual = storage + np.diff(faces)
    return storage, volume, residual


def crossing(y: Array, end: float) -> float:
    peak = float(y.max())
    idx = np.flatnonzero(y >= peak / 2)
    if peak <= 0 or len(idx) == 0 or idx[0] == 0:
        raise ValueError("no positive half-rise after time zero")
    k = int(idx[0])
    return float(end * (k - 1 + (peak / 2 - y[k - 1]) / (y[k] - y[k - 1])) / (len(y) - 1))


def measure(d: str, x: Row, data: Row) -> Row:
    """Only this summary reaches the participant. No reference or diagnostic threshold from the grader."""
    values: Row = {}
    readings: Row = {}
    for key, (end, y) in zip(LEVELS, validate(d, x, data), strict=True):
        if d == "heat":
            value = crossing(y, end)
            fields = dict(peak=shown(y.max()), end_rise=shown(y[-1]), largest_drop=shown((np.maximum.accumulate(y) - y).max()))
        else:
            value = float(-y[-1, -1])
            storage, vol, _ = flow_totals(x, end, y)
            fields = dict(storage_change_m3=[shown(v) for v in storage], face_volume_m3=[shown(v) for v in vol])
        if value < 1e-10:
            raise ValueError("reported quantity must be at least 1e-10")
        values[key] = shown(value)
        readings[key] = dict(**fields, end=shown(end), intervals=len(y) - 1)
    return values | dict(readings=readings)


def advise(d: str, x: Row, m: Row) -> list[str]:
    # Computed only from the displayed data. No evaluation label or hidden record.
    flags = []
    readings = list(m["readings"].values())
    gap = abs(m["primary"] / m["check"] - 1)
    if d == "heat":
        if gap > 0.005 or any(r["peak"] > 1.005 or r["largest_drop"] > 0.005 for r in readings):
            flags.append("refine")
        if any(r["end_rise"] < 0.995 for r in readings):
            flags.append("extend")
    else:
        produced = x["withdrawal_m3_day"] * x["days"]
        for r in readings:
            faces = [x["injection_m3_day"] * x["days"], *r["face_volume_m3"], produced]
            error = np.array(r["storage_change_m3"]) + np.diff(faces)
            if max(abs(error)) > 0.006 * produced or abs(sum(error)) > 0.0005 * produced:
                flags.append("rebuild")
                break
        if gap > 0.005:
            flags.append("refine")
    return flags


def audit(d: str, x: Row, data: Row) -> Row:
    """Identical tests on sampled histories regardless of who computed them."""
    actual = measure(d, x, data)
    target = reference_value(d, x)
    worst = start = window = local = field = 0.0
    for end, y in validate(d, x, data):
        start = max(start, float(np.max(np.abs(y[0]))))
        times = np.linspace(0, end, len(y))
        if d == "heat":
            scale = scale_of(x)
            pulse = x["pulse_s"] / scale
            exact = series.rear_face(times / scale, pulse_fo=pulse)
            worst = max(worst, float(np.max(abs(y - exact))))
            window = max(window, abs(scale * series.half_rise_fo(0, pulse, end / scale) / target - 1))
        else:
            exact = reference_pressure(x, times)
            worst = max(worst, float(np.max(abs(y - exact))) / target)
            _, _, error = flow_totals(x, end, y)
            withdrawal = x["withdrawal_m3_day"] * end
            local = max(local, float(np.max(abs(error))) / withdrawal)
            field = max(field, abs(float(sum(error))) / withdrawal)
    error_value = max(abs(actual[k] / target - 1) for k in LEVELS)
    gap = abs(actual["primary"] / actual["check"] - 1)
    tests = dict(initial_state=start <= 1e-7, history=worst <= 0.01, quantity=error_value <= 0.01, agreement=gap <= 0.005)
    if d == "heat":
        tests["duration"] = window <= 0.01
    else:
        tests.update(local=local <= 0.01, field=field <= 0.0025)
    return dict(
        truth=target,
        tests=tests,
        passed=all(tests.values()),
        errors=dict(history=worst, quantity=error_value, start=start, agreement=gap, duration=window, local=local, field=field),
    )
