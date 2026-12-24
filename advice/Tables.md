# Detailed tables for the Haiku studies

[About these studies](README.md) · [Glossary](../docs/glossary.md) · [Interactive pages](../lab/README.md)

These tables cover the main sessions of the four studies with Claude Haiku 5.5. Every session counts, including those that ended without a report. Pilot sessions are left out.

## How to read the tables

**Grades.** An answer is *correct* if it agrees with the reference. It is *supported* if the calculation behind it also passes every accuracy check and the report cites it exactly. A session is *complete* if its answer is supported and the agent did not replace a sound calculation. *Unneeded repairs* counts every replacement of a sound calculation, whether or not the rest of the session succeeded.

**Times and costs.** The time runs from the first request to the final answer and includes the calculations that the agent saw. It leaves out the check on the second problem, which the agent never saw. Interrupted sessions have no time. The cost is the estimated charge for all replies, without local computing. Times also depend on how busy the service and my computer were.

**Pairs.** Each problem was solved in every workflow, so two workflows can be compared problem by problem. A negative time difference means that the first one was faster. The median of the differences is not the difference of the two medians.

**Accuracy.** These tables cover the sessions that began with a faulty calculation. Each session has four values, two resolutions on the problem itself and two on the second problem, and the largest of their errors decides. If the agent kept the starting calculation or took no usable action, the starting calculation counts. A missing calculation counts as a failure. The studies asked for 1%. I applied the stricter limits afterward.

## Study 2D: advice with short replies

Each workflow has 120 sessions with up to 4,096 tokens per reply. On the 24 sound calculations the list of suggestions was empty.

| Workflow | Sessions | Reports | Correct | Correct, not supported | Supported | Unneeded repairs | Complete |
|---|---:|---:|---:|---:|---:|---:|---:|
| Python | 120 | 78 | 77 | 23 | 54 | 0 | 54 |
| Python with advice | 120 | 74 | 72 | 17 | 55 | 0 | 55 |
| Tools | 120 | 118 | 110 | 20 | 90 | 2 | 88 |
| Tools with advice | 120 | 116 | 114 | 20 | 94 | 1 | 93 |

| Workflow | Timed sessions | Mean (s) | Median (s) | 90th percentile (s) | Input tokens | Output tokens | Cost (USD) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Python | 120 | 16.33 | 18.73 | 23.73 | 274,380 | 388,768 | 0.221822 |
| Python with advice | 118 | 17.06 | 18.94 | 25.45 | 279,339 | 399,806 | 0.227837 |
| Tools | 120 | 9.49 | 7.66 | 16.30 | 308,079 | 214,468 | 0.138042 |
| Tools with advice | 120 | 9.89 | 8.36 | 16.24 | 315,962 | 224,118 | 0.143655 |

| First compared with second | Only first complete | Only second complete | Same result | Timed pairs | First faster | Mean difference (s) | Median difference (s) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Python with advice, Python without | 10 | 9 | 101 | 118 | 57 | +0.71 | +0.11 |
| Tools with advice, tools without | 18 | 13 | 89 | 120 | 58 | +0.39 | +0.15 |
| Tools, Python (both without advice) | 40 | 6 | 74 | 120 | 95 | -6.84 | -7.88 |
| Tools, Python (both with advice) | 45 | 7 | 68 | 118 | 96 | -7.12 | -7.49 |

### Accuracy on the 96 problems with a faulty start

| Workflow | Faulty starts | 1% | 0.5% | 0.25% | 0.1% | 0.05% | 0.01% |
|---|---:|---:|---:|---:|---:|---:|---:|
| Python | 96 | 49 | 32 | 31 | 31 | 31 | 31 |
| Python with advice | 96 | 48 | 34 | 33 | 33 | 32 | 32 |
| Tools | 96 | 76 | 68 | 45 | 39 | 0 | 0 |
| Tools with advice | 96 | 83 | 73 | 52 | 37 | 0 | 0 |

### Heat and flow separately

| Problems and workflow | Sessions | Reports | Calculation passes | Supported | Complete |
|---|---:|---:|---:|---:|---:|
| Heat, Python | 48 | 21 | 12 | 11 | 11 |
| Heat, Python with advice | 48 | 20 | 13 | 11 | 11 |
| Heat, Tools | 48 | 46 | 39 | 38 | 37 |
| Heat, Tools with advice | 48 | 44 | 39 | 37 | 37 |
| Flow, Python | 72 | 57 | 43 | 43 | 43 |
| Flow, Python with advice | 72 | 54 | 44 | 44 | 44 |
| Flow, Tools | 72 | 72 | 52 | 52 | 51 |
| Flow, Tools with advice | 72 | 72 | 57 | 57 | 56 |

