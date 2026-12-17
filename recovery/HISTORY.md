# Two reports, the same fitted property, different evidence

On sample S-117 the agent fitted a thermal diffusivity of 6.6321 × 10⁻⁶ m²/s in two
investigations. Each report passed seven applicable checks. To support the fit, the agent also
simulated the experiment. How long does it take the back of the sample to
reach half of its eventual temperature rise?

| What happened | Simulation end | Reported time | Error against half the full rise |
|---|---:|---:|---:|
| [One submission](../runs/main/self_reporting/finite_pulse-03-r1.jsonl) kept calls 4 and 5 | 0.6 s | 193.07 ms | 1.705% early |
| [Another submission](../runs/main/plain/finite_pulse-03-r0.jsonl) discarded short attempts and cited calls 13 and 14 | 2.5 s | 196.48 ms | 0.031% late |
| [Offline control](history.json) extended only call 4 to the end of the measurement record | 1.4787 s | 196.48 ms | 0.031% late |

At 0.6 seconds the sample had reached 97.545% of its eventual rise. The solver
reported half of that smaller rise. Even a perfectly calculated curve over that
window would have given 193.001 ms. Half the full rise takes 196.418 ms.
The short calculation's maximum temperature error was only 0.0903% of the plateau.
A shape check alone would clear it.

The submissions came from different tool versions and used different time steps.
Only the third row isolates the effect of changing the duration. It is a solver replay.
No agent submitted the third row. The error here affects the supporting timing
calculation. It leaves the fitted material property unchanged.

## Were the oscillations a new discovery?

The [original study](../REPORT.md#an-unstable-time-step) had already recorded
20 oscillating simulations across ten runs. In nine of those runs the agent
discarded all of the affected calculations. In one it cited an oscillating
curve as its refinement, despite flagging the curve as unreliable. Those are counts of
**attempts**, including work the agent rejected. The two curve discrepancies
below use another test on **the final cited evidence**. The S-117 timing
problem is different again. Its curve was accurate over the interval it covered.

## How often did the interval matter?

The [per-report file](history.csv) keeps every one of the 160 main submissions.
We compared analytical half-rise times over the submitted interval and over the
full response, holding the fitted inputs constant. For the 100 insulated reports we
also reconstructed the order of all 306 successful insulated calculations by model turn.

* At a retrospective 1% duration threshold, 35 reports covering 19 distinct records
  cited a longer pair below the threshold after a short attempt. We required the
  same physical parameters and a later turn for **both** citations. This documents a
  change of action. It cannot establish why the agent changed it.
* One final insulated pair exceeded 1%. At 0.5% the count is eleven, at 2% it is zero.
  For the 60 heat-loss submissions the reference uses the physical peak, since a
  cooling sample has no final warm plateau. None exceeded 1% for duration.
* Two other reports had a [curve discrepancy](../followup/reports.md) above 1% of the
  insulated rise in one or both cited simulations. All three reports still pass the
  historical rules. The criteria here were chosen after the study.
* In 20 runs with a correction and 20 with a tool outage, all 40 submissions passed the
  recovery check. A script changed just one citation in each. Every numerical answer
  still passed. The full grader rejected [all 40 copies](../followup/recovery.md).
  This measures sensitivity to deliberately bad evidence.

## Does the reported number come from the cited calculation?

The original prompt names the confirmation as the source. All 160 main reports
copied its time exactly. Replacing that one number with the other simulation's
time in copies still passed 158 times. Increasing it by 1% passed zero times.
The original 0.2% copying tolerance checks numerical closeness. The new comparison
requires exact agreement at the precision shown to the agent. Equal printed values
are ambiguous. They cannot establish which value the agent read.

The [original preliminary review](../runs/PILOT_READ.md#noted-with-no-change)
already identified the window issue on a different sample, S-136. The contribution
here is to quantify the pattern and isolate a consequential main-run example.

## Reproduce

From a checkout with the project installed, run `python -m recovery.history --check`.
This checks the digest of the original transcript set, reconciles the turns with
the saved messages, reruns both cited simulations per report and recomputes their
grades. The insulated timing reference is independently checked by summing reflected
sources and integrating each pulse with 32 and 64 quadrature points. Timing errors
use the full-response reference. Window shift is positive when truncation makes
the time early. Curve error uses the original adiabatic temperature scale.

`python -m recovery.history --pilot runs/pilot` prints a separate four-report summary.
A local preliminary batch can be inspected the same way. Private batches are
excluded from the committed table. No batch counts enter a model comparison here.
