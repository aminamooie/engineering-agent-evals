# How many finished reports cite an inaccurate calculation?

This is a retrospective diagnostic. The agent study, the original report about oscillations
and the [solver follow-ups](README.md) were already available when this was written.
We already know that three of 74 cited, insulated explicit calls exceeded 1% error in two
reports (one report in each tool configuration). The call-level result counts every
eligible trial, even when its author discarded it. This analysis changes the unit to
a final report and extends coverage to the other solvers and heat loss.

## Population and decision

Use the 160 unmodified main logs at `0b206ce`. Verify their aggregate digest, their
original registered passes and the two distinct successful simulation citations per report.
Replay the confirmation and the refinement with the recorded settings, including start-up
steps. Verify the rounded peak, half-rise and sampled curve against the log. Do not
require the time of the peak, which can differ across numerical libraries.

For each call, use the full history from the replay. At each computed time compare the rear
temperature with the analytical series for that call's pulse, heat loss and time scale.
Keep the largest absolute difference in fractions of the **adiabatic** final rise, even
when there is heat loss. The 1% boundary matches the previous comparison. A report clears
this extra test only when **both** citations are within tolerance. Count how many miss on
the confirmation alone, refinement alone or both. Show both arms and the 0.5%, 2% and 5%
sensitivity checks separately. Repeats and the two tool arms share cases. Do not rank models.

## Can a change made one call at a time spoil the pair?

Restrict the intervention to the pairs of insulated explicit solves. Keep the others as
original calculations. Compare three numerical policies on this eligible subset.

1. Original paired calls.
2. The released shape check and retry, independently on each request.
3. A joint retry. If either full-history check fires, halve both base steps if both fit.
   Otherwise use the one-split rule on both. Recheck both shapes. Withhold the pair if
   either solve fails or the two spatial and base temporal resolutions cease to differ by
   at least a factor of two in the same direction. Count all work, including rejected solves.

For each policy report pair coverage within 1%, how many pairs preserve the original
base-resolution relationship, how many also meet the registered relative half-rise
agreement limit, and the numerical work. Check the returned confirmation against the
analytical half-rise tolerance too. Record whether the original reported half-rise still
agrees with that confirmation within the grader's tolerance. A split adds a midpoint,
so the base step describes the main grid. It does not describe all update intervals.

The interventions have no access to reference scores. They may change what a model would
receive. They do not supply a new model report, satisfy the original protocol by construction,
or change a historical grade. If any returned pair breaks a condition, report that failure.
