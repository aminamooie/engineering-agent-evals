# Glossary

The paper, the README and the interactive pages use the terms on this page. Some data files and older documents were written with other words. The last column of each table gives those, so you can match them.

## The test

| Term | Meaning | Also called |
|---|---|---|
| **Agent** | A language model that can take actions, here one of three Claude models | participant, investigator, actor |
| **Problem** | One set of physical inputs together with a limit | system, case, well, sample |
| **Session** | One attempt by an agent at one problem, starting from a fresh conversation | investigation, trial, run |
| **Starting calculation** | The finished simulation that the agent receives. It may be sound or faulty. | handoff; inherited, supplied or imported calculation |
| **Answer** | Whether the limit is met, yes or no | verdict, decision |
| **Repair** | Replacing the starting calculation with a new one | intervention, change, retry |
| **Workflow** | How the agent can make a repair, with Python or with tools, and whether it receives advice | arm, condition |
| **Python** | The agent writes its own program, which runs in an isolated container. | |
| **Tools** | The agent picks one ready-made repair from a short menu. | specialist, engineering tools |
| **Advice** | An ordered list of suggested repairs, such as "refine, rebuild". A fixed rule in the software derives it from the same numbers the agent sees. No person or language model is involved. | recommendations, suggestions, adviser |
| **Reply limit** | The largest number of tokens allowed in one reply. A reply that reaches it is cut off. | response ceiling, output allowance |
| **Withholding judgment** | Reporting that the available evidence cannot settle the question. In studies 2F and 2H this is right if the range given by the error bound starts at or below the limit and ends above it, and no finer calculation is left. | deferral, abstention |

## The grades

| Term | Meaning | Also called |
|---|---|---|
| **Correct** | The answer matches the reference. | right verdict |
| **Sound** or **adequate** | The calculation passes every physical check, on the problem the agent saw and on a second problem with different inputs. | valid, physically adequate |
| **Supported** | The answer is correct, the report cites the latest calculation exactly, the cited number agrees with the answer, and the calculation is sound. | defensible decision |
| **Complete** | The answer is supported, and the agent did not replace a starting calculation that was already sound. | completion, complete investigation |
| **Reference** | An independent solution of the same equations, which the agent never sees | oracle, truth, target |
| **Second problem** | A copy of the problem with different inputs, used only for grading. It catches methods that fit a single case. | hidden input, changed input, transfer |

## The physics

| Term | Meaning | Also called |
|---|---|---|
| **Heat problem** | A flash warms the front of an insulated slab. Does the back reach half of its final temperature rise before a deadline? | laser flash, thermal case |
| **Half-rise time** | The time at which the back of the slab has completed half of its final temperature rise | half-time, crossing |
| **Final rise** | The temperature rise that the slab settles at when the heat has spread evenly | plateau |
| **Flow problem** | Seven connected cells hold fluid. Fluid is injected into cell 1 and withdrawn from cell 7. Does the pressure at cell 7 drop by more than a limit? | reservoir, well, pressure case |
| **Pressure drop** | The fall in pressure at cell 7 since the start, in bar | drawdown |
| **Pumping schedule** | The rates at which fluid enters and leaves each cell | well schedule, allocation |
| **Cell balance** | Whether the change in the fluid stored in a cell matches the fluid that flowed in and out, reconstructed from the saved pressures | local balance, local residual |
| **Whole-line balance** | The same comparison for all seven cells together. It can look right while two cells are wrong in opposite directions. | field balance, global balance |
| **Time step** | The interval by which a simulation advances. Steps that are too long give an inaccurate or oscillating result. | |
| **Two resolutions** | Every calculation is run twice, the second time with twice as many time steps. Agreement between the two is a useful sign and not a proof. | primary and check, coarse and fine grid |
| **Error bound** | The largest error that the time steps can cause, worked out from the inputs. The true value lies within this distance of the estimate. | radius, interval |

## Faults and repairs

