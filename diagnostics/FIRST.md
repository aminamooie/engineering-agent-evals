# What the first change fixed

The [design](STUDY.md) and policy code were committed locally as `d0bffd9` before generating the new numerical examples. These results describe a fixed script following the first unused suggestion. They do not measure a model. All versions were allowed two changes, with a new observation after each one.

## Replaying the 36 handoffs used in the live study

Each of the 24 faulty calculations could be fixed in one action. On six reservoir cases, the original warning suggested first rebuilding the schedule, then refining the time steps. The first action left all six trajectories unchanged. Refining first worked on both inputs.

| Policy | Adequate final evidence | First change fixed a fault | Total changes | Extra changes |
|---|---:|---:|---:|---:|
| Original | 36/36 | 18/24 | 36 | 6 |
| Reordered | 36/36 | 24/24 | 30 | 6 |
| Reordered with revised cutoffs | 36/36 | 24/24 | 24 | 0 |

These are development examples. Each final computation was checked on both the displayed and unseen inputs. [Path enumeration](retrospective.csv) · [Summary](retrospective.json)

## First independent set of synthetic systems

Of 288 starting calculations, 110 were adequate. All 178 inadequate ones had a valid path in at most two changes. Some needed both changes.

| Policy | Adequate final evidence | First change fixed a fault | Total changes | Extra changes |
|---|---:|---:|---:|---:|
| Original | 279/288 | 82/178 | 327 | 62 |
| Reordered | 279/288 | 103/178 | 306 | 62 |
| Reordered with revised cutoffs | 279/288 | 103/178 | 253 | 9 |

The same nine calculations remained inadequate under every rule. They came from three reservoirs with three versions each. The drawdowns agreed within 0.5%, but a local imbalance persisted. Rebuilding could fix a withdrawal error while leaving a discretization error. No rule suggested the needed refinement. The revised rule also recommended unnecessary extensions on nine already adequate thermal records near the duration threshold.

The numerical implementation compared all four sets of changes for every calculation against independent physics on two grids. Here there was no second input, model or decision limit. The 288 rows are six related variants per physical system. [Path enumeration](validation.csv) · [Summary](validation.json)

The policies are purpose-built for these two laboratory protocols. None can certify that a silent calculation is sound.
