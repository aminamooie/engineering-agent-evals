# Can an imported well schedule be verified without knowing the true pressure?

The reservoir example in this project moves part of a well's production from one
cell to its neighbor. That error survives a field total. A more demanding question
is whether errors can cancel **even in the cumulative total of each cell**.

## Decision before the additional offline comparison

Take every reservoir record in the development split with the original inputs,
before any disruption. Use the first 128-step grid on all 32 parameter sets.
Regenerate it with each of four schedules, always comparing with the intended
constant well rates.

1. Deliver the schedule as specified.
2. Omit 15% of production throughout.
3. Place 20% of production in the neighboring cell throughout.
4. Start the producer 20% below its scheduled rate for half the time. Make up
   the missing volume by running 20% above its scheduled rate for the second half.

The last schedule requires a time-dependent source in the solver. Record all
intercell transfers and changes in fluid storage. Check against the **intended**
schedule, independently of the source actually used. Keep the same time grid,
storage coefficients, conductances, initial pressures and injection schedule.

Compare four ways to audit the same history. Check the whole field over the full
interval, the field at each step, each cell over the full interval, or each cell
at each step. An error above 0.25% of scheduled production in the corresponding
interval fails. Use the largest absolute residual before combining decisions.
Report each method separately, including false alarms on the unaltered controls.

Also compare each final producer pressure drop with the discrete solution on
the correct schedule. This isolates the effect of the imported rate history
from temporal discretization. Count changed decisions at the existing case limits.
Do not tune the limits to force a reversal.

This is an offline solver experiment. None of its observations enters the
paired agent trial. The new checker should also work on a user-supplied network
without this simulator. It establishes consistency of the supplied volume
history with the supplied schedule. A self-consistent but wrong schedule, the
wrong rock properties or a wrong flux law can still pass.

## Results

The comparison plan above was committed in `d7adfb3` before computing the
[schedule comparison](schedules.py). All four schedules used the same 32 sets
of physical parameters. The unit is a schedule applied to one synthetic reservoir.
These are known changes, so the counts describe sensitivity to these particular
changes. They give no estimate of their frequency in practice.

| Imported schedule | Field total flagged | Field by step | Cells over full run | Cells by step | Pressure limit decision changed |
|---|---:|---:|---:|---:|---:|
| Correct control | 0/32 | 0/32 | 0/32 | 0/32 | 0/32 |
| Left out 15% of withdrawal | 32/32 | 32/32 | 32/32 | 32/32 | 5/32 |
| Took 20% from the next cell | 0/32 | 0/32 | 32/32 | 32/32 | 4/32 |
| Produced less early, more late | 0/32 | 32/32 | 0/32 | 32/32 | 0/32 |

The time shift changed final pressure drop by 1.95% to 6.70%. Every cell ended
with a balanced volume account over the whole interval. No decision changed
under the original limits for those cases. Misplacing a well changed the drop
by −14.33% to −8.02%. All four reversals in that group incorrectly suggested
the well met its pressure limit. [All 128 histories summarized by case](schedules.csv)
· [Counts](schedules.json)

### A decision that changed

The first reversal in the neighboring-cell comparison uses the parameters and
18.502 bar limit of `development-flow-borderline-1`. For this extra experiment
we put one fifth of the withdrawal in cell 6 instead of cell 7. Both field totals
balance. The pressure drop in the producer comes out to **16.626 bar**. That
suggests operation within the limit. The two cells each have a 20% discrepancy
relative to scheduled production, with equal and opposite signs.

Rebuilding the schedule gives **19.047 bar**, above the limit. An independent
continuous-time solution gives **19.075 bar**. This example was selected after
the sweep to illustrate the consequence. It is outside both the 64-case scripted
comparison and the prospective experiment.

Run `python -m engrecovery` to see the diagnostic trigger a recalculation by a
scripted operator. Run `python -m recovery.schedules --check` to reproduce the
sweep. The schedule experiment uses actual computed pressures and face flows.
It never inserts a fake final pressure.

## Check your own volume history

Use `python -m engrecovery balance recovery/balance-example.json`. It intentionally
exits 1. In the first interval cell 1 has two units of unexplained storage. In the
second it loses the same two units. The two cumulative checks pass.

The Python function handles larger fixed networks. Supply **integrated volumes**
in a common unit, with the same order of cells at every step. Convert rates
to volumes using the actual step lengths. Use reservoir volumes consistently.
For a variable-density fluid, use mass throughout or a reference-volume
formulation consistent with the simulator.

```python
from engrecovery import audit_volumes

audit = audit_volumes(
    storage=[[100, 100], [110, 92], [120, 80]],   # before the run, then after each step
    edges=[[0, 1]],                             # oriented from cell 0 toward cell 1
    transfers=[[0], [0]],                       # signed volume across each edge in each step
    scheduled=[[10, -10], [10, -10]],           # trusted wells and boundary flows, inflow positive
    relative=0.0025, absolute=1e-9,
)
print(audit["first_cell_failure"])
```

Indices start at zero in the returned data. Diagrams number the cells from one. A positive residual means excess
storage. At each step, the allowed absolute discrepancy is `absolute` plus
`relative` times the total scheduled withdrawal that step. The cumulative tests
use the same formula with withdrawal summed over time. Steps with no withdrawal
use only the absolute tolerance. Specify a meaningful tolerance for your units.

The checker needs a schedule drawn independently from the simulator's imported
one. If both use the same wrong source, volume accounting alone can agree.
The Python function takes arrays. The CLI takes JSON up to 256 KiB. There is no proprietary simulator or field dataset here.
