"""An opt-in full-rise measurement for the original insulated explicit solver."""

from __future__ import annotations

from dataclasses import dataclass

from checked_flash.guard import StepLimit
from checked_flash.pair import Joint, evaluate_pair, validate_pair
from checked_flash.pair import Pair as Grids

from .contracts import Row

END_RISE = 0.995
MAX_DOUBLINGS = 2


@dataclass(frozen=True)
class FullRise:
    attempts: tuple[Joint, ...]
    durations: tuple[float, ...]
    refusal: str | None = None

    @property
    def selected(self) -> Grids | None:
        return None if self.refusal else self.attempts[-1].selected

    def reply(self) -> Row:
        result = dict(
            durations_s=list(self.durations),
            methods=[r.method for r in self.attempts],
            steps=sum(r.steps for r in self.attempts),
            target="half of the eventual rise of an insulated slab",
        )
        if self.refusal:
            return dict(**result, status="withheld", reason=self.refusal)
        decision = self.attempts[-1].reply()
        return dict(
            **result,
            status="recalculated" if any(r.retry_steps for r in self.attempts) or len(self.attempts) > 1 else "unchanged",
            result=decision["result"],
            limit="The 99.5% endpoint screen does not prove accuracy.",
        )


def evaluate(a: Row, b: Row) -> FullRise:
    """Change duration only with explicit permission from the caller of full_rise."""
    attempts: list[Joint] = []
    durations: list[float] = []
    left, right = a.copy(), b.copy()
    for step in range(MAX_DOUBLINGS + 1):
        try:
            validate_pair(left, right)
        except (ValueError, ArithmeticError) as exc:
            if step == 0 and not isinstance(exc, StepLimit):
                raise
            return FullRise(tuple(attempts), tuple(durations), f"window unavailable ({exc})")
        joint = evaluate_pair(left, right)
        attempts.append(joint)
        durations.append(left["t_end_s"])
        if joint.selected is None:
            return FullRise(tuple(attempts), tuple(durations), joint.reason or "time estimates disagree")
        if all(reading.run.rear[-1] >= END_RISE for reading in joint.selected):
            return FullRise(tuple(attempts), tuple(durations))
        for req in (left, right):
            req["t_end_s"] *= 2
    return FullRise(tuple(attempts), tuple(durations), "end of simulation still below 99.5% of final rise")


def full_rise(request: object) -> Row:
    """Return no rejected values. Extending a fixed-window measurement is never implicit."""
    try:
        if not isinstance(request, dict) or request.keys() != {"allow_extension", "confirmation", "refinement"}:
            raise ValueError("provide confirmation, refinement and allow_extension")
        if request["allow_extension"] is not True:
            raise ValueError("full-rise measurement requires permission to extend the simulation")
        for role in ("confirmation", "refinement"):
            item = request[role]
            if not isinstance(item, dict) or "bi" in item or any(not isinstance(k, str) for k in item):
                raise ValueError("use explicit insulated inputs and omit bi")
        return evaluate(request["confirmation"], request["refinement"]).reply()
    except (ArithmeticError, ValueError, TypeError) as exc:
        return dict(status="invalid", reason=str(exc))