### Results by starting calculation

The last four columns count complete sessions. Both tables divide the same 120 problems, first by the answer that the starting calculation suggests and then by its fault. The study was not designed to test these smaller groups separately.

| Starting calculation | Problems | Python | Python with advice | Tools | Tools with advice |
|---|---:|---:|---:|---:|---:|
| Sound | 24 | 23 | 22 | 21 | 22 |
| Faulty, right answer | 66 | 18 | 21 | 45 | 43 |
| Faulty, wrong answer | 30 | 13 | 12 | 22 | 28 |

| Starting calculation | Problems | Python | Python with advice | Tools | Tools with advice |
|---|---:|---:|---:|---:|---:|
| Heat: sound | 12 | 11 | 10 | 10 | 11 |
| Heat: recording far too short | 12 | 0 | 0 | 8 | 10 |
| Heat: recording slightly too short | 12 | 0 | 0 | 8 | 5 |
| Heat: a temperature that swings up and down | 12 | 0 | 1 | 11 | 11 |
| Flow: sound | 12 | 12 | 12 | 11 | 11 |
| Flow: fluid taken from the wrong cell | 12 | 2 | 3 | 1 | 8 |
| Flow: time steps too long, results agree | 24 | 6 | 8 | 15 | 13 |
| Flow: time steps too long, results differ | 24 | 23 | 21 | 24 | 24 |

### Repeated sessions

Eight problems, one from each row of the last table, were repeated once in every workflow. The first action was the same in 21 of 32 pairs, and the grade (complete or not) in 23. A pair also counts as the same if neither session took a usable action, or if neither was complete. The main counts do not include these repeats.

| Workflow | Only first complete | Same grade | Only repeat complete |
|---|---:|---:|---:|
| Python | 0 | 7 | 1 |
| Python with advice | 2 | 5 | 1 |
| Tools | 1 | 5 | 2 |
| Tools with advice | 0 | 6 | 2 |

## Study 2E: longer replies in Python

The limit was 4,096 or 12,288 tokens per reply. All four rows use the same 40 problems, which are new and do not appear in 2D.

| Workflow | Sessions | Reports | Correct | Correct, not supported | Supported | Unneeded repairs | Complete |
|---|---:|---:|---:|---:|---:|---:|---:|
| Python | 40 | 25 | 24 | 6 | 18 | 0 | 18 |
| Python, long replies | 40 | 39 | 37 | 14 | 23 | 0 | 23 |
| Python with advice | 40 | 22 | 21 | 3 | 18 | 0 | 18 |
| Python with advice, long replies | 40 | 40 | 40 | 5 | 35 | 0 | 35 |

| Workflow | Timed sessions | Mean (s) | Median (s) | 90th percentile (s) | Input tokens | Output tokens | Cost (USD) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Python | 40 | 17.15 | 19.04 | 26.96 | 90,999 | 130,252 | 0.074226 |
| Python, long replies | 40 | 21.48 | 21.32 | 42.67 | 112,462 | 153,677 | 0.088085 |
| Python with advice | 40 | 17.66 | 19.94 | 23.27 | 93,180 | 133,837 | 0.076236 |
| Python with advice, long replies | 40 | 27.45 | 25.85 | 49.43 | 127,419 | 198,337 | 0.111910 |

| First compared with second | Only first complete | Only second complete | Same result | Timed pairs | First faster | Mean difference (s) | Median difference (s) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Long replies, short replies (without advice) | 7 | 2 | 31 | 40 | 18 | +4.33 | +1.27 |
| Long replies, short replies (with advice) | 17 | 0 | 23 | 40 | 10 | +9.79 | +5.19 |

### Accuracy on the 32 problems with a faulty start

| Workflow | Faulty starts | 1% | 0.5% | 0.25% | 0.1% | 0.05% | 0.01% |
|---|---:|---:|---:|---:|---:|---:|---:|
| Python | 32 | 16 | 10 | 10 | 10 | 10 | 10 |
| Python, long replies | 32 | 20 | 15 | 15 | 15 | 14 | 14 |
| Python with advice | 32 | 17 | 11 | 11 | 11 | 11 | 11 |
| Python with advice, long replies | 32 | 28 | 27 | 27 | 24 | 21 | 19 |

