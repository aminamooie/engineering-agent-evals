"""The oracle earns trust before it judges anyone: series, numerical reference, and their agreement."""

from __future__ import annotations

import math
import re

import numpy as np
import pytest
from scipy.integrate import quad

from engevals import fitting, harness
from engevals import numerics as nm
from engevals import series as s
from engevals.instances import data_arrays

BIOTS = [1e-6, 0.01, 0.1, 0.5, 2.0, 10.0]


def test_equations_md_names_only_tests_that_exist() -> None:
    # The pre-spend review (item 18): the equations are archived for offline checking, each beside its test.
    named = set(re.findall(r"`(test_\w+)`", (harness.ROOT / "EQUATIONS.md").read_text()))
    defined = {name for p in (harness.ROOT / "tests").glob("test_*.py") for name in re.findall(r"^def (test_\w+)", p.read_text(), re.M)}
    assert len(named) >= 12 and named <= defined


@pytest.mark.parametrize("bi", BIOTS)
def test_each_eigenvalue_is_the_root_in_its_own_interval_to_tolerance(bi: float) -> None:
    beta = s.eigenvalues(bi, 60)

    def f(b: float) -> float:  # the equation itself, pole-free: (b^2 - Bi^2) sin b - 2 Bi b cos b
        return (b * b - bi * bi) * math.sin(b) - 2.0 * bi * b * math.cos(b)

    for j, b in enumerate(beta):
        assert j * math.pi < b < (j + 1) * math.pi
        lo, hi = j * math.pi + 1e-300, (j + 1) * math.pi
        if j == 0:  # f has a double zero at 0; bracket away from it
            lo = 0.5 * b
        ref = s.find_root(f, lo, hi, xtol=1e-15, rtol=4 * float(np.finfo(float).eps))
        assert abs(b - ref) <= s.EIGEN_XTOL


@pytest.mark.parametrize("bi", [0.01, 0.1, 0.5, 2.0])
def test_mode_weights_sum_to_the_steady_flux_response(bi: float) -> None:
    # sum a_n / beta_n^2 = integral of V over all time = 1 / (Bi (Bi + 2)), the rear face of the
    # steady slab with unit flux in and heat loss Bi on both faces. Checks every weight's scale.
    beta = s.eigenvalues(bi, 4000)
    total = float(np.sum(s.coefficients(bi, beta) / beta**2))
    assert total == pytest.approx(1.0 / (bi * (bi + 2.0)), rel=1e-7)


def test_parker_series_matches_direct_sum_and_heat_loss_reduces_to_it() -> None:
    fo = np.array([0.02, 0.05, 0.1, 0.1388, 0.3, 1.0])
    n = np.arange(1, 400)
    direct = 1.0 + 2.0 * (((-1.0) ** n) * np.exp(-np.outer(fo, n**2) * math.pi**2)).sum(axis=1)
    np.testing.assert_allclose(s.rear_face(fo), direct, atol=1e-13)
    np.testing.assert_allclose(s.rear_face(fo, 1e-10), direct, atol=1e-8)


def test_parker_half_rise_constant() -> None:
    root = s.find_root(lambda f: float(s.rear_face(f)[0]) - 0.5, 0.05, 0.5, xtol=1e-15, rtol=1e-15)
    assert root == pytest.approx(s.PARKER_HALF_RISE, abs=1e-13)
    assert round(s.PARKER_HALF_RISE, 4) == 0.1388  # ASTM E1461's constant
    assert round(s.PARKER_HALF_RISE * math.pi**2, 2) == 1.37  # Parker et al. rounded it to 1.38


@pytest.mark.parametrize("bi", [0.0, 0.2])
def test_finite_pulse_is_the_average_of_the_instantaneous_response(bi: float) -> None:
    tau = 0.05
    for fo in (0.03, 0.06, 0.1, 0.2, 0.5):
        q, _ = quad(lambda x: float(s.rear_face(x, bi)[0]), max(0.0, fo - tau), fo, epsabs=1e-14, epsrel=1e-13, limit=200)
        assert float(s.rear_face(fo, bi, tau)[0]) == pytest.approx(q / tau, abs=1e-11)


def test_dropped_early_times_are_below_the_series_tolerance() -> None:
    s0 = s._quiet_fo(0.0, s.SERIES_TOL)
    assert s.early_bound(s0) < s.SERIES_TOL
    n = np.arange(1, 2000)
    direct = 1.0 + 2.0 * float(((-1.0) ** n * np.exp(-(n**2) * math.pi**2 * s0)).sum())
    assert abs(direct) < s.SERIES_TOL
    assert float(s.rear_face(s0)[0]) == 0.0


