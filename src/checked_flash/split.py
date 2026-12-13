"""Damp the alternating spatial mode during one source-free step of an insulated solve."""

from __future__ import annotations

import math

import numpy as np

from engevals import numerics, tools

from .guard import Args, Reading, StepLimit, observation, settings


def split_step(args: Args, *, track_energy: bool = False) -> Reading:
    """If r > 1/4, replace the first full interval after heating by two half steps.

    For the grid-scale alternating mode this changes the factor 1 - 4r to
    (1 - 2r)^2 on just that interval. It leaves the original observation times in
    the grid. The additional sample is scored too. No access to the reference.
    """
    s, scale, end, h, pulse = settings(args)
    n = s["n"]
    if h * n**2 <= 0.25:
        run = numerics.run(n, h, end, 0.0, pulse, numerics.EXPLICIT, track_energy=track_energy)
        return observation(s, scale, pulse, run)
    count = math.ceil(end / h - 1e-9)
    if count + 1 > tools.MAX_STEPS:
        raise StepLimit("no room for the split step")
    if pulse >= end:
        raise StepLimit("no full interval after the pulse")
    start = math.ceil(pulse / h)
    # Resolve roundoff in the division using the actual deposition endpoints.
    if start and (start - 1) * h >= pulse:
        start -= 1
    if start * h < pulse:
        start += 1
    if start + 1 > math.floor(end / h + 1e-9):
        raise StepLimit("no full interval after the pulse")
    # Same tridiagonal evolution and half-cell boundary weights as numerics.run.
    # Use integer indices so deposition and the split share the same endpoints.
    _, whole = numerics.step_matrices(n, 0.0, h, numerics.EXPLICIT)
    _, half = numerics.step_matrices(n, 0.0, h / 2, numerics.EXPLICIT)
    times = np.arange(count + 1, dtype=float) * h
    times[-1] = end
    times = np.insert(times, start + 1, (start + 0.5) * h)
    temperatures = np.zeros(n + 1)
    if pulse == 0:
        temperatures[0] = 2 * n
    rear = np.zeros_like(times)
    energy = np.zeros_like(times) if track_energy else None
    if energy is not None:
        energy[0] = float(pulse == 0)
    for j in range(1, len(times)):
        left, right = times[j - 1], times[j]
        matrix = half if j in (start + 1, start + 2) else whole
        if j == len(times) - 1 and abs(right - left - h) > 1e-9 * h and j != start + 2:
            _, matrix = numerics.step_matrices(n, 0.0, right - left, numerics.EXPLICIT)
        temperatures = matrix.matvec(temperatures)
        if left < pulse:
            temperatures[0] += 2 * n * ((min(right, pulse) - left) / pulse)
        rear[j] = temperatures[-1]
        if energy is not None:
            energy[j] = (temperatures.sum() - 0.5 * (temperatures[0] + temperatures[-1])) / n
    return observation(s, scale, pulse, numerics.Run(times, rear, energy, None))
