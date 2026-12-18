# Can two measurements of the same curve prevent an unnecessary extension?

This separate offline test addresses nine unnecessary extensions on previously seen thermal calculations. It uses no model, agent, decision limit or hidden second input. The live tasks, physical tests and participant transcripts stay fixed. This rule is specific to an insulated slab whose final normalized rise is known to be one. It is inappropriate on a cooling specimen.

### Measurement and intervention

An agent sees the time when the curve first crossed half of its highest observed rise. That target moves when a calculation stops early. The solver also recorded the sampled trajectory. Extract a second time by linear interpolation at a fixed rise of 0.5. This adds one observable per grid and requires no new simulation. The live model did not receive this extra measurement.

Preserve all earlier recommendations except an isolated instruction to extend. Suppress that instruction only if both grids reached the fixed target, the two fixed times agree to 0.5%, and on each grid the time measured from the observed maximum differs from the fixed time by at most 1% of the fixed time. Keep the earlier priorities on any reversal, overshoot or excessive disagreement. Apply the rule again after each change. Each fixed script takes the first unused recommendation up to twice.

The observed timing difference is a proxy for duration bias. It can be wrong if both curves are wrong. Neither a quiet checker nor a successful solver supplies the physical reference. The advice receives only the two sampled arrays and end times. No graded values, system labels, physical coefficients or analytical functions are available to it. The [measurement implementation](plateau.py) is separate from the [validation program](plateau_check.py).

### Evaluation specified before the new runs

1. Reproduce the previous 24 systems with six thermal conditions each. Check the prior policy paths against the archived rows. This is retrospective.
2. Generate 32 new systems using the namespace `two-measured-crossings-01`. Each has six variants with the same physical parameters, namely a long smooth calculation, a short interval, a near-limit time step, both faults, a near-warning interval and a boundary case. The boundary duration in diffusion times is uniform on [0.493, 0.537]. Cycle over 16, 20, 24 and 28 cells. Vary the pulse width and time step as specified in the code.
3. For every variant evaluate the initial calculation, extension alone, refinement alone and both changes. Each has 128 and 256 sampling intervals on its two grids. The calculation grid and sampling grid may differ. Compare the fixed crossings against an independent interpolation. Verify all physical grades with the established modal and reflected-source methods, including history, time, duration, initial state and agreement.
4. Report total changes, extra changes, first repairs, final adequacy, new failures and total internal time steps including the initial computation. Count all paths where a suppressed warning occurred on an inadequate pair, even if the policy did not take that path. Retain unattainable cases. Do not tune the policy after observing the new sample or infer a model effect.

This checks a laboratory-specific numerical warning. There is no significance test. Six related observations on one slab are not six independent physical systems.

### Results after the design commit

The two policies and populations were fixed in local commit `531d552` before either of these numerical replays. All prior policy paths matched. Both scripts achieved adequate final results on every thermal case. The measured rule avoided every previous unnecessary extension on these examples.

| Thermal set | Duration check | Adequate | Unnecessary changes | Changes | Time steps |
|---|---|---:|---:|---:|---:|
| 24 earlier slabs × 6 | Endpoint | 144/144 | 9 | 115 | 1,057,773 |
| 24 earlier slabs × 6 | Two crossings | 144/144 | 0 | 106 | 998,851 |
| 32 fresh slabs × 6 | Endpoint | 192/192 | 19 | 177 | 2,025,458 |
| 32 fresh slabs × 6 | Two crossings | 192/192 | 0 | 158 | 1,851,197 |

On the fresh set, 74 initial traces were adequate. Either script fixed 78 of 118 faults on the first try. The two-crossing rule used 174,261 fewer time steps, a reduction of 8.6%. Counts sum the internal steps on both grids over the initial calculation and all changes. This is a numerical work measure. It does not quantify wall time or API cost.

All 2,688 grids agreed with the separate audit. No suppressed warning appeared on any physically inadequate grid pair, including unchosen paths. The [earlier rows](plateau-earlier.csv) and [fresh rows](plateau-fresh.csv) include each initial measurement, chosen action sequence, step count and both final grades.

### When the warning stays silent

On fresh slab `2683d2b99eb31f7f595b`, stopping at 338.946 ms gives a final normalized rise of 0.98831 on the finer grid. The old cutoff of 0.99 calls for more time. The measured half-peak and half-plateau crossings differ by at most 0.8945% across the two grids. The independently calculated duration bias is 0.8942%. The complete calculation is already adequate.

The [interactive report](../results/index.html#thermalTool) lets you try 62 end times on that same slab. These are illustrative calculations on a known record. They add no observations to the validation set. In the [demonstration](plateau_demo.py) a deliberately altered copy changes every early normalized value `0 < v < 0.32` to `v² / 0.32`. The slope changes before either time is measured. Both crossings and recommendations stay identical. At the initial slider position, the maximum curve error increases from 0.657% to 8.642%. The independent history test catches the edit. This is why an accurate timing check alone cannot certify an engineering conclusion.

### Reproduce without model calls

Run from the repository root with the pinned numerical dependencies. The table checks regenerate both CSVs in memory. The example sends only the sampled grids to the checker.

```sh
export PYTHONPATH=src:.
python -m diagnostics.plateau_check earlier
python -m diagnostics.plateau_check fresh
python -m diagnostics.plateau_check fresh --example 0 | python -m diagnostics.plateau
python -m diagnostics.plateau_demo
python -m pytest diagnostics/test_plateau.py
```
