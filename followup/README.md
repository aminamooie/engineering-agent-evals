# When a plausible time comes from the wrong curve

[When a smooth curve is still wrong](resolution.md) · [What the model recovered](recovery.md) · [All 160 reports](reports.md) · [Offline explorer](explorer.html) · [Agent tool](#try-the-agent-tool) · [First protocol](protocol.md) · [Second protocol](split-plan.md) · [Reproducible rows](#inspect-the-numbers)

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

**How often did this matter in the final answer?** We checked all 320 simulations
cited across 160 reports. Three exceeded 1% waveform error. A new tool brought the
number of eligible reports with both curves within tolerance from 35/37 to 37/37.
[See both exceptions and compare the cost of retrying each grid or both](reports.md).

## Two decisions at different points

**After a solve**, a plain tool can report an impossible peak or a decline even though stability passed.
[The check](../src/checked_flash/guard.py) sees the same five-significant-digit peak and 41 rise samples as the agent.
It tries one smaller time step when needed, checks again and withholds an answer if the retry fails.
The check is restricted to an insulated slab. A body losing heat may cool legitimately.

**Before a solve**, we can also change how heat moves between neighboring grid points.
The explicit update takes weights `r, 1 − 2r, r`, with `r = α Δt / Δx²`. At r = 0.5 the center gets
zero weight. Apply those weights to the alternating pattern `+1, −1, +1, …`. The pattern
reverses on each update without shrinking. Two half steps multiply it by `(1 − 2r)²`, zero
at that boundary. The source can excite it again, so [the solver](../src/checked_flash/split.py) splits the first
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

## Try the agent tool

The [Python tool](../src/checked_flash/tool.py) ships with the installed package. Its input
file is in the source checkout. From that directory run

```bash
python -m checked_flash < followup/input.json
```

Or use the Python interface in an agent adapter from any directory. The schema omits
`bi` because this tool always simulates an insulated slab. Leave that key out of requests.

```python
from checked_flash import checked_flash, definition

schema = definition()
reply = checked_flash(dict(alpha_m2_s=4.501e-6, thickness_m=0.0027102, pulse_s=0.000185, n_cells=80, t_end_s=1.5))
print(reply["status"], reply["total_steps"])  # recovered 35297
if "result" in reply:
    print(reply["result"]["t_half_s"])  # 0.22656
```

This is a separate, opt-in tool. The historical agents never saw it. It checks the entire
internal rise for the same half-percentage-point violations as the first screen, before
rounding or sampling. On a violation it tries **one** smaller-step solve. If halving every
step would exceed the cap, it tries the split instead. It inspects the replacement too.
Each solve can take at most 60,000 steps. The original and retry both count as work.

The JSON reply contains a `result` only for `unchanged` or `recovered` (exit 0). A refused
replacement (`withheld`, exit 3) or invalid request (`invalid`, exit 2) has a reason and no
curve. A reported time is relative to half the peak **in that window**. Choosing a short
window can distort it. The physical model assumes an insulated slab. Shape alone cannot
establish adequate temporal or spatial resolution.

| Requests | Within 1% before | Within 1% after | Good results retried | Withheld | Bad results returned |
|---|---:|---:|---:|---:|---:|
| 129 recorded | 104 | 129 | 7 | 0 | 0 |
| ↳ 74 cited, included above | 71 | 74 | 6 | 0 | 0 |
| 128 stress | 94 | 124 | 3 | 0 | 4 |
| 96 additional | 64 | 94 | 1 | 0 | 2 |
| 87 new grid | 44 | 79 | 1 | 2 | 6 |

**The cost of reacting.** The tool took 1,740,334 updates on the saved requests, up from
1,420,728. Call 10 used a uniform retry and reached 0.0137% error after 35,297 total updates.
The preventive split in the figure took 11,767 updates and reached 0.0376%. Call 9 needed
the split because the uniform retry would not fit. None of these results changes the scores
of the original agent.

**What the check missed.** The 41 samples and peak missed 11 errors on the new grid.
Using every update cut that to six. All six used 12 cells. For example, the temperature
on `n12-r0.5-w4` rose without violating the rule, but its maximum error reached 2.48%.
Both refusals occurred at 60,000 steps. [See the plan](tool-plan.md) recorded in `baf42db`,
the [440 rows](tool.csv) and the [counts](tool-results.json). The 87 cases were specified
after seeing the first three sets. These sets were chosen to test numerical failure modes.

**Could the tool fix the six remaining errors?** [Let it change the grid](resolution.md)
and all six come within tolerance. The two refusals remain. On 120 new requests
the original solver yielded 62 accurate results. Checking shape raised that to 94.
Adding a minimum grid size raised it to 120. Requiring two grids to agree instead
cut yield to 95. [Inspect each case and the cost of the checks](resolution.html).

Open **`followup/explorer.html`** locally in a browser to step through five examples.
The chart uses [generated data](exhibits.py), with no downloads or model calls. The
full view uses extrema for the original and midranges for the retry. Zoom shows individual
updates at common physical times. Comparison against the series happens after the tool
decides what to return.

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
For code, `checked_flash.guard.guarded` exposes the retry decision and `checked_flash.split.split_step`
returns the entire history. Both are installed. The experiments and their records stay in the checkout.

## Inspect the numbers

* [First experiment](results.json) with [saved calls](saved.csv) and [stress grid](sweep.csv).
* [Four policies](comparison.json) with [saved calls](saved-comparison.csv),
  [stress grid](sweep-comparison.csv) and [additional inputs](additional-comparison.csv).
* In the CSVs, `seq` is a tool call within a saved run. Synthetic cases have one request each.
  Error columns use a fraction of the plateau. A blank error indicates no answer.
  Decisions use unrounded errors. Counts include retries and exclude preflight refusals.
* `--check` regenerates all twenty-eight files in memory and compares their bytes, the twelve
  [front-page figures](front_page.py) included. `--write` is
  an explicit maintenance command that changes only those follow-up outputs. To test with
  developer dependencies installed, run `python -m pytest followup`. The tests check an
  independent grid update, energy conservation, limits, refusal paths and the historical snapshot.

The first protocol is recorded in `05ebbdd` and the second in `3ff7a9f`. Local commit order
documents the development sequence. The inputs and engineering targets were chosen with
knowledge of the original study's failures.
