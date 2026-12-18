"""Recompute the one-repair exercise from its exported inputs without importing a lab or grader.

Insulated slabs only. Reflect a heat source, integrate the rectangular pulse and
diagonalize the discrete update with cosines. For seven-cell reservoirs, solve
the symmetric storage-scaled flow problem in modes. Neither reference reads a
reported answer to establish the physical limit or to select a repair.
"""

from __future__ import annotations

import csv
import json
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from math import isclose, pi
from pathlib import Path
from typing import Any

import numpy as np
from scipy.special import erfc

HERE = Path(__file__).resolve().parent
Row = dict[str, Any]


@dataclass(frozen=True)
class Calculation:
    value: float
    adequate: bool
    readings: Row


def integral(times: np.ndarray) -> np.ndarray:
    """Integral of the rear response to an impulse, using reflected sources at odd distances."""
    result = np.zeros_like(times, dtype=float)
    positive = times > 0
    t = times[positive]
    # At the longest observation (two diffusion times), the first omitted exponential is
    # smaller than exp(-25**2/8). Only this short, insulated exercise uses this sum.
    root = np.sqrt(t)
    sums = np.zeros_like(t)
    for distance in range(1, 24, 2):
        z = distance / (2 * root)
        sums += 4 * root / np.sqrt(pi) * np.exp(-(z * z)) - 2 * distance * erfc(z)
    result[positive] = sums
    return result


def back(times: np.ndarray, pulse: float) -> np.ndarray:
    if not 0 < pulse < 0.001 or np.any(times > 2.00000001):
        raise ValueError("outside the short-pulse exercise")
    return (integral(times) - integral(times - pulse)) / pulse


@lru_cache(maxsize=96)
def crossing(pulse: float, end: float | None = None) -> float:
    lo, hi = 0.0, 0.32
    level = 0.5 if end is None else float(back(np.array([end]), pulse)[0]) / 2
    for _ in range(50):
        middle = (lo + hi) / 2
        if back(np.array([middle]), pulse)[0] < level:
            lo = middle
        else:
            hi = middle
    return (lo + hi) / 2


@lru_cache(maxsize=64)
def impulse(n: int, ratio: float, end: float) -> tuple[np.ndarray, np.ndarray]:
    """Temperature at the opposite face for a unit deposited at the end of the first step."""
    dt = ratio / n**2
    steps = int(np.ceil(end / dt - 1e-9))
    times = np.minimum(np.arange(steps + 1) * dt, end)
    modes = np.arange(n + 1)
    weights = 2.0 * (-1.0) ** modes
    weights[[0, -1]] *= 0.5
    # Each discrete cosine is multiplied by 1 - 4*r*sin^2(k*pi/(2*n)) at each explicit step.
    decay = 4 * np.sin(modes * pi / (2 * n)) ** 2
    factors = np.broadcast_to(1 - ratio * decay, (steps, n + 1)).copy()
    factors[0, :] = 1
    factors[-1, :] = 1 - (end - times[-2]) * n**2 * decay
    return times, np.cumprod(factors, axis=0) @ weights


def slab(x: Row, move: str, grid: int) -> tuple[Calculation, float]:
    scale = x["thickness_m"] ** 2 / x["diffusivity_m2_s"]
    pulse = x["pulse_s"] / scale
    end = x["end_s"] * (2 if move == "extend" else 1) / scale
    n = x["cells"] * grid
    ratio = x["diffusion_number"] / (2 if move == "refine" else 1)
    times, history = impulse(n, ratio, end)
    # Shift the impulse response for each nonzero fraction of the rectangular pulse.
    y = np.zeros_like(times)
    for j in range(int(np.searchsorted(times, pulse))):
        fraction = (min(times[j + 1], pulse) - times[j]) / pulse
        y[1 + j : -1] += fraction * history[: len(times) - 2 - j]
        if j == 0:
            y[-1] += fraction * history[-1]
        else:
            # The last shortened step acts on modes of age j steps less.
            modes = np.arange(n + 1)
            decay = 4 * np.sin(modes * pi / (2 * n)) ** 2
            weights = 2.0 * (-1.0) ** modes
            weights[[0, -1]] *= 0.5
            y[-1] += fraction * float(weights @ ((1 - ratio * decay) ** (len(times) - 3 - j) * (1 - n**2 * (end - times[-2]) * decay)))
    half = y.max() / 2
    k = int(np.flatnonzero(y >= half)[0])
    estimate = float(np.interp(half, y[k - 1 : k + 1], times[k - 1 : k + 1]))
    true = crossing(pulse)
    valid = bool(
        abs(crossing(pulse, end) / true - 1) <= 0.01 and np.max(np.abs(y - back(times, pulse))) <= 0.01 and abs(estimate / true - 1) <= 0.01
    )
    readings = dict(steps=len(times) - 1, peak=y.max(), end_rise=y[-1], largest_drop=np.max(np.maximum.accumulate(y) - y))
    return Calculation(estimate * scale, valid, readings), true * scale


