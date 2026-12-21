"""Backward Euler with exact rational coefficients and explicit fixed-point rounding.

See PROTOCOL.md for the discretization and roundoff bounds. All returned
pressures are integers in millionths of a bar. Only the numerical model's
solution is enclosed. Its parameters and physical assumptions are fixed.
"""

from __future__ import annotations

from fractions import Fraction
from math import isqrt, lcm
from typing import NamedTuple

from engrecovery.contracts import Row

BAR = 1_000_000
SCALE = 10**12
GRIDS = (64, 128, 4096)


class Reading(NamedTuple):
    steps: int
    center: int
    radius: int

    def band(self) -> tuple[int, int]:
        return self.center - self.radius, self.center + self.radius


def check(x: Row, steps: int) -> None:
    c, g = x["storage_m3_per_bar"], x["conductance_m3_per_day_bar"]
    values = [*c, *g, x["days"], x["injection_m3_day"], x["withdrawal_m3_day"]]
    if len(c) != 7 or len(g) != 6 or any(type(v) is not int or v <= 0 for v in values):
        raise ValueError("expected seven positive integer stores, six links, positive times and rates")
    if type(steps) is not int or not 2 <= steps <= 4096:
        raise ValueError("step count outside the proven range")


def transfer(x: Row, steps: int) -> list[tuple[list[int], int, int]]:
    """Solve (C + dt L) p_next = C p + dt q for a one-step affine map, once."""
    check(x, steps)
    c = x["storage_m3_per_bar"]
    g = x["conductance_m3_per_day_bar"]
    q = [x["injection_m3_day"], 0, 0, 0, 0, 0, -x["withdrawal_m3_day"]]
    dt = Fraction(x["days"], steps)
    a = [[Fraction(c[i] if i == j else 0) for j in range(7)] for i in range(7)]
    for i, link in enumerate(g):
        a[i][i] += dt * link
        a[i + 1][i + 1] += dt * link
        a[i][i + 1] = a[i + 1][i] = -dt * link
    for i, row in enumerate(a):
        row.extend([Fraction(c[i] if j == i else 0) for j in range(7)] + [SCALE * dt * q[i]])
    for i in range(7):
        pivot = a[i][i]
        if pivot <= 0:
            raise ValueError("nonpositive pivot")
        a[i] = [v / pivot for v in a[i]]
        for j in range(7):
            if j != i:
                multiplier = a[j][i]
                a[j] = [v - multiplier * w for v, w in zip(a[j], a[i], strict=True)]
    result = []
    for row in a:
        denom = lcm(*(v.denominator for v in row[7:]))
        coeffs = [int(v * denom) for v in row[7:14]]
        if min(coeffs) < 0 or sum(coeffs) != denom:
            raise ValueError("one-step map failed the maximum norm check")
        result.append((coeffs, int(row[14] * denom), denom))
    return result


def radius(x: Row, steps: int) -> int:
    """Round the analytic bound outward. One additional microbar covers all rounding."""
    check(x, steps)
    c = x["storage_m3_per_bar"]
    sq = Fraction(x["injection_m3_day"] ** 2, c[0]) + Fraction(x["withdrawal_m3_day"] ** 2, c[-1])
    b2 = sq * Fraction((x["days"] * BAR) ** 2, (4 * steps) ** 2 * c[-1])
    lower = isqrt(b2.numerator // b2.denominator)
    return lower + int(lower**2 < b2) + 1


def solve(x: Row, steps: int) -> Reading:
    """Use integer floor division after each affine update. Each component loses <1/SCALE bar."""
    af = transfer(x, steps)
    p = [0] * 7
    for _ in range(steps):
        p = [(sum(v * w for v, w in zip(p, a, strict=True)) + b) // d for a, b, d in af]
    center = round(Fraction(-p[-1] * BAR, SCALE))
    return Reading(steps, center, radius(x, steps))


def justified(r: Reading, limit: int, can_refine: bool) -> str:
    low, high = r.band()
    if high <= limit:
        return "allow"
    if low > limit:
        return "reject"
    return "refine" if can_refine else "withhold"