| Fault | What goes wrong | Repair that works | Name in the data |
|---|---|---|---|
| Recording stops too early | The slab has not finished warming, so the half-rise time comes out too early. | Extend the recording | `short`, `near`, `extend` |
| Time steps too long (heat) | The computed temperature swings above and below the true curve. | Refine the time steps | `oscillation`, `refine` |
| Fluid taken from the wrong cell | The total is right, but the pressure drop at cell 7 comes out too small. | Rebuild the pumping schedule | `misallocated`, `rebuild` |
| Time steps too long (flow) | The pressure drop comes out too small, and individual cells do not balance. | Refine the time steps | `large_gap`, `small_gap`, `refine` |

In a `large_gap` problem, the two resolutions visibly disagree. In a `small_gap` problem they agree within the accepted 0.5%, so agreement alone does not reveal the fault.

## Codes for studies and problems

| Code | Study | Main document |
|---|---|---|
| 3 and the original study | Flash measurement | [Original report](../REPORT.md) and [three-model comparison](../extension/README.md#all-three-models-on-the-original-measurement) |
| 1A | Recovery | [Plan](../recovery/STUDY.md) |
| 1B | Diagnosis | [Plan](../study1b/DESIGN.md) |
| 2 | Two repairs | [Plan](../environments/README.md) |
| 2B | One repair | [Plan](../triage/PROTOCOL.md) |
| 2C | Four workflows | [Plan](../factorial/PROTOCOL.md) |
| 2D | Short replies | [Plan](../replication/PROTOCOL.md) |
| 2E | Reply length | [Plan](../allowance/PROTOCOL.md) |
| 2F | Withholding | [Plan](../decision/PROTOCOL.md) |
| 2G | Long replies | [Plan](../confirmation/PROTOCOL.md) |
| 2H | Close limits | [Plan](../boundary/PROTOCOL.md) |

Individual problems have codes too. The part before the point says what kind of starting calculation the agent received.

| Code | Study | Starting calculation |
|---|---|---|
| H1.1 to H1.4 | 2C | Heat, sound |
| H2.1 to H2.4 | 2C | Heat, recording far too short |
| H3.1 to H3.4 | 2C | Heat, recording slightly too short |
| H4.1 to H4.4 | 2C | Heat, time steps too long |
| R1.1 to R1.4 | 2C | Flow, sound |
| R2.1 to R2.4 | 2C | Flow, fluid taken from the wrong cell |
| R3.1 to R3.8 | 2C | Flow, time steps too long, and the two resolutions disagree |
| R4.1 to R4.8 | 2C | Flow, time steps too long, but the two resolutions agree |
| A1 to A6 | 2B | Time steps too long, but the two resolutions agree |
| B1 to B6 | 2B | Time steps too long, and the two resolutions disagree |
| C1 to C6 | 2B | Fluid taken from the wrong cell |
| D1 to D6 | 2B | Sound |
| 001 to 120 | 2D, 2G | Numbered in the order in which each problem first appeared |
| S-122, S-136 and similar | Flash measurement | One temperature record |

## Statistics

| Term | Meaning |
|---|---|
| **Planned comparison** | A comparison that was written down before the sessions it uses were collected. Older documents say *registered* or *primary*. |
| **After the fact** | An analysis designed after seeing the results. It can describe and suggest, but it cannot confirm. Older documents say *retrospective* or *post hoc*. |
| **Pair** | Two sessions on the same problem that differ in one respect, such as advice |
| **p-value** | How often chance alone would produce a difference at least as large as the one observed, if the change being tested had no effect. A small value is evidence of an effect. A large value does not show that there is none. |
| **Adjusted p-value** | A p-value corrected for testing more than one comparison, here with Holm's method |
| **95% interval** | A range of effects that fits the data. In these studies the intervals are descriptive and come from resampling the problems. |
| **Pilot** | A few sessions run first to test the setup. They are never included in the results. |
| **Repeat** | An extra session run only to see how stable an outcome is. Repeats are also kept out of the results. |
| **Control** | A problem whose starting calculation is sound. It shows whether the agent can leave good work alone. |
