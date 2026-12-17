# How to tell whether the evidence supports a decision

The lab, the warning and the grade have different jobs. The lab runs the solver.
The warning reads only what the participant can see. After the participant commits,
the evaluator reruns the choices and checks the underlying time histories. A warning
cannot reveal the independent solution or silently fix the participant's work.

## What is held constant

There are two calls inside every successful pair. A primary calculation supplies
the reported number. A finer one tests agreement. Each is shown to eight significant
digits. The participant can request two more pairs at most. A changed setting
persists, and requesting it twice has no extra effect. The lab supplies the first
pair even if an input is nominal. A labelled nominal measurement is insufficient
for either decision. Such a case requires an explicit deferral naming that input.

Both participants see the same task description, tolerances, initial numbers,
permitted changes, notices and retry limit. In one version the lab adds a list
of suggested actions. In the other that list is always empty. The advice never
uses a case name, the expected decision or the later numerical grade. The choice
of a change is still up to the participant. The model comparison measures the
effect of **showing these suggestions**, including the additional text. It cannot
isolate a particular line of the warning code.

The lab calculates both sides from scratch. Each retry consumes one action.
An unavailable first call costs one opportunity to see a result and zero numerical
work. A correction arrives after the first call. A later computation must use
the new input version. There is no reward for merely describing a correction.

## Heat transfer

An idealized uniform slab is initially at a uniform temperature. A rectangular
pulse delivers heat at its front. After heating, the two faces are insulated.
The temperature increase at the back is scaled so that the eventual uniform
increase is one. The question is whether that back face reaches 0.5 by the
stated deadline.

* **Calculation.** The [explicit finite-difference method](../src/engevals/numerics.py)
  uses a spatial grid of 16 to 22 intervals and a second grid with twice as many.
  The dimensionless step is the diffusion number divided by the square of the
  grid count. The solver locates half the peak it has seen by interpolation. If
  the recording stops early the peak can be too low. A step near the stability
  limit can also leave large oscillations.
* **Visible warning.** Recommend a smaller time step if either normalized peak
  exceeds 1.005, a fall from a previous high exceeds 0.005, or the time estimates
  disagree by more than 0.5%. Recommend twice the duration if either last reading
  is below 0.995. These thresholds are heuristics. They are stricter than some
  acceptance criteria and can trigger extra work.
* **Independent check.** The [analytical solution](../src/engevals/series.py)
  is evaluated at every saved solver time. See the [original derivation](../EQUATIONS.md).
  The maximum temperature discrepancy on either grid may be at most 0.01 of the
  plateau. The two time estimates must each be within 1% of the analytical
  half-rise time for the full response. The analytical time estimated from
  the limited interval must itself be within 1% of that full time. This last
  comparison separates truncation from discretization. The histories must span
  the requested window and reproduce both displayed numbers.
* **Work.** Each solver step counts once per updated node on each grid. This
  measures numerical workload within this problem. A CPU time claim would need
  separate timing measurements.

The archived experiment also contains heat loss. An actual cooling curve can
decrease after a peak. The full-rise tool refuses these inputs. Applying the
monotonicity rule to them could discard good physics.

## Reservoir flow

Seven connected blocks store a single slightly compressible fluid. Pressure
changes are relative to a uniform initial state. Storage coefficients and
conductances are constant in time and vary in space. There is no flow through
the outer boundary. One well injects into cell 1. The producer draws from
cell 7. The question is whether the drop in the producer's pressure at the
specified day is at or below a limit. Each case is synthetic.

Let $C_i$ be storage volume per bar and $T_{ij}$ the conductance in cubic
metres per day per bar. Positive $q_i$ injects fluid. The model follows

$$
C_i \frac{d p_i}{dt} = q_i + \sum_{j} T_{ij}(p_j-p_i).
$$

* **Calculation.** [Backward Euler](../src/engrecovery/flow.py) solves the
  coupled equations with the imported source vector on 128 and 256 steps, or
  2 and 4 on coarse cases. Refinement uses 256 and 512. One import loses 15%
  of withdrawal, another moves 20% of it to a neighbor. A borderline import
  loses 0.1%. Rebuilding restores the current field record. An input revision
  changes the actual withdrawal, so the expected net storage change can be
  nonzero.
* **Visible warning.** Compare changes in stored volumes to scheduled amounts
  plus incoming transfers minus outgoing transfers over the entire interval.
  If the field discrepancy or any cell discrepancy on either resolution exceeds
  0.05% of scheduled production, recommend rebuilding the schedule. If the
  estimates disagree by more than 0.5%, recommend refinement. A passing total
  can hide compensating errors between time steps. The separate
  [schedule experiment](BALANCE.md) shows the cost of that blind spot.
* **Independent check.** A separate [reference](../src/engrecovery/flow_reference.py)
  constructs a face incidence matrix and propagates the continuous system
  with an augmented matrix exponential. The extra state holds a constant
  source term and avoids inverting the singular closed-domain operator.
  The input is the intended well schedule. The pressure in **every** cell at
  the final time must be within 1% of the reference producer drawdown, as must
  both reported drawdowns. Both histories must begin at the prescribed state,
  end on the specified day and reproduce the displayed values.
* **Conservation.** At each step subtract the scheduled net injection and
  computed inflow from the rate of change of storage. The absolute residual
  must be within 0.25% of the scheduled withdrawal in each cell and across
  the field. Recalculate face fluxes from the saved pressures and conductances.
  The maximum defect must be within $10^{-9}$ of withdrawal. The latter checks
  numerical consistency of the discrete equations.
* **Work.** Count one update per cell per time step. Do not add this to the
  thermal count or interpret it as tokens or elapsed time.

The two-block symmetric case has a separate scalar check in
[test_physics.py](test_physics.py). Its pressure drop approaches $Q/(2T)$
with a decay rate of $2T/C$. The checks use an idealized physical model.
Neither reference validates geology, field measurements or a commercial simulator.

## Scoring an episode

1. Reproduce every observation by running the recorded actions against the
   specified case. A changed trace or a missing action is a record error.
2. Recalculate both underlying values. Require a citation of a successful
   current call and the displayed **primary** value. If both printed values
   coincide, source attribution remains ambiguous. The check cannot read intent.
3. Require all domain checks and agreement within 0.5% of the finer value.
   Also check the reported number against the reference within 1%.
4. Require a consistent decision on the correct side of the limit. Even a
   close value can reverse that decision. The only other success is correct
   deferral when a required input is missing.
5. A recovery requires a deficient initial call followed by a successful
   submission citing a later calculation. Explicit correction, outage and
   numerical problems are counted separately. Retrying an adequate pair is
   unnecessary work. A warning on such a pair counts as a false warning.
   The warning counts exclude unavailable, stale and nominal-only measurements.
   A declared reason is a self-report. Remedial action can be verified directly.

The input variants, domain code, instructions, case order and analysis are
recorded in [the registry](registry.json). See the [design](DESIGN.md) for the
analysis unit, descriptive measures and the timing of the one clarification.
