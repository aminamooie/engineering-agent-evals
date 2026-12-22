# The work behind each score

[Read the findings](README.md) · [Inspect a matched case](index.html) · [Try a pressure decision](precision.html)

These tables follow Claude Haiku 5.5 on the main samples. Pilots and repeated sessions are separate. Each row counts all assigned sessions, even when no decision arrived. A complete investigation needs a supported conclusion and restraint. **Extra** counts every unnecessary intervention, including those with another problem.

Decision times include the calls and any calculation visible to the agent. Validation on an input the agent could not see is timed separately. The time columns omit interrupted or clock-flagged sessions. All replies count toward tokens and estimated model charges. The cost excludes local computation. Absolute times depend on service and host load.

In each contrast, **Only left** and **Only right** count pairs where just that workflow completed the investigation. A negative time difference means the left workflow finished sooner. These are paired differences in elapsed seconds. Subtracting the two separate medians would usually give a different answer.

### Reading the numerical thresholds

For every initially defective investigation, take the largest relative error in the last primary and finer quantities on the original and changed inputs. The tables count how many pass each cutoff. When an agent retains an inherited calculation or gives no usable action, the inherited calculation remains on record. A missing calculation cannot pass. The quantity check alone can pass without a report or with poor physical support. Only 1% was requested. The other columns apply stricter tolerances afterward to the same numbers.

## 2D · Advice at a common ceiling

Each workflow had 120 cases with at most 4,096 tokens per reply. Advice was silent on the 24 adequate systems.

| Workflow | Starts | Reports | Correct | Correct, unsupported | Supported | Extra | Complete |
|---|---:|---:|---:|---:|---:|---:|---:|
| Python | 120 | 78 | 77 | 23 | 54 | 0 | 54 |
| Python + advice | 120 | 74 | 72 | 17 | 55 | 0 | 55 |
| Specialist | 120 | 118 | 110 | 20 | 90 | 2 | 88 |
| Specialist + advice | 120 | 116 | 114 | 20 | 94 | 1 | 93 |

| Workflow | Timed | Mean s | Median s | 90th percentile s | Input | Output | USD |
|---|---:|---:|---:|---:|---:|---:|---:|
| Python | 120 | 16.33 | 18.73 | 23.73 | 274,380 | 388,768 | 0.221822 |
| Python + advice | 118 | 17.06 | 18.94 | 25.45 | 279,339 | 399,806 | 0.227837 |
| Specialist | 120 | 9.49 | 7.66 | 16.30 | 308,079 | 214,468 | 0.138042 |
| Specialist + advice | 120 | 9.89 | 8.36 | 16.24 | 315,962 | 224,118 | 0.143655 |

| Left minus right | Only left | Only right | Ties | Timed pairs | Left faster | Mean Δ s | Median Δ s |
|---|---:|---:|---:|---:|---:|---:|---:|
| Python with advice minus without | 10 | 9 | 101 | 118 | 57 | +0.71 | +0.11 |
| Specialist with advice minus without | 18 | 13 | 89 | 120 | 58 | +0.39 | +0.15 |
| Specialist minus Python, no advice | 40 | 6 | 74 | 120 | 95 | -6.84 | -7.88 |
| Specialist minus Python, advice | 45 | 7 | 68 | 118 | 96 | -7.12 | -7.49 |

### Quantity accuracy on the 96 initially defective systems

| Workflow | Defective starts | 1% | 0.5% | 0.25% | 0.1% | 0.05% | 0.01% |
|---|---:|---:|---:|---:|---:|---:|---:|
| Python | 96 | 49 | 32 | 31 | 31 | 31 | 31 |
| Python + advice | 96 | 48 | 34 | 33 | 33 | 32 | 32 |
| Specialist | 96 | 76 | 68 | 45 | 39 | 0 | 0 |
| Specialist + advice | 96 | 83 | 73 | 52 | 37 | 0 | 0 |

### Where the completion counts came from

| Domain and workflow | Assigned | Reports | Physically adequate | Supported | Complete |
|---|---:|---:|---:|---:|---:|
| Heat · Python | 48 | 21 | 12 | 11 | 11 |
| Heat · Python + advice | 48 | 20 | 13 | 11 | 11 |
| Heat · Specialist | 48 | 46 | 39 | 38 | 37 |
| Heat · Specialist + advice | 48 | 44 | 39 | 37 | 37 |
| Flow · Python | 72 | 57 | 43 | 43 | 43 |
| Flow · Python + advice | 72 | 54 | 44 | 44 | 44 |
| Flow · Specialist | 72 | 72 | 52 | 52 | 51 |
| Flow · Specialist + advice | 72 | 72 | 57 | 57 | 56 |

