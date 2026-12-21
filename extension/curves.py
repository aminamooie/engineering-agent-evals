"""Reconstruct the physics using only the measured samples and problem inputs.

Independent implementation for these two finite families, with no imports from
the simulator or its graders. NumPy is the only third-party requirement.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import math
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np

Row = dict[str, Any]
LIMITS = {"history": 0.01, "quantity": 0.01, "agreement": 0.005, "duration": 0.01, "local": 0.01, "field": 0.0025, "start": 1e-7}
G, WEIGHT = np.polynomial.legendre.leggauss(12)
AGE = (G + 1.0) / 2.0
SQUARED = -(np.arange(1.0, 28.0, 2.0) ** 2) / 4.0


def require(ok: Any, why: str) -> None:
    if not ok:
        raise ValueError(why)


def fingerprint(obj: Any) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=True, allow_nan=False, separators=(",", ":")).encode()).hexdigest()


def heat(times: Any, width: float) -> Any:
    """Average the impulse response over the finite pulse using Gauss-Legendre nodes.

    Time is scaled by L^2/alpha. The two reflected families at odd distances
    have a combined factor 2, which cancels the change of interval factor 1/2.
    """
    t = np.atleast_1d(times)
    span = np.minimum(t, width)
    u = t[:, None] - span[:, None] * AGE
    u = np.maximum(u, 1.0e-28)
    terms = np.exp(SQUARED / u[:, :, None]).sum(axis=2)
    return ((terms / np.sqrt(math.pi * u)) @ WEIGHT) * (span / width)


@lru_cache(maxsize=4096)
def crossing(width: float, level: float) -> float:
    low, high = 0.0, 1.0
    require(0 < level < heat(1.0, width)[0], "unreachable half-rise")
    for _ in range(52):
        midpoint = (low + high) / 2
        if heat(midpoint, width)[0] < level:
            low = midpoint
        else:
            high = midpoint
    return (low + high) / 2.0


def pressure(x: Row, n: int) -> Any:
    """Advance the constant affine rate equation with a local Taylor series.

    Term j is h^j A^(j-1)/j!. Summing these terms against the current
    pressure derivative handles the constant mode without inversion.
    """
    c = np.array(x["storage_m3_per_bar"], dtype=float)
    g = np.array(x["conductance_m3_per_day_bar"], dtype=float)
    require(c.shape == (7,) and g.shape == (6,) and (c > 0).all() and (g > 0).all(), "reservoir dimensions")
    a = np.diag(g, 1) + np.diag(g, -1)
    a -= np.diag(np.sum(a, axis=1))
    a /= c[:, None]
    b = np.zeros(7)
    b[0] = x["injection_m3_day"] / c[0]
    b[-1] = -x["withdrawal_m3_day"] / c[-1]
    h = x["days"] / n
    require(h > 0 and np.linalg.norm(a * h, ord=np.inf) < 6, "Taylor step outside validated range")
    term = np.eye(7) * h
    phi = term.copy()
    for j in range(2, 47):
        term = term @ a * (h / j)
        phi += term
    require(abs(term).max() < 1e-18, "Taylor truncation")
    y = np.zeros((n + 1, 7))
    for i in range(n):
        y[i + 1] = y[i] + phi @ (a @ y[i] + b)
    return y


def deviation(x: Row, grid: list[Any]) -> tuple[float, float, dict[str, float]]:
    end, y = float(grid[0]), np.asarray(grid[1], dtype=float)
    n = len(y) - 1
    require(end > 0 and np.isfinite(y).all() and np.max(abs(y)) < 1e10, "invalid samples")
    errors = dict.fromkeys(LIMITS, 0.0)
    errors["start"] = float(abs(y[0]).max())
    if "pulse_s" in x:
        scale = x["thickness_m"] ** 2 / x["diffusivity_m2_s"]
        duration = end / scale
        width = x["pulse_s"] / scale
        require(y.ndim == 1 and 0 < width < duration <= 4 + 1e-12 and width < 0.02, "heat grid")
        reference = heat(np.linspace(0, duration, n + 1), width)
        full = crossing(width, 0.5)
        truth = scale * full
        errors["duration"] = abs(crossing(width, float(reference[-1]) / 2) / full - 1)
        errors["history"] = float(abs(y - reference).max())
        half = float(y.max()) / 2
        upper = int(np.argmax(y >= half))
        require(upper > 0 and half > 0, "undefined half-rise")
        frac = (half - y[upper - 1]) / (y[upper] - y[upper - 1])
        value = (upper - 1 + frac) * (end / n)
    else:
        require(y.shape == (n + 1, 7) and math.isclose(end, x["days"], rel_tol=1e-10), "flow grid")
        reference = pressure(x, n)
        truth = float(-reference[-1, -1])
        value = -y[-1, -1]
        errors["history"] = float(abs(y - reference).max() / truth)
        volume = x["withdrawal_m3_day"] * end
        # Integrate the seven cell pressures first. Differences of the
        # integrals give the total throughput of the six connections.
        integral = (y[1:-1, :].sum(axis=0) + (y[0] + y[-1]) / 2) * (end / n)
        moved = (integral[:-1] - integral[1:]) * x["conductance_m3_per_day_bar"]
        incoming = np.append(x["injection_m3_day"] * end, moved)
        outgoing = np.append(moved, volume)
        residual = y[-1] * x["storage_m3_per_bar"] - incoming + outgoing
        errors["local"] = float(abs(residual).max() / volume)
        errors["field"] = abs(float(sum(residual))) / volume
    require(value > 0 and truth > 0, "nonpositive quantity")
    return float(format(value, ".8g")), truth, errors


def inspect(x: Row, data: Row) -> Row:
    first, check = data["grids"]
    levels = (128, 256) if "pulse_s" in x else (64, 128)
    require((len(first[1]) - 1, len(check[1]) - 1) == levels, "output resolution")
    a, t, oa = deviation(x, first)
    b, u, ob = deviation(x, check)
    require(math.isclose(t, u, rel_tol=2e-12), "inconsistent truth")
    e = {k: max(oa[k], ob[k]) for k in LIMITS}
    e["agreement"] = abs(a - b) / b
    e["quantity"] = max(abs(a - t), abs(b - t)) / t
    return dict(primary=a, check=b, truth=t, passed=int(all(e[k] <= v for k, v in LIMITS.items())), **e)


def audit(source: Path, rows: list[dict[str, str]]) -> Row:
    with gzip.open(source, "rt") as file:
        obj = json.load(file)
    systems, pairs = obj["systems"], obj["pairs"]
    require(set(systems) == {r["system"] for r in rows}, "unknown system")
    require(all(k == fingerprint(v) for k, v in pairs.items()), "grid fingerprint")
    checked: dict[tuple[str, str, str], Row] = {}
    links = missing = 0
    delta = 0.0
    for row in rows:
        key = row["system"]
        for role in ("visible", "hidden"):
            x = systems[key][role]
            require(("pulse_s" in x) == (row["domain"] == "heat"), "discipline mismatch")
            for phase in ("initial", "last"):
                col = f"{phase}_{role}_"
                digest = row[col + "digest"]
                if not digest:
                    require(phase == "last" and row[col + "passed"] == "0" and bool(row[role + "_error"]), "missing evidence")
                    missing += 1
                    continue
                cachekey = key, role, digest
                if cachekey not in checked:
                    checked[cachekey] = inspect(x, pairs[digest])
                for k, v in checked[cachekey].items():
                    recorded = float(row[col + k])
                    require(math.isfinite(recorded), "nonfinite record")
                    if k in ("passed", "primary", "check"):
                        require(recorded == v, f"{key} {col}{k} does not replicate")
                    else:
                        gap = abs(recorded - v) / (v if k == "truth" else 1.0)
                        delta = max(delta, gap)
                        require(gap < 5e-8, f"{key} {col}{k} differs by {gap}")
                links += 1
    require(set(pairs) == {k[2] for k in checked}, "unreferenced curves")
    return dict(systems=len(systems), pairs=len(pairs), distinct_checks=len(checked), links=links, missing=missing, max_deviation=delta)
