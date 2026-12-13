"""Check the output an agent can see, without using an answer key."""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np

from engevals import numerics, tools

ALLOWANCE = 0.005
Args = dict[str, Any]


class StepLimit(ValueError):
    """The requested discretization exceeds the tool's step cap."""


@dataclass(frozen=True)
class Reading:
    dt: float
    n_cells: int
    scale: float
    pulse_fo: float
    run: numerics.Run
    output: dict[str, Any]

    @property
    def steps(self) -> int:
        return len(self.run.fo) - 1


@dataclass(frozen=True)
class Decision:
    first: Reading
    flags: tuple[str, ...]
    retry: Reading | None
    refusal: str | None

    @property
    def selected(self) -> Reading | None:
        if self.refusal is not None:
            return None
        return self.retry or self.first


def screen(peak: float, samples: Sequence[float]) -> tuple[str, ...]:
    """Only for the insulated flash slab. A cooling trace may legitimately decline."""
    if len(samples) != tools.CURVE_POINTS:
        raise ValueError(f"need {tools.CURVE_POINTS} rise samples")
    if not all(type(x) in (float, int) and math.isfinite(x) for x in (peak, *samples)):
        raise ValueError("the solver response must be finite")
    flags: list[str] = []
    if peak > 1.0 + ALLOWANCE:
        flags.append("overshoot")
    if min(samples) < -ALLOWANCE:
        flags.append("negative")
    high = samples[0]
    for x in samples[1:]:
        high = max(high, x)
        if high > x + ALLOWANCE:
            flags.append("fall")
            break
    return tuple(flags)


def settings(args: Args) -> tuple[Args, float, float, float, float]:
    """Validate the physical domain before running either explicit solver."""
    tools.validate("simulate_explicit", args)
    if args.get("bi", 0.0) != 0:
        raise ValueError("this check requires an insulated slab (Bi = 0)")
    try:
        s = tools.sim_settings(numerics.EXPLICIT, args)
        scale = s["alpha"] / s["thickness"] ** 2
        end, step, pulse = s["t_end"] * scale, s["dt"] * scale, s["pulse"] * scale
        if not (0 < end <= tools.MAX_FO and math.isfinite(step) and step > 0 and math.isfinite(pulse)):
            raise ValueError("outside the finite time range of the simulator")
        if s["t_end"] / s["dt"] > tools.MAX_STEPS + 1e-9:
            raise StepLimit(f"would exceed {tools.MAX_STEPS} steps")
        if step * s["n"] ** 2 > 0.5 + 1e-12:
            raise ValueError("outside the explicit solver's stability limit")
    except ArithmeticError as e:
        raise ValueError("unrepresentable time or length scale") from e

    return s, scale, end, step, pulse


def solve(args: Args) -> Reading:
    """Run the frozen FTCS solver and retain its internal grid for later scoring."""
    s, scale, end, step, pulse = settings(args)
    run = numerics.run(s["n"], step, end, 0.0, pulse, numerics.EXPLICIT)
    return observation(s, scale, pulse, run)


def observation(s: Args, scale: float, pulse: float, run: numerics.Run) -> Reading:
    """Expose the same rounded measurements for both solvers."""
    half, peak = run.half_rise()
    times = np.linspace(0.0, s["t_end"], tools.CURVE_POINTS)
    output = tools.bound(
        {
            "peak_rise": peak,
            "t_half_s": half / scale,
            "curve": {"t_s": times.tolist(), "rise": run.sample(times * scale).tolist()},
        }
    )
    return Reading(s["dt"], s["n"], scale, pulse, run, output)


def flags_for(reading: Reading) -> tuple[str, ...]:
    """The policy sees only the peak and rounded sampled ordinates."""
    return screen(reading.output["peak_rise"], reading.output["curve"]["rise"])


def guarded(args: Args, *, solver: Callable[[Args], Reading] = solve) -> Decision:
    """Use the original solve or one bounded retry. Never return a flagged retry as selected."""
    first = solver(args)
    flags = flags_for(first)
    if not flags:
        return Decision(first, (), None, None)
    try:
        retry = solver({**args, "dt_s": first.dt / 2})
        second = flags_for(retry)
    except (ValueError, ArithmeticError) as exc:
        return Decision(first, flags, None, f"retry unavailable ({exc})")
    return Decision(first, flags, retry, "retry still flagged" if second else None)