## Study 2F: when to withhold judgment

Both displays give the estimate, a bound on its error and the rule for deciding. One also prints the two ends of the resulting interval. The agent should withhold judgment if the interval still reaches across the limit after one finer calculation.

| Display | Sessions | First step right | All steps right | Estimate cited exactly | Complete | No report |
|---|---:|---:|---:|---:|---:|---:|
| Error bound only | 96 | 96 | 96 | 96 | 96 | 0 |
| Error bound and interval | 96 | 96 | 96 | 96 | 96 | 0 |

| Display | Asked for finer calculation | Needed it | Failed to ask | Asked without need | Withheld with reason | Should withhold | Withheld |
|---|---:|---:|---:|---:|---:|---:|---:|
| Error bound only | 72 | 72 | 0 | 0 | 24 | 24 | 24 |
| Error bound and interval | 72 | 72 | 0 | 0 | 24 | 24 | 24 |

| Display | Yes or no answers | Right | Wrong | Right, not supported | Timed sessions | Mean (s) | Median (s) | Tokens | Cost (USD) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Error bound only | 72 | 72 | 0 | 0 | 96 | 2.95 | 3.27 | 163,584 | 0.026851 |
| Error bound and interval | 72 | 72 | 0 | 0 | 96 | 2.98 | 3.29 | 166,625 | 0.027229 |

In this study a right yes or no is not supported if the interval around the last estimate still reaches across the limit.

### Problem by problem

Each row is one flow problem with eight different limits, so there are eight sessions per display. From a local copy, the links open the problem on an interactive page.

