"""After grading, bound the continuous seven-cell solution by an exact rational series.

These computations were unavailable to the participant. They answer whether
the numerical ambiguity belongs to the equations or to the supplied estimates.
No NumPy, model, service, participant code or time-step solver is needed.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
from fractions import Fraction as F
from pathlib import Path
from typing import Any, NamedTuple

from lab import rates

ROOT = Path(__file__).resolve().parents[1]
REG = "614847b0ec30c924c9626b838401426226e79d3701dc496f0e8ccd99d38af27e"
EPS = F(1, 10**15)
PLACE = 10**13


class Band(NamedTuple):
    low: F
    high: F

    def verdict(self, limit: F) -> str:
        if self.high <= limit:
            return "allow"
        if self.low > limit:
            return "reject"
        return "unresolved"


def rational(value: Any) -> F:
    """Read the finite decimals stated in the problem, without importing binary roundoff."""
    return F(str(value))


def enclose(inputs: dict[str, Any]) -> Band:
    """Enclose -p_7(T) for constant forcing on this chain, starting from zero pressure change."""
    stores = list(map(rational, inputs["storage_m3_per_bar"]))
    conductance = list(map(rational, inputs["conductance_m3_per_day_bar"]))
    days, q_in, q_out = (rational(inputs[k]) for k in ("days", "injection_m3_day", "withdrawal_m3_day"))
    if len(stores) != 7 or len(conductance) != 6 or min(*stores, *conductance, days, q_in, q_out) <= 0:
        raise ValueError("expected seven stores, six links, time and end rates, all positive")
    # H is the infinity norm of B = -T C^-1 L. Start with the constant term T C^-1 q.
    coeff = [days / c for c in stores]
    g = [F(0), *conductance, F(0)]
    h = 2 * max(coeff[i] * (g[i] + g[i + 1]) for i in range(7))
    term = [coeff[0] * q_in, *([F(0)] * 5), -coeff[6] * q_out]
    drop = F(0)
    for k in range(512):
        drop -= term[6]
        # Integrated exponential series. Pairwise currents telescope by construction.
        flow = [F(0), *(g[i] * (term[i - 1] - term[i]) for i in range(1, 7)), F(0)]
        term = [coeff[i] * (flow[i] - flow[i + 1]) / (k + 2) for i in range(7)]
        # This first omitted term is exact. All later norm ratios are at most H/(k+3).
        ratio = h / (k + 3)
        if ratio < 1:
            tail = max(map(abs, term)) / (1 - ratio)
            if tail <= EPS:
                return Band(drop - tail, drop + tail)
    raise ArithmeticError("insufficient terms for this chain")


def row(source: str, system: str, label: str, limit: F, value: Band, permitted: str) -> list[str]:
    # Round outward. A displayed bound must justify the printed verdict by itself.
    lower = math.floor(value.low * PLACE)
    upper = math.ceil(value.high * PLACE)
    verdict = Band(F(lower, PLACE), F(upper, PLACE)).verdict(limit)
    if verdict == "unresolved" or verdict != value.verdict(limit):
        raise ValueError("reference too close to publish at this precision")
    if permitted not in {verdict, "unresolved", "infeasible"}:
        raise ValueError("decision inconsistent with reference")

    def decimal(n: int) -> str:
        if n <= 0:
            raise ValueError("expected positive drops")
        return f"{n // PLACE}.{n % PLACE:013}"

    if (limit * PLACE).denominator != 1:
        raise ValueError("limit exceeds display precision")
    return [source, system, label, decimal(int(limit * PLACE)), decimal(lower), decimal(upper), verdict, permitted]


def rate_sweep() -> tuple[list[list[str]], Band]:
    """Linearity in the withdrawal rate gives all intermediate bounds by convex combination."""
    _, problem, threshold = rates.inputs()
    last = {**problem, "withdrawal_m3_day": rational(problem["withdrawal_m3_day"]) * F(41, 40)}
    left, right = enclose(problem), enclose(last)
    limit = rational(threshold)
    if not left.high < limit < right.low:
        raise ValueError("unbracketed operating limit")
    # At both endpoints a higher drop moves the crossing left.
    low = F(5, 2) * (limit - left.high) / (right.high - left.high)
    high = F(5, 2) * (limit - left.low) / (right.low - left.low)
    example = ROOT / "lab/data/well-data.js"
    entries = json.loads(example.read_text().split("=", 1)[1].strip().removesuffix(";"))["rows"]
    result = []
    for i, (tag, v) in enumerate(zip(rates.RATES, entries, strict=True)):
        t = F(i, 50)
        if rational(tag) != t * F(5, 2) or rational(v["increase_pct"]) != rational(tag) or rational(v["limit"]) != limit:
            raise ValueError("unexpected rate or limit")
        z = Band((1 - t) * left.low + t * right.low, (1 - t) * left.high + t * right.high)
        if max(abs(rational(v["reference"]) - x) for x in z) > F(1, 10**10):
            raise ValueError("pressure does not match saved rate sweep")
        if v["feasible"] not in {"none", "rebuild"}:
            raise ValueError("unexpected specialist choice")
        permitted = "infeasible" if v["feasible"] == "none" else ("allow" if rational(v["primary"]) <= limit else "reject")
        result.append(row("rate sweep", "R2.2", tag, limit, z, permitted))
    return result, Band(low, high)


def pressure_tasks() -> list[list[str]]:
    raw = (ROOT / "prereg/haiku-decision-78.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != REG:
        raise ValueError("unexpected decision protocol")
    schedule = json.loads(raw)["schedule"]
    result = []
    for stage, size in (("pilot", 1), ("main", 12)):
        systems = schedule[stage]["systems"]
        if len(systems) != size:
            raise ValueError("unexpected system count")
        for s in systems:
            value = enclose(s["inputs"])
            readings = s["estimates"]
            if [n for n, _, _ in readings] != [64, 128, 4096]:
                raise ValueError("resolution order")
            bands = [Band(F(c - r, 10**6), F(c + r, 10**6)) for _, c, r in readings]
            if any(b.low > value.low or b.high < value.high for b in bands):
                raise ValueError("claimed bound misses the continuous solution")
            for label, u in s["limits"].items():
                limit = F(u, 10**6)
                permitted = bands[1].verdict(limit)
                if permitted == "unresolved":
                    permitted = bands[2].verdict(limit)
                result.append(row("2F " + stage, s["key"], label, limit, value, permitted))
    return result


def build() -> tuple[str, Band]:
    series, threshold = rate_sweep()
    lines = series + pressure_tasks()
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(["sample", "system", "setting", "limit_bar", "lower_bar", "upper_bar", "reference", "available_evidence"])
    writer.writerows(lines)
    return out.getvalue(), threshold


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="compare with the checked-in reference table")
    parser.add_argument("--csv", action="store_true", help="write the reference table to standard output")
    args = parser.parse_args()
    text, threshold = build()
    if args.check and text != Path(__file__).with_name("reference.csv").read_text(encoding="utf-8"):
        raise ValueError("reference table changed")
    if args.csv:
        print(text, end="")
        return
    print("Verified the continuous pressure drop at 51 retrospective settings and on 13 fresh systems including one pilot.")
    low, high = math.floor(threshold.low * 10**9), math.ceil(threshold.high * 10**9)
    print(f"The R2.2 crossing lies between {low / 1e9:.9f}% and {high / 1e9:.9f}%.")
    print("These tighter bounds were never supplied to the agent.")


if __name__ == "__main__":
    main()
