# Validation of the oracle

Written by `python scripts/validate.py`; CI reruns it with `--check`, which fails if any number here changes.
The same checks run as tests in `tests/test_oracle.py`. In the environment `pylock.toml` pins, `--check` also
redraws the four figures and fails if one differs by a byte; elsewhere it says it did not, since a figure's
bytes depend on the versions that drew it, and `python -m engevals.prereg check` covers the figures by digest.
Both paid stages of the runner refuse to start unless `--check` passes, run in the runner's own process; the
offline grading of the scripted arms does not wait on it.

The oracle has two independent parts:

- **Series solutions** (`src/engevals/series.py`): Parker et al. (1961) for the adiabatic slab, and the heat-loss
  solution of Cowan (1963) and Cape and Lehman (1963) with a rectangular pulse of finite duration. Each eigenvalue
  is bisected inside its own interval (j pi, (j + 1) pi) to within 1e-12; the truncated tail is bounded below 1e-12
  of the plateau.
- **A finite-difference reference** (`src/engevals/numerics.py`): the theta-scheme on a half-cell grid (explicit,
  Crank-Nicolson with Rannacher start-up, backward Euler). Its monotonicity is checked on the assembled matrices.

Units: Fo = alpha t / L^2; V is the rear-face rise as a fraction of the adiabatic plateau Q / (rho c L).

## Convergence under grid refinement

Maximum rear-face error against the series at Fo = 0.1, 0.15, 0.2, 0.3, 0.5, with r = alpha dt / dx^2 held fixed.

| scheme | r | Bi | pulse (Fo) | N = 20 | 40 | 80 | 160 | observed order |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Crank-Nicolson | 1.0 | 0.0 | 0.0 | 0.00122 | 0.000287 | 7.07e-05 | 1.76e-05 | 2.01 |
| Crank-Nicolson | 0.9 | 0.3 | 0.03 | 0.000644 | 0.000178 | 4.56e-05 | 1.15e-05 | 1.99 |
| explicit (FTCS) | 0.4 | 0.0 | 0.0 | 0.00159 | 0.000394 | 9.85e-05 | 2.46e-05 | 2.00 |
| backward Euler | 1.0 | 0.1 | 0.0 | 0.00756 | 0.00193 | 0.000486 | 0.000122 | 2.00 |

![Grid and step refinement](validation/convergence.png)

## Convergence under step refinement

N = 200, Bi = 0.1. Differences between successive runs (the step in Fo, Δτ = alpha dt / L^2, halved each time), so
the spatial error cancels.

| scheme | Δτ 0.01 vs 0.005 | 0.005 vs 0.0025 | 0.0025 vs 0.00125 | observed order |
| --- | --- | --- | --- | --- |
| Crank-Nicolson, Rannacher start-up | 0.0015 | 0.000379 | 9.51e-05 | 2.00 |
| Crank-Nicolson, no start-up | 0.000892 | 0.000219 | 5.44e-05 | 2.01 |
| backward Euler | 0.0119 | 0.00615 | 0.00313 | 0.98 |

Crank-Nicolson without start-up also converges at the rear face: the pulse's stiff modes, which it multiplies by
nearly -1 each step, stay near the front face where the pulse landed. There they do not decay:

| front-face error, Bi = 0, N = 200 | Δτ 0.01 | 0.005 | 0.0025 | 0.00125 |
| --- | --- | --- | --- | --- |
| Crank-Nicolson, no start-up | 329 | 262 | 148 | 29.5 |
| Crank-Nicolson, Rannacher start-up | 0.00449 | 0.00109 | 0.000286 | 9.19e-05 |

## Series and numerical solutions agree

Crank-Nicolson, N = 160, r (1 + h dx / k) = 1, against the series over 0.02 <= Fo <= 1.2.

| Bi | pulse (Fo) | max abs difference in V | half-rise time, relative difference |
| --- | --- | --- | --- |
| 0.0 | 0.0 | 2.18e-05 | 2.54e-05 |
| 0.1 | 0.0 | 2.15e-05 | 2.07e-05 |
| 0.5 | 0.0 | 2.05e-05 | 7.63e-06 |
| 0.1 | 0.03 | 1.94e-05 | 1.8e-05 |