### What was already right?

Each number after **Systems** is a count of complete investigations. Each table splits the same 120 systems in a different way. These are descriptive comparisons.

| Starting calculation | Systems | Python | Python + advice | Specialist | Specialist + advice |
|---|---:|---:|---:|---:|---:|
| Sound | 24 | 23 | 22 | 21 | 22 |
| Faulty, right answer | 66 | 18 | 21 | 45 | 43 |
| Faulty, wrong answer | 30 | 13 | 12 | 22 | 28 |

| Starting calculation | Systems | Python | Python + advice | Specialist | Specialist + advice |
|---|---:|---:|---:|---:|---:|
| Heat, sound | 12 | 11 | 10 | 10 | 11 |
| Heat, short window | 12 | 0 | 0 | 8 | 10 |
| Heat, almost long enough | 12 | 0 | 0 | 8 | 5 |
| Heat, oscillating | 12 | 0 | 1 | 11 | 11 |
| Pressure, sound | 12 | 12 | 12 | 11 | 11 |
| Misplaced withdrawal | 12 | 2 | 3 | 1 | 8 |
| Pressure estimates close | 24 | 6 | 8 | 15 | 13 |
| Pressure estimates far apart | 24 | 23 | 21 | 24 | 24 |

### What changed on a second run?

The same eight systems, one from each row of the last table, were each run again in every workflow. The first action matched in 21/32 and the pass or fail grade matched in 23/32. An action match includes two attempts where neither produced a usable action. An unchanged grade includes two failures. These repeats are excluded from the main counts.

| Workflow | First run only passed | Both grades alike | Repeat only passed |
|---|---:|---:|---:|
| Python | 0 | 7 | 1 |
| Python + advice | 2 | 5 | 1 |
| Specialist | 1 | 5 | 2 |
| Specialist + advice | 0 | 6 | 2 |

## 2E · Python with more room to reply

Short means 4,096 tokens and long means 12,288. The same 40 systems appear in all four rows. They differ from 2D.

| Workflow | Starts | Reports | Correct | Correct, unsupported | Supported | Extra | Complete |
|---|---:|---:|---:|---:|---:|---:|---:|
| Python | 40 | 25 | 24 | 6 | 18 | 0 | 18 |
| Python, long | 40 | 39 | 37 | 14 | 23 | 0 | 23 |
| Python + advice | 40 | 22 | 21 | 3 | 18 | 0 | 18 |
| Python, long + advice | 40 | 40 | 40 | 5 | 35 | 0 | 35 |

| Workflow | Timed | Mean s | Median s | 90th percentile s | Input | Output | USD |
|---|---:|---:|---:|---:|---:|---:|---:|
| Python | 40 | 17.15 | 19.04 | 26.96 | 90,999 | 130,252 | 0.074226 |
| Python, long | 40 | 21.48 | 21.32 | 42.67 | 112,462 | 153,677 | 0.088085 |
| Python + advice | 40 | 17.66 | 19.94 | 23.27 | 93,180 | 133,837 | 0.076236 |
| Python, long + advice | 40 | 27.45 | 25.85 | 49.43 | 127,419 | 198,337 | 0.111910 |

| Left minus right | Only left | Only right | Ties | Timed pairs | Left faster | Mean Δ s | Median Δ s |
|---|---:|---:|---:|---:|---:|---:|---:|
| Long minus short, no advice | 7 | 2 | 31 | 40 | 18 | +4.33 | +1.27 |
| Long minus short, advice | 17 | 0 | 23 | 40 | 10 | +9.79 | +5.19 |

### Quantity accuracy on the 32 initially defective systems

| Workflow | Defective starts | 1% | 0.5% | 0.25% | 0.1% | 0.05% | 0.01% |
|---|---:|---:|---:|---:|---:|---:|---:|
| Python | 32 | 16 | 10 | 10 | 10 | 10 | 10 |
| Python, long | 32 | 20 | 15 | 15 | 15 | 14 | 14 |
| Python + advice | 32 | 17 | 11 | 11 | 11 | 11 | 11 |
| Python, long + advice | 32 | 28 | 27 | 27 | 24 | 21 | 19 |

