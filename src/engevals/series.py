"""Series solutions for the rear-face temperature rise in the flash method.

A slab 0 <= x <= L absorbs a pulse of energy Q per unit area at its front face x = 0; the rise of
the rear face x = L is recorded. Everything here is dimensionless:

    Fo = alpha t / L**2                 Fourier number
    V  = T(L, t) / (Q / (rho c L))      rise as a fraction of the adiabatic plateau
    Bi = h L / k                        Biot number of the linear heat loss, equal on both faces

Sources:
    Parker, W. J., Jenkins, R. J., Butler, C. P. and Abbott, G. L. (1961). Flash method of
        determining thermal diffusivity, heat capacity, and thermal conductivity. Journal of
        Applied Physics 32(9), 1679-1684.  (the adiabatic solution, Bi = 0)
    Cowan, R. D. (1963). Pulse method of measuring thermal diffusivity at high temperatures.
        Journal of Applied Physics 34(4), 926-927.  (linear heat loss from both faces)
    Cape, J. A. and Lehman, G. W. (1963). Temperature and finite pulse-time effects in the flash
        method for measuring thermal diffusivity. Journal of Applied Physics 34(7), 1909-1913.
        (heat loss and a pulse of finite duration)

With heat loss the rear face is V(Fo) = sum_n a_n exp(-beta_n**2 Fo), where beta_n are the positive
roots of tan(beta) = 2 beta Bi / (beta**2 - Bi**2) and
a_n = 2 beta_n (beta_n cos beta_n + Bi sin beta_n) / (beta_n**2 + Bi**2 + 2 Bi).
At Bi = 0 this is Parker's V = 1 + 2 sum_n (-1)**n exp(-n**2 pi**2 Fo). A rectangular pulse of
duration tau is the average of the instantaneous response over the pulse, done mode by mode.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from typing import Any, cast

import numpy as np
import numpy.typing as npt
from scipy.optimize import brentq, minimize_scalar

FloatArray = npt.NDArray[np.float64]
_brentq = cast(Any, brentq)


def find_root(f: Callable[[float], float], lo: float, hi: float, xtol: float = 1e-14, rtol: float = 1e-14) -> float:
    """Brent's method on a bracket [lo, hi] (scipy.optimize.brentq, typed)."""
    return float(_brentq(f, lo, hi, xtol=xtol, rtol=rtol))


#: Each eigenvalue is bisected 60 times inside its own interval (j pi, (j + 1) pi), which leaves
#: it within pi * 2**-60 (~3e-18) or a few units in the last place; tests hold it to this bound.
EIGEN_XTOL = 1e-12
#: Bound on the truncated tail and on the dropped early-time part, as a fraction of the plateau.
SERIES_TOL = 1e-12
MAX_TERMS = 20000


def eigenvalues(bi: float, n: int) -> FloatArray:
    """First n roots beta of tan(beta) = 2 beta Bi / (beta**2 - Bi**2), one in each (j pi, (j+1) pi).

    The equation splits into the modes even and odd about the mid-plane:
    (beta/2) tan(beta/2) = Bi/2 for even j and (beta/2) cot(beta/2) = -Bi/2 for odd j. Both are
    written without poles and bisected on their brackets, so no root is skipped or found twice.
    At Bi = 0 the roots are j pi, starting with the plateau mode beta = 0.
    """
    if bi < 0 or not math.isfinite(bi):
        raise ValueError(f"Biot number must be finite and >= 0, got {bi}")
    j = np.arange(n, dtype=np.float64)
    if bi == 0.0:
        return j * math.pi
    even = (np.arange(n) % 2) == 0
    lo = j * math.pi
    hi = (j + 1.0) * math.pi

    def g(beta: FloatArray) -> FloatArray:
        half = beta / 2.0
        even_branch = half * np.sin(half) - 0.5 * bi * np.cos(half)
        odd_branch = half * np.cos(half) + 0.5 * bi * np.sin(half)
        return np.where(even, even_branch, odd_branch)

    g_lo = g(lo)
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        g_mid = g(mid)
        same = np.sign(g_mid) == np.sign(g_lo)
        lo = np.where(same, mid, lo)
        g_lo = np.where(same, g_mid, g_lo)
        hi = np.where(same, hi, mid)
    return 0.5 * (lo + hi)


def coefficients(bi: float, beta: FloatArray) -> FloatArray:
    """Rear-face weight a_n of each mode for a pulse absorbed at the front face (|a_n| <= 2)."""
    if bi == 0.0:
        a = 2.0 * np.cos(beta)  # = 2 (-1)**n at beta = n pi
        a[0] = 1.0  # the plateau
        return a
    num = 2.0 * beta * (beta * np.cos(beta) + bi * np.sin(beta))
    return num / (beta**2 + bi**2 + 2.0 * bi)


def early_bound(fo: float) -> float:
    """Upper bound on V at Fo for an instantaneous pulse, from the image series of the adiabatic slab.

    V_adiabatic = (2 / sqrt(pi Fo)) sum_m exp(-(2m+1)**2 / (4 Fo)); heat loss only lowers it.
    """
    if fo <= 0:
        return 0.0
    lead = 2.0 / math.sqrt(math.pi * fo) * math.exp(-1.0 / (4.0 * fo))
    return lead / (1.0 - math.exp(-2.0 / fo))


