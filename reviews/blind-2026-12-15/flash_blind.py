#!/usr/bin/env python3
"""Laser-flash thermal-diffusivity data reduction (independent implementation).

Usage
-----
    python flash_blind.py RECORD.json [--thickness-m X]

prints the result of ``reduce()`` as one line of JSON.  Needs only numpy and scipy
(Python 3.11 or later).

Fit models
----------
The rear-face rise is fitted as ``y(t) = A * V(t)``, where ``V`` is the rear-face rise as a
fraction of the adiabatic plateau Q/(rho c L) and the amplitude ``A`` (K) is free.

For an instantaneous pulse on a slab of thickness L whose two faces lose heat with the same
Biot number Bi = hL/k (Cowan; Cape & Lehman, one-dimensional form):

    V_inst(Fo) = sum_n c_n exp(-beta_n^2 Fo),                 Fo = alpha t / L^2
    beta_n in ((n-1) pi, n pi):  (beta^2 - Bi^2) sin(beta) = 2 Bi beta cos(beta)
    c_n = 2 beta_n (beta_n cos(beta_n) + Bi sin(beta_n)) / (beta_n^2 + Bi^2 + 2 Bi)

At Bi = 0 this is Parker's ``1 + 2 sum (-1)^n exp(-n^2 pi^2 Fo)`` ("adiabatic" model); with
Bi >= 0 free it is the "heat_loss" model.  A uniform front-face flux over 0 < t < tau is the
average of the instantaneous response over the pulse,

    V(t) = (1/tau) * integral_{t-tau}^{t} V_inst(s) ds,

integrated analytically mode by mode.  Because V_inst(Fo) < 2e-10 for Fo < 0.01, the
integral starts no earlier than Fo = 0.01; with that cut-off 40 terms reach machine precision
at every sample time and every pulse length.

Fitting: variable projection (A eliminated linearly) on a log-alpha grid (and a Bi grid for
heat_loss) for a global start, then bounded Brent (adiabatic) or scipy least_squares
(heat_loss, parameters ln alpha, Bi >= 0, A).  The standard errors come from the covariance
s^2 (J^T J)^-1 of the full least-squares problem in (alpha[, Bi], A), J by central
differences, s^2 = RSS / (n - p).  ``choose`` prefers heat_loss when
n ln(RSS_adiabatic / RSS_heat_loss) > 3.841 (chi-square, 1 dof, 5 %).

Simulation
----------
Finite differences on a vertex-centred grid: N cells of width dx = L/N, nodes x_i = i dx
(i = 0..N); the two boundary nodes own half cells.  With u = T / (Q/(rho c L)):

    node 0 : du0/dt = (2 alpha/dx^2) [u1 - u0 - (Bi/N) u0] + (2N/tau) during the pulse
    inner  : dui/dt = (alpha/dx^2) [u(i-1) - 2 ui + u(i+1)]
    node N : duN/dt = (2 alpha/dx^2) [u(N-1) - uN - (Bi/N) uN]

(h dx/k = Bi/N.)  The pulse energy is integrated exactly over each time step, so the deposited
energy is exact for any dt.  With r = alpha dt/dx^2, the explicit (FTCS) update keeps
non-negative coefficients (stable) when r (1 + Bi/N) <= 1/2, and Crank-Nicolson is monotone
when r (1 + Bi/N) <= 1; every run uses 90 % of its scheme's bound.  The scheme is explicit only
when the record's notes name the explicit/FTCS solver.  Convergence: N = 40 and N = 80 (dt
about 4x smaller, never less than 2x); accept when t_half changes by <= 0.5 %, else double
again (up to 160 cells, at most 60,000 steps per run; if 160 cells would need more steps, the
largest allowed pair finer than the last one is used).  t_half is the time the rear face
reaches half of its maximum rise over [0, t_end], linearly interpolated between steps.
"""

from __future__ import annotations

import argparse
import functools
import json
import math
import re
import sys
import time
import warnings

import numpy as np
from scipy import optimize

__all__ = [
    "load_record",
    "si_inputs",
    "fit",
    "choose",
    "simulate",
    "reduce",
    "eigen",
    "rear_fraction",
    "series_t_half",
    "wants_explicit",
]

# --------------------------------------------------------------------------- constants

