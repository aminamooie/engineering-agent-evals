"""Offline-only replay including the very early transient discussed in the results.

The finite series drops terms under an absolute tolerance. It may see
zero rise over an entire window far before arrival at the rear face.
Use a closed-form heat-kernel integral and independent image quadrature
for just that domain. No participant, tool output, grade, or live entry point
is changed. All other inconsistencies still interrupt the analysis.
"""

from __future__ import annotations

import argparse
import json
import math
from collections.abc import Iterator
from contextlib import contextmanager
from functools import cache

from followup import models
from modelcost import analysis, authority
from recovery import history

from engevals import series
from engrecovery.contracts import Row

_ORIGINAL = history.targets


def integrated(z: float) -> float:
    """Integral from zero to z of the first reflected pair, in Fourier time."""
    if z <= 0:
        return 0.0
    return 4 * math.sqrt(z / math.pi) * math.exp(-0.25 / z) - 2 * math.erfc(0.5 / math.sqrt(z))


def kernel(z: float, pulse: float) -> float:
    """Rectangular pulse or instantaneous response. Used only for z <= 0.008."""
    if z <= 0:
        return 0.0
    if pulse:
        return (integrated(z) - integrated(z - pulse)) / pulse
    return 2 * math.exp(-0.25 / z) / math.sqrt(math.pi * z)


def early_half(rate: float, pulse: float, end: float) -> float:
    """Independently bisect the pulse integral and verify two quadrature orders."""
    stop = rate * end
    width = rate * pulse
    if not (0.001 <= stop <= 0.008 and rate > 0 and 0 <= width < math.inf):
        raise ValueError("outside the verified very early interval")
    # The next pair is at most exp(-2/stop) times the first, and the
    # successive ratios decrease. The relative tail is below 3e-109.
    target = kernel(stop, width) / 2
    if not math.isfinite(target) or target <= 0:
        raise ValueError("unable to resolve the early signal")
    lo, hi = 0.0, stop
    for _ in range(64):
        mid = (lo + hi) / 2
        if kernel(mid, width) < target:
            lo = mid
        else:
            hi = mid
    value = (lo + hi) / (2 * rate)
    if not (0 < value < end) or not math.isclose(kernel(value * rate, width), target, rel_tol=1e-8):
        raise ValueError("early integral residual too large")
    for order in (32, 64):
        other = history.image_half(rate, pulse, end, order)
        if not math.isclose(value, other, rel_tol=1e-8):
            raise ValueError("independent early references disagree")
    return value


@cache
def targets(alpha: float, length: float, pulse: float, bi: float, end: float) -> tuple[float, float]:
    """Retain every conventional result and fail closed on any other disagreement."""
    try:
        return _ORIGINAL(alpha, length, pulse, bi, end)
    except ValueError as exc:
        rate = alpha / length**2
        stop = end * rate
        if (
            str(exc) != "independent insulated references disagree"
            or bi != 0
            or not 0.001 <= stop <= 0.008
            or series.rear_face(stop, 0, pulse * rate)[0] != 0
        ):
            raise
    value = early_half(rate, pulse, end)
    full = _ORIGINAL(alpha, length, pulse, bi, math.inf)[1]
    # If the finite record is demonstrably shorter than 99% of the full
    # half-rise, even its upper bound must exceed the short-window criterion.
    if end >= 0.99 * full:
        raise ValueError("early interval does not independently imply a short window")
    return value, full


@contextmanager
def offline_reference() -> Iterator[None]:
    """Use in this single-process reporting command only. Restore the exact prior function."""
    if history.targets is not _ORIGINAL:
        raise RuntimeError("unexpected reference function")
    history.targets = targets
    try:
        yield
    finally:
        history.targets = _ORIGINAL


def checked(name: str | None) -> Row:
    reg = authority.check()
    if name is None:
        with offline_reference():
            return analysis.report(reg)
    key = models.OPUS if name == "opus" else authority.NAMES[name]
    if key != models.OPUS:
        authority.original()
        authority.verify_admissions(reg)
    with offline_reference():
        return analysis.stage_report(key, "main")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("opus", "haiku", "sonnet", "report"))
    args = parser.parse_args()
    print(json.dumps(checked(None if args.action == "report" else args.action), allow_nan=False, indent=2))


if __name__ == "__main__":
    main()
