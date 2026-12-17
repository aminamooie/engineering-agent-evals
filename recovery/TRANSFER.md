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
