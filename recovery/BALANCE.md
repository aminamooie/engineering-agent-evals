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