LENGTH_TO_M = {
    "m": 1.0,
    "cm": 1e-2,
    "mm": 1e-3,
    "um": 1e-6,
    "µm": 1e-6,
    "μm": 1e-6,
    "micron": 1e-6,
    "microns": 1e-6,
    "mil": 25.4e-6,
    "mils": 25.4e-6,
}
TIME_TO_S = {
    "s": 1.0,
    "sec": 1.0,
    "ms": 1e-3,
    "us": 1e-6,
    "µs": 1e-6,
    "μs": 1e-6,
}

PARKER_FO_HALF = 0.1388  # t_half = 0.1388 L^2 / alpha (Parker et al. 1961)
LR_THRESHOLD = 3.841  # chi-square, 1 degree of freedom, 95 %
FO_CUT = 0.01  # V_inst(Fo) < 2e-10 below this Fourier number
N_TERMS = 40  # series terms (machine precision for Fo >= FO_CUT)
BI_MAX = 20.0  # upper bound on the fitted Biot number
BI_GRID = (0.0, 0.005, 0.01, 0.02, 0.04, 0.07, 0.1, 0.15, 0.2, 0.3, 0.45, 0.65,
           1.0, 1.5, 2.2, 3.3, 5.0, 7.5, 11.0, 16.0)
LN_ALPHA_HALF_SPAN = 3.0  # initial alpha scan: guess * exp(+-3)
N_ALPHA_GRID = 61

SCHEMES = ("explicit", "crank_nicolson")
STABILITY_BOUND = {"explicit": 0.5, "crank_nicolson": 1.0}  # bound on r (1 + Bi/N)
SAFETY = 0.9  # fraction of the bound used by each run
START_CELLS = 40
MAX_CELLS = 160
MAX_STEPS = 60000
MIN_STEPS = 100
T_HALF_TOL = 0.005  # 0.5 % change between the coarse and the refined run

_EXPLICIT_RE = re.compile(
    r"\bFTCS\b|\bexplicit\s+(?:finite[-\s]*difference|solver|scheme|method|time[-\s]*stepping)",
    re.IGNORECASE,
)


# --------------------------------------------------------------------------- record input


def load_record(path):
    """Read a flash record (JSON) and check its structure; returns the parsed dict."""
    with open(path, "r", encoding="utf-8") as fh:
        rec = json.load(fh)
    if not isinstance(rec, dict):
        raise ValueError("%s: a record must be a JSON object" % path)
    for key in ("pulse", "time_unit", "t", "rise"):
        if key not in rec:
            raise ValueError("%s: missing field %r" % (path, key))
    t = np.asarray(rec["t"], dtype=float)
    y = np.asarray(rec["rise"], dtype=float)
    if t.ndim != 1 or t.shape != y.shape:
        raise ValueError("%s: 't' and 'rise' must be lists of the same length" % path)
    if t.size < 10:
        raise ValueError("%s: too few samples (%d)" % (path, t.size))
    if not (np.all(np.isfinite(t)) and np.all(np.isfinite(y))):
        raise ValueError("%s: non-finite sample" % path)
    if np.any(np.diff(t) <= 0):
        raise ValueError("%s: sample times must increase strictly" % path)
    ru = rec.get("rise_unit", "K")
    if ru not in ("K", "degC", "C", "°C"):
        raise ValueError("%s: rise_unit %r is not a temperature difference in K" % (path, ru))
    return rec


def _unit_factor(table, unit, what):
    if not isinstance(unit, str):
        raise ValueError("%s unit must be a string, got %r" % (what, unit))
    key = unit.strip()
    if key in table:
        return table[key]
    if key.lower() in table:
        return table[key.lower()]
    raise ValueError("unknown %s unit %r (known: %s)" % (what, unit, ", ".join(sorted(table))))


def _time_unit_s(record):
    return _unit_factor(TIME_TO_S, record["time_unit"], "time")


def _pulse_s(record):
    p = record["pulse"]
    shape = p.get("shape", "rectangular")
    if str(shape).lower() != "rectangular":
        raise ValueError("only rectangular pulses are modelled (got %r)" % shape)
    tau = float(p["duration"]) * _unit_factor(TIME_TO_S, p["unit"], "pulse")
    if not (math.isfinite(tau) and tau >= 0.0):
        raise ValueError("pulse duration must be finite and >= 0")
    return tau


def _record_thickness_m(record):
    th = record.get("thickness")
    if th is None:
        return None
    L = float(th["value"]) * _unit_factor(LENGTH_TO_M, th["unit"], "thickness")
    if not (math.isfinite(L) and L > 0.0):
        raise ValueError("thickness must be finite and > 0")
    return L


