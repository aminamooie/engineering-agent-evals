"""How many steps justify the decision? Apply the 2F bound to the earlier R2.2 sweep.

This is an offline calculation on the corrected schedule, outside every agent task.
It uses neither the observed error nor the independent reference to set a radius.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
from fractions import Fraction
from math import floor, lcm
from pathlib import Path
from typing import Any

from decision import bounds
from lab import rates

from .certificate import Band, rate_sweep, rational

HERE = Path(__file__).resolve().parent
STEPS = (128, 256, 512, 1024, 2048, 4096)
BAR = bounds.BAR
ROW = dict[str, Any]


def normalize(x: ROW, index: int) -> ROW:
    """Write the same pressure equation with integer coefficients and unit duration.

    In the dimensionless time u=t/T, C dp/du + T L p = T q. Multiplying
    C, T L and T q by a common positive integer changes neither the trajectory
    nor the radius in pressure units. Inputs are the stated finite decimals.
    """
    if type(index) is not int or not 0 <= index <= 50:
        raise ValueError("outside the fixed sweep")
    t = rational(x["days"])
    c = [rational(v) for v in x["storage_m3_per_bar"]]
    g = [t * rational(v) for v in x["conductance_m3_per_day_bar"]]
    inj = t * rational(x["injection_m3_day"])
    prod = t * rational(x["withdrawal_m3_day"]) * (1 + Fraction(index, 2000))
    factor = lcm(*(z.denominator for z in (*c, *g, inj, prod)))

    def scaled(z: Fraction) -> int:
        value = z * factor
        if value.denominator != 1 or value <= 0:
            raise ValueError("expected positive exact coefficients")
        return value.numerator

    return dict(
        days=1,
        storage_m3_per_bar=[scaled(v) for v in c],
        conductance_m3_per_day_bar=[scaled(v) for v in g],
        injection_m3_day=scaled(inj),
        withdrawal_m3_day=scaled(prod),
    )


def decide(reading: bounds.Reading, limit: Fraction) -> str:
    """Compare the integer microbar endpoints to the exact threshold."""
    # For integer endpoints m, m <= x iff m <= floor(x). The same applies to >.
    return bounds.justified(reading, floor(limit * BAR), can_refine=False)


def check(reading: bounds.Reading, limit: Fraction, reference: Band) -> str:
    """Fail if the independent series gives an incompatible pressure or decision."""
    verdict = decide(reading, limit)
    lo, hi = reading.band()
    if not Fraction(lo, BAR) <= reference.low <= reference.high <= Fraction(hi, BAR):
        raise ValueError("independent pressure outside the computed interval")
    if verdict not in ("withhold", reference.verdict(limit)):
        raise ValueError("decision contradicts the independent reference")
    return verdict


def build() -> tuple[str, str]:
    _, x, threshold = rates.inputs()
    limit = rational(threshold)
    reference, _ = rate_sweep()
    if len(reference) != 51:
        raise ValueError("incomplete reference sweep")
    buffer = io.StringIO()
    rows = csv.writer(buffer, lineterminator="\n")
    rows.writerow(
        [
            "increase_pct",
            "steps",
            "estimate_microbar",
            "radius_microbar",
            "lower_microbar",
            "upper_microbar",
            "limit_bar",
            "point_verdict",
            "bounded_verdict",
            "reference_verdict",
        ]
    )
    groups: list[list[dict[str, int | str]]] = []
    for index, (_, _, tag, threshold_text, low, high, truth, _) in enumerate(reference):
        if rational(tag) != Fraction(index, 20) or rational(threshold_text) != limit:
            raise ValueError("wrong threshold or rate")
        exact = Band(rational(low), rational(high))
        system = normalize(x, index)
        group: list[dict[str, int | str]] = []
        for n in STEPS:
            r = bounds.solve(system, n)
            verdict = check(r, limit, exact)
            point = "allow" if r.center <= limit * BAR else "reject"
            rows.writerow([tag, n, r.center, r.radius, *r.band(), threshold_text, point, verdict, truth])
            group.append(dict(steps=n, estimate=r.center, radius=r.radius, choice=verdict))
        groups.append(group)
    return buffer.getvalue(), "window.wellBounds = " + json.dumps(groups, separators=(",", ":")) + ";\n"


def work(records: str) -> str:
    """Count steps from scratch at each requested grid, stopping at a justified decision."""
    fields = list(csv.DictReader(io.StringIO(records)))
    if len(fields) != len(STEPS) * len(rates.RATES):
        raise ValueError("incomplete six-grid sweep")
    schedules = {"double": STEPS, "jump": (128, 4096), "finest": (4096,)}
    buf = io.StringIO()
    out = csv.writer(buf, lineterminator="\n")
    out.writerow(["increase_pct", "schedule", "last_steps", "solves", "total_steps", "decision"])
    for tag in rates.RATES:
        group = [r for r in fields if r["increase_pct"] == tag]
        if tuple(int(r["steps"]) for r in group) != STEPS:
            raise ValueError("unmatched grid steps")
        seen = set()
        for key, levels in schedules.items():
            total = solves = steps = 0
            result = "withhold"
            for r in group:
                steps = int(r["steps"])
                if steps not in levels:
                    continue
                total += steps
                solves += 1
                result = r["bounded_verdict"]
                if result != "withhold":
                    break
            seen.add(result)
            out.writerow([tag, key, steps, solves, total, result])
        if len(seen) != 1:
            raise ValueError("schedules disagree")
    return buf.getvalue()


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true")
    field = cli.parse_args()
    table, js = build()
    for name, text in (("well-bounds.csv", table), ("well-bounds.js", js), ("well-work.csv", work(table))):
        target = HERE / name
        if field.check:
            if target.read_text(encoding="utf-8") != text:
                raise ValueError(f"{name} does not match the six-grid calculation")
        else:
            target.write_text(text, encoding="utf-8")
    print("Verified six step counts at 51 rates against the independent pressure intervals.")


if __name__ == "__main__":
    main()
