# Why an advice rule confused two different problems

In the workflow experiment, 11 of 12 Opus sessions using the engineering solver rebuilt a well schedule before refining a coarse calculation. Both grids came back unchanged all 11 times. Five of those sessions received no recommendations. This observation motivated a new diagnostic.

Two things can break local conservation in the sampled record. The solver might have taken water out of the wrong cell. Or the saved pressures might be too sparse for the trapezoidal integration of the face volumes to reproduce the balance of the solver's internal steps. A whole-field check can miss both. Rebuilding the schedule can fix the first problem. Smaller time steps can fix the second.

### Compare what each rule would suggest

From the repository root, with the package or its source directory on the Python path, run

```sh
export PYTHONPATH=src:.
python -m diagnostics --example coarse
python -m diagnostics --example misplaced --show-input | python -m diagnostics --stdin
```

The comparison reads the same displayed figures as the agent. For each grid it computes each cell's signed imbalance as a fraction of prescribed production. Let *a* and *b* denote these vectors from the original and finer grids. If the leading discretization error scales with the time step, *a − b* estimates the part on the finer grid due to sampling and *2b − a* estimates the persistent part. At a local imbalance with otherwise acceptable drawdown agreement and field totals, a larger grid-dependent component favors refinement first. See the [derivation and limitations](TREND.md).

These checks are built for the displayed quantities, units and error tolerances in this lab. Two grids cannot establish the convergence order. A recommendation neither certifies the calculation nor replaces an independent physical solution.

### Fixed scripts, separate from model performance

We first tested [order and cutoffs](STUDY.md) on replayed records and 288 additional synthetic calculations. The [first attempt](FIRST.md) left nine reservoir calculations inadequate. They motivated the two-grid diagnostic. The rule, evaluation and seeds were committed as `5543c51` before generating the next set. Every script took the first unused recommendation, rechecked the measurements and made at most two changes.

| Policy on 32 fresh reservoirs × 6 variants | Adequate at finish | Recovered | One change sufficed | All changes | Changes after adequate evidence |
|---|---:|---:|---:|---:|---:|
| Original | 162/192 | 96/126 | 36/126 | 220 | 34 |
| Reordered with revised cutoffs | 162/192 | 96/126 | 56/126 | 166 | 0 |
| Also checked grid dependence | 192/192 | 126/126 | 66/126 | 186 | 0 |

The 30 avoided failures arose in ten reservoirs. Related variants share a physical system. The newer rule performed 20 more changes than the middle policy to finish the missing work. The original rule wasted time on 32 changes that returned identical calculations. The new rule returned none of those. The [earlier 144 reservoir cases](trend-earlier.csv) are development evidence. The [fresh cases](trend-fresh.csv) use disjoint seeds and vary the prescribed withdrawal separately from injection. The [nine unnecessary thermal extensions](FIRST.md) motivated a [separate temperature check](PLATEAU.md). That check uses an extra measurement extracted from the same sampled curves. Under a fixed script it prevented all nine and saved 19 extensions in 192 fresh thermal calculations. It has not been tested on a live agent.

### Reproduce the checks

```sh
python -m diagnostics.recount
python -m diagnostics.independent
python -m diagnostics.validation retrospective
python -m diagnostics.validation validation
python -m diagnostics.transfer earlier
python -m diagnostics.transfer fresh
python -m pytest diagnostics
```

The recount checks paths against attainable outcomes and recomputes the tables. The independent program imports no project modules. It regenerates every fresh case, uses an adaptive DOP853 solution of the cell equations, reconstructs sampled backward Euler trajectories with a separate recurrence and checks all 1,536 grids and 576 policy paths. The last four simulation commands optionally take `--export PATH` to save new copies in a new directory. They make no API calls.
