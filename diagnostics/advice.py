"""Propose the next check from displayed measurements. No case identity or reference solution."""

from __future__ import annotations

from dataclasses import dataclass
from math import fsum, isfinite
from typing import Any

Row = dict[str, Any]


@dataclass(frozen=True)
class Advice:
    actions: tuple[str, ...]
    reason: str
    observations: dict[str, float]


def number(item: Any, *, positive: bool = False) -> float:
    if type(item) not in (float, int) or not -1e24 < item < 1e24 or (positive and item <= 0):
        raise ValueError("invalid or nonpositive physical input")
    return float(item)


def volumes(v: Any, n: int) -> list[float]:
    if not isinstance(v, list) or len(v) != n:
        raise ValueError("seven storage changes and six face volumes are required")
    return [number(i) for i in v]


def reservoir(x: Row, measurements: list[Row]) -> tuple[float, float]:
    days = number(x["days"], positive=True)
    injection = days * number(x["injection_m3_day"], positive=True)
    production = days * number(x["withdrawal_m3_day"], positive=True)
    if production == 0:
        raise ValueError("zero production")
    local = field = 0.0
    for reading in measurements:
        cells = volumes(reading["storage_change_m3"], 7)
        face = [injection, *volumes(reading["face_volume_m3"], 6), production]
        residual = [fsum((v, face[i + 1], -face[i])) / production for i, v in enumerate(cells)]
        local = max(local, max(map(abs, residual)))
        field = max(field, abs(fsum(residual)))
    return local, field


def suggest(domain: str, x: Row, observed: Row, *, order_only: bool = False) -> Advice:
    """Rank checks. An empty tuple means no detected symptom, never a certificate.

    With order_only, use the original sensitive cutoffs to separate the effect of
    prioritizing discretization from the effect of changing the trigger.
    """
    try:
        gap = abs(number(observed["primary"], positive=True) / number(observed["check"], positive=True) - 1)
        readings = [observed["readings"][key] for key in ("primary", "check")]
        if not isfinite(gap):
            raise ValueError("invalid relative disagreement")
        metrics = {"disagreement": gap}
        if domain == "flow":
            local, total = reservoir(x, readings)
            if not isfinite(local + total):
                raise ValueError("invalid residual")
            metrics.update(local=local, total=total)
            field_error = total > (0.0005 if order_only else 0.0025)
            local_error = local > (0.006 if order_only else 0.01)
            if field_error:
                reason = "The whole field is out of balance. Check the specified rates, then recheck both grids."
                actions = ("rebuild", "refine") if gap > 0.005 else ("rebuild",)
            elif gap > 0.005:
                reason = "Drawdowns disagree across time grids. Refine first, then check whether the local imbalance persists."
                actions = ("refine", "rebuild") if local_error else ("refine",)
            elif local_error:
                reason = "Drawdowns agree but the cell volumes do not balance. Check well allocation."
                actions = ("rebuild",)
            else:
                return Advice((), "No measured balance or agreement issue. Independent review still applies.", metrics)
        elif domain == "heat":
            rise = min(number(r["end_rise"]) for r in readings)
            drop = max(number(r["largest_drop"]) for r in readings)
            peak = max(number(r["peak"]) for r in readings)
            if any(number(r["largest_drop"]) < 0 or number(r["peak"]) < float(r["end_rise"]) for r in readings):
                raise ValueError("impossible temperature summary")
            metrics.update(final_rise=rise, drop=drop, peak=peak)
            unstable = drop > 0.005 or peak > 1.005
            short = rise < (0.995 if order_only else 0.99)
            if unstable:
                actions = ("refine", "extend") if short else ("refine",)
                reason = "A reversal or overshoot can corrupt the observed plateau. Refine and inspect the window again."
            elif short:
                actions = ("extend", "refine") if gap > 0.005 else ("extend",)
                reason = "A smooth rise is still below the plateau criterion. Extend the window, then check agreement."
            elif gap > 0.005:
                actions = ("refine",)
                reason = "The half-rise times disagree across grids. Check resolution."
            else:
                return Advice((), "No detected reversal, short window or grid disagreement. Verify the physical path separately.", metrics)
        else:
            raise ValueError("unsupported engineering domain")
    except (KeyError, TypeError, OverflowError, ZeroDivisionError) as exc:
        raise ValueError("incomplete or invalid measurements") from exc
    return Advice(actions, reason, metrics)
