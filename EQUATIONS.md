# The equations the oracle uses

The oracle's series solutions (`src/engevals/series.py`) and its finite-difference reference
(`src/engevals/numerics.py`) rest on the equations below. Each is written out with the few lines that derive it from
the heat equation, so it can be checked offline, without the papers, and the test that checks the code against it
is named beside it. The papers are cited for where each solution comes from.

## Sources

- Parker, W. J., Jenkins, R. J., Butler, C. P. and Abbott, G. L. (1961). Flash method of determining thermal
  diffusivity, heat capacity, and thermal conductivity. *Journal of Applied Physics* 32(9), 1679–1684. The
  adiabatic slab, Bi = 0.
- Cowan, R. D. (1963). Pulse method of measuring thermal diffusivity at high temperatures. *Journal of Applied
  Physics* 34(4), 926–927. Linear heat loss from both faces.
- Cape, J. A. and Lehman, G. W. (1963). Temperature and finite pulse-time effects in the flash method for measuring
  thermal diffusivity. *Journal of Applied Physics* 34(7), 1909–1913. Heat loss and a pulse of finite duration.

**What has not been checked.** The forms below have not been compared with the forms printed in these papers. The
papers are not in this repository, and no comparison with them was made, so no equation numbers are given. The
same holds for the constants the code's comments attribute to Parker et al. (1.38 for π² Fo½) and to ASTM E1461
(0.1388). The papers treat more than the code uses: the code takes Cape and Lehman's case only as far as a slab
with losses equal on both faces, no radial loss, and a rectangular pulse.

## The problem

A slab 0 ≤ x ≤ L absorbs a pulse of energy Q per unit area at its front face x = 0, and loses heat linearly from
both faces with coefficient h. The rear face x = L is recorded. Write the temperature rise as T(x, t) and

    ξ = x / L,    Fo = α t / L²,    Bi = h L / k,    V = T / (Q / (ρ c L)).

Then, for an instantaneous pulse,

    ∂V/∂Fo = ∂²V/∂ξ²,    ∂V/∂ξ = Bi V at ξ = 0,    ∂V/∂ξ = −Bi V at ξ = 1,    V(ξ, 0) = δ(ξ),

with the delta's whole weight inside the slab, so ∫₀¹ V dξ = 1 at Fo = 0. V = 1 is the adiabatic plateau Q/(ρcL).

## Heat loss from both faces (Cowan; Cape and Lehman)

**Eigenfunctions.** X(ξ) = β cos βξ + Bi sin βξ meets the condition at ξ = 0 for every β. The condition at ξ = 1,
−β² sin β + Bi β cos β = −Bi (β cos β + Bi sin β), is

    (β² − Bi²) sin β = 2 β Bi cos β,    that is,    tan β = 2 β Bi / (β² − Bi²).

Using tan β = 2u/(1 − u²) with u = tan(β/2), it factors as (β tan(β/2) − Bi)(β cot(β/2) + Bi) = 0: modes even
about the mid-plane, (β/2) tan(β/2) = Bi/2, and odd ones, (β/2) cot(β/2) = −Bi/2. For Bi > 0 there is one root
β_j in each interval (jπ, (j + 1)π), j = 0, 1, 2, …: an even mode for even j, an odd one for odd j. The code
bisects each on its own interval. Test: `test_each_eigenvalue_is_the_root_in_its_own_interval_to_tolerance`.

**Norm.** Integrating X² over (0, 1) and using the eigenvalue equation to replace (β² − Bi²) sin 2β / (4β) by
Bi cos² β:

    ∫₀¹ X² dξ = (β² + Bi²)/2 + Bi cos² β + Bi sin² β = (β² + Bi² + 2 Bi) / 2.

**Rear face.** Expanding δ(ξ) in the X_n gives the weights X_n(0) / ∫X_n² = 2 β_n / (β_n² + Bi² + 2 Bi), so

    V(1, Fo) = Σ_n a_n exp(−β_n² Fo),    a_n = 2 β_n (β_n cos β_n + Bi sin β_n) / (β_n² + Bi² + 2 Bi).

Since |β cos β + Bi sin β| ≤ (β² + Bi²)^½, every |a_n| ≤ 2. A check on every weight at once: integrating the
equation over all time, U(ξ) = ∫₀^∞ V dFo solves the steady problem with unit flux in at ξ = 0 and loss Bi from
both faces, whose rear face is U(1) = 1 / (Bi (Bi + 2)); so Σ a_n / β_n² = 1 / (Bi (Bi + 2)). Test:
`test_mode_weights_sum_to_the_steady_flux_response`.

**Truncation.** With β_n ≥ nπ and |a_n| ≤ 2, the modes from N on add at most
2 exp(−N² π² Fo) / (1 − exp(−(2N + 1) π² Fo)) at any Fo, since (N + m)² − N² ≥ (2N + 1) m. The code takes the
smallest N that puts this below 1e-12 of the plateau at the earliest Fo it evaluates.

