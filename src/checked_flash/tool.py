"""A simulation tool that never hands the caller a curve that failed its shape check.

Use as a Python function or pipe one JSON request to `python -m checked_flash`.
The simulator's maximum is per solve, with at most two solves per request.
"""

from __future__ import annotations

import json
import sys
from copy import deepcopy
from dataclasses import dataclass
from typing import Any

import numpy as np

from engevals import tools

from .guard import ALLOWANCE, Args, Reading, StepLimit, settings, solve
from .split import split_step


def definition() -> dict[str, Any]:
    """Provider-independent name, description and input schema for a tool adapter."""
    schema = deepcopy(tools.SCHEMAS["simulate_explicit"])
    schema["properties"].pop("bi")
    return {
        "name": "checked_flash",
        "description": (
            "Simulate the rear-face temperature rise for an insulated slab, in SI units. "
            "Returns a fraction of the final rise. The half-rise uses half the simulated peak within "
            "the requested time window. A short window can bias it. The full history is screened "
            "for overshoot and decline and the tool may retry with a smaller time step. "
            "If withheld or invalid do not report a value. A clear screen does not establish convergence."
        ),
        "input_schema": schema,
    }


def inspect(reading: Reading) -> tuple[str, ...]:
    """Only numerical samples are used. The series reference is reserved for evaluation."""
    y = reading.run.rear
    if len(y) < 2 or not np.isfinite(y).all():
        return ("invalid",)
    flags: list[str] = []
    if y.max() > 1 + ALLOWANCE:
        flags.append("overshoot")
    if y.min() < -ALLOWANCE:
        flags.append("negative")
    if (np.maximum.accumulate(y) > y + ALLOWANCE).any():
        flags.append("fall")
    return tuple(flags)


@dataclass(frozen=True)
class Outcome:
    """Keep the rejected numerical history internal. Only send reply() to the caller."""

    first: Reading
    flags: tuple[str, ...]
    method: str
    retry: Reading | None = None
    refusal: str | None = None

    @property
    def selected(self) -> Reading | None:
        return None if self.refusal else self.retry or self.first

    @property
    def steps(self) -> int:
        return self.first.steps + (self.retry.steps if self.retry else 0)

    def reply(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "status": "withheld" if self.refusal else "recovered" if self.retry else "unchanged",
            "method": self.method,
            "initial_flags": list(self.flags),
            "original_steps": self.first.steps,
            "retry_steps": self.steps - self.first.steps,
            "total_steps": self.steps,
        }
        result = self.selected
        if result is None:
            return {**data, "reason": self.refusal}
        return {
            **data,
            "check": "shape only, insulated slab",
            "n_cells": result.n_cells,
            "base_dt_s": result.dt,
            "half_rise_target": "half of the peak within the requested window",
            "rise_unit": "fraction of adiabatic plateau",
            "result": result.output,
        }


def evaluate(args: Args) -> Outcome:
    """One retry at most. A failed half-step preflight never invokes the solver."""
    first = solve(args)
    flags = inspect(first)
    if not flags:
        return Outcome(first, (), "original")
    smaller = {**args, "dt_s": first.dt / 2}
    method = "half"
    try:
        try:
            settings(smaller)
        except StepLimit:
            method = "split"
            retry = split_step(args)
        else:
            retry = solve(smaller)
    except (ValueError, ArithmeticError) as exc:
        return Outcome(first, flags, method, refusal=f"retry unavailable ({exc})")
    bad = inspect(retry)
    if bad:
        return Outcome(first, flags, method, retry, "retry failed: " + ", ".join(bad))
    return Outcome(first, flags, method, retry)


def checked_flash(args: object) -> dict[str, Any]:
    """The agent-facing boundary. Invalid requests and withheld results carry no simulated value."""
    try:
        if not isinstance(args, dict) or not all(isinstance(k, str) for k in args):
            raise ValueError("arguments must be an object with string keys")
        if "bi" in args:
            raise ValueError("the tool supports an insulated slab only. Omit bi")
        return evaluate(args).reply()
    except (ValueError, ArithmeticError) as exc:
        return {"status": "invalid", "reason": str(exc)}


def main() -> int:
    try:
        reply = checked_flash(json.load(sys.stdin))
    except (ValueError, RecursionError) as exc:
        reply = {"status": "invalid", "reason": str(exc)}
    print(json.dumps(reply, indent=2, allow_nan=False))
    return {"invalid": 2, "withheld": 3}.get(reply["status"], 0)


if __name__ == "__main__":
    raise SystemExit(main())
