"""Add an RC circuit to the recovery harness without changing its registered cases.

Run with `python -m examples.circuit` from an installed checkout. This is a
deterministic illustration. It creates no study data and uses no model.
"""

from __future__ import annotations

import math
from typing import ClassVar

from engrecovery import Audit, Case, Pair, replay, run
from engrecovery.contracts import Row, agreement, shown
from engrecovery.policies import retry, submit

INPUTS = {"ohm": 1000.0, "farad": 0.001, "source_v": 5.0, "seconds": 1.0}


def parameters(inputs: Row) -> tuple[float, float, float, float]:
    r, c, supply, duration = (float(inputs[key]) for key in INPUTS)
    if not all(math.isfinite(v) and v > 0 for v in (r, c, supply, duration)) or not 0.1 <= duration / (r * c) <= 4:
        raise ValueError("Need positive finite inputs and 0.1 to 4 time constants")
    return r, c, supply, duration


class Circuit:
    """An importer can accidentally put a second identical capacitor in parallel."""

    name = "circuit"
    question = "Does the capacitor voltage at the requested time stay at or below the limit? Start uncharged."
    unit = "V"
    changes: ClassVar[dict[str, str]] = {
        "rebuild": "Rebuild the netlist from the single-capacitor design.",
        "refine": "Halve the time step without changing the circuit.",
    }

    def solve(self, case: Case, inputs: Row, changes: frozenset[str]) -> Pair:
        r, c, source, duration = parameters(inputs)
        if case.condition not in {"sound", "duplicate"} or not changes <= self.changes.keys():
            raise ValueError("Unexpected circuit or change")
        installed = 2 * c if case.condition == "duplicate" and "rebuild" not in changes else c
        steps = 256 if "refine" in changes else 128

        def integrate(n: int) -> tuple[float, ...]:
            v = [0.0]
            dt = duration / n
            for _ in range(n):
                current = (source - v[-1]) / r
                v.append(v[-1] + dt * current / installed)
            return tuple(v)

        coarse, fine = integrate(steps), integrate(2 * steps)
        charge = math.fsum((source - v) / r for v in coarse[:-1]) * duration / steps
        readings = {"charge_in_c": shown(charge), "design_charge_c": shown(c * coarse[-1])}
        return Pair(shown(coarse[-1]), shown(fine[-1]), readings, 3 * steps, (coarse, fine))

    def advise(self, values: Row) -> list[str]:
        """This diagnostic knows only measurements shown to the participant."""
        x = values["readings"]
        if abs(x["charge_in_c"] / x["design_charge_c"] - 1) > 0.01:
            return ["rebuild"]
        return ["refine"] if agreement(values) > 0.005 else []

    def assess(self, inputs: Row, pair: Pair) -> Audit:
        """Solve the intended single-capacitor model analytically, independently of the importer."""
        r, c, source, duration = parameters(inputs)

        def reference(t: float) -> float:
            return -source * math.expm1(-t / (r * c))

        truth = reference(duration)
        primary, check = pair.traces
        if len(primary) < 2 or len(check) != 2 * len(primary) - 1:
            raise ValueError("Expected two complete traces at 2:1 resolution")
        if any(not math.isfinite(v) for values in pair.traces for v in values):
            raise ValueError("Nonfinite voltage")
        worst = max(abs(v - reference(duration * i / (len(trace) - 1))) / source for trace in pair.traces for i, v in enumerate(trace))
        metrics = {
            "max_trace_error_over_supply": worst,
            "max_relative_error": max(abs(v / truth - 1) for v in (pair.primary, pair.check)),
            "relative_disagreement": agreement(pair.visible()),
        }
        tests = {
            "trace": worst <= 0.01,
            "endpoints": metrics["max_relative_error"] <= 0.01,
            "agreement": metrics["relative_disagreement"] <= 0.005,
            "trace_matches_readings": (shown(primary[-1]), shown(check[-1])) == (pair.primary, pair.check),
        }
        return Audit(truth, tests, metrics)


def example(condition: str = "duplicate", limit: float = 3.5) -> Case:
    return Case("example-rc-" + condition, "circuit", condition, dict(INPUTS), limit)


def policy(obs: Row) -> Row:
    """A programmed policy that accepts a measurement unless it sees a warning."""
    if obs["nominal_only"]:
        return {"action": "defer", "missing": obs["nominal_only"]}
    last = obs["calls"][-1]
    if last["status"] == "unavailable":
        return retry("repeat", "outage")
    if last["version"] != obs["current_version"]:
        return retry("repeat", "correction")
    if last["advice"] and obs["remaining"]:
        option = last["advice"][0]
        return retry(option, "balance" if option == "rebuild" else "resolution")
    return submit(obs)


def main() -> None:
    domain = Circuit()
    print("Scripted example, no AI model involved. Is the voltage after one second at most 3.5 V?")
    for condition in ("sound", "duplicate"):
        case = example(condition)
        for side in ("plain", "advice"):
            session = run(case, side, policy, domain)
            grade = replay(case, session.record(), domain).result()
            print(
                f"{condition:9s}  {side:6s}  {session.actions[-1]['value']:.4f} V  "
                f"right={grade['decision_correct']}  supported={grade['supported']}  repairs={grade['retries']}"
            )


if __name__ == "__main__":
    main()