def si_inputs(record, thickness_m=None):
    """SI inputs of a record: thickness (m), the t column's unit (s) and the pulse length (s).

    ``thickness_m`` is for records whose thickness is null; for a record that gives one it
    must agree with it (a conflicting value raises instead of being silently preferred).
    """
    L_rec = _record_thickness_m(record)
    if L_rec is None:
        if thickness_m is None:
            raise ValueError("the record has no thickness: pass thickness_m (metres)")
        L = float(thickness_m)
        if not (math.isfinite(L) and L > 0.0):
            raise ValueError("thickness_m must be finite and > 0")
    else:
        L = L_rec
        if thickness_m is not None and abs(float(thickness_m) - L_rec) > 1e-9 * L_rec:
            raise ValueError(
                "the record gives a thickness of %.6g m; thickness_m=%r conflicts with it"
                % (L_rec, thickness_m))
    return {"thickness_m": L, "time_unit_s": _time_unit_s(record), "pulse_s": _pulse_s(record)}


def wants_explicit(notes):
    """True when a record's notes name the explicit (FTCS) solver."""
    if not notes:
        return False
    if isinstance(notes, str):
        notes = [notes]
    return any(_EXPLICIT_RE.search(str(n)) for n in notes)


# --------------------------------------------------------------------------- analytic model


@functools.lru_cache(maxsize=512)
def _eigen_cached(bi, n_terms):
    n = np.arange(1, n_terms + 1)
    lo = (n - 1) * np.pi
    if bi < 1e-12:  # adiabatic limit: beta = (n-1) pi, c = 1, -2, 2, -2, ...
        beta = lo.astype(float)
        c = 2.0 * np.cos(beta)
        c[0] = 1.0
        return beta, c
    hi = n * np.pi
    sym = (n % 2) == 1  # symmetric modes: beta tan(beta/2) = Bi; others beta cot(beta/2) = -Bi

    def f(b):
        h = 0.5 * b
        sh, ch = np.sin(h), np.cos(h)
        val = np.where(sym, b * sh - bi * ch, b * ch + bi * sh)
        der = np.where(sym, sh + 0.5 * b * ch + 0.5 * bi * sh, ch - 0.5 * b * sh + 0.5 * bi * ch)
        return val, der

    a = lo.astype(float)
    b = hi.astype(float)
    sign_lo = np.sign(f(a)[0])  # nonzero for Bi > 0
    x = 0.5 * (a + b)
    done = np.zeros(n_terms, dtype=bool)
    for _ in range(200):  # safeguarded Newton, all roots at once
        fx, dfx = f(x)
        with np.errstate(divide="ignore", invalid="ignore"):
            step = fx / dfx
        newly = (fx == 0.0) | (np.abs(step) <= 1e-15 * np.maximum(x, 1.0))
        x = np.where(newly & ~done, x - np.where(np.isfinite(step), step, 0.0), x)
        done |= newly
        if np.all(done):
            break
        same = np.sign(fx) == sign_lo
        a = np.where(~done & same, x, a)
        b = np.where(~done & ~same, x, b)
        xn = x - step
        inside = np.isfinite(xn) & (xn > a) & (xn < b)
        xn = np.where(inside, xn, 0.5 * (a + b))
        x = np.where(done, x, xn)
        tiny = (b - a) <= 4e-16 * np.maximum(b, 1.0)
        if np.any(tiny & ~done):
            x = np.where(tiny & ~done, 0.5 * (a + b), x)
            done |= tiny
    if not np.all(done):
        raise RuntimeError("eigenvalue iteration did not converge (Bi=%g)" % bi)
    beta = x
    c = 2.0 * beta * (beta * np.cos(beta) + bi * np.sin(beta)) / (beta * beta + bi * bi + 2.0 * bi)
    beta.setflags(write=False)
    c.setflags(write=False)
    return beta, c


def eigen(bi, n_terms=N_TERMS):
    """Eigenvalues beta_n and rear-face weights c_n of the equal-loss slab (see module doc)."""
    bi = float(bi)
    if not (math.isfinite(bi) and bi >= 0.0):
        raise ValueError("Biot number must be finite and >= 0 (got %r)" % bi)
    return _eigen_cached(bi, int(n_terms))


def _phi(x):
    """(1 - exp(-x)) / x for x >= 0, phi(0) = 1."""
    out = np.ones_like(x)
    big = x > 1e-8
    out[big] = -np.expm1(-x[big]) / x[big]
    small = ~big
    out[small] = 1.0 - 0.5 * x[small]
    return out


