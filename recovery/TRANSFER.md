# Does the new check help on the archived calculations?

This is a retrospective tool test, written after seeing the flagged reports.
It cannot tell us what a model would have done with a warning. The tool can be
useful even if a particular agent would have fixed the problem unaided.

## Population and comparison

Take all 37 pairs of **explicit, insulated** simulations cited in final submissions.
This is the scope of the existing paired solver. The other 123 pairs use a different
method or lose heat. Include every eligible case, including unproblematic ones.
Use the two fitted inputs from each report. Never feed a grade back to the tool.

1. Replay the original pair.
2. Use the existing paired shape and agreement screen, including its one common
   time-step retry or split when necessary.
3. Add the duration screen. If either final normalized temperature is below 0.995,
   double both durations together and run the same paired solver at the original
   requested resolution. Allow at most two doublings. Preserve physical inputs,
   keep the existing step and cell caps, and withhold if a pair cannot be supported.
   Never return a number from a rejected attempt. Extending a simulation requires
   the caller to opt in to the full-rise target.

An independent evaluator compares **both** calculated curves against the analytical
solution on every solver step. On both grids the timing relative to half the full
rise must be within 1%. The largest temperature deviation must be within 1% of
the plateau. The shift from truncating the reference must be at most 1% and the
pair must agree within 0.5%. A withheld pair cannot count as a successful one.
Report all transitions, including changes to previously sufficient pairs,
the number withheld and the extra numerical steps. Changes are new simulations.
They do not rewrite historical citations or repair a report already submitted.

## What happened on those 37 pairs?

| Tool on the same inputs | Pairs meeting all conditions | Previously adequate pairs recalculated | Total numerical steps |
|---|---:|---:|---:|
| Original | 34 | 0 | 1,061,688 |
| Existing shape and agreement checks | 36 | 6 | 1,269,863 |
| Same checks plus enough time to warm up | 37 | 10 | 1,620,683 |

The existing check recovered two pairs with inaccurate temperature curves.
The duration check recovered one additional pair on sample S-117. Nine pairs
were extended. No previously adequate pair failed and no result was withheld.
The last method used **52.7% more numerical steps** than the original. That
increase includes both successful and discarded work. It is not a wall-time estimate.

The [archived short pair](short-pair.json) ran to 0.6 seconds. The new tool
doubled that to 1.2 seconds. The larger of the two time errors dropped from
1.73% to 0.011%. The separate [duration-only control](HISTORY.md) uses
the end of the experimental record at 1.4787 seconds. Its purpose is to isolate
what happened in the old report. The new tool works without knowing the length
of that experimental record.

The 37 pairs include the examples that prompted this work. They are a regression
test, not a new estimate of general performance. The earlier [harder simulation
sweep](../followup/measurement.md) shows errors a shape screen can miss.

```bash
python -m engrecovery full-rise recovery/short-pair.json
python -m recovery.transfer --check
```

[Every input and outcome by report ID](transfer.csv) · [Summary](transfer.json) ·
[Intervention](../src/engrecovery/flash.py) · [Independent assessment](transfer.py)