def test_energy_balance_plateau_equals_q_over_rho_c_l() -> None:
    q, rho, c, thickness = 5.0e3, 2700.0, 900.0, 2.0e-3  # J/m^2, kg/m^3, J/(kg K), m
    plateau = q / (rho * c * thickness)
    alpha = 9.7e-5
    late = 4.0 * thickness**2 / alpha  # Fo = 4
    assert float(s.rise(late, alpha, thickness, amplitude=plateau)[0]) == pytest.approx(plateau, rel=1e-12)
    for pulse in (0.0, 0.05):
        r = nm.run(50, 1.0 / 2500, 4.0, 0.0, pulse, nm.CRANK_NICOLSON, track_energy=True)
        assert r.energy is not None
        after = r.fo > pulse + 1e-12
        np.testing.assert_allclose(r.energy[after], 1.0, atol=1e-12)
        assert plateau * r.rear[-1] == pytest.approx(plateau, rel=1e-12)  # the slowest transient left is exp(-pi^2 4)


@pytest.mark.parametrize("theta", [nm.EXPLICIT, nm.CRANK_NICOLSON, nm.BACKWARD_EULER])
def test_a_run_ends_exactly_at_the_requested_time_and_integrates_the_source_to_it(theta: float) -> None:
    # 0.03001 is not a whole number of steps of 0.000625; the run once took a whole last step to 0.030625.
    assert nm.run(40, 0.000625, 0.03001, theta=theta).fo[-1] == 0.03001
    # A pulse still on at the end: with no losses the energy put in is exactly the window's share of it.
    r = nm.run(40, 0.0003, 0.03001, 0.0, 0.05, theta, track_energy=True)  # r = 0.48, stable for every theta
    assert r.energy is not None and r.energy[-1] == pytest.approx(0.03001 / 0.05, rel=1e-12)


def test_a_run_with_no_rise_has_no_half_rise_time() -> None:
    unstable = nm.run(40, 0.1, 0.4, theta=nm.EXPLICIT)  # r = 160: the explicit scheme blows up
    with pytest.raises(nm.Unresolved):
        unstable.half_rise()


def test_the_fit_covariance_matches_an_independent_qr_calculation() -> None:
    # unit_trap-03's heat-loss fit: alpha, Bi and the amplitude differ in scale by 1e10, and a pseudo-inverse
    # of the unscaled normal matrix once dropped a direction (alpha SE 4.36e-10, Bi~amplitude -1.0).
    inst = next(i for i in harness.load_cases() if i.id == "unit_trap-03")
    assert inst.oracle is not None
    rec = inst.revised_record()
    t, y = data_arrays(rec)
    thickness, pulse = inst.oracle.thickness_m, rec.pulse_s()
    f = fitting.fit(t, y, thickness, "heat_loss", pulse)

    def resid(z: np.ndarray) -> np.ndarray:
        return s.rise(t, math.exp(z[0]), thickness, z[1], pulse, z[2]) - y

    x = np.array([math.log(f.alpha), f.bi, f.amplitude])
    cols = []
    for k in range(3):  # another step size than the fit's, and one-sided at Bi's bound of 0
        step = np.zeros(3)
        step[k] = 1e-5 * max(abs(float(x[k])), 1e-3)
        lower = x - step if x[k] - step[k] >= 0.0 or k == 0 else x
        cols.append((resid(x + step) - resid(lower)) / float(step[k] + (x - lower)[k]))
    r = resid(x)
    _, upper = np.linalg.qr(np.column_stack(cols))
    inv = np.linalg.inv(upper)
    cov = float(r @ r) / (t.size - 3) * inv @ inv.T
    corr = cov / np.sqrt(np.outer(np.diag(cov), np.diag(cov)))
    assert f.alpha_se == pytest.approx(f.alpha * math.sqrt(cov[0, 0]), rel=1e-4)
    np.testing.assert_allclose(f.correlation, corr, atol=1e-4)
    assert f.correlation[1, 2] == pytest.approx(0.9722, abs=1e-4)