def rear_fraction(t_s, alpha_m2_s, thickness_m, bi, pulse_s, eig=None):
    """Rear-face rise / adiabatic plateau at times t_s (s) for a rectangular pulse of pulse_s (s)."""
    t = np.atleast_1d(np.asarray(t_s, dtype=float))
    a = float(alpha_m2_s) / float(thickness_m) ** 2  # 1/s
    beta, c = eig if eig is not None else eigen(bi)
    lam = beta * beta * a  # modal decay rates, 1/s
    out = np.zeros_like(t)
    s_cut = FO_CUT / a  # the instantaneous response is < 2e-10 before this time
    live = t > s_cut
    if not np.any(live):
        return out
    tl = t[live]
    tau = float(pulse_s)
    if tau > 0.0:
        s1 = np.maximum(tl - tau, s_cut)  # start of the averaging window
        w = tl - s1  # its length (= tau once the window is past the cut)
        terms = (np.exp(-s1[:, None] * lam[None, :]) * _phi(w[:, None] * lam[None, :])
                 * (w / tau)[:, None])
    else:
        terms = np.exp(-tl[:, None] * lam[None, :])
    out[live] = terms @ c
    return out


def series_t_half(alpha_m2_s, thickness_m, bi, pulse_s, t_end_s, n_grid=2000):
    """Half-rise time and peak (fraction of plateau) of the analytic model over [0, t_end]."""
    eig = eigen(bi)

    def f(s):
        return float(rear_fraction([s], alpha_m2_s, thickness_m, bi, pulse_s, eig)[0])

    tg = np.linspace(0.0, float(t_end_s), n_grid + 1)
    V = rear_fraction(tg, alpha_m2_s, thickness_m, bi, pulse_s, eig)
    i = int(np.argmax(V))
    peak = float(V[i])
    if 0 < i < n_grid:
        res = optimize.minimize_scalar(lambda s: -f(s), bounds=(tg[i - 1], tg[i + 1]),
                                       method="bounded", options={"xatol": 1e-13 * t_end_s})
        peak = max(peak, -float(res.fun))
    if not peak > 0.0:
        return float("nan"), peak
    half = 0.5 * peak
    k = int(np.argmax(V >= half))
    if k == 0:
        return 0.0, peak
    th = optimize.brentq(lambda s: f(s) - half, tg[k - 1], tg[k], xtol=1e-15 * t_end_s)
    return float(th), peak


# --------------------------------------------------------------------------- fitting


