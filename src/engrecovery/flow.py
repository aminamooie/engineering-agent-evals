"""Closed, slightly compressible reservoir. All quantities are synthetic and in reservoir units."""

from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar

import numpy as np
from numpy.typing import NDArray

from .contracts import Audit, Case, Pair, Row, agreement, shown

Vector = NDArray[np.float64]


@dataclass(frozen=True)
class FlowTrace:
    # The step flux is positive from cell i to cell i+1. Pressure is relative to the initial state.
    dt: float
    pressure: Vector
    flux: Vector


def imported(case: Case, inputs: Row, rebuilt: bool) -> Vector:
    """Source mistakes are planted at import, never by editing the calculated answer."""
    q = np.zeros(len(inputs["storage_m3_per_bar"]))
    q[0], q[-1] = inputs["injection_m3_day"], -inputs["withdrawal_m3_day"]
    if not rebuilt:
        if case.condition == "loss":
            q[-1] *= 0.85
        if case.condition == "misplaced":
            q[-2] = 0.2 * q[-1]
            q[-1] -= q[-2]
        if case.condition == "borderline":
            q[-1] *= 0.999
    return q


def simulate(inputs: Row, q: Vector, steps: int) -> FlowTrace:
    """Backward Euler finite volumes. Each row includes both of its intercell pressure fluxes."""
    dt = inputs["days"] / steps
    c = np.array(inputs["storage_m3_per_bar"], dtype=float)
    t = np.array(inputs["conductance_m3_per_day_bar"], dtype=float)
    if not 2 <= len(c) <= 64 or len(t) != len(c) - 1 or not 0 < steps <= 4096 or not dt > 0 or not np.all(c > 0) or not np.all(t > 0):
        raise ValueError("invalid cell chain, duration or time step count")
    if q.shape not in ((len(c),), (steps, len(c))) or not np.isfinite(q).all():
        raise ValueError("expected one well schedule or a schedule at each step")
    system = np.diag(c / dt + np.r_[0, t] + np.r_[t, 0]) - np.diag(t, 1) - np.diag(t, -1)
    states = np.zeros((steps + 1, len(c)))
    for k in range(steps):
        states[k + 1] = np.linalg.solve(system, c / dt * states[k] + (q if q.ndim == 1 else q[k]))
    flux = t * (states[1:, :-1] - states[1:, 1:])
    return FlowTrace(dt, states, flux)


def totals(run: FlowTrace, inputs: Row) -> Row:
    volume = run.dt * run.flux.sum(axis=0)
    storage = run.pressure[-1] * inputs["storage_m3_per_bar"]
    return dict(steps=len(run.flux), storage_change_m3=[shown(v) for v in storage], face_volume_m3=[shown(v) for v in volume])


class Reservoir:
    name = "flow"
    question = (
        "At the specified day will drawdown in the producing cell be at or below the limit? "
        "Seven closed, connected cells. Injection enters cell 1 and withdrawal leaves cell 7. "
        "The imported well schedule may differ from the field record. Face volume is positive to the right. "
        "Storage change equals well input plus incoming volume minus outgoing volume. Check each cell and the field. "
        "Backward Euler is used with two time resolutions. Require each cell and the field to balance at each step "
        "within 0.25% of withdrawal. Require consistent face fluxes and both final pressure profiles and "
        "drawdowns accurate to 1% of producer drawdown."
    )
    unit = "bar"
    changes: ClassVar[dict[str, str]] = {
        "rebuild": "Recreate the well schedule from the current field record.",
        "refine": "Use at least 256 time steps.",
    }

    def solve(self, case: Case, inputs: Row, changes: frozenset[str]) -> Pair:
        steps = 2 if case.condition == "coarse" else 128
        if "refine" in changes:
            steps = 256
        q = imported(case, inputs, "rebuild" in changes)
        a, b = simulate(inputs, q, steps), simulate(inputs, q, steps * 2)
        return Pair(
            shown(-a.pressure[-1, -1]),
            shown(-b.pressure[-1, -1]),
            dict(
                injected_m3=shown(inputs["injection_m3_day"] * inputs["days"]),
                withdrawn_m3=shown(inputs["withdrawal_m3_day"] * inputs["days"]),
                primary=totals(a, inputs),
                check=totals(b, inputs),
            ),
            len(q) * 3 * steps,
            (a, b),
        )

    def advise(self, values: Row) -> list[str]:
        r = values["readings"]
        flags = []
        for role in ("primary", "check"):
            book = r[role]
            faces = [r["injected_m3"], *book["face_volume_m3"], r["withdrawn_m3"]]
            residuals = [dv - (faces[i] - faces[i + 1]) for i, dv in enumerate(book["storage_change_m3"])]
            if max(abs(sum(residuals)), *(abs(x) for x in residuals)) > 0.0005 * r["withdrawn_m3"]:
                flags.append("rebuild")
                break
        if agreement(values) > 0.005:
            flags.append("refine")
        return flags

    def assess(self, inputs: Row, pair: Pair) -> Audit:
        from .flow_reference import assess_flow

        return assess_flow(inputs, pair)
