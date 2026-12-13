# When a smooth curve is still wrong

**Should a simulation tool change the grid, pay for another solve, or withhold its answer?**
I tested these choices on an insulated slab heated by a pulse. An agent needs the time
it takes the other face to warm halfway. A plausible time can conceal a distorted
temperature curve. A perfectly smooth curve can also be wrong.

[Try the local explorer](resolution.html) · [Plan](resolution-plan.md) · [All inputs and errors](resolution.csv) · [Tool](../src/checked_flash/resolution.py) · [Reproduce](#reproduce)

![Among 120 synthetic requests the original solver met the error target 62 times, shape checks 94, a minimum grid 120, and successive grid agreement 95. Agreement withheld 25.](resolution.svg)

**The engineering choice.** For this family of requests, I would let the caller opt
into a minimum of 32 cells. On 120 new inputs it corrected all 26 errors left by a
shape check, using 4.4% more node updates in total. Requiring two grids to agree
also removed those errors but withheld 25 previously accurate answers. A caller
who requires the original mesh can keep the [same-grid tool](README.md#try-the-agent-tool).

## One run to inspect

In [trial-4-7-08](resolution.html#trial-4-7-08), the four-cell solution rose without
any flag. Its maximum error was **12.63%** of the final temperature rise. Repeating
on 32 cells brought that to **0.077%**. That one repair cost 43,296 node updates
instead of 105. The average cost across the suite hides that difference.

From a local [installation](../README.md#quick-start), run the case without an API key.

```bash
python -m checked_flash.resolution < followup/coarse.json
```

The response reports the requested and returned grids, step counts, flags, any
inter-grid gaps and the selected measurement. Choosing `"policy": "agreement"`
asks for a second opinion from a finer grid. Exit 0 returns a result. An invalid
request exits 2. A refusal exits 3 with a reason. Neither error path supplies
a measurement. A tool caller should use only `resolve_flash(...)` or the JSON
interface. The Python research API retains rejected curves for inspection.

## How much did each check buy?

The denominator always includes refusals. A pass requires the largest absolute
temperature error across **every internal output time** to be no more than 1% of
the adiabatic final rise. The [series reference](../src/engevals/series.py)
enters only after each policy decides what to return. Work counts all time steps
times the number of nodes, including discarded solves. It is not wall time.

| 120 new requests | Within tolerance | Returned outside tolerance | Withheld | Million node updates |
|---|---:|---:|---:|---:|
| Requested calculation | 62 | 58 | 0 | 80.826 |
| Check shape on the requested grid | 94 | 26 | 0 | 121.703 |
| Use at least 32 cells and check shape | **120** | 0 | 0 | 127.098 |
| Check shape and require agreement | 95 | 0 | 25 | 189.266 |

**Why the two policies diverged.** The 26 remaining errors came from grids with
fewer than 16 cells. In contrast, 24 of the 25 agreement refusals came from the
largest range. Twenty-one requests hit the cell limit, two the step limit and two
the conservative work reservation. None of these refusals demonstrated an inaccurate
first answer. Check the [outcomes by grid size](resolution.json).

### Two earlier sets

Each cell below reads **accurate / inaccurate / withheld**. The 74 cited calls
are part of the 129. They are never added to that denominator.

| Inputs | Requested | Shape | Minimum | Agreement |
|---|---:|---:|---:|---:|
| 129 eligible archived calls | 104 / 25 / 0 | **129 / 0 / 0** | 129 / 0 / 0 | 61 / 0 / 68 |
| ↳ 74 cited in final reports | 71 / 3 / 0 | **74 / 0 / 0** | 74 / 0 / 0 | 35 / 0 / 39 |
| 87 known stress inputs | 44 / 43 / 0 | 79 / 6 / 2 | **85 / 0 / 2** | 45 / 0 / 42 |

On the archived calls the shape check already returned every result within tolerance
at slightly lower cost than the minimum grid (140.095 vs 140.304 million node
updates). On the 87 stress inputs a grid minimum fixed the six remaining errors,
with work rising from 231.828 to 233.186 million. The two temporal retries at
the step limit remained unavailable. Agreement fixed those same six errors and
withheld 40 previously accurate answers in addition to the existing two refusals.

## What the tool can know before it answers

1. The [shape check](../src/checked_flash/tool.py) looks for a rise beyond the
   plateau or a decline and permits at most one temporal retry per grid. This
   relies on an insulated slab. Real heat loss can make cooling legitimate.
2. **Minimum** starts directly at `max(32, requested cells)`. **Agreement** starts
   at the requested grid and doubles up to three times. Both preserve physical
   times and the initial diffusion number by rescaling the time step with the
   square of cell width.
3. Agreement requires the largest gap between consecutive piecewise-linear
   curves to be at most 1% of the final rise. The tool compares the union of
   both time grids because the gap can reach its maximum at a knot of either
   curve. Agreement alone offers no proof of convergence.
4. Each solve permits 160 cells and 60,000 steps. Each call permits 19,320,000
   node updates. The tool reserves capacity for a full solve and retry before
   admitting another grid, then bills actual work. It may decline a grid that
   would have fit in hindsight.

## Reproduce

```bash
python -m followup.resolution_study --check
python -m pytest followup/test_resolution.py
```

The first command verifies the [plan](resolution-plan.md), replays all 336 inputs
and checks the published files. It reconciles the original and shape outcomes
on both older sets with [the earlier experiment](tool.csv). The 120 new inputs
come from a fixed random seed over five grid ranges, 24 per range. The plan in
`2f87757` preceded the comparison. The choice of 32 cells was informed by
the earlier 12-cell misses. This is a development test on synthetic cases.

**Scope.** These calculations were performed offline. The model never saw a
replacement. The [two original 80/80 grades](../REPORT.md) stand. For actual
model behavior after a correction or outage, see [40 saved reports](recovery.md).
For the effect on what the model cited, see [the 320 cited curves](reports.md).
This test cannot rank agents or establish a general grid requirement.
