"""Opt-in spatial refinement for a synthetic, insulated flash experiment.

A larger cell count changes the work the caller requested. Require an explicit
policy, preserve all physical quantities and report the grid actually used.
Neither the reference solution nor an answer key is a dependency.
"""

from __future__ import annotations

import json
import math
import sys
from dataclasses import dataclass
from typing import Any

import numpy as np

from engevals import tools

from .guard import Args, Reading, StepLimit, settings
from .tool import Outcome, evaluate
from .tool import definition as shape_definition

MIN_CELLS = 32
MAX_DOUBLINGS = 3
AGREEMENT = 0.01
MAX_WORK = 2 * tools.MAX_STEPS * (tools.MAX_CELLS + 1)
OPTIONS = ("minimum", "agreement")


def definition() -> dict[str, Any]:
    """Schema for callers who explicitly permit a spatial resolution change."""
    schema = shape_definition()["input_schema"]
    schema["properties"]["policy"] = {"type": "string", "enum": list(OPTIONS)}
    schema["required"] = [*schema["required"], "policy"]
    return {
        "name": "resolve_flash",
        "description": (
            "Explicit, insulated slab only, SI units. You authorize a change in grid and time step. "
            "Minimum uses at least 32 cells. Agreement requires successive curves within 1% of the final rise. "
            "Use only the returned grid and result. Neither policy certifies accuracy. Do not cite a withheld value."
        ),
        "input_schema": schema,
    }


def distance(a: Reading, b: Reading) -> float:
    """Supremum of the difference of two piecewise linear temperature histories.

    Between adjacent knots of the union, the difference is affine, so the
    maximum of its absolute value is attained at a knot.
    """
    # The original solver accumulates nominal time increments. Different step
    # counts can move the recorded endpoint by roundoff for the same request.
    for r in (a.run, b.run):
        if len(r.fo) != len(r.rear) or len(r.fo) < 2 or r.fo[0] != 0 or not np.isfinite(r.fo).all() or not (np.diff(r.fo) > 0).all():
            raise ValueError("invalid time grid")
    if (a.scale, a.pulse_fo) != (b.scale, b.pulse_fo) or not math.isclose(a.run.fo[-1], b.run.fo[-1], rel_tol=1e-10):
        raise ValueError("compare the same experiment and time window")
    value = 0.0
    for x, y in ((a.run, b.run), (b.run, a.run)):
        delta = np.abs(x.rear - np.interp(x.fo, y.fo, y.rear))
        if not np.isfinite(delta).all():
            raise ValueError("non-finite temperature or time")
        value = max(value, float(delta.max()))
    return value


def work(outcome: Outcome) -> int:
    """One update per node per time step, including any rejected solve."""
    return outcome.steps * (outcome.first.n_cells + 1)


@dataclass(frozen=True)
class Resolution:
    policy: str
    requested: int
    levels: tuple[Outcome, ...]
    differences: tuple[float, ...]
    refusal: str | None = None

    @property
    def selected(self) -> Reading | None:
        return None if self.refusal else self.levels[-1].selected

    @property
    def updates(self) -> int:
        return sum(work(grid) for grid in self.levels)

    def reply(self) -> dict[str, Any]:
        info: dict[str, Any] = {
            "policy": self.policy,
            "requested_cells": self.requested,
            "grids": [{"cells": o.first.n_cells, "method": o.method, "steps": o.steps, "flags": list(o.flags)} for o in self.levels],
            "max_gaps": list(self.differences),
            "node_updates": self.updates,
        }
        if self.refusal:
            return {**info, "status": "withheld", "reason": self.refusal}
        result = self.selected
        if result is None:
            raise ValueError("no selected curve")
        return {
            **info,
            "status": "returned",
            "check": "shape and minimum grid" if self.policy == "minimum" else "shape and successive grid agreement",
            "limit": "Neither check proves convergence. The half-rise uses the peak within the requested window.",
            "rise_unit": "fraction of the adiabatic plateau",
            "n_cells": result.n_cells,
            "base_dt_s": result.dt,
            "result": result.output,
        }


def resolve(args: Args, policy: str) -> Resolution:
    """Compare shape-screened grids, never falling back to an unconfirmed curve."""
    if policy not in OPTIONS:
        raise ValueError("choose minimum or agreement")
    # Archived explicit requests can spell out bi=0. settings rejects nonzero loss.
    base = settings(args)[0]
    requested = int(base["n"])
    n = max(requested, MIN_CELLS) if policy == "minimum" else requested
    levels: list[Outcome] = []
    differences: list[float] = []
    remaining = MAX_WORK

    def finish(reason: str | None = None) -> Resolution:
        return Resolution(policy, requested, tuple(levels), tuple(differences), reason)

    previous: Reading | None = None
    for _ in range(MAX_DOUBLINGS + 1):
        if n > tools.MAX_CELLS:
            return finish("cell limit before agreement")
        # A full reservation also covers a one-step split or a temporal retry.
        reservation = 2 * tools.MAX_STEPS * (n + 1)
        if reservation > remaining:
            return finish("insufficient node budget for the next grid")
        request = args if n == requested else {**args, "n_cells": n, "dt_s": base["dt"] * (requested / n) ** 2}
        try:
            settings(request)
        except StepLimit:
            return finish("step limit on the refined grid")
        except (ValueError, ArithmeticError) as exc:
            return finish(f"grid unavailable ({exc})")
        result = evaluate(request)
        levels.append(result)
        remaining -= work(result)
        current = result.selected
        if current is None:
            return finish(result.refusal or "shape check failed")
        if policy == "minimum":
            return finish()
        if previous is not None:
            gap = distance(previous, current)
            differences.append(gap)
            if gap <= AGREEMENT:
                return finish()
        previous = current
        n *= 2
    return finish("grid disagreement after three refinements")


def resolve_flash(args: object) -> dict[str, Any]:
    """The only caller-facing output. Refusals carry no rejected measurement."""
    try:
        if not isinstance(args, dict) or not all(isinstance(k, str) for k in args):
            raise ValueError("expected an object with string keys")
        if "bi" in args:
            raise ValueError("insulated slab only, omit bi")
        payload = args.copy()
        policy = payload.pop("policy", None)
        if not isinstance(policy, str):
            raise ValueError("explicit grid policy required")
        return resolve(payload, policy).reply()
    except (ValueError, ArithmeticError) as exc:
        return {"status": "invalid", "reason": str(exc)}


def main() -> int:
    try:
        reply = resolve_flash(json.load(sys.stdin))
    except (ValueError, RecursionError) as exc:
        reply = {"status": "invalid", "reason": str(exc)}
    print(json.dumps(reply, allow_nan=False, indent=2))
    return {"invalid": 2, "withheld": 3}.get(reply["status"], 0)


if __name__ == "__main__":
    raise SystemExit(main())