## The adiabatic slab (Parker et al.)

As Bi → 0, β_n → nπ. For n ≥ 1, a_n → 2 cos nπ = 2 (−1)ⁿ. For n = 0 the even branch gives β_0² ≈ 2 Bi, so
a_0 → 2 β_0² / (β_0² + 2 Bi) → 1. So

    V(1, Fo) = 1 + 2 Σ_{n ≥ 1} (−1)ⁿ exp(−n² π² Fo).

The code uses this directly at Bi = 0. Test: `test_parker_series_matches_direct_sum_and_heat_loss_reduces_to_it`,
which also checks that Bi = 1e-10 reproduces it.

**Half rise.** The root of V(1, Fo) = 1/2 is Fo½ = 0.13878529704271975, so α = 0.13879 L² / t½. Test:
`test_parker_half_rise_constant` solves for the root again.

**Early times.** The same solution by images: insulated faces reflect the source at ξ = 0 into sources at every
even ξ, so

    V(1, Fo) = (2 / (π Fo)^½) Σ_{m ≥ 0} exp(−(2m + 1)² / (4 Fo)),

each term at most exp(−2/Fo) times the one before. The code drops times where this is below 1e-12 of the
plateau; heat loss only lowers V, so the bound holds for every Bi. Test:
`test_dropped_early_times_are_below_the_series_tolerance`.

## A pulse of finite duration (Cape and Lehman)

A rectangular pulse delivers Q evenly over a time τ, or Fo_τ = α τ / L². By superposition the response is the
instantaneous one averaged over the pulse,

    V_τ(Fo) = (1 / Fo_τ) ∫ V(s) ds  over  max(0, Fo − Fo_τ) ≤ s ≤ Fo,

done mode by mode: ∫ exp(−λ s) ds from a to Fo is exp(−λ a) (1 − exp(−λ (Fo − a))) / λ, with λ = β², and is
Fo − a for the plateau mode λ = 0. While the pulse is still on, the code starts the integral at the early time
below which V is under 1e-12 of the plateau, not at 0. Test:
`test_finite_pulse_is_the_average_of_the_instantaneous_response` compares it with a direct numerical integral.

## The finite-difference reference

N cells of width Δξ = 1/N; nodes ξ_i = i/N, the two face nodes holding half cells. dV/dFo = A V, with interior rows
N² (V_{i−1} − 2 V_i + V_{i+1}) and face rows 2N² (V_1 − V_0) − 2N² β V_0 (and its mirror), where β = Bi/N = h Δx / k.
A step of Δτ in Fo (Δτ = α Δt / L²; k is the conductivity throughout) is (I − θ Δτ A) V' = (I + (1 − θ) Δτ A) V:
θ = 0 explicit, 1/2 Crank-Nicolson, 1 backward Euler. Write r = Δτ N² = α Δt / Δx².

**Nonnegative coefficients.** The explicit part I + (1 − θ) Δτ A has positive off-diagonal entries, interior
diagonal 1 − 2 (1 − θ) r and face diagonal 1 − 2 (1 − θ) r (1 + β). Every coefficient is nonnegative exactly when

    (1 − θ) r (1 + β) ≤ 1/2,

the face rows binding once β > 0: r (1 + h Δx / k) ≤ 1/2 for the explicit scheme, and 1 for Crank-Nicolson. The
implicit part I − θ Δτ A is an M-matrix for every step. Tests:
`test_assembled_matrices_agree_with_the_monotonicity_bound_at_its_edge`,
`test_implicit_matrix_is_an_m_matrix_for_every_step`.

**The criterion the tools and the grader use.** For an explicit run, every coefficient nonnegative:
r (1 + h Δx / k) ≤ 1/2. For an implicit run, I − θ Δτ A an M-matrix and the spectral radius at most 1.

**Spectral radius.** With the weights w = (1/2, 1, …, 1, 1/2), W A is symmetric, so A has real eigenvalues μ ≤ 0,
and one step multiplies each mode by g(μ) = (1 + (1 − θ) Δτ μ) / (1 − θ Δτ μ). The step matrix is self-adjoint in
the inner product weighted by w, so its spectral radius, max |g(μ)|, is also its norm in that weighted norm. It is
not its plain 2-norm, which can be larger. The explicit criterion is stricter than a spectral radius of at most 1:
at r = 1/2 and Bi > 0 the face entry is −β and the spectral radius exceeds 1
(`test_textbook_explicit_limit_fails_once_the_boundary_loses_heat`), but the 80-cell run at r = 0.4988 from the
pre-spend review (item 8) fails it with a spectral radius below 1
(`test_item_8_an_explicit_run_with_a_negative_coefficient_fails_stability_alone`). Test of the norm:
`test_the_spectral_radius_is_the_step_s_norm_weighted_by_the_half_cells_not_its_plain_norm`.

**Agreement.** The two parts are independent; `test_series_and_numerical_solutions_agree` holds them together, and
[VALIDATION.md](VALIDATION.md) reports the observed orders and the agreement.
