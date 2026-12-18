"""Use the change in cell residuals across two grids to prioritize a numerical check.

This is a separate post-study adviser. It never approves a result or changes a grade.
"""

from __future__ import annotations

from math import fsum, isclose, isfinite
from typing import Any

from .advice import Advice, number, suggest, volumes

Row = dict[str, Any]


def residuals(inputs: Row, reading: Row) -> list[float]:
    """Signed volume imbalance of each cell as a fraction of specified withdrawal."""
    try:
        duration = number(inputs["days"], positive=True)
        injection = duration * number(inputs["injection_m3_day"], positive=True)
        withdrawal = duration * number(inputs["withdrawal_m3_day"], positive=True)
        if not isclose(number(reading["end"], positive=True), duration, rel_tol=1e-7):
            raise ValueError("grid ends on a different day")
        storage = volumes(reading["storage_change_m3"], 7)
        faces = [injection, *volumes(reading["face_volume_m3"], 6), withdrawal]
        values = [fsum((storage[k], faces[k + 1], -faces[k])) / withdrawal for k in range(7)]
        if not all(map(isfinite, values)):
            raise ValueError("nonfinite balance")
        return values
    except (KeyError, TypeError, ZeroDivisionError, OverflowError) as exc:
        raise ValueError("incomplete or invalid grid balance") from exc


def diagnose(inputs: Row, measurement: Row) -> Advice:
    """Prefer refinement if a first-order change dominates a persistent cell error.

    Two grid levels are evidence for prioritizing the next check, not proof
    of first-order convergence. Recompute the recommendation after each change.
    """
    former = suggest("flow", inputs, measurement)
    a, b = (measurement["readings"][role] for role in ("primary", "check"))
    n, m = a.get("intervals"), b.get("intervals")
    if type(n) is not int or n <= 0 or type(m) is not int or m != 2 * n:
        raise ValueError("a 2:1 time-grid pair is required")
    first, second = residuals(inputs, a), residuals(inputs, b)
    change = max(abs(i - j) for i, j in zip(first, second, strict=True))
    persistent = max(abs(2 * j - i) for i, j in zip(first, second, strict=True))
    if not isfinite(change + persistent):
        raise ValueError("unusable grid estimates")
    obs = former.observations | dict(change=change, persistent=persistent)
    if former.actions == ("rebuild",) and obs["total"] <= 0.0025 and change > persistent:
        return Advice(
            ("refine", "rebuild"),
            "The cell imbalance changes more with the grid than it appears to persist. "
            "Refine first and recompute the balance before changing the schedule.",
            obs,
        )
    return Advice(former.actions, former.reason, obs)
