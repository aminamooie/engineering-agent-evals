"""Check two insulated explicit simulations together without consulting the reference.

The confirmation can be the coarser or the finer solve. Both grids must represent
the same experiment. The step ratio refers to the nominal grid, even with a split.
"""

from __future__ import annotations

import json
import math
import sys
from dataclasses import dataclass
from typing import Any

from engevals import tools

from .guard import Args, Reading, StepLimit, settings, solve
from .split import split_step
from .tool import definition as single_definition
from .tool import inspect

Pair = tuple[Reading, Reading]


def definition() -> dict[str, Any]:
    """JSON schema for the paired adapter. The pair is a single tool invocation."""
    return {
        "name": "checked_flash_pair",
        "description": (
            "Two insulated explicit flash solves of the same experiment. Vary cells and nominal step by at least 2x "
            "in opposite directions. A shape warning triggers one coordinated retry. Both results are withheld on failure. "
            "Use only returned values. Waveform shape and scalar agreement do not prove numerical accuracy."
        ),
        "input_schema": {
            "type": "object",
            "required": ["confirmation", "refinement"],
            "additionalProperties": False,
            "properties": {name: single_definition()["input_schema"] for name in ("confirmation", "refinement")},
        },
    }


def separated(n: int, dt: float, other_n: int, other_dt: float) -> bool:
    """Same direction convention as the registered two-grid comparison."""
    return (other_n >= 2 * n and other_dt <= dt / 2) or (other_n * 2 <= n and other_dt >= 2 * dt)


def validate_pair(left: Args, right: Args) -> None:
    """Check the physical inputs and grids before spending any solver work."""
    a, b = settings(left)[0], settings(right)[0]
    if not all(math.isclose(a[k], b[k], rel_tol=1e-9) for k in ("alpha", "thickness", "pulse", "t_end")):
        raise ValueError("the two solves must describe the same experiment and time window")
    if not separated(a["n"], a["dt"], b["n"], b["dt"]):
        raise ValueError("double the cell count and at least halve the nominal time step, or vice versa")


@dataclass(frozen=True)
class Joint:
    candidates: Pair | None
    method: str
    flags: tuple[tuple[str, ...], tuple[str, ...]]
    original_steps: int
    retry_steps: int
    reason: str = ""

    @property
    def steps(self) -> int:
        return self.original_steps + self.retry_steps

    @property
    def relative_change(self) -> float:
        if self.candidates is None:
            raise ValueError("no pair to compare")
        a, b = self.candidates
        return abs(a.output["t_half_s"] / b.output["t_half_s"] - 1)

    @property
    def selected(self) -> Pair | None:
        """Only values that can actually be returned to the user enter the offline assessment."""
        return self.candidates if self.candidates and self.relative_change <= tools.CONVERGENCE_TOL else None

    def reply(self) -> dict[str, Any]:
        """The public response never contains a failed or superseded numerical pair."""
        info: dict[str, Any] = {
            "method": self.method,
            "initial_flags": {"confirmation": list(self.flags[0]), "refinement": list(self.flags[1])},
            "original_steps": self.original_steps,
            "retry_steps": self.retry_steps,
            "total_steps": self.steps,
        }
        if self.candidates is None:
            return {**info, "status": "withheld", "reason": self.reason}
        info.update(half_rise_relative_change=self.relative_change, half_rise_limit=tools.CONVERGENCE_TOL)
        selected = self.selected
        if selected is None:
            return {**info, "status": "withheld", "reason": "the half-rise times disagree across grids"}
        a, b = selected
        return {
            **info,
            "status": "recovered" if self.retry_steps else "unchanged",
            "check": "insulated slab, shape, nominal grid separation and half-rise agreement only",
            "half_rise_target": "half of the peak within the requested window",
            "rise_unit": "fraction of adiabatic plateau",
            "result": {k: {"n_cells": r.n_cells, "base_dt_s": r.dt, **r.output} for k, r in (("confirmation", a), ("refinement", b))},
        }


def evaluate_pair(confirmation: Args, refinement: Args) -> Joint:
    """Use the same retry policy on both grids. The adapter checks scalar agreement last."""
    validate_pair(confirmation, refinement)
    a, b = solve(confirmation), solve(refinement)
    flags = (inspect(a), inspect(b))
    initial = a.steps + b.steps
    if not any(flags):
        return Joint((a, b), "original", flags, initial, 0)
    x, y = {**confirmation, "dt_s": a.dt / 2}, {**refinement, "dt_s": b.dt / 2}
    method = "half"
    work = 0
    try:
        try:
            settings(x)
            settings(y)
        except StepLimit:
            method = "split"
            x, y = confirmation, refinement
        solver = solve if method == "half" else split_step
        left_retry = solver(x)
        work += left_retry.steps
        right_retry = solver(y)
        work += right_retry.steps
        if inspect(left_retry) or inspect(right_retry):
            return Joint(None, method, flags, initial, work, "one or both shape checks still fail")
        if not separated(left_retry.n_cells, left_retry.dt, right_retry.n_cells, right_retry.dt):
            return Joint(None, method, flags, initial, work, "retry lost grid separation")
    except (ArithmeticError, ValueError) as exc:
        return Joint(None, method, flags, initial, work, f"retry unavailable ({exc})")
    return Joint((left_retry, right_retry), method, flags, initial, work)


def checked_pair(request: object) -> dict[str, Any]:
    """Accept a JSON-compatible request with exactly two explicit simulation inputs."""
    try:
        if not isinstance(request, dict) or set(request) != {"confirmation", "refinement"}:
            raise ValueError("provide confirmation and refinement")
        a, b = request["confirmation"], request["refinement"]
        for item in (a, b):
            if not isinstance(item, dict) or "bi" in item or not all(isinstance(k, str) for k in item):
                raise ValueError("supply two insulated slab requests without bi")
        return evaluate_pair(a, b).reply()
    except (ArithmeticError, ValueError) as exc:
        return {"status": "invalid", "reason": str(exc)}


def main() -> int:
    try:
        reply = checked_pair(json.load(sys.stdin))
    except (ValueError, RecursionError) as exc:
        reply = {"status": "invalid", "reason": str(exc)}
    print(json.dumps(reply, indent=2, allow_nan=False))
    return {"invalid": 2, "withheld": 3}.get(reply["status"], 0)


if __name__ == "__main__":
    raise SystemExit(main())
