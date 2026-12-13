# When a plausible time comes from the wrong curve

[Quick start](../README.md#quick-start) · [First protocol](protocol.md) · [Second protocol](split-plan.md) · [Reproducible rows](#inspect-the-numbers)

In a flash experiment a brief pulse heats one side of a slab. The time it takes the far side
to warm halfway helps estimate thermal diffusivity. A synthetic sample lets us compare the
whole temperature history with a series solution.

In [one recorded run](../runs/main/self_reporting/unit_trap-00-r1.jsonl) the model warned
that its curves oscillated but still used the half-rise. Its 80-cell calculation reached
half of **its own peak** at 0.22655 s. A new solve reaches it at 0.22657 s. The old peak was
1.378 times the physical plateau. The error in the peak also raised the target for the
half-rise, so a nearly unchanged time could hide a large error in temperature.

![Envelope of the oscillations, with the new solution](waveform.svg)

The orange band uses the full internal history. Each bin shows the minimum through maximum.
The line connects the midranges of the new solution. The score uses all steps before binning.
The illustration here uses call 10 in `unit_trap-00-r1`. Figure 8 of the [original report](../REPORT.md)
shows a different example where the model did choose a smaller step.

## Two decisions at different points

**After a solve**, a plain tool can report an impossible peak or a decline even though stability passed.
[The check](guard.py) sees the same five-significant-digit peak and 41 rise samples as the agent.
It tries one smaller time step when needed, checks again and withholds an answer if the retry fails.
The check is restricted to an insulated slab. A body losing heat may cool legitimately.

**Before a solve**, we can also change how heat moves between neighboring grid points.
The explicit update takes weights `r, 1 − 2r, r`, with `r = α Δt / Δx²`. At r = 0.5 the center gets
zero weight. Apply those weights to the alternating pattern `+1, −1, +1, …`. The pattern
reverses on each update without shrinking. Two half steps multiply it by `(1 − 2r)²`, zero
at that boundary. The source can excite it again, so [the solver](split.py) splits the first
full step **after** the pulse when r exceeds 0.25. This costs one extra update. The other
time intervals and spatial grid are unchanged. That argument concerns a specific mode.
Other errors remain possible.

## Which approach worked?

A usable solve has maximum absolute error at most 1% of the plateau against the
[series solution](../src/engevals/series.py) at every internal time, including the new midpoint.
We chose that tolerance for this follow-up. Missing output counts against the denominator.
The score and analytical solution are unavailable to the intervention logic.

| Input set | Original | Check, then retry | Half step throughout | Split once if needed |
|---|---:|---:|---:|---:|
| 129 saved calls | 104 | 128 | 119 | **129** |
| 74 of those cited in final reports | 71 | 73 | 64 | **74** |
| 128 stress cases | 94 | 121 | **128** | 126 |
| 96 additional inputs | 64 | 94 | **96** | 94 |

**The tradeoff is visible on all 96 additional inputs.** Halving every step reached the
tolerance on all 96 with 846,036 updates. The single split reached it on 94 with 423,118
updates, just 80 more than the original. One update has different costs at different grid sizes.
These are counts of numerical updates. No hardware speedup was measured.

**Why did uniform halving fare worse on the saved calls?** The tool refuses a solve above
60,000 steps. Ten would have exceeded it. Of the ten, nine had already been usable at
the original step. The step totals include no work for a preflight rejection.
The single split took 1,420,830 steps across the saved calls, up from 1,420,728.
It brought all 25 out-of-tolerance calls inside the limit, including three cited calls.
Nine of the ten original reports with large oscillations had already avoided citing the
offending curves. Improving a discarded trial need not improve a finished answer.

**Where did the methods fail?** Of 27 alerts on saved calls, two concerned already usable
curves. One flagged 160-cell solve could not retry within the budget. Among the 128 stress
cases the output check missed seven errors, all on 16-cell grids. The split still missed the
tolerance twice on that grid. Its two misses among the 96 additional cases were both on
12-cell grids (rows `additional-03` and `additional-74`). Finer temporal resolution
won on these cases. The [full comparison](comparison.json) includes losses and refusals.

### What was compared

Of 178 attempted explicit calls, one failed and 48 successful calls had heat loss.
All 129 remaining calls appear here. They include exploratory work and repeated inputs.
The cited row overlaps that group. The stress grid crosses four cell counts, four step
sizes and eight pulse widths. We specified the second approach after seeing the retry
results, before running it on the [additional seeded inputs](split-plan.md). The same slab
model underlies both solver and reference. These are tests of numerical methods, with no
new language model calls, real specimens or change to the registered study.

## Use the solver

Run from the repository root after [installation](../README.md#quick-start).

```bash
python -m followup
python -m followup --simulate followup/input.json
python -m followup --check
```

The example command replays the two cited calls and prints their errors. In the report
the 160-cell call is labeled confirmation and the 80-cell call refinement. The solver
command accepts [JSON](input.json) using the explicit simulator's SI units, with `bi` absent or
zero. Set `dt_s` to choose the base step or omit it to use the explicit limit. The solver
returns a JSON curve with times in seconds. Invalid inputs and impossible budgets return 2.
For code, `followup.guard.guarded` exposes the retry decision and `followup.split.split_step`
returns the entire history. These modules run from the source checkout.

## Inspect the numbers

* [First experiment](results.json) with [saved calls](saved.csv) and [stress grid](sweep.csv).
* [Four policies](comparison.json) with [saved calls](saved-comparison.csv),
  [stress grid](sweep-comparison.csv) and [additional inputs](additional-comparison.csv).
* In the CSVs, `seq` is a tool call within a saved run. Synthetic cases have one request each.
  Error columns use a fraction of the plateau. A blank error indicates no answer.
  Decisions use unrounded errors. Counts include retries and exclude preflight refusals.
* `--check` regenerates all eight files in memory and compares their bytes. `--write` is
  an explicit maintenance command that changes only those follow-up outputs. To test with
  developer dependencies installed, run `python -m pytest followup`. The tests check an
  independent grid update, energy conservation, limits, refusal paths and the historical snapshot.

The first protocol is recorded in `05ebbdd` and the second in `3ff7a9f`. Local commit order
documents the development sequence. The inputs and engineering targets were chosen with
knowledge of the original study's failures.
