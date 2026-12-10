"""Least-squares fits of the series models to a rear-face record, and the noise-limited uncertainty.

Models (series.py): y = A * V(alpha t / L**2; Bi, tau) + noise, with Bi = 0 for Parker's adiabatic
model. The noise is taken as independent and Gaussian with unknown variance, so least squares is
maximum likelihood and the profile likelihood of alpha is n log(RSS_min(alpha) / RSS_min); its 95%
interval is where that stays below the chi-square(1) quantile 3.841.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
import numpy.typing as npt
from scipy.optimize import least_squares

from . import series

FloatArray = npt.NDArray[np.float64]
CHI2_1_95 = 3.841458820694124
BI_MAX = 20.0
BI_FLOOR = 1e-9  # a fitted Bi below this is on its lower bound


@dataclass(frozen=True)
class Fit:
    model: str
    alpha: float
    bi: float
    amplitude: float
    alpha_se: float
    bi_se: float | None
    rms: float
    residuals: FloatArray
    correlation: FloatArray
    params: tuple[str, ...]


def half_rise_time(t: FloatArray, y: FloatArray) -> float:
    """Model-free half-rise time: first crossing of half the mean of the samples above 95% of the max."""
    top = float(np.mean(y[y >= 0.95 * y.max()]))
    i = int(np.flatnonzero(y >= 0.5 * top)[0])
    if i == 0:
        return float(t[0])
    frac = (0.5 * top - y[i - 1]) / (y[i] - y[i - 1])
    return float(t[i - 1] + frac * (t[i] - t[i - 1]))


def _model(t: FloatArray, alpha: float, bi: float, amp: float, thickness_m: float, pulse_s: float) -> FloatArray:
    return series.rise(t, alpha, thickness_m, bi, pulse_s, amp)


def fit(t: FloatArray, y: FloatArray, thickness_m: float, model: str, pulse_s: float = 0.0) -> Fit:
    """Fit 'adiabatic' (alpha, A) or 'heat_loss' (alpha, Bi, A) by least squares."""
    if model not in ("adiabatic", "heat_loss"):
        raise ValueError(f"unknown model {model!r}")
    alpha0 = series.PARKER_HALF_RISE * thickness_m**2 / max(half_rise_time(t, y) - 0.5 * pulse_s, 1e-12)
    amp0 = float(y.max())
    if model == "adiabatic":

        def resid(x: FloatArray) -> FloatArray:
            return _model(t, math.exp(x[0]), 0.0, x[1], thickness_m, pulse_s) - y

        x0, lo, hi = [math.log(alpha0), amp0], [-math.inf, 0.0], [math.inf, math.inf]
        names: tuple[str, ...] = ("alpha", "amplitude")
    else:

        def resid(x: FloatArray) -> FloatArray:
            return _model(t, math.exp(x[0]), x[1], x[2], thickness_m, pulse_s) - y

        x0, lo, hi = [math.log(alpha0), 0.05, amp0], [-math.inf, 0.0, 0.0], [math.inf, BI_MAX, math.inf]
        names = ("alpha", "bi", "amplitude")
    tight = {"x_scale": "jac", "ftol": 1e-14, "xtol": 1e-14, "gtol": 1e-14}
    x = least_squares(resid, x0, bounds=(lo, hi), **tight).x
    if model == "heat_loss" and x[1] < BI_FLOOR:
        # Bi on its bound. Where the optimizer stops along the bound is rounding noise, and it differs
        # between runs when the BLAS is not bit-reproducible, so solve the rest with Bi = 0 exactly.
        def resid0(z: FloatArray) -> FloatArray:
            return _model(t, math.exp(z[0]), 0.0, z[1], thickness_m, pulse_s) - y

        sub = least_squares(resid0, [x[0], x[2]], bounds=([-math.inf, 0.0], [math.inf, math.inf]), **tight).x
        x = np.array([sub[0], 0.0, sub[1]])
    r = resid(x)
    dof = max(1, t.size - x.size)
    s2 = float(r @ r) / dof
    jac = _jacobian(resid, x)
    jac[:, 0] /= math.exp(x[0])  # d/d(alpha) from d/d(log alpha)
    cov = s2 * np.linalg.pinv(jac.T @ jac)
    se = np.sqrt(np.clip(np.diag(cov), 0.0, None))
    corr = cov / np.outer(se, se) if np.all(se > 0) else np.eye(x.size)
    bi = float(x[1]) if model == "heat_loss" else 0.0
    return Fit(
        model=model,
        alpha=math.exp(x[0]),
        bi=bi,
        amplitude=float(x[-1]),
        alpha_se=float(se[0]),
        bi_se=float(se[1]) if model == "heat_loss" else None,
        rms=math.sqrt(float(r @ r) / t.size),
        residuals=-r,
        correlation=corr,
        params=names,
    )


def _jacobian(resid: Callable[[FloatArray], FloatArray], x: FloatArray) -> FloatArray:
    """Central-difference Jacobian; one-sided where a parameter sits on its lower bound of 0."""
    cols = []
    for i in range(x.size):
        h = 1e-6 * max(abs(float(x[i])), 1e-3)
        xp, xm = x.copy(), x.copy()
        xp[i] += h
        xm[i] -= h
        if i > 0 and xm[i] < 0:
            xm[i] = x[i]
            cols.append((resid(xp) - resid(xm)) / h)
        else:
            cols.append((resid(xp) - resid(xm)) / (2 * h))
    return np.column_stack(cols)


def profile_rss(t: FloatArray, y: FloatArray, thickness_m: float, model: str, alpha: float, pulse_s: float = 0.0) -> float:
    """Smallest residual sum of squares with alpha held fixed (amplitude, and Bi if present, free)."""
    if model == "adiabatic":
        v = series.rise(t, alpha, thickness_m, 0.0, pulse_s)
        amp = float(v @ y) / float(v @ v)
        r = amp * v - y
        return float(r @ r)
    best = math.inf
    for bi0 in (0.0, 0.1, 0.5):

        def resid(x: FloatArray) -> FloatArray:
            return _model(t, alpha, x[0], x[1], thickness_m, pulse_s) - y

        sol = least_squares(resid, [bi0, float(y.max())], bounds=([0.0, 0.0], [BI_MAX, math.inf]), ftol=1e-14, xtol=1e-14)
        best = min(best, float(sol.fun @ sol.fun))
    return best


def profile_interval(
    t: FloatArray, y: FloatArray, thickness_m: float, model: str, pulse_s: float = 0.0, level: float = CHI2_1_95
) -> tuple[float, float, float]:
    """(alpha_hat, lower, upper): the profile-likelihood interval n log(RSS(alpha)/RSS_min) <= level."""
    best = fit(t, y, thickness_m, model, pulse_s)
    rss_min = profile_rss(t, y, thickness_m, model, best.alpha, pulse_s)
    n = t.size

    def excess(log_alpha: float) -> float:
        rss = profile_rss(t, y, thickness_m, model, math.exp(log_alpha), pulse_s)
        return n * math.log(rss / rss_min) - level

    centre = math.log(best.alpha)
    step = max(4.0 * best.alpha_se / best.alpha, 1e-4)
    bounds = []
    for sign in (-1.0, 1.0):
        far = centre + sign * step
        while excess(far) < 0:
            far = centre + 2.0 * (far - centre)
        lo, hi = sorted((centre, far))
        bounds.append(math.exp(series.find_root(excess, lo, hi, xtol=1e-10)))
    return best.alpha, bounds[0], bounds[1]


def residual_structure(residuals: FloatArray) -> dict[str, float]:
    """Lag-1 autocorrelation, the runs-test z score of the signs, and mean residual per quarter (in RMS units)."""
    e = np.asarray(residuals, dtype=np.float64)
    rms = math.sqrt(float(e @ e) / e.size) or 1.0
    lag1 = float(e[:-1] @ e[1:]) / float(e @ e) if float(e @ e) > 0 else 0.0
    signs = e > 0
    n_pos, n_neg = int(signs.sum()), int((~signs).sum())
    runs = 1 + int(np.count_nonzero(signs[1:] != signs[:-1]))
    if n_pos and n_neg:
        mean_runs = 2.0 * n_pos * n_neg / (n_pos + n_neg) + 1.0
        var_runs = (mean_runs - 1.0) * (mean_runs - 2.0) / (n_pos + n_neg - 1.0)
        z = (runs - mean_runs) / math.sqrt(var_runs) if var_runs > 0 else 0.0
    else:
        z = -math.inf
    quarters = [float(q.mean()) / rms for q in np.array_split(e, 4)]
    return {"lag1_autocorrelation": lag1, "runs_z": z, **{f"mean_q{i + 1}": q for i, q in enumerate(quarters)}}
