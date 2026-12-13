# A second, separate comparison • change one solver step

The first comparison found seven missed waveforms in the sweep. A cited 160-cell call
could not halve the step within its 60,000-step limit. The first results stay on record.
This second rule is exploratory on both original sets. Record the design and a new input
set in a separate commit before running it. No paid inference or edit of an agent report.

## Why one step?

In the insulated explicit scheme, neighboring cells have opposite signs in the alternating
mode. Its amplification per step is 1 − 4r. At r = 1/2, this is −1. Two half steps instead
multiply by (1 − 2r)², which vanishes at the boundary. A heat pulse can excite the mode
again, so split the first full, source-free time step after the pulse. Apply this when
r > 1/4. At smaller steps the highest mode already has a nonnegative multiplier.
Keep the grid, pulse, horizon and all other steps fixed. For the impulse at t = 0 split
the first full step. If the split is required but cannot fit, withhold the answer.
This is damping applied to the evolution itself. No smoothing of saved samples.

## Comparisons

Use the original two sets, plus **96 additional** inputs for a check away from the
design grid. Use Python `random.Random(20261213)`. For each integer i from 0 through 95,
draw in order using one `random()` for each of the following four values.

* cells = 12 + floor(69 u)
* r = 0.5 when i is divisible by 3, otherwise 0.20 + 0.30 u. Consume the draw in both cases.
* pulse width in **original** steps = 0 when i is divisible by 5, otherwise 12 u.
  Consume the draw in both cases.
* end time in seconds = 0.35 + 0.5 u. As in the original stress grid use 1 mm, 10⁻⁶ m²/s and Bi = 0.

Compare the unaltered step, the output-triggered retry from the first experiment,
always halving the step from the outset, and the split above. Each fresh solve gets the
same 60,000-step cap. Count an unavailable result as unusable. Score each on its own full
time grid with the original 0.01 absolute tolerance. Report the number usable, improvements
and losses relative to the original solve, outputs withheld and time steps taken, counting
both solves for the retry policy. Include every case, regardless of outcome.

These are deterministic numerical comparisons. The additional inputs are sampled from the
same physical model. They cannot establish an improvement in language-model reasoning,
independent replication, or a measured speedup on hardware.