def test_a_heat_loss_fit_on_its_bound_is_the_adiabatic_fit_bit_for_bit_every_time() -> None:
    # A rerun of the scripted arms changed adiabatic-03's heat-loss fit in a fifth digit: on the bound Bi = 0 the
    # optimizer's stopping point moves with where Accelerate's dot products find their operands in memory, and the
    # solve with Bi = 0 started from it. It now starts where the adiabatic fit does.
    inst = next(i for i in harness.load_cases() if i.id == "adiabatic-03")
    t, y = data_arrays(inst.record)
    thickness, pulse = 0.001991, inst.record.pulse_s()
    adiabatic = fitting.fit(t, y, thickness, "adiabatic", pulse)
    results = set()
    for k in range(12):
        churn = [np.empty(7 * j + 1) for j in range(k)]  # other addresses for the next fit's arrays
        f = fitting.fit(t, y, thickness, "heat_loss", pulse)
        results.add((f.alpha.hex(), f.bi.hex(), f.amplitude.hex(), f.residuals.tobytes()))
        del churn
    assert len(results) == 1
    assert results.pop()[:3] == (adiabatic.alpha.hex(), (0.0).hex(), adiabatic.amplitude.hex())


SAMPLE_FO = np.array([0.1, 0.15, 0.2, 0.3, 0.5])


def _space_errors(theta: float, r: float, bi: float, pulse: float, cells: tuple[int, ...]) -> list[float]:
    exact = s.rear_face(SAMPLE_FO, bi, pulse)
    out = []
    for n in cells:
        run = nm.run(n, r / n**2, 0.5 + 1e-12, bi, pulse, theta)
        out.append(float(np.abs(run.sample(SAMPLE_FO) - exact).max()))
    return out


@pytest.mark.parametrize(
    ("theta", "r", "bi", "pulse"),
    [
        (nm.CRANK_NICOLSON, 1.0, 0.0, 0.0),
        (nm.CRANK_NICOLSON, 0.9, 0.3, 0.03),
        (nm.EXPLICIT, 0.4, 0.0, 0.0),
        (nm.BACKWARD_EULER, 1.0, 0.1, 0.0),
    ],
)
def test_observed_order_under_grid_refinement_is_two(theta: float, r: float, bi: float, pulse: float) -> None:
    errs = _space_errors(theta, r, bi, pulse, (20, 40, 80, 160))
    orders = [math.log2(errs[i] / errs[i + 1]) for i in range(3)]
    assert 1.9 < orders[-1] < 2.1, orders


@pytest.mark.parametrize(("theta", "rannacher", "expected"), [(nm.CRANK_NICOLSON, True, 2.0), (nm.BACKWARD_EULER, False, 1.0)])
def test_observed_order_under_step_refinement(theta: float, rannacher: bool, expected: float) -> None:
    sample = np.array([0.1, 0.2, 0.3, 0.4])
    vals = [nm.run(200, k, 0.4 + 1e-12, 0.1, 0.0, theta, rannacher).sample(sample) for k in (0.01, 0.005, 0.0025, 0.00125)]
    diffs = [float(np.abs(vals[i] - vals[i + 1]).max()) for i in range(3)]
    order = math.log2(diffs[-2] / diffs[-1])
    assert abs(order - expected) < 0.1, order


@pytest.mark.parametrize(("bi", "pulse"), [(0.0, 0.0), (0.1, 0.0), (0.5, 0.0), (0.1, 0.03)])
def test_series_and_numerical_solutions_agree(bi: float, pulse: float) -> None:
    n = 160
    run = nm.run(n, 1.0 / (n**2 * (1.0 + bi / n)), 1.2, bi, pulse)
    fo = np.linspace(0.02, 1.2, 60)
    assert float(np.abs(run.sample(fo) - s.rear_face(fo, bi, pulse)).max()) < 1e-4
    fo_half, _ = run.half_rise()  # half of the largest value inside the run's window, as the series does
    assert fo_half == pytest.approx(s.half_rise_fo(bi, pulse, fo_end=1.2), rel=5e-4)


@pytest.mark.parametrize("theta", [nm.EXPLICIT, nm.CRANK_NICOLSON])
@pytest.mark.parametrize("beta", [0.0, 0.01, 0.2])
def test_assembled_matrices_agree_with_the_monotonicity_bound_at_its_edge(theta: float, beta: float) -> None:
    n = 40
    bound = nm.formula_bound(theta, beta)
    inside = nm.monotonicity(n, beta * n, bound * (1 - 1e-8) / n**2, theta, verify_inverse=True)
    outside = nm.monotonicity(n, beta * n, bound * (1 + 1e-8) / n**2, theta, verify_inverse=True)
    assert inside.monotone and inside.m_matrix
    assert not outside.monotone and outside.m_matrix  # only the explicit matrix fails


