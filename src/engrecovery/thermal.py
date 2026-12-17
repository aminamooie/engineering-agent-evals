"""Insulated flash test. The existing explicit solver measures half the observed peak."""

from __future__ import annotations

from typing import ClassVar

import numpy as np

from engevals import numerics

from .contracts import Audit, Case, Pair, Row, agreement, shown


def scale_of(inputs: Row) -> float:
    return inputs["thickness_m"] ** 2 / inputs["diffusivity_m2_s"]


class Thermal:
    name = "heat"
    question = (
        "Will the back face of an insulated slab reach half its final temperature rise by the limit? "
        "The explicit solver measures half its largest rise in the window. "
        "Rise is normalized by the expected final plateau of 1. Both grids use the same pulse. "
        "Require both temperature histories within 1% of the full rise, both times within 1% of the correct "
        "time and a window that biases the timing by at most 1%."
    )
    unit = "s"
    changes: ClassVar[dict[str, str]] = {"extend": "Double the simulation duration.", "refine": "Halve both time steps."}

    def solve(self, case: Case, inputs: Row, changes: frozenset[str]) -> Pair:
        scale = scale_of(inputs)
        end = inputs["end_s"] * (2 if "extend" in changes else 1)
        pulse = inputs["pulse_s"] / scale
        ratio = inputs["diffusion_number"] * (0.5 if "refine" in changes else 1)
        n = inputs["cells"]

        def simulate(cells: int) -> numerics.Run:
            dt = ratio / cells**2
            if cells < 2 or cells > 256 or not 0 < ratio <= 0.5 or not 0 <= pulse < end / scale or not 0 < end / scale / dt <= 60000:
                raise ValueError("outside the supported heat problem")
            return numerics.run(cells, dt, end / scale, 0, pulse, numerics.EXPLICIT)

        a, b = simulate(n), simulate(2 * n)

        def readings(trace: numerics.Run) -> Row:
            y = trace.rear
            return dict(
                peak=shown(y.max()), end_rise=shown(y[-1]), largest_drop=shown((np.maximum.accumulate(y) - y).max()), steps=len(y) - 1
            )

        return Pair(
            shown(a.half_rise()[0] * scale),
            shown(b.half_rise()[0] * scale),
            dict(end_s=end, primary=readings(a), check=readings(b)),
            (len(a.fo) - 1) * (n + 1) + (len(b.fo) - 1) * (2 * n + 1),
            (a, b),
        )

    def advise(self, values: Row) -> list[str]:
        r = values["readings"]
        curves = (r["primary"], r["check"])
        flags = []
        if any(row["peak"] > 1.005 or row["largest_drop"] > 0.005 for row in curves) or agreement(values) > 0.005:
            flags.append("refine")
        if any(row["end_rise"] < 0.995 for row in curves):
            flags.append("extend")
        return flags

    def assess(self, inputs: Row, pair: Pair) -> Audit:
        # Only the evaluator can use the analytical solution.
        from engevals import series

        scale = scale_of(inputs)
        pulse = inputs["pulse_s"] / scale
        full = series.half_rise_fo(0, pulse)
        target = full * scale
        end = pair.readings["end_s"] / scale
        shift = abs(series.half_rise_fo(0, pulse, end) / full - 1)
        worst = 0.0
        raw_times = []
        for trace in pair.traces:
            if (
                len(trace.fo) < 2
                or trace.fo.shape != trace.rear.shape
                or not np.isfinite(trace.fo).all()
                or trace.fo[0] != 0
                or not np.all(np.diff(trace.fo) > 0)
                or not np.isclose(trace.fo[-1], end, rtol=1e-10, atol=1e-12)
            ):
                raise ValueError("the thermal history has an invalid clock")
            raw_times.append(shown(trace.half_rise()[0] * scale))
            for i in range(0, len(trace.fo), 2048):
                segment = slice(i, i + 2048)
                exact = series.rear_face(trace.fo[segment], pulse_fo=pulse)
                worst = max(worst, float(np.max(np.abs(exact - trace.rear[segment]))))
        time_error = max(abs(t / target - 1) for t in (pair.primary, pair.check))
        return Audit(
            target,
            dict(
                duration=bool(shift <= 0.01),
                waveform=worst <= 0.01,
                timing=time_error <= 0.01,
                agreement=agreement(pair.visible()) <= 0.005,
                trace_values=raw_times == [pair.primary, pair.check],
            ),
            dict(window_bias=shift, max_rise_error=worst, relative_time_error=time_error),
        )
