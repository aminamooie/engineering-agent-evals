# Does the cell imbalance shrink as the grid gets finer?

This is a new reservoir-only check prompted by the nine unresolved records in the [first validation](FIRST.md). All earlier results remain unchanged. This additional policy is independent of the live runners.

## Engineering rationale

Let r be the vector of cell volume residuals divided by the prescribed production, keeping the sign of each component. The residual uses the change in storage plus outflow minus inflow. Measurements cover the same duration on grids with twice as many intervals in the check. If the residual at spacing h behaves approximately as a persistent source error b plus a numerical term c h, the two grids give the following estimates.

```text
coarse residual  ≈ b + c h
finer residual   ≈ b + c h / 2
persistent part  ≈ 2 × finer residual − coarse residual
numerical part on the finer grid  ≈ coarse residual − finer residual
```

Use the largest absolute component of each estimated part. The first-order model is motivated by backward Euler. The output is interpolated and its fluxes integrated by the trapezoidal rule. Two grid levels cannot prove an order of convergence. The decomposition can fail outside the asymptotic regime or when errors cancel. It is used only to prioritize a check.

Keep all prior warning cutoffs. At the one ambiguous branch where the total field balances, local balances fail and the two drawdowns agree, prefer refinement when the numerical estimate exceeds the persistent estimate. Otherwise retain the existing priority. Reassess from the new measurements after each intervention. A satisfactory grid check alone cannot establish physical adequacy.

## Fixed evaluation

Use the same script, two-intervention limit, six reservoir versions, sampled physical errors and independent verification as [the first check](STUDY.md). Compare original, revised and residual-based recommendations. No model will be called. A code change is evaluated with its own tests and separate table.

* Reconstruct the 144 earlier reservoir examples. Require identical original and revised baseline rows before reporting on the third policy. These examples motivated the method.
* Separately generate 32 new physical reservoirs in namespace `balance-convergence-validation-v1`. The six versions give 192 calculations. Vary the prescribed withdrawal independently from injection by a factor drawn uniformly from 0.85 to 1.15 and round to four decimals. Cycle the coarse solver count through 2, 4, 8, 12, 16, 20, 24 and 32. This includes non-nested internal and displayed grids. Use the same output sampling for all policies.
* Freeze the procedure and seeds in [transfer.py](transfer.py) before generating these new outcomes. Count all terminal failures, extra changes, unchanged calculations, cases restored by the first change, total changes, recovery and available paths. Each group of six shares a physical system. No significance test or model-performance claim is attached to these synthetic checks.

The thermal advice remains unchanged. Nine unnecessary thermal extensions in the earlier study remain part of that result.
