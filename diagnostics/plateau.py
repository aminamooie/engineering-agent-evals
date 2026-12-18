"""A second time measurement for insulated laboratory slabs. No reference curve is used here."""

from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import asdict

from .advice import Advice, Row, number, suggest


def first_crossing(y: list[float], end: float, level: float) -> float | None:
    """Linear interpolation on the uniformly sampled clock, earliest upward intersection."""
    if len(y) < 2 or not math.isfinite(end) or end <= 0 or level <= 0 or not math.isfinite(level) or y[0] >= level:
        raise ValueError("requires a positive crossing after the first sample")
    for j, b in enumerate(y[1:]):
        if b >= level:
            a = y[j]
            return end * (j + (level - a) / (b - a)) / (len(y) - 1)
    return None


def measure(packet: Row) -> Row:
    """Read just the two normalized traces. The extra fields are measurements of these same curves."""
    if not isinstance(packet, dict) or set(packet) != {"grids"} or type(packet["grids"]) is not list or len(packet["grids"]) != 2:
        raise ValueError("expected two sampled grids")
    readings: Row = {}
    out: Row = {"readings": readings}
    for (role, n), item in zip((("primary", 128), ("check", 256)), packet["grids"], strict=True):
        if type(item) is not list or len(item) != 2 or type(item[1]) is not list or len(item[1]) != n + 1:
            raise ValueError("expected 129 and 257 uniformly spaced temperature measurements")
        end = number(item[0], positive=True)
        y = [number(v) for v in item[1]]
        if abs(y[0]) > 1e-7 or max(y) <= 0:
            raise ValueError("invalid normalized initial state or peak")
        peak = 0.0
        drop = 0.0
        for v in y:
            peak = max(peak, v)
            drop = max(drop, peak - v)
        relative = first_crossing(y, end, peak / 2)
        absolute = first_crossing(y, end, 0.5)
        if relative is None:
            raise ValueError("missing half peak")
        out[role] = float(f"{relative:.8g}")
        readings[role] = dict(
            end_rise=float(f"{y[-1]:.8g}"),
            peak=float(f"{peak:.8g}"),
            largest_drop=float(f"{drop:.8g}"),
            half_plateau=None if absolute is None else float(f"{absolute:.8g}"),
        )
    return out


def review(packet: Row) -> Advice:
    """Withdraw an isolated duration warning only with two mutually consistent fixed crossings."""
    obs = measure(packet)
    old = suggest("heat", {}, obs)
    if old.actions != ("extend",):
        return old
    a, b = (obs["readings"][k]["half_plateau"] for k in ("primary", "check"))
    if a is None or b is None:
        return old
    gap = abs(a / b - 1)
    shift = max(abs(obs["primary"] / a - 1), abs(obs["check"] / b - 1))
    numbers = old.observations | dict(fixed_gap=gap, observed_shift=shift, primary_fixed=a, check_fixed=b)
    if shift > 0.01 or gap > 0.005:
        return Advice(old.actions, old.reason, numbers)
    return Advice((), "On both grids the half-peak and half-plateau times agree within 1%. Check the full paths independently.", numbers)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    raw = sys.stdin.buffer.read(65537)
    if len(raw) > 65536:
        parser.error("expected at most 64 KiB")
    try:
        packet = json.loads(raw)
        print(json.dumps(asdict(review(packet)), indent=2, allow_nan=False))
    except (ValueError, TypeError, OverflowError) as e:
        parser.error(str(e))


if __name__ == "__main__":
    main()