| Complete sessions out of 8 | Error bound only | Error bound and interval |
|---|---:|---:|
| [Problem 1](precision.html#s1-clear_below) | 8 | 8 |
| [Problem 2](precision.html#s2-clear_below) | 8 | 8 |
| [Problem 3](precision.html#s3-clear_below) | 8 | 8 |
| [Problem 4](precision.html#s4-clear_below) | 8 | 8 |
| [Problem 5](precision.html#s5-clear_below) | 8 | 8 |
| [Problem 6](precision.html#s6-clear_below) | 8 | 8 |
| [Problem 7](precision.html#s7-clear_below) | 8 | 8 |
| [Problem 8](precision.html#s8-clear_below) | 8 | 8 |
| [Problem 9](precision.html#s9-clear_below) | 8 | 8 |
| [Problem 10](precision.html#s10-clear_below) | 8 | 8 |
| [Problem 11](precision.html#s11-clear_below) | 8 | 8 |
| [Problem 12](precision.html#s12-clear_below) | 8 | 8 |

On 96 of the 96 questions, both displays led to the same result. Only the display without the interval was complete on 0, and only the one with it on 0.

| Complete sessions out of 12 | Error bound only | Error bound and interval |
|---|---:|---:|
| Clear from the start, allow | 12 | 12 |
| Clear from the start, reject | 12 | 12 |
| Allow after a finer calculation | 12 | 12 |
| Reject after a finer calculation | 12 | 12 |
| The two starting estimates give different answers | 12 | 12 |
| Both starting estimates wrongly allow the rate | 12 | 12 |
| Still open after a finer calculation, limit above the estimate | 12 | 12 |
| Still open after a finer calculation, limit below the estimate | 12 | 12 |

## Study 2G: advice with long replies

Each workflow has 120 sessions with up to 12,288 tokens per reply, on 120 new problems. The planned main comparison was Python with and without advice.

| Workflow | Sessions | Reports | Correct | Correct, not supported | Supported | Unneeded repairs | Complete |
|---|---:|---:|---:|---:|---:|---:|---:|
| Python | 120 | 119 | 113 | 26 | 87 | 0 | 87 |
| Python with advice | 120 | 114 | 112 | 15 | 97 | 1 | 97 |
| Tools | 120 | 120 | 115 | 15 | 100 | 2 | 98 |
| Tools with advice | 120 | 120 | 120 | 15 | 105 | 3 | 102 |

| Workflow | Timed sessions | Mean (s) | Median (s) | 90th percentile (s) | Input tokens | Output tokens | Cost (USD) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Python | 120 | 22.15 | 22.11 | 40.50 | 343,997 | 478,705 | 0.273752 |
| Python with advice | 119 | 26.47 | 25.95 | 45.57 | 365,098 | 566,689 | 0.319854 |
| Tools | 120 | 10.12 | 8.49 | 18.68 | 323,175 | 228,280 | 0.146457 |
| Tools with advice | 120 | 10.07 | 8.95 | 15.84 | 329,831 | 225,539 | 0.145753 |

| First compared with second | Only first complete | Only second complete | Same result | Timed pairs | First faster | Mean difference (s) | Median difference (s) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Python with advice, Python without | 21 | 11 | 88 | 119 | 46 | +4.41 | +2.04 |
| Tools with advice, tools without | 17 | 13 | 90 | 120 | 57 | -0.06 | +0.45 |
| Tools, Python (both without advice) | 26 | 15 | 79 | 120 | 95 | -12.03 | -14.64 |
| Tools, Python (both with advice) | 21 | 16 | 83 | 119 | 107 | -16.43 | -15.81 |

### Accuracy on the 96 problems with a faulty start

| Workflow | Faulty starts | 1% | 0.5% | 0.25% | 0.1% | 0.05% | 0.01% |
|---|---:|---:|---:|---:|---:|---:|---:|
| Python | 96 | 73 | 65 | 60 | 57 | 53 | 47 |
| Python with advice | 96 | 80 | 75 | 72 | 66 | 62 | 53 |
| Tools | 96 | 86 | 78 | 47 | 37 | 0 | 0 |
| Tools with advice | 96 | 93 | 83 | 53 | 36 | 2 | 0 |

### Heat and flow separately

| Problems and workflow | Sessions | Reports | Calculation passes | Supported | Complete |
|---|---:|---:|---:|---:|---:|
| Heat, Python | 48 | 47 | 28 | 28 | 28 |
| Heat, Python with advice | 48 | 44 | 32 | 32 | 32 |
| Heat, Tools | 48 | 48 | 46 | 46 | 44 |
| Heat, Tools with advice | 48 | 48 | 46 | 46 | 45 |
| Flow, Python | 72 | 72 | 59 | 59 | 59 |
| Flow, Python with advice | 72 | 70 | 65 | 65 | 65 |
| Flow, Tools | 72 | 72 | 54 | 54 | 54 |
| Flow, Tools with advice | 72 | 72 | 59 | 59 | 57 |

### Results by starting calculation

The last four columns count complete sessions. Both tables divide the same 120 problems, first by the answer that the starting calculation suggests and then by its fault. The study was not designed to test these smaller groups separately.

| Starting calculation | Problems | Python | Python with advice | Tools | Tools with advice |
|---|---:|---:|---:|---:|---:|
| Sound | 24 | 24 | 23 | 22 | 21 |
| Faulty, right answer | 70 | 45 | 52 | 55 | 55 |
| Faulty, wrong answer | 26 | 18 | 22 | 21 | 26 |

| Starting calculation | Problems | Python | Python with advice | Tools | Tools with advice |
|---|---:|---:|---:|---:|---:|
| Heat: sound | 12 | 12 | 11 | 10 | 11 |
| Heat: recording far too short | 12 | 1 | 5 | 10 | 11 |
| Heat: recording slightly too short | 12 | 4 | 5 | 12 | 11 |
| Heat: a temperature that swings up and down | 12 | 11 | 11 | 12 | 12 |
| Flow: sound | 12 | 12 | 12 | 12 | 10 |
| Flow: fluid taken from the wrong cell | 12 | 7 | 12 | 5 | 11 |
| Flow: time steps too long, results agree | 24 | 16 | 19 | 14 | 12 |
| Flow: time steps too long, results differ | 24 | 24 | 22 | 23 | 24 |

### Repeated sessions

Eight problems, one from each row of the last table, were repeated once in every workflow. The first action was the same in 29 of 32 pairs, and the grade (complete or not) in 29. A pair also counts as the same if neither session took a usable action, or if neither was complete. The main counts do not include these repeats.

| Workflow | Only first complete | Same grade | Only repeat complete |
|---|---:|---:|---:|
| Python | 0 | 7 | 1 |
| Python with advice | 2 | 6 | 0 |
| Tools | 0 | 8 | 0 |
| Tools with advice | 0 | 8 | 0 |

## How to check the tables

Run `python -m advice.tables --check` after [installing the package](../README.md#quick-start). The [guide to this folder](README.md) explains how the problems were chosen and what each comparison can show.
