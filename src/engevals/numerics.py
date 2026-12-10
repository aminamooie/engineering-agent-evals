"""Finite-difference reference for the flash method, with monotonicity checked on the matrices it builds.

Grid: n cells, nodes x_i = i L / n (i = 0..n). Each boundary node owns a half cell, so the Robin
condition -k dT/dn = h T is a loss from that half cell (the same rows a ghost node gives). In Fo units
(L = alpha = 1) the semi-discrete system is dV/dFo = A V + s with

    interior rows   n**2 * (1, -2, 1)
    boundary rows   2 n**2 * (-(1 + beta), 1),   beta = Bi / n = h dx / k

One theta-step of length k (in Fo) solves

    (I - theta k A) V_new = (I + (1 - theta) k A) V_old + (the source integrated over the step)

theta = 0 is the explicit scheme (FTCS), 1/2 Crank-Nicolson, 1 backward Euler.

Monotonicity (nonnegative data stay nonnegative; with no source, max V_new <= max V_old) holds when
the implicit matrix M = I - theta k A is a nonsingular M-matrix and the explicit matrix
E = I + (1 - theta) k A is entrywise nonnegative: then M^-1 >= 0, and M^-1 E >= 0 has row sums
<= 1. As built, M has a Z pattern, a positive diagonal and strictly dominant rows for every k > 0,
so it is always an M-matrix. E >= 0 needs, with r = k n**2 = alpha dt / dx**2,

    interior rows   1 - 2 (1 - theta) r >= 0
    boundary rows   1 - 2 (1 - theta) r (1 + h dx / k) >= 0

So Crank-Nicolson needs r <= 1 inside, tightened to r (1 + h dx / k) <= 1 at a face that loses heat,
and FTCS needs half of each (for FTCS, E >= 0 with row sums <= 1 is also max-norm stability).
Crank-Nicolson is 2-norm stable for every r but not monotone above the bound: one step from a unit
spike at r = 60 gives -1 + 2 / sqrt(1 + 2 r) = -9/11 (about -0.818) at the spike. The code
assembles M and E and checks their entries; the formulas above only explain the result.

Rannacher start-up: the first two Crank-Nicolson steps are replaced by four backward-Euler half
steps, which damp the pulse's high-frequency content; Crank-Nicolson alone multiplies a stiff mode
by nearly -1 every step.

References:
    Crank, J. and Nicolson, P. (1947). A practical method for numerical evaluation of solutions of
        partial differential equations of the heat-conduction type. Proceedings of the Cambridge
        Philosophical Society 43(1), 50-67.
    Rannacher, R. (1984). Finite element solution of diffusion problems with irregular data.
        Numerische Mathematik 43, 309-327.
    Giles, M. B. and Carter, R. (2006). Convergence analysis of Crank-Nicolson and Rannacher
        time-marching. Journal of Computational Finance 9(4), 89-112.
    Berman, A. and Plemmons, R. J. (1994). Nonnegative Matrices in the Mathematical Sciences.
        SIAM Classics in Applied Mathematics 9.  (M-matrices)
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
import numpy.typing as npt
from scipy.linalg import eigvalsh_tridiagonal, get_lapack_funcs

FloatArray = npt.NDArray[np.float64]

EXPLICIT, CRANK_NICOLSON, BACKWARD_EULER = 0.0, 0.5, 1.0
NONNEGATIVE_TOL = 1e-12


@dataclass(frozen=True)
class Tridiag:
    """A tridiagonal matrix: lower[i] = (i+1, i), diag[i] = (i, i), upper[i] = (i, i+1)."""

    lower: FloatArray
    diag: FloatArray
    upper: FloatArray

    def matvec(self, v: FloatArray) -> FloatArray:
        out = self.diag * v
        out[1:] += self.lower * v[:-1]
        out[:-1] += self.upper * v[1:]
        return out

    def dense(self) -> FloatArray:
        return np.diag(self.diag) + np.diag(self.lower, -1) + np.diag(self.upper, 1)

    def scaled_identity_plus(self, c: float) -> Tridiag:
        """I + c * self."""
        return Tridiag(c * self.lower, 1.0 + c * self.diag, c * self.upper)


def operator(n_cells: int, bi: float) -> Tridiag:
    """The matrix A of dV/dFo = A V on n_cells cells, heat loss Bi on both faces."""
    if n_cells < 2:
        raise ValueError("need at least 2 cells")
    n2 = float(n_cells) ** 2
    beta = bi / n_cells
    nodes = n_cells + 1
    diag = np.full(nodes, -2.0 * n2)
    diag[0] = diag[-1] = -2.0 * n2 * (1.0 + beta)
    lower = np.full(nodes - 1, n2)
    upper = np.full(nodes - 1, n2)
    lower[-1] = 2.0 * n2
    upper[0] = 2.0 * n2
    return Tridiag(lower, diag, upper)


def step_matrices(n_cells: int, bi: float, dfo: float, theta: float) -> tuple[Tridiag, Tridiag]:
    """(M, E) = (I - theta k A, I + (1 - theta) k A) for a step of k = dfo."""
    a = operator(n_cells, bi)
    return a.scaled_identity_plus(-theta * dfo), a.scaled_identity_plus((1.0 - theta) * dfo)


@dataclass(frozen=True)
class MatrixCheck:
    """What the assembled step matrices satisfy, entry by entry."""

    z_pattern: bool
    positive_diagonal: bool
    strictly_dominant: bool
    inverse_nonnegative: bool | None
    explicit_min_entry: float
    explicit_nonnegative: bool

    @property
    def m_matrix(self) -> bool:
        ok = self.z_pattern and self.positive_diagonal and self.strictly_dominant
        return ok and self.inverse_nonnegative is not False

    @property
    def monotone(self) -> bool:
        return self.m_matrix and self.explicit_nonnegative


def check_matrices(m: Tridiag, e: Tridiag, verify_inverse: bool = False) -> MatrixCheck:
    """Check M for the M-matrix property and E for nonnegativity on their actual entries.

    A Z-matrix with a positive diagonal and strictly dominant rows is a nonsingular M-matrix
    (Berman and Plemmons 1994, ch. 6); verify_inverse also forms M^-1 and checks its sign.
    """
    off = np.concatenate([m.lower, m.upper])
    z = bool(np.all(off <= 0.0))
    pos = bool(np.all(m.diag > 0.0))
    offsum = np.zeros_like(m.diag)
    offsum[1:] += np.abs(m.lower)
    offsum[:-1] += np.abs(m.upper)
    dominant = bool(np.all(m.diag > offsum))
    inv_ok: bool | None = None
    if verify_inverse:
        inv = np.linalg.inv(m.dense())
        inv_ok = bool(np.all(inv >= -NONNEGATIVE_TOL * float(np.abs(inv).max())))
    entries = np.concatenate([e.lower, e.diag, e.upper])
    scale = max(1.0, float(np.abs(entries).max()))
    emin = float(entries.min())
    return MatrixCheck(z, pos, dominant, inv_ok, emin, emin >= -NONNEGATIVE_TOL * scale)


def monotonicity(n_cells: int, bi: float, dfo: float, theta: float, verify_inverse: bool = False) -> MatrixCheck:
    m, e = step_matrices(n_cells, bi, dfo, theta)
    return check_matrices(m, e, verify_inverse)


def formula_bound(theta: float, beta: float) -> float:
    """Largest r for which E >= 0 by the formula: 1 / (2 (1 - theta) (1 + beta)); inf for theta = 1."""
    if theta >= 1.0:
        return math.inf
    return 1.0 / (2.0 * (1.0 - theta) * (1.0 + beta))


def spectral_radius(n_cells: int, bi: float, dfo: float, theta: float) -> float:
    """Spectral radius of one step, max |g(mu)| over the eigenvalues mu of A.

    A is similar to a symmetric tridiagonal matrix (scale by the half-cell weights), so its
    eigenvalues are real and <= 0; g(mu) = (1 + (1 - theta) k mu) / (1 - theta k mu). The step
    matrix is self-adjoint in the 2-norm weighted by the half-cell widths (1/2 at each face node,
    1 inside), so this is also its norm in that weighted norm. It is not the step's plain 2-norm,
    which is larger where the face nodes' rows differ from the interior's.
    """
    a = operator(n_cells, bi)
    mu = np.asarray(eigvalsh_tridiagonal(a.diag, np.sqrt(a.lower * a.upper)), dtype=np.float64)
    g = (1.0 + (1.0 - theta) * dfo * mu) / (1.0 - theta * dfo * mu)
    return float(np.abs(g).max())


class Unresolved(ValueError):
    """The run has no half-rise time: it did not stay finite, or the rear face never rose from its start."""


@dataclass(frozen=True)
class Run:
    """Rear-face history of one simulation, in Fo units and fractions of the plateau."""

    fo: FloatArray
    rear: FloatArray
    energy: FloatArray | None
    states: FloatArray | None

    def sample(self, fo_points: npt.ArrayLike) -> FloatArray:
        return np.interp(np.asarray(fo_points, dtype=np.float64), self.fo, self.rear)

    def half_rise(self) -> tuple[float, float]:
        """(Fo, V_max): the first time the rear face reaches half its largest value in the run, interpolated
        between the two samples around it. Raises Unresolved when there is no such crossing after the start."""
        if not bool(np.all(np.isfinite(self.rear))):
            raise Unresolved("the run did not stay finite")
        v_max = float(self.rear.max())
        above = np.flatnonzero(self.rear >= 0.5 * v_max)
        i = int(above[0]) if above.size else 0
        if v_max <= 0.0 or i == 0:
            raise Unresolved("the rear face never rose above its starting value")
        f0, f1, v0, v1 = self.fo[i - 1], self.fo[i], self.rear[i - 1], self.rear[i]
        frac = (0.5 * v_max - v0) / (v1 - v0) if v1 != v0 else 0.0
        return float(f0 + frac * (f1 - f0)), v_max


class _Stepper:
    """One factorized theta-step of length k."""

    def __init__(self, n_cells: int, bi: float, k: float, theta: float) -> None:
        self.k = k
        self.theta = theta
        m, self.e = step_matrices(n_cells, bi, k, theta)
        self.implicit = theta > 0.0
        if self.implicit:
            gttrf, self._gttrs = get_lapack_funcs(("gttrf", "gttrs"), dtype=np.float64)
            dl, d, du, du2, ipiv, info = gttrf(m.lower, m.diag, m.upper)
            if info != 0:
                raise np.linalg.LinAlgError("singular implicit matrix")
            self._lu = (dl, d, du, du2, ipiv)

    def __call__(self, v: FloatArray, source: FloatArray | None) -> FloatArray:
        rhs = self.e.matvec(v)
        if source is not None:
            rhs += source
        if not self.implicit:
            return rhs
        x, info = self._gttrs(*self._lu, rhs)
        if info != 0:
            raise np.linalg.LinAlgError("tridiagonal solve failed")
        return x


def run(
    n_cells: int,
    dfo: float,
    fo_end: float,
    bi: float = 0.0,
    pulse_fo: float = 0.0,
    theta: float = CRANK_NICOLSON,
    rannacher: bool = True,
    track_energy: bool = False,
    keep_states: bool = False,
    initial: FloatArray | None = None,
) -> Run:
    """March the theta-scheme from Fo = 0 to exactly fo_end: full steps of dfo, then one shorter step for
    whatever is left, so the run never describes a window longer than the one asked for.

    The pulse puts unit energy (the plateau, in these units) into the front half cell: all at
    Fo = 0 when pulse_fo = 0, otherwise at a constant rate over 0 < Fo < pulse_fo, integrated exactly
    over each step, the shorter last one included. `initial` replaces the pulse with given nodal values
    (used by tests).
    """
    if dfo <= 0 or fo_end <= 0:
        raise ValueError("dfo and fo_end must be > 0")
    nodes = n_cells + 1
    if initial is not None:
        v = np.array(initial, dtype=np.float64)
    else:
        v = np.zeros(nodes)
        if pulse_fo == 0.0:
            v[0] = 2.0 * n_cells
    weights = np.ones(nodes)
    weights[0] = weights[-1] = 0.5

    def source(f0: float, f1: float) -> FloatArray | None:
        if pulse_fo <= 0.0 or initial is not None or f0 >= pulse_fo:
            return None
        s = np.zeros(nodes)
        s[0] = 2.0 * n_cells * (min(f1, pulse_fo) - f0) / pulse_fo
        return s

    full = math.floor(fo_end / dfo + 1e-9)  # whole steps inside the window
    last = fo_end - full * dfo  # what they leave; under a billionth of a step is rounding, not a step
    if last <= 1e-9 * dfo:
        last = 0.0
    plan: list[tuple[_Stepper, int]] = []
    if theta == CRANK_NICOLSON and rannacher and full >= 2:
        plan.append((_Stepper(n_cells, bi, dfo / 2.0, BACKWARD_EULER), 4))
        plan.append((_Stepper(n_cells, bi, dfo, theta), full - 2))
    elif full > 0:
        plan.append((_Stepper(n_cells, bi, dfo, theta), full))
    if last > 0.0:
        plan.append((_Stepper(n_cells, bi, last, theta), 1))
    total = sum(count for _, count in plan) + 1
    fo = np.empty(total)
    rear = np.empty(total)
    energy = np.empty(total) if track_energy else None
    states = np.empty((total, nodes)) if keep_states else None
    fo[0], rear[0], t, i = 0.0, v[-1], 0.0, 0
    if energy is not None:
        energy[0] = float(weights @ v) / n_cells
    if states is not None:
        states[0] = v
    final = plan[-1][0] if last > 0.0 else None
    for stepper, count in plan:
        for _ in range(count):
            end = fo_end if stepper is final else t + stepper.k
            v = stepper(v, source(t, end))
            t = end
            i += 1
            fo[i], rear[i] = t, v[-1]
            if energy is not None:
                energy[i] = float(weights @ v) / n_cells
            if states is not None:
                states[i] = v
    return Run(fo, rear, energy, states)
