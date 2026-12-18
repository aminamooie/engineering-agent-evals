"""Trusted offline control. Integrate each Fourier mode over the finite pulse."""

from __future__ import annotations

from typing import Any

import numpy as np


def solve(x: dict[str, Any], n: int) -> tuple[float, list[float]]:
    scale = x["thickness_m"] ** 2 / x["diffusivity_m2_s"]
    pulse = x["pulse_s"] / scale
    times = np.linspace(0, 0.8, n + 1)
    m = np.arange(1, 241)
    lam = (np.pi * m) ** 2
    values = [0.0]
    for t in times[1:]:
        w = min(t, pulse)
        modes = np.exp(-lam * (t - w)) * (-np.expm1(-lam * w)) / (lam * pulse)
        values.append(float(w / pulse + 2 * np.sum((-1.0) ** m * modes)))
    return float(0.8 * scale), values