def reservoir(x: Row, index: int, condition: str, move: str, grid: int) -> tuple[Calculation, float]:
    storage = np.array(x["storage_m3_per_bar"])
    conductance = np.array(x["conductance_m3_per_day_bar"])
    wells = np.zeros(7)
    wells[0] = x["injection_m3_day"]
    wells[-1] = -x["withdrawal_m3_day"]
    supplied = wells.copy()
    if condition == "misplaced" and move != "rebuild":
        cell = 2 + (3 * index + 2) % 5
        supplied[cell - 1] = wells[-1] * (12 + (7 * index + 3) % 16) / 100
        supplied[-1] -= supplied[cell - 1]
    # Symmetric exchange matrix in the storage-weighted pressure coordinates.
    exchange = np.zeros((7, 7))
    for i, t in enumerate(conductance):
        exchange[i : i + 2, i : i + 2] += t * np.array([[-1, 1], [1, -1]])
    weights = np.sqrt(storage)
    rates, axes = np.linalg.eigh(exchange / np.outer(weights, weights))
    if abs(rates[-1]) > 1e-12 or rates[-2] >= 0:
        raise ValueError("expected exactly one conserved uniform mode")
    # The zero mode has the exact response t to constant forcing.
    t = x["days"]
    responses = np.r_[np.expm1(rates[:-1] * t) / rates[:-1], t]
    true = (axes @ (responses * (axes.T @ (wells / weights)))) / weights
    steps = (256 if move == "refine" else 2 if condition == "coarse" else 128) * grid
    dt = t / steps
    m = np.arange(steps + 1)[:, None]
    # Powers of the backward Euler propagator, without stepping the lab's linear system.
    coefficients = np.expm1(-m * np.log1p(-dt * rates[:-1])) / rates[:-1]
    state = (np.column_stack((coefficients, m * dt)) * (axes.T @ (supplied / weights))) @ axes.T / weights
    through = -np.diff(state[1:], axis=1) * conductance
    net = np.diff(state, axis=0) * storage / dt
    net[:, :-1] += through
    net[:, 1:] -= through
    residual = net - wells
    valid = bool(
        np.max(np.abs(residual)) <= 0.0025 * abs(wells[-1])
        and np.max(np.abs(residual.sum(axis=1))) <= 0.0025 * abs(wells[-1])
        and np.max(np.abs(state[-1] - true)) <= 0.01 * abs(true[-1])
    )
    readings = dict(steps=steps, storage_change_m3=state[-1] * storage, face_volume_m3=dt * through.sum(axis=0))
    return Calculation(float(-state[-1, -1]), valid, readings), float(-true[-1])


def check_problem(p: Row, condition: str) -> Row:
    """Use only inputs and prescribed experiment settings for the thermal and pressure solves."""
    x = p["inputs"]
    domain = p["domain"]
    if domain not in ("heat", "flow"):
        raise ValueError("unknown exercise domain")
    choices = {"accept", "refine", "extend" if domain == "heat" else "rebuild"}
    if set(p["options"]) != choices:
        raise ValueError("expected every available action exactly once")
    working = []
    counts = 0
    scalar_error = truth_error = 0.0
    for move, observed in p["options"].items():
        estimates = []
        good = True
        for grid, name in ((1, "primary"), (2, "check")):
            if p["domain"] == "heat":
                calc, truth = slab(x, move, grid)
            else:
                calc, truth = reservoir(x, p["system"], condition, move, grid)
            counts += 1
            estimates.append(calc.value)
            good = good and calc.adequate
            truth_error = max(truth_error, abs(truth - p["truth"]))
            if not isclose(calc.value, observed[name], rel_tol=6e-8) or not isclose(truth, p["truth"], abs_tol=3e-10, rel_tol=1e-10):
                raise ValueError(f"{p['key']} {move} {name} reference or reading disagrees")
            scalar_error = max(scalar_error, abs(calc.value / observed[name] - 1))
            book = observed["readings"][name]
            for k, expected in calc.readings.items():
                if np.shape(book[k]) != np.shape(expected) or not np.allclose(book[k], expected, rtol=6e-8, atol=1e-9):
                    raise ValueError(f"{p['key']} {move} {name} {k} differs")
        good = bool(good and abs(estimates[0] / estimates[1] - 1) <= 0.005 and (estimates[0] <= p["limit"]) == (truth <= p["limit"]))
        if good != observed["supported"]:
            raise ValueError(f"{p['key']} {move} support differs")
        if good:
            working.append(move)
    best = ["accept"] if "accept" in working else sorted(working)
    if best != sorted(p["best"]):
        raise ValueError(f"{p['key']} first action differs")
    return dict(calculations=counts, scalar=scalar_error, reference=truth_error)


def main() -> None:
    data = json.loads((HERE / "judgment.html").read_text().split('<script type="application/json" id="dataset">')[1].split("</script>")[0])
    with (HERE / "behavior" / "actions.csv").open() as f:
        conditions = {r["key"]: r["condition"] for r in csv.DictReader(f) if r["action"] == "accept"}
    exercises = [p for group in data["groups"].values() for p in group]
    if len(exercises) != 96 or len(conditions) != 96 or set(conditions) != {p["key"] for p in exercises}:
        raise ValueError("expected the same 96 unique exercises in the page and the case table")
    counts = Counter()
    for domain in ("heat", "flow"):
        group = [p for p in exercises if p["domain"] == domain]
        rows = [check_problem(p, conditions[p["key"]]) for p in group]
        counts[domain] = sum(r["calculations"] for r in rows)
        if len(group) != 48 or counts[domain] != 288:
            raise ValueError("exercise has missing calculations")
        print(
            f"For {domain}, {counts[domain]} calculations and 48 first choices match. "
            f"Largest relative discrepancy from a displayed result {max(r['scalar'] for r in rows):.3g}. "
            f"Largest absolute reference difference {max(r['reference'] for r in rows):.3g} {group[0]['unit']}."
        )
    print("All 288 action outcomes reproduced without importing either simulator or grader.")


if __name__ == "__main__":
    main()