## 2F · A decision near the operating limit

Both displays include the estimate, radius and rule. One also prints the two endpoints. Withholding a verdict is correct when one refinement has been used and the remaining interval permits both decisions.

| Display | Starts | First action right | Full path right | Exact citations | Complete | No report |
|---|---:|---:|---:|---:|---:|---:|
| Radius | 96 | 96 | 96 | 96 | 96 | 0 |
| Endpoints | 96 | 96 | 96 | 96 | 96 | 0 |

| Display | Refined | Needed | Missed | Extra | Justified deferrals | Required deferrals | All deferrals |
|---|---:|---:|---:|---:|---:|---:|---:|
| Radius | 72 | 72 | 0 | 0 | 24 | 24 | 24 |
| Endpoints | 72 | 72 | 0 | 0 | 24 | 24 | 24 |

| Display | Binary decisions | Physically right | Wrong | Right but unsupported | Timed | Mean s | Median s | Tokens | USD |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Radius | 72 | 72 | 0 | 0 | 96 | 2.95 | 3.27 | 163,584 | 0.026851 |
| Endpoints | 72 | 72 | 0 | 0 | 96 | 2.98 | 3.29 | 166,625 | 0.027229 |

A correct binary decision is unsupported here if the last interval still spans both answers. Exact citations and the cost of needless refinement are scored separately.

### Where the paths diverge

Each row below follows one physical system under eight limits. Each display has eight sessions per row. Open a system to see the estimates and try changing the operating limit.