@pytest.mark.parametrize("theta", [nm.EXPLICIT, nm.CRANK_NICOLSON, nm.BACKWARD_EULER])
def test_implicit_matrix_is_an_m_matrix_for_every_step(theta: float) -> None:
    for r in (0.1, 1.0, 10.0, 1000.0):
        for bi in (0.0, 0.5, 5.0):
            assert nm.monotonicity(30, bi, r / 900, theta, verify_inverse=True).m_matrix


@pytest.mark.parametrize(("theta", "r", "bi"), [(nm.EXPLICIT, 0.45, 0.3), (nm.CRANK_NICOLSON, 0.95, 0.5), (nm.BACKWARD_EULER, 50.0, 1.0)])
def test_maximum_principle_holds_where_its_conditions_hold(theta: float, r: float, bi: float) -> None:
    n = 30
    k = r / n**2
    assert nm.monotonicity(n, bi, k, theta).monotone  # the conditions, checked on the matrices
    rng = np.random.default_rng(7)
    for _ in range(5):
        init = rng.random(n + 1) * rng.choice([0.0, 1.0], n + 1)
        states = nm.run(n, k, 60 * k, bi, 0.0, theta, rannacher=False, keep_states=True, initial=init).states
        assert states is not None
        assert float(states.min()) >= -1e-14
        assert np.all(np.diff(states.max(axis=1)) <= 1e-14)


def test_crank_nicolson_above_the_bound_can_overshoot() -> None:
    # One CN step from a unit spike on a long line: the spike's own value is -1 + 2/sqrt(1 + 2r).
    n, r = 400, 60.0
    init = np.zeros(n + 1)
    init[n // 2] = 1.0
    states = nm.run(n, r / n**2, r / n**2, 0.0, 0.0, nm.CRANK_NICOLSON, rannacher=False, keep_states=True, initial=init).states
    assert states is not None
    assert float(states[-1, n // 2]) == pytest.approx(-1.0 + 2.0 / math.sqrt(1.0 + 2.0 * r), abs=1e-9)
    assert round(float(states[-1, n // 2]), 3) == -0.818
    assert not nm.monotonicity(n, 0.0, r / n**2, nm.CRANK_NICOLSON).monotone
    damped = nm.run(n, r / n**2, 4 * r / n**2, 0.0, 0.0, nm.CRANK_NICOLSON, rannacher=True, keep_states=True, initial=init).states
    assert damped is not None and float(damped[:5].min()) >= 0.0  # the backward-Euler start-up steps


def test_textbook_explicit_limit_fails_once_the_boundary_loses_heat() -> None:
    n, bi = 40, 0.2
    k = 0.5 / n**2  # r = 1/2, the interior limit
    assert nm.monotonicity(n, 0.0, k, nm.EXPLICIT).monotone
    check = nm.monotonicity(n, bi, k, nm.EXPLICIT)
    assert not check.explicit_nonnegative
    assert check.explicit_min_entry == pytest.approx(-bi / n)  # 1 - 2 r (1 + h dx / k) = -h dx / k
    assert nm.spectral_radius(n, bi, k, nm.EXPLICIT) > 1.0
    assert nm.spectral_radius(n, bi, 0.45 / n**2, nm.EXPLICIT) < 1.0


@pytest.mark.parametrize("theta", [nm.EXPLICIT, nm.CRANK_NICOLSON, nm.BACKWARD_EULER])
def test_the_spectral_radius_is_the_step_s_norm_weighted_by_the_half_cells_not_its_plain_norm(theta: float) -> None:
    # The pre-spend review (item 18): the docstring called it the 2-norm amplification, which it is not.
    n, bi = 80, 0.2
    w = np.sqrt(np.r_[0.5, np.ones(n - 1), 0.5])
    for r in (0.3, 0.5, 2.0):
        m, e = nm.step_matrices(n, bi, r / n**2, theta)
        step = np.linalg.solve(m.dense(), e.dense())
        rho = nm.spectral_radius(n, bi, r / n**2, theta)
        assert np.linalg.norm(w[:, None] * step / w[None, :], 2) == pytest.approx(rho, rel=1e-12)
        assert np.linalg.norm(step, 2) > rho * (1 + 1e-3)
