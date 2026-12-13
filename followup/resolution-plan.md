# When does a second grid earn its cost?

**Development follow-up.** The shape tool in [the first tool comparison](tool-plan.md)
returned six curves outside the 1% tolerance on the 87-case grid. All six used
12 cells. A smooth result can hide a spatial error. This record fixes a comparison
before scoring the policies below. We know the earlier results, including the
12-cell failures. We have no new model outputs.

## What callers can choose

Restrict the test to valid explicit, insulated slab requests. A caller must opt in
to a change of spatial grid. Hold material, thickness, heat pulse and observation
window fixed. At grid n, start with the requested time step multiplied by the square
of the original cell count divided by n. This preserves the initial diffusion number.
At each grid use the existing full-history shape test and its one allowed temporal
retry. Preserve the tool's 160-cell and 60,000-step limits per solve.

1. **Requested.** Original solver, before any checks. Count the first solve only.
2. **Shape.** Existing tool on the requested grid, unchanged.
3. **Minimum.** Run the same shape tool once on at least 32 cells. Keep larger
   grids as supplied. The floor is an engineering choice informed by coarse-grid
   failures. It is neither a convergence criterion nor an optimized threshold.
4. **Agreement.** Begin on the requested grid, then double cells up to three times.
   Compare successive shape-accepted curves at the union of their time grids,
   interpolating linearly. Accept the finer curve when the maximum difference
   is at most 1% of the final rise. Withhold on a failed shape check, lack of
   agreement, or inability to run the next required grid. A small discrepancy
   can still occur when two approximations are both wrong.

No policy reads the series solution or sees the scoring result. Enforce an overall
bound of 2 × 160-cell solver cost at 60,000 steps, or 19,320,000 node updates
per request. Reserve up to two full solves before each grid. Charge actual work
for the next admission decision. A refused preflight consumes no solver work.
Count all executed steps, including discarded results, times the number of nodes
(cells plus one). This measures numerical work, not elapsed time.

## Inputs and outcomes

- Reuse the 129 eligible saved calls and the 87 known stress inputs separately.
  Include the 74 cited calls as an overlapping slice. Reconcile the existing
  shape results with [the earlier file](tool.csv).
- Generate a new set of 120 requests using Python `random.Random(73142026)`.
  In order, use cell ranges 4–7, 8–15, 16–31, 32–63 and 64–159. For each range
  draw 24 sets of five uniforms a,b,c,d,e in [0,1). With j starting at zero
  in each range, use the lower bound plus floor(a × range size) cells,
  r = 0.5 for every third j (starting with zero), otherwise 0.10 + 0.40 b.
  Thickness = 0.0006 + 0.002 c metres and diffusivity = 0.000001 m²/s.
  Set the pulse to zero every fourth j, otherwise 9 d nominal steps. The final
  Fourier number is min(0.40 + 0.4 e, 59000 r / n²). Use the requested grid
  to compute the physical time step and keep physical times fixed across policies.
  This is a stress design. It does not represent a field population.
- Primary measure on each set is the count of requests returning a result with
  maximum absolute error no greater than 0.01 of the final rise against the
  existing series reference at every internal output time. Denominator includes
  refusals. Show inaccurate returns, withheld results and node updates alongside
  successes. Report improvements and losses against Shape, including the case
  where an inaccurate answer becomes a refusal. Break out the new set by grid range.
- Prefer higher accurate yield, then fewer incorrect returns, then lower work.
  If budgets, refusal rates or the three sets give different decisions, show the
  tradeoff. Keep the original tool available. Do not change the earlier score,
  the original answers or their grading rules.

This is a deterministic solver comparison. It cannot tell us whether an LLM
would choose the right tool, notice its refusal or change its final report.
