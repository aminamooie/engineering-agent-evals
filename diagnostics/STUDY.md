# Which correction should a warning put first?

This is a separate offline extension after viewing the workflow study. The original recommendations, participant records, scores and registered analyses stay fixed. No model or account is consulted here.

The observation motivating the extension occurred on six under-resolved reservoir schedules. A local imbalance can come from inconsistent withdrawal, but it can also result from using trapezoidal integration on a sampled, coarse backward Euler trajectory. Across the 12 sessions using the engineering solver, rebuilding came first 11 times. All 11 rebuilds left both trajectories unchanged. Five of the 11 occurred with no advice. The observations alone cannot attribute these choices to the warning.

## Freeze this design before generating the new outcomes

Use three deterministic policies on the same cases. At each step take the first suggested action that has not already been used. Recompute the recommendations on the new measurement. Stop if no unused action remains or after two changes. This is a test of recommendations under a fixed response rule. It cannot predict how a model will respond.

1. Use the [registered suggestions](../environments/physics.py) in their original order.
2. Keep the same set of suggested actions. When the field balances but the two drawdowns disagree, put refinement ahead of rebuilding. When the temperature rise is smooth but unfinished, put extending the window ahead of refinement. Stabilize an oscillating trace first.
3. Use the second ordering and align balance cutoffs with the stated tolerances, 1% locally and 0.25% field-wide. Replace the 0.995 thermal endpoint heuristic with the 0.99 rule supplied in the diagnostic study. These thresholds can miss problems. A quiet checker never certifies a calculation.

Only the physical inputs and displayed measurement summaries can inform the recommendation. The generator, expected answer, reference physics, task key, mutation and audit stay outside its interface. Independently check the audit on both numerical grids. Score physical adequacy, first change that restores adequacy, changes after adequate evidence, total changes, avoidable failures, and the best attainable outcome in at most two changes. Enumerate all four sets of changes for each system. Keep raw counts, including failures and impossible cases. Publish discrepancies. Use no hypothesis tests or statistical extrapolation.

## Two different records

* **Retrospective.** Check all 36 public main handoffs on their original and hidden inputs. Compare branch choices with the released actions only after reconstructing what each action could have accomplished. These systems were seen when designing the change.
* **New numerical checks.** For each of 24 new synthetic physical systems per discipline, build six versions under the namespace `engineering-advice-validation-v1`. Each of the 288 calculations has two grids. They test numerical adequacy with the same reference thresholds as the workflow study. There is no participant, limit decision or hidden input in this second set. Each system contributes six related records.
  * Reservoir variants are a correct schedule, 0.1% omitted production, production misplaced by 12–27%, coarse integration, both coarse and misplaced, and coarse with 15% omitted. Vary the affected cell across cells 2–6. Use 2, 4, 8 or 16 initial coarse steps in rotation. Sound calculations use 128 steps. Refinement sets the count to 256. The second grid takes twice as many steps in all cases.
  * Thermal variants are a smooth rise, a short window, oscillations, a short oscillatory run, a window near the warning threshold and a window near the timing tolerance. Use 20 spatial cells. Use the same physical pulse and properties within each six-case group. Reference time and waveform determine adequacy, even if a named challenge happens to pass.
  * Fixed parameters, including ratios and generators, are in [validation.py](validation.py). The original simulator is reused. A separate implementation checks the numerical reference on every path. No tuning on the new outcomes is allowed in the reported version.

The problem-specific cutoffs are appropriate only for this laboratory and output contract. Advice can be incomplete even with two consistent grids. A model-level claim would require a new prospective comparison.
