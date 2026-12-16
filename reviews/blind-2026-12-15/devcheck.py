"""Development checks for flash_blind (roots, series vs finite differences, Parker)."""
import os
import sys
import time
import math

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("VECLIB_MAXIMUM_THREADS", "1")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np
from scipy import optimize

import flash_blind as fb


def check_roots():
    worst = 0.0
    for bi in (1e-9, 1e-6, 1e-3, 0.01, 0.1, 0.5, 1.0, 3.0, 10.0, 20.0):
        beta, c = fb.eigen(bi)
        F = lambda b: (b * b - bi * bi) * math.sin(b) - 2 * bi * b * math.cos(b)
        for n in range(1, 41):
            lo, hi = (n - 1) * math.pi, n * math.pi
            # F has a trivial root at 0: start just inside
            a = lo + 1e-14 if n > 1 else 1e-300
            ref = optimize.brentq(F, max(a, 1e-12 if n == 1 else a), hi - 1e-14 * hi, xtol=1e-15, rtol=1e-15)
            worst = max(worst, abs(ref - beta[n - 1]) / max(ref, 1e-12))
    print("roots: worst relative difference vs brentq =", worst)
    # sum c_n / beta_n^2 = 1/(Bi (2+Bi)) (steady state of a unit flux)
    for bi in (0.05, 0.5, 2.0):
        beta, c = fb.eigen(bi, 4000)
        print("  Bi=%g  sum c/beta^2 = %.10f  vs 1/(Bi(2+Bi)) = %.10f" % (bi, np.sum(c / beta ** 2), 1 / (bi * (2 + bi))))


def check_parker():
    f = lambda Fo: fb.rear_fraction([Fo], 1.0, 1.0, 0.0, 0.0)[0] - 0.5
    fo = optimize.brentq(f, 0.05, 0.5, xtol=1e-14)
    print("Parker half-rise Fourier number (series) = %.6f" % fo)


def check_fd_vs_series():
    L = 2e-3
    alpha = 1e-5
    t_ref = L * L / alpha  # 0.4 s
    for bi in (0.0, 0.1, 1.0):
        for tau_fo in (0.0, 0.001, 0.05, 0.2):
            tau = tau_fo * t_ref
            t_end = 1.2 * t_ref
            th_s, pk_s = fb.series_t_half(alpha, L, bi, tau, t_end)
            line = "Bi=%-4g tau_Fo=%-6g series t_half Fo=%.6f peak=%.6f |" % (bi, tau_fo, th_s / t_ref, pk_s)
            for scheme in ("explicit", "crank_nicolson"):
                for N in (20, 40, 80):
                    steps = fb._steps_for(alpha, L, bi, t_end, N, scheme)
                    t0 = time.process_time()
                    r = fb.simulate(alpha, L, bi, tau, t_end, N, t_end / steps, scheme)
                    dtc = time.process_time() - t0
                    line += " %s N=%d: %+.4f%% (%d steps, %.2fs)" % (scheme[:2], N, 100 * (r["t_half_s"] - th_s) / th_s, steps, dtc)
            print(line)


def check_energy():
    # Bi = 0, long run: rear face must approach 1 (all pulse energy retained)
    L, alpha = 1e-3, 1e-6
    t_end = 2.0 * L * L / alpha
    for scheme in ("explicit", "crank_nicolson"):
        steps = fb._steps_for(alpha, L, 0.0, t_end, 20, scheme)
        r = fb.simulate(alpha, L, 0.0, 0.3 * L * L / alpha, t_end, 20, t_end / steps, scheme)
        print("energy check %s: peak rise %.8f (expect -> 1)" % (scheme, r["peak_rise"]))


if __name__ == "__main__":
    check_roots()
    check_parker()
    check_energy()
    check_fd_vs_series()
