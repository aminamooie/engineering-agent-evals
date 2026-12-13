# What should the agent receive after a bad solve?

The first check used the peak and 41 returned points. It missed seven bad curves on
the original stress grid. A separate experiment showed that one additional update can
damp oscillations under a step limit. This third comparison combines the two lessons at
the tool boundary. It follows the first two results. It cannot change the model study.

## Decision fixed before running the tool comparison

1. For the explicit insulated slab only, run the original request. Check **every internal step**
   for a rise above 1.005, below −0.005 or a drop of more than 0.005 from any previous high.
   Compare at full precision. The allowance matches the first experiment. Neither the
   true material value nor the Fourier solution is available to the policy.
2. If clear, return the original. Otherwise retry once. Halve all time steps when the
   solver permits it. If this exceeds the 60,000-update limit, preflight the one-split
   method instead. A rejected preflight does not execute a solve. Keep the same physics,
   grid and end time. Screen every internal point of the retry too.
3. Withhold a flagged or infeasible replacement. The agent receives the method, flags,
   step counts and a usable curve or an explicit refusal. Do not return a number from
   the rejected calculation. Count the initial work and any retry. One call can therefore
   cost up to two solves, each capped separately.

## Comparison

Use the same reference, tolerance (1% of the final rise) and scoring convention as
[before](protocol.md). Compare original against this tool on the 129 saved calls
(report the 74 citations separately), the 128 stress cases and the 96 additional cases.
All three sets were seen during design. Include decisions, time-step counts, missed errors,
flagged good solves, improvements, regressions and withheld results. Also show how many
issues the 41-point screen alone would have missed. Keep the first two policies intact.

Separately use this new 87-request grid. Thickness 1 mm, diffusivity 10⁻⁶ m²/s.
Set Δt = r / n² seconds and scale the pulse width by Δt.

- Cross n = 12, 23, 47, 93, 151 with r = 0.4, 0.498, 0.5 and widths 0, 1.1, 2.4, 4, 11.
  Use an end time of 0.45 seconds.
- Cross n = 160, r = 0.5 with 29,999, 30,001, 59,999, 60,000 steps and widths 0, 1, 2.
  These deliberately test the half-step and split-step budget boundaries.

The new cases share the same physics. They stress the policy without giving population
rates. A monotone simulation can still have a discretization error. We test the output a
tool would return, **not** the report a model would write after seeing it. A general agent
comparison and a model comparison would require separate experiments.