![Rear-face rise](validation/rear_face.png)

## Energy balance: the adiabatic plateau equals Q / (rho c L)

With Bi = 0 the half-cell grid conserves sum(w_i V_i) dx exactly, so every step keeps the pulse's energy and the
late rear face settles on the plateau. N = 50, r = 1, Fo up to 4. Both errors are rounding, whose digits differ
between platforms and BLAS libraries, so they are shown as the bound `tests/test_oracle.py` asserts.

| case | max abs (energy - 1) after the pulse | abs(V_rear(Fo = 4) - 1) |
| --- | --- | --- |
| instantaneous pulse | < 1e-12 | < 1e-12 |
| pulse of Fo 0.05 | < 1e-12 | < 1e-12 |

The series gives the plateau exactly: its Bi = 0 plateau mode has weight 1.

## Monotonicity, checked on the assembled matrices

For the scheme as built (half cells at the faces) and a step of Δτ in Fo, E = I + (1 - theta) Δτ A is nonnegative
exactly when r <= 1 / (2 (1 - theta)) inside and r (1 + h dx / k) <= 1 / (2 (1 - theta)) in the boundary rows,
with k the conductivity: r <= 1 for Crank-Nicolson, tightened to r (1 + h dx / k) <= 1 by heat loss, and half of
each for the explicit scheme. The code checks the matrices' entries, not the formula; the table shows the two agree
one part in 1e8 either side of the bound (N = 40). The implicit matrix M = I - theta Δτ A was an M-matrix in every
case (Z pattern, positive diagonal, strictly dominant rows, and a nonnegative inverse formed explicitly).

| scheme | beta = h dx / k | bound on r | M is an M-matrix | E >= 0 just inside | E >= 0 just outside |
| --- | --- | --- | --- | --- | --- |
| explicit (FTCS) | 0.0 | 0.5 | True | True | False |
| explicit (FTCS) | 0.01 | 0.495 | True | True | False |
| explicit (FTCS) | 0.2 | 0.417 | True | True | False |
| Crank-Nicolson | 0.0 | 1 | True | True | False |
| Crank-Nicolson | 0.01 | 0.99 | True | True | False |
| Crank-Nicolson | 0.2 | 0.833 | True | True | False |

![The smallest entry of E crosses zero at the bound](validation/monotonicity.png)

The maximum principle (nonnegative data stay nonnegative; the maximum never grows without a source) is tested
only where the matrices pass: explicit r = 0.45 with Bi = 0.3, Crank-Nicolson r = 0.95 with Bi = 0.5, backward
Euler r = 50 with Bi = 1, five random nonnegative starts each, 60 steps
(`test_maximum_principle_holds_where_its_conditions_hold`).

The explicit default the tools use, dt = dx^2 / (2 alpha), sits on the interior limit r = 1/2. With heat loss
its boundary rows have the entry -h dx / k and the iteration's spectral radius exceeds 1
(`test_textbook_explicit_limit_fails_once_the_boundary_loses_heat`). One study instance family is built on this.

## Crank-Nicolson above the bound can overshoot

At r = 60, one Crank-Nicolson step from a unit spike on a long line (N = 400) gives -0.818182 at the spike;
the closed form -1 + 2 / sqrt(1 + 2 r) gives -9/11 = -0.818182 there. With the four backward-Euler half
steps of the Rannacher start-up the same spike stays nonnegative (smallest value 2.65e-17).

![Crank-Nicolson overshoot](validation/overshoot.png)

## Limits

- One dimension, constant properties, linear heat loss equal on both faces, a rectangular pulse absorbed at the
  surface. Radial loss, temperature-dependent properties, semitransparent samples and other pulse shapes are not
  modelled.
- The series is the reference for every synthetic measurement, so the study cannot find an error the series and
  the finite-difference reference share. They share only the problem statement.
- Orders are measured on smooth rear-face output after the pulse; they say nothing about very early times.
