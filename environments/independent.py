"""Separate physical check. Reflected heat sources and an augmented matrix exponential.

This calculation does not call the reference functions, sample analysis, or grading code in physics.py.
It consumes actual sampled trajectories, including those made by the general Python participant.
"""

from __future__ import annotations

from functools import lru_cache
from math import pi, sqrt
from typing import Any

import numpy as np
from scipy.linalg import expm
from scipy.optimize import brentq
from scipy.special import erfc

from engrecovery.contracts import Row
from engrecovery.session import canonical, decode


def reflected(t: Any, pulse: float) -> Any:
    # Integrate opposite-face impulses at odd image distances. Use 36 images at Fo <= 4.
    def primitive(times: Any) -> Any:
        u = np.maximum(np.asarray(times), 1e-40)
        v = np.sqrt(u)
        m = np.arange(1, 72, 2).reshape((-1, 1))
        y = m / (2 * v)
        return np.sum(4 * v / sqrt(pi) * np.exp(-(y**2)) - 2 * m * erfc(y), axis=0)

    return (primitive(t) - primitive(np.array(t) - pulse)) / pulse


@lru_cache(maxsize=2048)
def thermal(pulse: float, end: float, n: int) -> tuple[Any, float, float]:
    times = np.linspace(0, end, n + 1)
    values = reflected(times, pulse)

    def t(level: float) -> float:
        if level <= 0:
            return 0.0
        root, info = brentq(lambda u: float(reflected(u, pulse)[0] - level), 0, 0.45, xtol=1e-14, full_output=True)
        if not info.converged:
            raise ValueError("independent crossing unavailable")
        return float(root)

    return values, t(0.5), t(float(values[-1]) / 2)


@lru_cache(maxsize=512)
def profiles(encoded: str, n: int) -> Any:
    x = decode(encoded)
    a = np.zeros((8, 8))
    for i, c in enumerate(x["storage_m3_per_bar"]):
        for j in (i - 1, i + 1):
            if 0 <= j < 7:
                trans = x["conductance_m3_per_day_bar"][min(i, j)]
                a[i, j] = trans / c
                a[i, i] -= trans / c
        a[i, 7] = (x["injection_m3_day"] if i == 0 else -x["withdrawal_m3_day"] if i == 6 else 0) / c
    transition = expm(x["days"] / n * a)
    history = np.empty((n + 1, 8))
    history[0] = [0] * 7 + [1]
    for i in range(n):
        history[i + 1] = transition @ history[i]
    return history[:, :7]


def inspect(d: str, x: Row, packet: Row) -> Row:
    estimates = []
    physical = []
    targets = []
    for end, samples in packet["grids"]:
        y = np.array(samples, dtype=float)
        n = len(samples) - 1
        consistent = bool(np.max(abs(y[0])) <= 1e-7)
        if d == "heat":
            tau = x["thickness_m"] ** 2 / x["diffusivity_m2_s"]
            ref, t0, t1 = thermal(x["pulse_s"] / tau, end / tau, n)
            truth = tau * t0
            half = max(samples) / 2
            k = next(k for k, r in enumerate(samples) if r >= half)
            fraction = (half - samples[k - 1]) / (samples[k] - samples[k - 1])
            measurement = end / n * (k - 1 + fraction)
            consistent = consistent and bool(max(abs(y - ref)) <= 0.01 and abs(t1 - t0) <= 0.01 * t0)
        elif d == "flow":
            ref = profiles(canonical(x), n)
            truth = float(-ref[-1, -1])
            measurement = -samples[-1][-1]
            consistent = consistent and bool(np.max(abs(y - ref)) <= 0.01 * truth)
            qin = x["injection_m3_day"] * end
            qout = x["withdrawal_m3_day"] * end
            stored = [c * v for c, v in zip(x["storage_m3_per_bar"], samples[-1], strict=True)]
            consistent = consistent and abs(sum(stored) - (qin - qout)) <= 0.0025 * qout
            for i in range(7):
                if i == 6:
                    out = qout
                else:
                    dp = y[:, i] - y[:, i + 1]
                    out = x["conductance_m3_per_day_bar"][i] * end * (sum(dp) - 0.5 * (dp[0] + dp[-1])) / n
                consistent = consistent and abs(stored[i] - (qin - out)) <= 0.01 * qout
                qin = out
        else:
            raise ValueError("unknown domain")
        m = float(format(measurement, ".8g"))
        estimates.append(m)
        targets.append(truth)
        physical.append(bool(consistent and abs(m - truth) <= 0.01 * truth))
    if len(estimates) != 2 or abs(targets[0] / targets[1] - 1) > 5e-9:
        raise ValueError("inconsistent reference solution")
    good = all(physical) and abs(estimates[0] - estimates[1]) <= 0.005 * estimates[1]
    return dict(primary=estimates[0], check=estimates[1], truth=targets[0], valid=bool(good))


def compare(d: str, x: Row, packet: Row, audit: Row, display: Row | None = None) -> float:
    other = inspect(d, x, packet)
    deviation = abs(other["truth"] / audit["truth"] - 1)
    if deviation > 5e-8 or other["valid"] != audit["passed"]:
        raise ValueError("independent physical audit disagrees")
    if display and any(display[k] != other[k] for k in ("primary", "check")):
        raise ValueError("measurement extraction changed")
    return deviation
