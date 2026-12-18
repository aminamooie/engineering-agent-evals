"""Reconstruct the fresh 192-case experiment without importing its solver, advice or scorer.

Only the published table and fixed seed-generating recipe are inputs. Integrate
the constant-rate chain with DOP853. Use an independently assembled recurrence
for the simulated handoff and a separate implementation of each decision rule.
"""

from __future__ import annotations

import csv
import hashlib
from collections import Counter
from dataclasses import dataclass
from math import isclose
from pathlib import Path
from random import Random
from typing import Any

import numpy as np
from scipy.integrate import solve_ivp


def digest(s: str) -> str:
    return hashlib.sha256(("engrecovery:1/" + s).encode()).hexdigest()


def rounded(v: float) -> float:
    return float(format(v, ".8g"))


@dataclass
class System:
    i: int
    key: str
    mass: Any
    faces: Any
    wells: Any
    matrix: Any
    days: float
    offset: float
    truth: Any

    @classmethod
    def make(cls, i: int) -> System:
        key = digest(f"balance-convergence-validation-v1/flow/{i}")[:20]
        rng = Random(digest(key))
        injection = round(rng.uniform(85, 155), 2)
        c = np.array([round(rng.uniform(10, 22), 2) for _ in range(7)])
        g = np.array([round(rng.uniform(5, 12), 2) for _ in range(6)])
        days = round(rng.uniform(2, 5), 2)
        extra = Random(digest(key + "/parameters"))
        production = round(injection * extra.uniform(0.85, 1.15), 4)
        q = np.array([injection, 0, 0, 0, 0, 0, -production])
        fraction = extra.randint(12, 27) / 100
        op = np.zeros((7, 7))
        for j, k in enumerate(g):
            op[j : j + 2, j : j + 2] += k * np.array([[-1, 1], [1, -1]])
        matrix = op / c[:, None]

        def dynamics(_t: float, p: Any) -> Any:
            return (q - np.diff(np.r_[0, -np.diff(p) * g, 0])) / c

        ref = solve_ivp(dynamics, (0, days), np.zeros(7), method="DOP853", t_eval=np.linspace(0, days, 129), atol=1.0e-13, rtol=1.0e-13)
        if not ref.success or ref.y.shape != (7, 129):
            raise ValueError("DOP853 did not cover the prescribed interval")
        return cls(i, key, c, g, q, matrix, days, fraction, ref.y.T)

    def path(self, kind: str, code: int) -> Check:
        n = (2, 4, 8, 12, 16, 20, 24, 32)[self.i % 8] if kind.startswith("coarse") else 128
        if code & 1:
            n = 256
        q = self.wells.copy()
        if not code & 2:
            if kind.endswith("misplaced"):
                j = self.i % 5 + 1
                q[j] = q[-1] * self.offset
                q[-1] *= 1 - self.offset
            if kind == "coarse_omitted":
                q[-1] *= 0.85
            if kind == "small_omission":
                q[-1] *= 0.999
        reference = -self.truth[-1, -1]
        produced = -self.wells[-1] * self.days
        cited, residuals = [], []
        valid = True
        for scale in (1, 2):
            intervals = n * scale
            h = self.days / intervals
            inv = np.linalg.inv(np.eye(7) - h * self.matrix)
            result = np.zeros((intervals + 1, 7))
            for j in range(intervals):
                result[j + 1] = inv @ (result[j] + h * q / self.mass)
            # Linearly interpolate by index, including both endpoints.
            k = np.linspace(0, intervals, 64 * scale + 1)
            left = np.minimum(k.astype(int), intervals - 1)
            values = result[left] + (k - left)[:, None] * (result[left + 1] - result[left])
            P = rounded(-values[-1, -1])
            cited.append(P)
            actual = values[-1] * self.mass
            flux = -np.diff(values, axis=1) * self.faces
            integrated = (flux[0] / 2 + flux[1:-1].sum(axis=0) + flux[-1] / 2) * self.days / (len(values) - 1)
            dz = actual + np.diff(np.r_[self.wells[0] * self.days, integrated, produced])
            valid &= bool(max(abs(dz)) / produced <= 0.01 and abs(dz.sum()) / produced <= 0.0025)
            valid &= bool(np.max(abs(values - self.truth[:: 2 // scale])) / reference <= 0.01 and abs(P / reference - 1) <= 0.01)
            valid &= bool(max(abs(values[0])) <= 1e-7)
            shown = np.array([rounded(v) for v in actual])
            shown_faces = np.r_[self.wells[0] * self.days, [rounded(v) for v in integrated], produced]
            residuals.append((shown + np.diff(shown_faces)) / produced)
        disagreement = abs(cited[0] / cited[1] - 1)
        local = float(np.max(np.abs(residuals)))
        field = max(abs(float(sum(z))) for z in residuals)
        a, b = residuals
        return Check(
            valid and disagreement <= 0.005,
            disagreement,
            local,
            field,
            float(max(abs(a - b))),
            float(max(abs(2 * b - a))),
            (n, *q.tolist()),
        )


@dataclass
class Check:
    ok: bool
    disagreement: float
    local: float
    total: float
    numerical_estimate: float
    persistent_estimate: float
    identity: tuple[float, ...]

    def advise(self, rule: str) -> list[str]:
        refine = self.disagreement > 0.005
        if rule == "original":
            return ["rebuild"] * (self.total > 0.0005 or self.local > 0.006) + ["refine"] * refine
        if rule not in ("trend", "revised"):
            raise ValueError("unknown rule")
        local = self.local > 0.01
        if self.total > 0.0025:
            return ["rebuild"] + ["refine"] * refine
        if refine:
            return ["refine"] + ["rebuild"] * local
        if local and rule == "trend" and self.numerical_estimate > self.persistent_estimate:
            return ["refine", "rebuild"]
        return ["rebuild"] * local


def verify(table: Path) -> dict[str, int]:
    with table.open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    index = {(r["system"], r["condition"], r["policy"]): r for r in rows}
    if len(index) != len(rows):
        raise ValueError("repeated row")
    choices = ("keep", "refine", "rebuild", "rebuild + refine")
    tallies: Counter[str] = Counter()
    for i in range(32):
        p = System.make(i)
        for condition in ("clean", "small_omission", "misplaced", "coarse", "coarse_misplaced", "coarse_omitted"):
            check = [p.path(condition, k) for k in range(4)]
            possible = " / ".join(sorted(choices[k] for k, v in enumerate(check) if v.ok)) or "none"
            for policy in ("original", "revised", "trend"):
                key = p.key, condition, policy
                row = index.pop(key)
                seq: list[str] = []
                code = redundant = unchanged = 0
                solved_first = False
                for step in range(2):
                    offered = [z for z in check[code].advise(policy) if z not in seq]
                    if not offered:
                        break
                    seq.append(offered[0])
                    redundant += int(check[code].ok)
                    before = check[code]
                    code |= choices.index(offered[0])
                    unchanged += int(before.identity == check[code].identity)
                    if step == 0:
                        solved_first = not before.ok and check[code].ok
                end = check[code].ok
                wanted = dict(
                    domain="flow",
                    available=possible,
                    single_change_possible=check[1].ok or check[2].ok,
                    grids_checked=8,
                    initial=check[0].ok,
                    offered=" / ".join(check[0].advise(policy)),
                    actions=" / ".join(seq),
                    changes=len(seq),
                    unchanged=unchanged,
                    extra=redundant,
                    first_restored=solved_first,
                    adequate=end,
                    recovered=end and not check[0].ok,
                    spoiled=check[0].ok and not end,
                    avoidable=possible != "none" and not end,
                )
                for field, v in wanted.items():
                    if row[field] != str(v):
                        raise ValueError((key, field, row[field], v))
                for field in ("disagreement", "local", "total", "numerical_estimate", "persistent_estimate"):
                    if not isclose(getattr(check[0], field), float(row[field]), abs_tol=5.1e-12, rel_tol=0):
                        raise ValueError((key, field, row[field], getattr(check[0], field)))
                tallies[policy] += int(end)
            tallies["cases"] += 1
            tallies["grids"] += 8
    if index:
        raise ValueError("unexpected case")
    return dict(tallies)


if __name__ == "__main__":
    print(verify(Path(__file__).with_name("trend-fresh.csv")))
