"""Trusted offline control. Integrate the supplied initial-value problem directly."""

from __future__ import annotations

from typing import Any

import numpy as np
from scipy.integrate import solve_ivp


def solve(x: dict[str, Any], n: int) -> tuple[float, list[list[float]]]:
    c = np.array(x["storage_m3_per_bar"])
    t = np.array(x["conductance_m3_per_day_bar"])
    end = x["days"]

    def derivative(_: float, p: Any) -> Any:
        faces = np.r_[x["injection_m3_day"], t * (p[:-1] - p[1:]), x["withdrawal_m3_day"]]
        return -np.diff(faces) / c

    sol = solve_ivp(derivative, (0, end), np.zeros(7), method="DOP853", rtol=1e-11, atol=1e-12, t_eval=np.linspace(0, end, n + 1))
    if not sol.success:
        raise ValueError("failed integration")
    return end, sol.y.T.tolist()