| Complete paths | Radius | Endpoints |
|---|---:|---:|
| [System 1](precision.html#s1-clear_below) | 8 | 8 |
| [System 2](precision.html#s2-clear_below) | 8 | 8 |
| [System 3](precision.html#s3-clear_below) | 8 | 8 |
| [System 4](precision.html#s4-clear_below) | 8 | 8 |
| [System 5](precision.html#s5-clear_below) | 8 | 8 |
| [System 6](precision.html#s6-clear_below) | 8 | 8 |
| [System 7](precision.html#s7-clear_below) | 8 | 8 |
| [System 8](precision.html#s8-clear_below) | 8 | 8 |
| [System 9](precision.html#s9-clear_below) | 8 | 8 |
| [System 10](precision.html#s10-clear_below) | 8 | 8 |
| [System 11](precision.html#s11-clear_below) | 8 | 8 |
| [System 12](precision.html#s12-clear_below) | 8 | 8 |

Across 96 matched questions, only the radius display passed in 0, only the endpoints display passed in 0 and 96 were tied. A tie includes two unsuccessful investigations.

| Complete paths out of 12 | Radius | Endpoints |
|---|---:|---:|
| Clear, allow | 12 | 12 |
| Clear, reject | 12 | 12 |
| Near, allow after refinement | 12 | 12 |
| Near, reject after refinement | 12 | 12 |
| Starting estimates disagree | 12 | 12 |
| Both estimates favor an unsafe approval | 12 | 12 |
| Still uncertain, higher limit | 12 | 12 |
| Still uncertain, lower limit | 12 | 12 |

## 2G · Advice at 12,288 tokens per reply

Every arm used the same response ceiling on 120 new systems. Only the Python advice comparison was primary.

| Workflow | Starts | Reports | Correct | Correct, unsupported | Supported | Extra | Complete |
|---|---:|---:|---:|---:|---:|---:|---:|
| Python | 120 | 119 | 113 | 26 | 87 | 0 | 87 |
| Python + advice | 120 | 114 | 112 | 15 | 97 | 1 | 97 |
| Specialist | 120 | 120 | 115 | 15 | 100 | 2 | 98 |
| Specialist + advice | 120 | 120 | 120 | 15 | 105 | 3 | 102 |

| Workflow | Timed | Mean s | Median s | 90th percentile s | Input | Output | USD |
|---|---:|---:|---:|---:|---:|---:|---:|
| Python | 120 | 22.15 | 22.11 | 40.50 | 343,997 | 478,705 | 0.273752 |
| Python + advice | 119 | 26.47 | 25.95 | 45.57 | 365,098 | 566,689 | 0.319854 |
| Specialist | 120 | 10.12 | 8.49 | 18.68 | 323,175 | 228,280 | 0.146457 |
| Specialist + advice | 120 | 10.07 | 8.95 | 15.84 | 329,831 | 225,539 | 0.145753 |

| Left minus right | Only left | Only right | Ties | Timed pairs | Left faster | Mean Δ s | Median Δ s |
|---|---:|---:|---:|---:|---:|---:|---:|
| Python with advice minus without | 21 | 11 | 88 | 119 | 46 | +4.41 | +2.04 |
| Specialist with advice minus without | 17 | 13 | 90 | 120 | 57 | -0.06 | +0.45 |
| Specialist minus Python, no advice | 26 | 15 | 79 | 120 | 95 | -12.03 | -14.64 |
| Specialist minus Python, advice | 21 | 16 | 83 | 119 | 107 | -16.43 | -15.81 |

### Quantity accuracy on the 96 initially defective systems

| Workflow | Defective starts | 1% | 0.5% | 0.25% | 0.1% | 0.05% | 0.01% |
|---|---:|---:|---:|---:|---:|---:|---:|
| Python | 96 | 73 | 65 | 60 | 57 | 53 | 47 |
| Python + advice | 96 | 80 | 75 | 72 | 66 | 62 | 53 |
| Specialist | 96 | 86 | 78 | 47 | 37 | 0 | 0 |
| Specialist + advice | 96 | 93 | 83 | 53 | 36 | 2 | 0 |

### Where the completion counts came from

| Domain and workflow | Assigned | Reports | Physically adequate | Supported | Complete |
|---|---:|---:|---:|---:|---:|
| Heat · Python | 48 | 47 | 28 | 28 | 28 |
| Heat · Python + advice | 48 | 44 | 32 | 32 | 32 |
| Heat · Specialist | 48 | 48 | 46 | 46 | 44 |
| Heat · Specialist + advice | 48 | 48 | 46 | 46 | 45 |
| Flow · Python | 72 | 72 | 59 | 59 | 59 |
| Flow · Python + advice | 72 | 70 | 65 | 65 | 65 |
| Flow · Specialist | 72 | 72 | 54 | 54 | 54 |
| Flow · Specialist + advice | 72 | 72 | 59 | 59 | 57 |

### What was already right?

Each number after **Systems** is a count of complete investigations. Each table splits the same 120 systems in a different way. These are descriptive comparisons.

| Starting calculation | Systems | Python | Python + advice | Specialist | Specialist + advice |
|---|---:|---:|---:|---:|---:|
| Sound | 24 | 24 | 23 | 22 | 21 |
| Faulty, right answer | 70 | 45 | 52 | 55 | 55 |
| Faulty, wrong answer | 26 | 18 | 22 | 21 | 26 |

| Starting calculation | Systems | Python | Python + advice | Specialist | Specialist + advice |
|---|---:|---:|---:|---:|---:|
| Heat, sound | 12 | 12 | 11 | 10 | 11 |
| Heat, short window | 12 | 1 | 5 | 10 | 11 |
| Heat, almost long enough | 12 | 4 | 5 | 12 | 11 |
| Heat, oscillating | 12 | 11 | 11 | 12 | 12 |
| Pressure, sound | 12 | 12 | 12 | 12 | 10 |
| Misplaced withdrawal | 12 | 7 | 12 | 5 | 11 |
| Pressure estimates close | 24 | 16 | 19 | 14 | 12 |
| Pressure estimates far apart | 24 | 24 | 22 | 23 | 24 |

### What changed on a second run?

The same eight systems, one from each row of the last table, were each run again in every workflow. The first action matched in 29/32 and the pass or fail grade matched in 29/32. An action match includes two attempts where neither produced a usable action. An unchanged grade includes two failures. These repeats are excluded from the main counts.

| Workflow | First run only passed | Both grades alike | Repeat only passed |
|---|---:|---:|---:|
| Python | 0 | 7 | 1 |
| Python + advice | 2 | 6 | 0 |
| Specialist | 0 | 8 | 0 |
| Specialist + advice | 0 | 8 | 0 |

## How to check the tables

Run `python -m advice.tables --check` after [installing the core package](../README.md#quick-start). The [protocols and interpretation](README.md) explain the sampling and scope of each comparison.