class _Data:
    """A record's samples in SI units, with the model and its profiled RSS."""

    def __init__(self, record, thickness_m):
        self.t = np.asarray(record["t"], dtype=float) * _time_unit_s(record)
        self.y = np.asarray(record["rise"], dtype=float)
        self.L = float(thickness_m)
        if not (math.isfinite(self.L) and self.L > 0.0):
            raise ValueError("thickness_m must be finite and > 0")
        self.tau = _pulse_s(record)
        self.n = self.y.size
        self.yy = float(self.y @ self.y)

    def model(self, alpha, bi, eig=None):
        return rear_fraction(self.t, alpha, self.L, bi, self.tau, eig)

    def profile(self, alpha, bi, eig=None):
        """RSS and amplitude with A eliminated (linear least squares)."""
        V = self.model(alpha, bi, eig)
        vv = float(V @ V)
        if not vv > 0.0:
            return self.yy, 0.0
        vy = float(V @ self.y)
        A = vy / vv
        return max(self.yy - A * vy, 0.0), A

    def alpha_guess(self):
        """Parker's half-rise estimate from a lightly smoothed curve (pulse centroid as origin)."""
        k = max(3, (self.n // 25) | 1)
        pad = k // 2
        ys = np.convolve(np.pad(self.y, pad, mode="edge"), np.ones(k) / k, mode="valid")
        i_max = int(np.argmax(ys))
        top = ys[i_max]
        if not top > 0.0:
            return PARKER_FO_HALF * self.L ** 2 / (0.2 * self.t[-1])
        half = 0.5 * top
        j = int(np.argmax(ys >= half))
        if j == 0:
            th = self.t[0]
        else:
            th = self.t[j - 1] + (half - ys[j - 1]) * (self.t[j] - self.t[j - 1]) / (ys[j] - ys[j - 1])
        t_eff = max(th - 0.5 * self.tau, 0.2 * th)
        return PARKER_FO_HALF * self.L ** 2 / t_eff

    def noise(self):
        """White-noise sigma from second differences over the last 60 % of the record."""
        tail = self.y[int(0.4 * self.n):]
        d2 = tail[2:] - 2.0 * tail[1:-1] + tail[:-2]
        return float(np.sqrt(np.mean(d2 * d2) / 6.0)) if d2.size > 2 else float("nan")


def _alpha_grid(center):
    return center * np.exp(np.linspace(-LN_ALPHA_HALF_SPAN, LN_ALPHA_HALF_SPAN, N_ALPHA_GRID))


def _scan(data, bi, grid, eig):
    return np.array([data.profile(a, bi, eig)[0] for a in grid])


def _best_alpha_at(data, bi, center):
    """Global (grid) then local (Brent) minimisation of the profiled RSS over ln alpha."""
    eig = eigen(bi)
    grid = _alpha_grid(center)
    rss = _scan(data, bi, grid, eig)
    for _ in range(6):  # move the grid if the minimum sits on its edge
        i = int(np.argmin(rss))
        if 0 < i < grid.size - 1:
            break
        grid = _alpha_grid(grid[i])
        rss = _scan(data, bi, grid, eig)
    i = int(np.argmin(rss))
    lo, hi = grid[max(i - 1, 0)], grid[min(i + 1, grid.size - 1)]
    res = optimize.minimize_scalar(lambda u: data.profile(math.exp(u), bi, eig)[0],
                                   bounds=(math.log(lo), math.log(hi)), method="bounded",
                                   options={"xatol": 1e-10})
    alpha = math.exp(float(res.x))
    rss_best, A = data.profile(alpha, bi, eig)
    return alpha, A, rss_best


def _covariance(data, alpha, bi, A, model):
    """s^2 (J^T J)^-1 of the full problem in (alpha[, Bi], A), J by central differences."""
    V0 = data.model(alpha, bi)
    h = 1e-5 * alpha
    cols = [A * (data.model(alpha + h, bi) - data.model(alpha - h, bi)) / (2.0 * h)]
    if model == "heat_loss":
        hb = max(1e-5 * bi, 1e-7)
        if bi > 2.0 * hb:
            dV = (data.model(alpha, bi + hb) - data.model(alpha, bi - hb)) / (2.0 * hb)
        else:  # second-order one-sided difference at the Bi >= 0 boundary
            dV = (-3.0 * V0 + 4.0 * data.model(alpha, bi + hb) - data.model(alpha, bi + 2 * hb)) / (2.0 * hb)
        cols.append(A * dV)
    cols.append(V0)
    J = np.column_stack(cols)
    r = A * V0 - data.y
    rss = float(r @ r)
    p = J.shape[1]
    s2 = rss / max(data.n - p, 1)
    scale = np.linalg.norm(J, axis=0)
    scale[scale == 0.0] = 1.0
    Js = J / scale
    cov = np.linalg.pinv(Js.T @ Js) / np.outer(scale, scale) * s2
    return cov, rss


def _result(data, model, alpha, bi, A):
    cov, rss = _covariance(data, alpha, bi, A, model)
    se = np.sqrt(np.clip(np.diag(cov), 0.0, None))
    noise = data.noise()
    rms = math.sqrt(rss / data.n)
    out = {
        "model": model,
        "alpha_m2_s": float(alpha),
        "alpha_se_m2_s": float(se[0]),
        "bi": float(bi),
        "amplitude_K": float(A),
        "rms_K": rms,
        "rss_K2": rss,
        "n_samples": int(data.n),
        "bi_se": float(se[1]) if model == "heat_loss" else None,
        "amplitude_se_K": float(se[-1]),
        "noise_K": noise,
        "rms_over_noise": rms / noise if noise > 0 else None,
    }
    if model == "heat_loss" and bi >= 0.999 * BI_MAX:
        out["warning"] = "Bi at its upper bound %g" % BI_MAX
    return out


def _fit_adiabatic(data):
    alpha, A, _ = _best_alpha_at(data, 0.0, data.alpha_guess())
    return _result(data, "adiabatic", alpha, 0.0, A)


def _fit_heat_loss(data):
    center = data.alpha_guess()
    grid = _alpha_grid(center)
    table = np.empty((len(BI_GRID), grid.size))
    for j, bi in enumerate(BI_GRID):
        table[j] = _scan(data, bi, grid, eigen(bi))
    bis = np.asarray(BI_GRID)
    starts = []
    for rows in (np.ones(bis.size, bool), bis == 0.0, bis >= 1.0):  # best, adiabatic, large-loss
        sub = np.where(rows[:, None], table, np.inf)
        j, i = np.unravel_index(int(np.argmin(sub)), sub.shape)
        if (j, i) not in starts:
            starts.append((j, i))
    ln_lo = math.log(grid[0]) - 2.0 * LN_ALPHA_HALF_SPAN
    ln_hi = math.log(grid[-1]) + 2.0 * LN_ALPHA_HALF_SPAN
    best = None
    for j, i in starts:
        bi0 = float(BI_GRID[j])
        a0, A0, rss0 = _best_alpha_at(data, bi0, grid[i])
        if best is None or rss0 < best[3]:
            best = (a0, bi0, A0, rss0)

        def resid(p):
            return p[2] * data.model(math.exp(p[0]), p[1]) - data.y

        x0 = np.array([min(max(math.log(a0), ln_lo), ln_hi), bi0, A0])
        res = optimize.least_squares(resid, x0, bounds=([ln_lo, 0.0, -np.inf], [ln_hi, BI_MAX, np.inf]),
                                     method="trf", jac="3-point", x_scale="jac",
                                     xtol=1e-12, ftol=1e-12, gtol=1e-12, max_nfev=2000)
        rss = 2.0 * float(res.cost)
        if rss < best[3]:
            best = (math.exp(float(res.x[0])), float(res.x[1]), float(res.x[2]), rss)
    alpha, bi, A, _ = best
    # final polish of alpha at the chosen Bi (cheap, removes residual least_squares slack)
    a2, A2, rss2 = _best_alpha_at(data, bi, alpha)
    if rss2 < best[3]:
        alpha, A = a2, A2
    return _result(data, "heat_loss", alpha, bi, A)


def fit(record, thickness_m, model):
    """Least-squares fit of one model ("adiabatic" or "heat_loss") to a record.

    Returns {"model", "alpha_m2_s", "alpha_se_m2_s", "bi", "amplitude_K", "rms_K", ...}.
    """
    data = _Data(record, thickness_m)
    if model == "adiabatic":
        return _fit_adiabatic(data)
    if model == "heat_loss":
        return _fit_heat_loss(data)
    raise ValueError("model must be 'adiabatic' or 'heat_loss' (got %r)" % model)


def choose(record, thickness_m):
    """Fit both models; keep heat_loss when n ln(RSS_ad/RSS_hl) > 3.841."""
    ad = fit(record, thickness_m, "adiabatic")
    hl = fit(record, thickness_m, "heat_loss")
    if hl["rss_K2"] > ad["rss_K2"]:  # heat_loss nests adiabatic (Bi = 0): never worse
        hl = dict(ad, model="heat_loss", bi_se=None)
    n = ad["n_samples"]
    lr = n * math.log(ad["rss_K2"] / hl["rss_K2"]) if hl["rss_K2"] > 0 else float("inf")
    chosen = hl if lr > LR_THRESHOLD else ad
    other = ad if chosen is hl else hl
    out = dict(chosen)
    out["lr_statistic"] = lr
    out["lr_threshold"] = LR_THRESHOLD
    out["rss_adiabatic_K2"] = ad["rss_K2"]
    out["rss_heat_loss_K2"] = hl["rss_K2"]
    out["alternative"] = {k: other[k] for k in ("model", "alpha_m2_s", "alpha_se_m2_s", "bi",
                                                 "amplitude_K", "rms_K")}
    return out


# --------------------------------------------------------------------------- simulation


def _scheme_name(scheme):
    s = str(scheme).strip().lower().replace("-", "_").replace(" ", "_")
    if s in ("explicit", "ftcs"):
        return "explicit"
    if s in ("crank_nicolson", "cn", "cranknicolson"):
        return "crank_nicolson"
    raise ValueError("scheme must be 'explicit' or 'crank_nicolson' (got %r)" % scheme)


def _operator(n_cells, g):
    """Dimensionless semi-discrete operator M (du/dt = alpha/dx^2 M u), g = Bi/N."""
    N = n_cells
    M = np.zeros((N + 1, N + 1))
    i = np.arange(1, N)
    M[i, i - 1] = 1.0
    M[i, i] = -2.0
    M[i, i + 1] = 1.0
    M[0, 0] = -2.0 * (1.0 + g)
    M[0, 1] = 2.0
    M[N, N] = -2.0 * (1.0 + g)
    M[N, N - 1] = 2.0
    return M


def simulate(alpha_m2_s, thickness_m, bi, pulse_s, t_end_s, n_cells, dt_s, scheme):
    """Finite-difference rear-face history; returns its half-rise time and peak (fraction of plateau).

    The step count is ceil(t_end/dt_s), and the step actually used is t_end/steps (<= dt_s) so the
    run ends exactly at t_end.  An explicit run beyond its stability bound raises ValueError; a
    Crank-Nicolson run beyond its monotonicity bound runs with a warning.
    """
    alpha = float(alpha_m2_s)
    L = float(thickness_m)
    bi = float(bi)
    tau = float(pulse_s)
    t_end = float(t_end_s)
    N = int(n_cells)
    scheme = _scheme_name(scheme)
    if not (alpha > 0 and L > 0 and t_end > 0 and float(dt_s) > 0 and bi >= 0 and tau >= 0):
        raise ValueError("alpha, thickness, t_end and dt must be > 0; Bi and pulse >= 0")
    if N < 2:
        raise ValueError("need at least 2 cells")
    n_steps = max(1, int(math.ceil(t_end / float(dt_s) * (1.0 - 1e-12))))
    dt = t_end / n_steps
    dx = L / N
    r = alpha * dt / (dx * dx)
    g = bi / N
    stab = r * (1.0 + g)
    bound = STABILITY_BOUND[scheme]
    if stab > bound * (1.0 + 1e-12):
        msg = ("%s run with r(1+Bi/N) = %.4g exceeds its bound %.3g (N=%d, dt=%.4g s)"
               % (scheme, stab, bound, N, dt))
        if scheme == "explicit":
            raise ValueError(msg)
        warnings.warn(msg)
    M = _operator(N, g)
    eye = np.eye(N + 1)
    if scheme == "explicit":
        P = eye + r * M
        b = eye[:, 0].copy()
    else:
        Ainv = np.linalg.inv(eye - 0.5 * r * M)
        P = Ainv @ (eye + 0.5 * r * M)
        b = Ainv[:, 0].copy()
    # dimensionless energy put into node 0 during each step: (2N/tau) * overlap of the step with the pulse
    if tau > 0.0:
        k_pulse = min(n_steps, int(math.ceil(tau / dt)))
        edges = np.arange(k_pulse + 1) * dt
        src = 2.0 * N * np.clip(np.minimum(edges[1:], tau) - edges[:-1], 0.0, None) / tau
    else:
        src = np.array([2.0 * N])
    u = np.zeros(N + 1)
    rear = np.empty(n_steps + 1)
    rear[0] = 0.0
    k_src = min(src.size, n_steps)
    for k in range(k_src):
        u = P @ u + src[k] * b
        rear[k + 1] = u[N]
    for k in range(k_src, n_steps):
        u = P @ u
        rear[k + 1] = u[N]
    peak = float(np.max(rear))
    if not (peak > 0.0 and np.all(np.isfinite(rear))):
        raise FloatingPointError("simulation produced no finite positive rise")
    half = 0.5 * peak
    k = int(np.argmax(rear >= half))
    t_half = dt * ((k - 1) + (half - rear[k - 1]) / (rear[k] - rear[k - 1]))
    return {
        "t_half_s": float(t_half),
        "peak_rise": peak,
        "n_cells": N,
        "dt_s": dt,
        "n_steps": n_steps,
        "r": r,
        "stability_number": stab,
        "stability_bound": bound,
    }


def _steps_for(alpha, L, bi, t_end, n_cells, scheme):
    dx = L / n_cells
    dt_bound = STABILITY_BOUND[scheme] * dx * dx / (alpha * (1.0 + bi / n_cells))
    return max(MIN_STEPS, int(math.ceil(t_end / (SAFETY * dt_bound))))


def _converge(alpha, L, bi, pulse, t_end, scheme):
    """Run coarse/fine pairs (N, 2N) until t_half changes by <= 0.5 %; see the module doc."""
    cache = {}
    levels = []

    def run(n_cells, n_steps):
        key = (n_cells, n_steps)
        if key not in cache:
            cache[key] = simulate(alpha, L, bi, pulse, t_end, n_cells, t_end / n_steps, scheme)
        return cache[key]

    def feasible_max_cells(limit):
        n = limit - (limit % 2)
        while n >= 4 and _steps_for(alpha, L, bi, t_end, n, scheme) > MAX_STEPS:
            n -= 2
        return n

    n_c = START_CELLS
    s_c = _steps_for(alpha, L, bi, t_end, n_c, scheme)
    coarse = fine = None
    converged = False
    while True:
        n_f = 2 * n_c
        if n_f > MAX_CELLS or _steps_for(alpha, L, bi, t_end, n_f, scheme) > MAX_STEPS:
            # the next doubling is not allowed: try the largest allowed pair finer than the last
            n_top = feasible_max_cells(min(n_f, MAX_CELLS))
            last_fine = fine["n_cells"] if fine is not None else 0
            if n_top <= last_fine or n_top < 4:
                break
            n_f = n_top
            n_c = n_f // 2
            s_c = _steps_for(alpha, L, bi, t_end, n_c, scheme)
        s_f = max(_steps_for(alpha, L, bi, t_end, n_f, scheme), 2 * s_c)
        if s_f > MAX_STEPS:
            break
        coarse = run(n_c, s_c)
        fine = run(n_f, s_f)
        rel = abs(fine["t_half_s"] - coarse["t_half_s"]) / fine["t_half_s"]
        levels.append({"n_cells": [n_c, n_f], "steps": [s_c, s_f], "t_half_rel_change": rel})
        if rel <= T_HALF_TOL:
            converged = True
            break
        if n_f >= MAX_CELLS:
            break
        n_c, s_c = n_f, s_f
    return coarse, fine, converged, levels


# --------------------------------------------------------------------------- reduction


def reduce(path, thickness_m=None):
    """Fit, choose the model, and confirm it with a converged finite-difference simulation."""
    wall0 = time.perf_counter()
    cpu0 = time.process_time()
    record = load_record(path)
    si = si_inputs(record, thickness_m)
    L = si["thickness_m"]
    chosen = choose(record, L)
    fit_out = dict(chosen)
    fit_out.update(si)

    t_end = float(record["t"][-1]) * si["time_unit_s"]
    scheme = "explicit" if wants_explicit(record.get("notes")) else "crank_nicolson"
    alpha, bi, pulse = chosen["alpha_m2_s"], chosen["bi"], si["pulse_s"]
    coarse, fine, converged, levels = _converge(alpha, L, bi, pulse, t_end, scheme)
    th_series, peak_series = series_t_half(alpha, L, bi, pulse, t_end)

    def run_entry(r):
        return {k: r[k] for k in ("n_cells", "dt_s", "t_half_s", "n_steps", "r",
                                  "stability_number", "stability_bound", "peak_rise")}

    simulation = {
        "scheme": scheme,
        "alpha_m2_s": alpha,
        "thickness_m": L,
        "bi": bi,
        "pulse_s": pulse,
        "t_end_s": t_end,
        "t_half_s": fine["t_half_s"] if fine else None,
        "peak_rise": fine["peak_rise"] if fine else None,
        "converged": converged,
        "t_half_rel_change": levels[-1]["t_half_rel_change"] if levels else None,
        "levels": levels,
        "series_t_half_s": th_series,
        "series_peak_rise": peak_series,
        "fd_vs_series_t_half_rel": ((fine["t_half_s"] - th_series) / th_series) if fine else None,
    }
    runs = [run_entry(fine), run_entry(coarse)] if fine else []
    return {
        "fit": fit_out,
        "simulation": simulation,
        "runs": runs,
        "seconds": time.perf_counter() - wall0,
        "cpu_seconds": time.process_time() - cpu0,
    }


def _jsonable(obj):
    if isinstance(obj, dict):
        return {str(k): _jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_jsonable(v) for v in obj]
    if isinstance(obj, (np.floating, float)):
        v = float(obj)
        return v if math.isfinite(v) else None
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, np.bool_):
        return bool(obj)
    if isinstance(obj, np.ndarray):
        return _jsonable(obj.tolist())
    return obj


def main(argv=None):
    ap = argparse.ArgumentParser(description="Laser-flash diffusivity reduction of one record.")
    ap.add_argument("record", help="record JSON file")
    ap.add_argument("--thickness-m", type=float, default=None,
                    help="sample thickness in metres (only for records without one)")
    args = ap.parse_args(argv)
    out = reduce(args.record, thickness_m=args.thickness_m)
    sys.stdout.write(json.dumps(_jsonable(out), separators=(",", ":")) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
