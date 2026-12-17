"""Audit volume conservation across an arbitrary fixed network without calling a simulator."""

from __future__ import annotations

import math

import numpy as np
from numpy.typing import ArrayLike, NDArray

from .contracts import Row

Matrix = NDArray[np.float64]


def matrix(data: ArrayLike) -> Matrix:
    a = np.asarray(data)
    if a.ndim != 2 or a.dtype.kind not in "iuf" or not np.isfinite(a).all():
        raise ValueError("use rectangular arrays of finite volumes")
    result = np.asarray(a, dtype=float)
    if not np.isfinite(result).all():
        raise ValueError("history cannot be represented at double precision")
    return result


def audit_volumes(
    storage: ArrayLike,
    edges: ArrayLike,
    transfers: ArrayLike,
    scheduled: ArrayLike,
    *,
    relative: float = 0.0025,
    absolute: float = 0.0,
) -> Row:
    """All entries are volumes. Positive sources inject, positive edge transfers follow the edge.

    Levels, integrations and unit conversions belong to the caller. Arrays use zero-based cell
    and interval indices. Normalize against total scheduled withdrawal in the relevant interval.
    For a shut-in or injection-only step supply an absolute tolerance in volume units.
    """
    for tolerance in (relative, absolute):
        if type(tolerance) not in (int, float) or not math.isfinite(tolerance) or tolerance < 0:
            raise ValueError("provide nonnegative finite tolerances")
    levels, moved, intended = (matrix(x) for x in (storage, transfers, scheduled))
    steps, cells = intended.shape
    links = np.asarray(edges)
    if links.size == 0:
        if links.shape not in ((0,), (0, 2)):
            raise ValueError("empty edge list expected")
        links = np.empty((0, 2), dtype=np.int64)
    if links.ndim != 2 or links.shape[1] != 2 or links.dtype.kind not in "iu":
        raise ValueError("edges must be integer pairs")
    if not cells or not steps or levels.shape != (steps + 1, cells) or moved.shape != (steps, len(links)):
        raise ValueError("expected one additional storage row and one transfer per edge and step")
    if np.any(links < 0) or np.any(links >= cells) or np.any(links[:, 0] == links[:, 1]):
        raise ValueError("edges must connect two different valid cells")
    with np.errstate(over="raise", invalid="raise", divide="raise"):
        # Positive residual means unexplained excess storage. Parallel and reverse flows are allowed.
        residual = np.diff(levels, axis=0) - intended
        for i, (origin, destination) in enumerate(links):
            residual[:, origin] += moved[:, i]
            residual[:, destination] -= moved[:, i]
        withdrawal = -np.minimum(intended, 0.0).sum(axis=1)
        tolerances = absolute + relative * withdrawal
        total = float(absolute + relative * withdrawal.sum())
        by_time = np.abs(residual.sum(axis=1))
        by_cell = np.abs(residual.sum(axis=0))
        field = abs(float(residual.sum()))
        violations = np.abs(residual) > tolerances[:, None]
        row, col = map(int, np.unravel_index(np.argmax(np.abs(residual)), residual.shape))
        first = np.argwhere(violations)
        flags = dict(
            field_total=field <= total,
            field_each_step=bool(np.all(by_time <= tolerances)),
            cells_total=bool(np.all(by_cell <= total)),
            cells_each_step=not bool(np.any(violations)),
        )

        def at(r: int, c: int) -> Row:
            return dict(interval=r, cell=c, residual=float(residual[r, c]), allowed=float(tolerances[r]))

        return dict(
            passed=all(flags.values()),
            checks=flags,
            intervals=steps,
            cells=cells,
            failures=int(violations.sum()),
            field_total_error=field,
            largest_field_error_per_step=float(by_time.max()),
            largest_cell_total_error=float(by_cell.max()),
            largest_cell_error=at(row, col),
            first_cell_failure=at(int(first[0, 0]), int(first[0, 1])) if len(first) else None,
        )


def from_request(request: Row) -> Row:
    required = {"storage", "edges", "transfers", "scheduled"}
    if not required <= request.keys() <= required | {"absolute", "relative"}:
        raise ValueError("use storage, edges, transfers, scheduled and optionally relative and absolute")
    return audit_volumes(**request)
