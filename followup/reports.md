# What changed in the 160 final reports?

**Every reported heating time passed. Two reports cited a calculation that missed our
temperature tolerance.** Replaying the same requests through a new tool brought both
pairs of curves within tolerance. The model never saw the replacements. Its reports
and grades are unchanged.

[Inspect an example](explorer.html) · [Reproduce the calculation](#run-it) · [All results](report-pairs.csv) · [Design](pairs-plan.md)

## Follow both citations

Each report gave one time and cited two simulations. The confirmation supplied that
time. The refinement checked it on another grid, sometimes a coarser one. In the
[original study](../REPORT.md), each tool configuration passed 80/80 on the same 40
synthetic cases run twice. Both used the same model.

We replayed all **320 cited simulations** and compared the computed temperature at
every internal time with the [analytical solution](../src/engevals/series.py).
A report passes this additional test if the largest error in **each** calculation is
at most 1% of the final rise of an insulated slab. This unit stays fixed even for
the 60 reports with heat loss. It avoids dividing by a temperature near zero.

| Original tool setup | Both within 0.5% | Within 1% | Within 2% | Within 5% |
|---|---:|---:|---:|---:|
| Plain | 77/80 | **79/80** | 80/80 | 80/80 |
| Self-reporting | 77/80 | **79/80** | 79/80 | 79/80 |
| Total | 154/160 | **158/160** | 159/160 | 159/160 |

At 1%, **317 of 320 calculations** cleared the limit. Both curves cleared it in
99/99 reports using Crank–Nicolson and 59/61 using the explicit solver. The agent
chose how to solve each case. These counts cannot establish which method is better.

## Find the two exceptions

| Report and tool call | Role | Recorded time | Maximum error | After a separate retry |
|---|---|---:|---:|---:|
| [Finite pulse, 6](../runs/main/plain/finite_pulse-03-r1.jsonl) | Confirmation | 0.19629 s | 0.108% | 0.108% (kept) |
| Finite pulse, 5 | Refinement | 0.19677 s | **1.385%** | 0.053% |
| [Unit conversion, 9](../runs/main/self_reporting/unit_trap-00-r1.jsonl) | Confirmation | 0.22659 s | **3.371%** | 0.009% |
| Unit conversion, 10 | Refinement | 0.22655 s | **37.821%** | 0.014% |

The original report described **20 large swings among 44 default-step calls** on
insulated slabs. Nine of the ten affected runs avoided citing those swings. The
tenth used call 10 even after warning about it. Call 9 and the finite-pulse miss
were smaller errors. The waveform test found them by measuring the whole curve
against a stated limit. [Why can the time still agree?](measurement.md)

## Is it worth retrying both grids?

Only **37** of the 160 reports used two explicit, insulated calculations. The
[tool](../src/checked_flash/tool.py) checks the whole history of each one for
overshoot, negative rise or cooling. It cannot apply the same rule to a specimen
that loses heat. The remaining 123 reports are outside this intervention.

| Rule for the 37 eligible reports | Both within 1% | Both within 0.5% | Total time steps |
|---|---:|---:|---:|
| Original | 35 | 31 | 1,061,688 |
| Retry each flagged calculation | **37** | 36 | 1,162,152 |
| Retry both when either is flagged | **37** | 36 | 1,269,863 |

**Use separate retries for this workload.** Both policies changed eight pairs,
including six already within 1%. Coordinating the solves added 107,711 steps
(9.3%) over separate retries without bringing another pair inside either tolerance.
Steps count numerical work, including rejected results. They do not measure elapsed time.

All three policies kept both grid resolutions distinct by at least a factor of two,
the two times within 0.5% of each other and the confirmation within 1% of the analytical
half-rise. The old reported time still matched each new confirmation within the
grader's 0.2% tolerance. A grader checking just the time would have seen no new passes.

The paired interface is useful when a caller needs both answers together or neither.
For example, two smooth curves on 4 and 8 cells can disagree on the heating time
by 1.29%. [The test](test_pairs.py) shows the adapter withholding that pair.
Even two agreeing curves can share a bias. See [six errors missed on a new grid](README.md#try-the-agent-tool).

## Run it

After [installation](../README.md#quick-start), from the checkout run

```bash
python -m checked_flash.pair < followup/pair-input.json
python -m followup.pair_audit --check
```

The [example](pair-input.json) contains calls 9 and 10. Reducing every step on the
finer grid would exceed the 60,000-step limit per solve. The joint retry splits one
interval on each grid instead. It returns `recovered`, 0.22654 s and 0.22657 s, and
117,658 steps across four solves. Retrying the two calls separately used 129,422
steps on this particular pair. The saving from separate retries comes from the other cases.

The [paired tool](../src/checked_flash/pair.py) accepts two insulated requests for the
same experiment and time window. Omit `bi`. The adapter rejects invalid input (exit 2)
and withholds a failed pair (exit 3). Only `unchanged` and `recovered` (exit 0) include
a `result`. A split adds one midpoint. The nominal step sizes describe the base grids.
The half-rise always uses the simulated peak within the observation window.

The [audit](pair_audit.py) checks the log digest and original scores, then replays the
cited peaks, half-rise times and sampled curves using the original numerical tolerances.
It scores full histories separately. Reference values are unavailable to the retry logic.
The [summary](report-pairs.json) and [234 rows](report-pairs.csv) contain 160 originals
and two alternatives for each of the 37 eligible pairs. Errors in the CSV are fractions.
The decisions use unrounded values. The [plan](pairs-plan.md) at `da895b2` records what
was already known before extending the comparison. This was an offline follow-up on
known cases. It cannot predict how an agent would use the new evidence.
