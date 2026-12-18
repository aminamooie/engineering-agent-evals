"""Stand-alone cross-check of values, symptoms and actions in the 1B case file.

Run with python -I study1b/independent.py. Imports no lab, model adapter or grader.
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from math import isclose
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))

from recovery.reference_check import Calculation, slab  # noqa: E402 - resolve only this checkout in isolated mode

Row = dict[str, Any]


def flow(r: Row, move: str, grid: int) -> tuple[Calculation, float]:
    """Solve a closed chain in storage-normalized modes. Reconstruct face volumes by summing storage."""
    x = r["inputs"]
    c = np.array(x["storage_m3_per_bar"])
    rates = np.array(x["conductance_m3_per_day_bar"])
    prescribed = np.zeros(7)
    prescribed[0] = x["injection_m3_day"]
    prescribed[-1] = -x["withdrawal_m3_day"]
    actual = prescribed.copy()
    if move != "rebuild":
        if r["condition"] == "misplaced":
            cell, pct = r["diversion"]
            actual[cell - 1] = prescribed[-1] * pct / 100
            actual[-1] -= actual[cell - 1]
        elif r["condition"] == "sound" and r["warning_on_sound"]:
            actual[-1] *= 0.999
    steps = (256 if move == "refine" else 2 if r["condition"] == "coarse" else 128) * grid
    t = x["days"]
    k = np.diag(rates, 1) + np.diag(rates, -1)
    k -= np.diag(k.sum(axis=0))
    root = np.sqrt(c)
    eig, axis = np.linalg.eigh(k / np.outer(root, root))
    if abs(eig[-1]) > 1e-12 or eig[-2] >= 0:
        raise ValueError("expected one conserved pressure mode")

    def propagate(loading: np.ndarray, exponent: np.ndarray) -> np.ndarray:
        gain = np.r_[np.expm1(exponent) / eig[:-1], t]
        return (axis @ (gain * (axis.T @ (loading / root)))) / root

    truth = propagate(prescribed, t * eig[:-1])
    p = propagate(actual, -steps * np.log1p(-eig[:-1] * t / steps))
    dv = c * p
    f = np.cumsum(actual * t - dv)[:-1]
    # With constant loading, the source mismatch is the same at every step.
    delta = actual - prescribed
    ok = bool(
        max(float(np.max(np.abs(delta))), abs(float(sum(delta)))) <= 0.0025 * abs(prescribed[-1])
        and np.max(np.abs(p - truth)) <= 0.01 * abs(truth[-1])
    )
    return Calculation(float(-p[-1]), ok, dict(steps=steps, storage_change_m3=dv, face_volume_m3=f)), float(-truth[-1])


def verify(row: Row) -> float:
    x = row["inputs"]
    thermal = row["domain"] == "heat"
    options = row["decisions"]
    if set(options) != {"accept", "refine", "extend" if thermal else "rebuild"}:
        raise ValueError("an alternative is missing")
    best = []
    worst = 0.0
    for move, display in options.items():
        values = []
        sound = True
        for grid, key in ((1, "primary"), (2, "check")):
            calc, reference = slab(x, move, grid) if thermal else flow(row, move, grid)
            if not isclose(reference, row["truth"], abs_tol=3e-10, rel_tol=1e-10):
                raise ValueError("reference result differs")
            if not isclose(calc.value, display[key], rel_tol=6e-8):
                raise ValueError(f"{move} {key} reading differs")
            worst = max(worst, abs(calc.value / display[key] - 1))
            sound = sound and calc.adequate
            values.append(calc.value)
            book = display["readings"][key]
            if set(book) != set(calc.readings):
                raise ValueError("incomplete response")
            for field, expected in calc.readings.items():
                if np.shape(expected) != np.shape(book[field]) or not np.allclose(expected, book[field], atol=1e-9, rtol=6e-8):
                    raise ValueError(f"{row['key']} {move} {key} {field} differs")
        r = display["readings"]
        meta = (
            {"end_s": x["end_s"] * (2 if move == "extend" else 1)}
            if thermal
            else {"withdrawn_m3": x["withdrawal_m3_day"] * x["days"], "injected_m3": x["injection_m3_day"] * x["days"]}
        )
        if set(r) != {"primary", "check", *meta} or any(not isclose(r[k], v, rel_tol=6e-8) for k, v in meta.items()):
            raise ValueError("window or scheduled volumes differ")
        side = (values[0] <= row["limit"]) == (reference <= row["limit"])
        good = sound and abs(values[0] / values[1] - 1) <= 0.005 and side
        if display["right_side"] is not side or display["supported"] is not good:
            raise ValueError(f"{move} validity or choice differs")
        if good:
            best.append(move)
    if (["accept"] if "accept" in best else best) != [row["best"]]:
        raise ValueError("no unique shortest action")
    # Recompute actual warnings from the published numerical responses.
    initial = options["accept"]
    gap = abs(initial["primary"] - initial["check"]) / initial["check"]
    measurements = initial["readings"]
    grids = [measurements[g] for g in ("primary", "check")]
    flags = []
    if thermal:
        if gap > 0.005 or max(g["peak"] for g in grids) > 1.005 or max(g["largest_drop"] for g in grids) > 0.005:
            flags.append("refine")
        if min(g["end_rise"] for g in grids) < 0.995:
            flags.append("extend")
    else:
        for g in grids:
            flux = [measurements["injected_m3"], *g["face_volume_m3"], measurements["withdrawn_m3"]]
            residual = np.diff(flux) + g["storage_change_m3"]
            if np.max(np.abs(np.r_[residual, residual.sum()])) > 0.0005 * measurements["withdrawn_m3"]:
                flags.append("rebuild")
                break
        if gap > 0.005:
            flags.append("refine")
    if flags != row["original"] or row["display"]["control"] or sorted(flags) != sorted(row["display"]["advice"]):
        raise ValueError("displayed recommendations differ from physical warnings")
    if len(flags) == 2 and row["display"].get("opposite") != row["display"]["advice"][::-1]:
        raise ValueError("alternative order missing")
    return worst


def check() -> None:
    rows = [json.loads(s) for s in (ROOT / "study1b/calculations.jsonl").read_text().splitlines()]
    counts = Counter((r["stage"], r["domain"]) for r in rows)
    if len({r["key"] for r in rows}) != 150 or counts != {(s, d): n for s, n in [("pilot", 3), ("main", 72)] for d in ("heat", "flow")}:
        raise ValueError("case inventory differs")
    for d in ("heat", "flow"):
        diffs = [verify(r) for r in rows if r["domain"] == d]
        print(
            f"{d} / {len(diffs) * 6} numerical results and {len(diffs)} first choices agree. Largest relative difference {max(diffs):.3g}."
        )
    print("All 450 action paths, physical verdicts and recommendation lists checked.")


if __name__ == "__main__":
    check()
