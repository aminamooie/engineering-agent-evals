"""Synthetic recovery test: data from a fine finite-difference run plus white noise, then choose().

Checks that alpha is recovered without bias, that the reported standard error matches the
scatter (z-scores), and how often the likelihood-ratio rule picks heat_loss.
"""
import os
import sys

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
    os.environ.setdefault(_v, "1")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import numpy as np

import flash_blind as fb


def fd_curve(alpha, L, bi, tau, t):
    """Reference curve from the simulator at 160 cells, interpolated to the sample times."""
    t_end = float(t[-1])
    N = 160
    steps = fb._steps_for(alpha, L, bi, t_end, N, "crank_nicolson")
    steps = min(steps, fb.MAX_STEPS)
    dt = t_end / steps
    # reuse the simulator's matrices through a short local loop to get the whole history
    dx = L / N
    r = alpha * dt / dx ** 2
    M = fb._operator(N, bi / N)
    eye = np.eye(N + 1)
    Ainv = np.linalg.inv(eye - 0.5 * r * M)
    P = Ainv @ (eye + 0.5 * r * M)
    b = Ainv[:, 0]
    u = np.zeros(N + 1)
    rear = np.zeros(steps + 1)
    for k in range(steps):
        t0, t1 = k * dt, (k + 1) * dt
        s = 2.0 * N * max(0.0, min(t1, tau) - t0) / tau if tau > 0 else (2.0 * N if k == 0 else 0.0)
        u = P @ u + s * b
        rear[k + 1] = u[N]
    return np.interp(t, np.arange(steps + 1) * dt, rear)


def main():
    rng = np.random.default_rng(12345)
    cases = [  # alpha, L, Bi, tau, noise (K), amplitude (K)
        (1.5e-5, 2.0e-3, 0.0, 2e-5, 0.03, 2.5),
        (5.0e-6, 1.5e-3, 0.0, 15e-3, 0.03, 1.5),
        (8.0e-6, 2.0e-3, 0.15, 5e-5, 0.02, 2.0),
    ]
    trials = 12
    for alpha, L, bi, tau, sig, A in cases:
        t_half = fb.PARKER_FO_HALF * L * L / alpha
        t = np.linspace(0.08 * t_half, 8 * t_half, 100)
        clean = A * fd_curve(alpha, L, bi, tau, t)
        z, picked, rel = [], [], []
        for _ in range(trials):
            y = clean + rng.normal(0.0, sig, t.size)
            rec = {"thickness": {"value": L, "unit": "m"}, "pulse": {"duration": tau, "unit": "s",
                   "shape": "rectangular"}, "time_unit": "s", "rise_unit": "K", "notes": [],
                   "t": t.tolist(), "rise": y.tolist()}
            ch = fb.choose(rec, L)
            z.append((ch["alpha_m2_s"] - alpha) / ch["alpha_se_m2_s"])
            rel.append(ch["alpha_m2_s"] / alpha - 1.0)
            picked.append(ch["model"])
        z = np.array(z)
        print("alpha=%.1e Bi=%.2f tau=%.0e: mean rel err %+.3f%%, z mean %+.2f sd %.2f, heat_loss chosen %d/%d"
              % (alpha, bi, tau, 100 * np.mean(rel), z.mean(), z.std(ddof=1), picked.count("heat_loss"), trials))


if __name__ == "__main__":
    main()