def _quiet_fo(pulse_fo: float, tol: float) -> float:
    """Largest Fo below which the instantaneous response (or its pulse average) can be dropped."""
    s0 = 0.008
    while early_bound(s0) > tol or (pulse_fo > 0 and s0 * early_bound(s0) / pulse_fo > tol):
        s0 /= 2.0
    return s0


def terms_needed(fo_min: float, tol: float = SERIES_TOL, pulse_fo: float = 0.0) -> int:
    """Smallest N for which the tail beyond N modes is below tol at every Fo >= fo_min.

    Uses |a_n| <= 2 and beta_n >= n pi, so the tail is at most
    2 exp(-(N pi)**2 fo_min) / (1 - exp(-(2N + 1) pi**2 fo_min)), times 1 / ((N pi)**2 tau) when a
    pulse of duration tau is averaged over.
    """
    if fo_min <= 0:
        raise ValueError("fo_min must be > 0")
    for n in range(2, MAX_TERMS):
        lam = (n * math.pi) ** 2
        tail = 2.0 * math.exp(-lam * fo_min) / (1.0 - math.exp(-(2 * n + 1) * math.pi**2 * fo_min))
        if pulse_fo > 0:
            tail *= max(1.0, 1.0 / (lam * pulse_fo))
        if tail < tol:
            return n
    raise ValueError(f"series needs more than {MAX_TERMS} terms at Fo = {fo_min}")


def rear_face(fo: npt.ArrayLike, bi: float = 0.0, pulse_fo: float = 0.0, tol: float = SERIES_TOL) -> FloatArray:
    """Rear-face rise V(Fo), as a fraction of the adiabatic plateau, for a rectangular pulse.

    pulse_fo = 0 is the instantaneous pulse. Values are accurate to about tol (truncated tail plus
    the dropped early-time part, both bounded above).
    """
    fo_arr = np.atleast_1d(np.asarray(fo, dtype=np.float64))
    if pulse_fo < 0:
        raise ValueError("pulse_fo must be >= 0")
    out = np.zeros_like(fo_arr)
    s0 = _quiet_fo(pulse_fo, tol)
    if pulse_fo == 0.0:
        mask = fo_arr > s0
        if not mask.any():
            return out
        n = terms_needed(float(fo_arr[mask].min()), tol)
        beta = eigenvalues(bi, n)
        a = coefficients(bi, beta)
        out[mask] = np.exp(-np.outer(fo_arr[mask], beta**2)) @ a
        return out
    lower = np.maximum(fo_arr - pulse_fo, s0)
    mask = fo_arr > lower
    if not mask.any():
        return out
    lo = lower[mask]
    width = fo_arr[mask] - lo
    n = terms_needed(float(lo.min()), tol, pulse_fo)
    beta = eigenvalues(bi, n)
    a = coefficients(bi, beta)
    lam = beta**2
    lam_w = np.outer(width, lam)
    with np.errstate(invalid="ignore", divide="ignore"):
        window = np.where(lam > 0, -np.expm1(-lam_w) / np.where(lam > 0, lam, 1.0), width[:, None])
    out[mask] = (np.exp(-np.outer(lo, lam)) * window) @ a / pulse_fo
    return out


def rear_face_peak(bi: float, pulse_fo: float = 0.0) -> tuple[float, float]:
    """(Fo, V) of the rear-face maximum. Without heat loss the maximum is the plateau, V = 1."""
    if bi == 0.0:
        return math.inf, 1.0
    res = minimize_scalar(
        lambda f: -float(rear_face(f, bi, pulse_fo)[0]),
        bounds=(0.02 + pulse_fo, 5.0 + pulse_fo),
        method="bounded",
        options={"xatol": 1e-10},
    )
    return float(res.x), -float(res.fun)


def half_rise_fo(bi: float = 0.0, pulse_fo: float = 0.0, fo_end: float = math.inf) -> float:
    """Fo at which the rear face first reaches half of its largest value on 0 < Fo <= fo_end.

    The rise is increasing up to its peak, so a window that ends before the peak has its largest
    value at fo_end; that is how a finite record or simulation sees it.
    """
    fo_peak, v_peak = rear_face_peak(bi, pulse_fo)
    if fo_peak > fo_end:
        fo_peak, v_peak = fo_end, float(rear_face(fo_end, bi, pulse_fo)[0])
    upper = min(fo_peak, 3.0 + pulse_fo)
    return find_root(lambda f: float(rear_face(f, bi, pulse_fo)[0]) - 0.5 * v_peak, 1e-3, upper)


#: Parker's constant: alpha = PARKER_HALF_RISE * L**2 / t_half (0.1388 in ASTM E1461; Parker et al.
#: quote omega = 1.38, i.e. 1.38 / pi**2 = 0.1398). The root of V(Fo) = 1/2; a test re-solves it.
PARKER_HALF_RISE = 0.13878529704271975


def rise(
    t_s: npt.ArrayLike,
    alpha: float,
    thickness_m: float,
    bi: float = 0.0,
    pulse_s: float = 0.0,
    amplitude: float = 1.0,
) -> FloatArray:
    """Rear-face rise in physical units: amplitude * V(alpha t / L**2)."""
    scale = alpha / thickness_m**2
    t = np.asarray(t_s, dtype=np.float64)
    return amplitude * rear_face(t * scale, bi, pulse_s * scale)
