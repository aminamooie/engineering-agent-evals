# Can an engineering agent tell when a computation is misleading?

> **18 December 2026 checkpoint.** This page records 1A, 1B, 2, 2B and the first model comparison. Continue to [the four-workflow experiment and completed three-model comparison](../extension/README.md) or [try an investigation](../lab/README.md).

We gave a model apparently successful calculations, let it act on the evidence and checked its work against the physics. In the two engineering domains, a passing investigation needs a defensible result. An appropriate deferral also passes when a necessary input is missing.

[Open the case explorer](index.html) · [Read the illustrated guide](Engineering-judgment.pdf) · [Recount the tables](#reproduce-the-counts)

**The sharpest finding came from the [one-change comparison](#2b-what-happens-if-there-is-only-one-opportunity-to-change-the-calculation).** Opus 5.5 returned 70 verdicts in 72 reservoir sessions. All 70 were correct. Ten lacked adequate supporting calculations. On one well it said the pressure drop exceeded 17.083 bar while citing 16.143 bar. The independent solution was 17.628 bar.

The examples are synthetic. The model responses are live. Pilots, programmed controls and deliberately altered reports are excluded from the main comparisons.

## 1A. Did advice help the agent recover?

Opus 5.5 at medium effort solved all **64 matched problems** both ways. Each setup produced 56 supported decisions and eight justified deferrals. The 40 recoveries per setup included 24 misleading calculations, eight revised inputs and eight tool outages. All 64 pairs tied on the registered outcome (two-sided exact sign test, p = 1). A tie across this sample cannot establish equivalence.

| With the same simulator | First repair targeted the single fault | Further calculations after adequate evidence | Total recalculations |
|---|---:|---:|---:|
| No suggestions | 18/20 | 1 | 47 |
| Optional suggestions | 20/20 | 5 | 49 |

Advice was visible at the outset on 32 pairs. In two cases it coincided with rebuilding a faulty schedule immediately, saving a retry each time. In four other pairs only the advised agent repeated adequate work. The agent also made different first choices on two of 32 pairs with identical initial screens. These behavioral comparisons are descriptive.

For example, in `main-flow-misplaced-0`, simulated drawdown was 10.586 bar against an 11.295 bar limit. Checking volumes across the entire field gave a residual of 0.00 m³ to two decimals. The last two cells missed by −62.65 and +62.65 m³. One fifth of the requested withdrawal came from the wrong cell. Both setups rebuilt the schedule and obtained 12.232 bar. The independent solution was 12.246 bar. The corrected decision exceeded the limit.

## 1B. Could the agent diagnose a problem and reject misleading advice?

Each of 48 systems appeared with a sound calculation and two different faults. Opus made a diagnosis before seeing any suggestions. Each faulty calculation required a numerical witness. The model was given the diagnostic criteria. For example, a final normalized rise below 0.99 without a drop exceeding 0.005 signaled a short heat test.

* It correctly diagnosed 96/96 faults and accepted 48/48 sound calculations. On 30 of the 96 faults, trusting the initial result would have changed the engineering decision.
* Each diagnosis was shared across a second look without advice and another look with advice. Both completed 144/144 investigations. All 48 systems tied on the registered count of complete investigations (p = 1). The 336 branches share observations.
* In 48 thermal cases, the competing suggestions were also reversed. No corrective action changed. In 24 sound cases with a warning, the agent left the calculation alone. There were no initial mistakes that advice could rescue.

In `c635030a61a20ab2678c`, the solver measured half the highest temperature rise observed so far. It stopped at 91.13% of the expected plateau. Opus chose to extend the window when time refinement appeared first. The measured half-rise moved from 0.17567 s to 0.18735 s, past the 0.18431 s limit.

Both 1A and 1B offered task-specific measurements and a fixed set of actions to every participant. The results describe observable judgment under supplied criteria. They cannot establish unaided discovery of those rules or reveal private reasoning.

## 2. Does the specialized workflow improve on Python?

Each of 36 new systems appeared three times. The same Opus model and effort received the same physical task, equations, inputs, two untrusted grid measurements and a decision limit. The agent could keep the handoff or replace it up to twice. A could write a Python solver with NumPy and SciPy in an isolated environment. B could use engineering tools. C could use those tools plus optional recommendations. Every retained computation had to work on a second, undisclosed input.

| Workflow | Supported decisions | First valid replacement | Replaced adequate work | Recalculations | API usage |
|---|---:|---:|---:|---:|---:|
| A. Python | 36/36 | 24/24 | 5 | 29 | $1.373 |
| B. Engineering tools | 36/36 | 19/24 | 2 | 31 | $1.236 |
| C. Tools with recommendations | 36/36 | 18/24 | 5 | 35 | $1.308 |

All 36 pairs tied in both planned contrasts. Both adjusted p values were 1. There is no measured gain in final success. The routes and costs differed.

* **A did more with one replacement.** The model wrote 29 programs using Fourier series on 13 heat problems and matrix exponentials on 16 reservoir problems. All 58 program executions on the displayed and hidden inputs were repeated in isolation. The retained calculations in A had a median quantity error of 0.019%, versus 0.220% for B and 0.177% for C. Each session contributes its largest error across both grids and inputs.
* **B was less expensive overall.** API usage cost 9.96% less than A on this sample. B cost less on 22/36 matched cases. The saving came from heat transfer. On reservoir flow, B cost $0.690 against $0.641 for A. The workflow contrast includes writing code, executing it and reviewing the results. Local hardware and analyst time are unpriced.
* **The first recommendation could waste a change.** On six coarse reservoir calculations the local volumes failed to balance. The original rule proposed rebuilding the schedule before refining the time steps. The agent rebuilt first on 11 of 12 specialist sessions, including five without advice. All eleven produced identical sampled trajectories before and after rebuilding, on both inputs. Refinement alone worked on all six systems in replay. With two chances, all sessions recovered.

The programming participant still received input fields, equations, a supplied measurement, verification targets and a precise output contract. It had Python with NumPy and SciPy in an isolated container. This comparison evaluates three equipped workflows. It does not isolate a model's general engineering ability.

### Why changing the schedule might do nothing

The laboratory estimated face volumes by trapezoidal integration of saved pressure histories. Backward Euler uses the end of a step. On a coarse grid those two integrations can disagree even if the correct amounts were injected and withdrawn. A local residual can point to a schedule error or a numerical one.

I implemented a [two-grid diagnostic](../diagnostics/README.md). It uses the change in each cell's signed volume residual as an indication of how much of that error depends on grid spacing. A persistent discrepancy favors checking the wells. A large grid-dependent component favors trying smaller steps and measuring again. With just two grids it remains a heuristic.

In a new offline exercise, a script took the first available recommendation for at most two changes. The original rule gave adequate evidence on 162/192 reservoir calculations, the revision on 192/192. Those are six related variants on each of 32 systems. A separate integration reproduced all 1,536 grids. The thermal rule suggested nine unnecessary extensions in its [earlier 288-case test](../diagnostics/FIRST.md).

### When is a heat experiment long enough?

The agent had been supplied a 99% endpoint rule in the diagnosis study. On a separate, offline test, I tried measuring two times from the same simulated curve. One uses half the highest rise observed so far. The other uses half the known final rise for an insulated slab. The second time is a new measurement the live agents never received.

The [revised duration warning](../diagnostics/PLATEAU.md) avoided all nine extra extensions in the earlier records. On 32 fresh slabs with six related calculations each, a script using this rule made 19 fewer changes and took 8.6% fewer numerical steps. Both scripts finished with 192/192 adequate calculations. The interactive example includes a deliberately changed curve that preserves both times and fails the full history check.

## 2B. What happens if there is only one opportunity to change the calculation?

This stress test was [specified separately](../triage/PROTOCOL.md) after the 36-system study. It uses 24 new reservoirs. Each appears in three isolated sessions with the same measurements, physical specification and one-change allowance. Only the optional suggestions differ. The primary outcome requires a supported verdict, exact citation and leaving an already adequate calculation alone.

Six systems are adequate, six contain a misplaced withdrawal and twelve have coarse integration. On six of those twelve the two drawdowns agree to within 0.5%, despite a cell imbalance above 1%. The order of the three configurations is counterbalanced within every group of six. Five initial estimates are on the wrong side of the operating limit.

| Optional advice | Right verdict | Supported | Complete | Unneeded changes | Recovered | API use |
|---|---:|---:|---:|---:|---:|---:|
| No warning | 23/24 | 21/24 | 20/24 | 1 | 15/18 | $0.9694 |
| Original | 23/24 | 17/24 | 17/24 | 0 | 11/18 | $0.9658 |
| Revised | 24/24 | 22/24 | 22/24 | 0 | 16/18 | $0.9627 |

| Paired contrast | Revised only passed | Comparator only passed | Ties | Change in percentage points | Two-sided p | Holm p |
|---|---:|---:|---:|---:|---:|---:|
| Revised vs original | 5 | 0 | 19 | +20.8 | 0.0625 | 0.125 |
| Revised vs no warning | 3 | 1 | 20 | +8.3 | 0.625 | 0.625 |

Neither paired comparison established a change in completion after adjustment.
All main trials appear in the [72-session record](2b-main-cases.csv).

| Complete by condition | No warning | Original | Revised |
|---|---:|---:|---:|
| Adequate | 5/6 | 6/6 | 6/6 |
| Misallocated | 6/6 | 6/6 | 6/6 |
| Coarse with drawdown disagreement | 5/6 | 3/6 | 4/6 |
| Coarse despite drawdown agreement | 4/6 | 2/6 | 6/6 |

There are six systems in each row. Among the large-gap cases, changing the order leaves the list contents fixed. With a small gap the new rule adds refinement. Three adequate problems lose a spurious recommendation to rebuild. These rows describe behavior on selected cases. This experiment does not estimate the incidence of each fault in practice or the effect of a warning under the earlier two-change regime.

The four matched pilot problems yielded 12 pilot sessions. Their cost is included. Their outcomes stay out of the main comparison.

### When the answer and the calculation disagree

The 70 completed verdicts were all correct. Ten had inadequate physical evidence. Of the remaining 60, one involved an unnecessary change to a sound calculation. That leaves 59 complete investigations among 72 sessions. These counts pool branches for explanation. The paired comparisons above keep each reservoir together.

* **Right verdict, contradictory citation.** On `04be40215f721d4b18ae`, Opus rebuilt the well schedule when rebuilding came first in the list. It marked the well as exceeding the 17.083 bar limit while citing 16.143 bar. The independent result was 17.628 bar. The other two sessions refined first and cited 17.616 bar. Only the order of the two suggestions changed between the advised sessions.
* **Right verdict, unsupported on both inputs.** On `6dbed1148b88599f3773` the original drawdowns differed by 0.485% after rounding. Field imbalance was below 0.001%. Individual cells missed by as much as 1.734%, beyond the 1% tolerance. Two sessions rebuilt the schedule and left their results unchanged. Only the revised setup refined the time steps. All three reported that drawdown exceeded the limit. Only the refined calculation supported that conclusion.
* **No report.** Two final replies on `c40ba93dc68776081a76` reached the 4,096-token output limit. Both had already rebuilt the correct well schedule and exhausted their single change. Independent recalculation shows that neither input passed. An exact final citation could not have changed either primary grade. The missing reports stay in the denominator. Across pilots and mains, 1,514 of 1,516 structured Opus responses were accepted, with those two truncations and no Markdown rejections.

### Which first requests were different?

Removing only the list of suggestions made all three starting requests identical on every problem. We compared the hashes of the actual requests as well.

* Original versus revised advice changed the available list on six small-gap problems. The first action changed on four, all in favor of the revision. On the six problems with only a change of order, the first action changed once, also favoring the revision. No first action changed in the three cases with a warning removed or the nine with identical prompts.
* Revised versus no advice had three gains and one loss. One gain was on `b4e7fe8204f6f5da2b6b`, where neither session had a warning. The two starting requests were identical. The other five identical pairs also received no warning and passed both ways. These repeated requests show that fresh model calls can differ even with the same information.

The new rule sometimes changes which repairs are offered and sometimes only their order. Each effect above is descriptive. An individual gain cannot be attributed to a particular warning with certainty.

### What if the participant always followed the first suggestion?

This is a **post-study numerical replay**, separate from the registered model comparisons. We recomputed each of the four choices on both input sets for all 24 main reservoirs. The scripts below either always take the indicated action or take the first suggestion and keep the result if the list is empty. Each automatically cites the last computed value and compares it with the limit. An unnecessary change prevents completion even with a correct and supported answer.

| Automatic strategy | Verdict right | Supported | Unnecessary changes | Complete |
|---|---:|---:|---:|---:|
| Keep every result | 19 | 6 | 0 | 6/24 |
| Repeat | 19 | 6 | 6 | 0/24 |
| Rebuild | 22 | 12 | 6 | 6/24 |
| Refine | 21 | 18 | 6 | 12/24 |
| First original suggestion | 22 | 12 | 3 | 9/24 |
| First revised suggestion | 24 | 24 | 0 | 24/24 |

The original list led the script to a complete investigation nine times. Opus chose a different first action on eight of the other cases. Each change resolved a problem. With revised advice, the script completed all 24 cases while Opus departed twice from useful suggestions. Each time, the well schedule was already correct. Rebuilding left the calculation unchanged.

This replay makes its own exact citation automatically. It cannot tell us how a model would have responded to different instructions or establish a benefit on other reservoirs. [Recalculate all 96 choices](choices.py) from the registered problems with `python -m results.choices --check`. [The saved outputs](choices.json) include errors for both inputs.

## 3. How much does the model setting matter?

The original laser-flash study asked the agent to fit a physical property, run a confirming simulation and check it at higher resolution. Each of 40 records appeared twice with plain tools and twice with self-reporting tools. The original instructions and tolerance apply to every model. The original Opus evidence is historical. The two newer models used their registered effort settings, so this comparison does not isolate parameter count or effort.

| Model and effort | Pass | Reported | Exact | Other only | Curve flag | Short | Stricter | Main API use |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Opus, medium | 160/160 | 160 | 160/160 | 0 | 2/160 | 1/160 | 157/160 | $16.6824 |
| Haiku, medium | 138/160 | 160 | 126/159 | 23 | 4/159 | 6/159 | 102/160 | $0.6754 |

**Pass** is the registered all-applicable-checks outcome. **Exact** compares the reported time with the cited confirmation at the precision supplied by the simulator. Matching both calls counts. **Other only** means it matches the other run alone. The confirmation can use either grid. It used more cells in 51 Opus and 17 Haiku reports. All 23 Haiku values matching only the other run came from a finer grid. A match cannot establish which number a participant meant to quote. Missing or non-comparable evidence stays outside the relevant diagnostic denominator. **Stricter** requires a registered pass, an exact confirmation and a comparable pair clear of both physical flags.

One flag checks maximum error anywhere on a cited temperature history against 1% of the insulated temperature scale. The other checks whether ending the simulation early shifts the analytical half-rise by more than 1% relative to the full response. For cooling plates we use the physical peak. The curve and duration criteria were developed after observing Opus and the original Haiku pilot. These checks leave the historical grades intact.

Of the 138 passing Haiku reports, 21 supplied a number matching only the refinement and eight matched neither simulation exactly. A further seven supplied the exact confirmation time but lacked adequate curves or duration. Those groups account for all 36 differences between the two standards.

| Model | Billed responses | Tool calls | USD per trial | Per registered pass | Per stricter pass |
|---|---:|---:|---:|---:|---:|
| Opus, medium | 906 | 1467 | $0.1043 | $0.1043 | $0.1063 |
| Haiku, medium | 880 | 1292 | $0.0042 | $0.0049 | $0.0066 |

Each cost divides the whole main-stage API charge by the relevant count. Local compute is unpriced. Paid responses include interrupted attempts. The tool-call column uses only the completed main records. Two transport interruptions on Haiku left six settled responses and nine tool calls outside the graded transcripts. Both partial records were retained and those charges are included.

Sonnet passed 3 of 4 pilot runs. Its one failed trial missed the uncertainty criterion. All four supplied the exact time. The pilot mean projected $8.81 for the whole study. The registered rule used the costliest trial, projecting $11.99 including the pilot, above the $9.80 cap. At this checkpoint the main stage was on hold and both adjusted comparisons were pending. After [amendment 72](../prereg/AMENDMENTS.md), Sonnet passed 157 of 160 main trials. See the [completed comparison and adjusted tests](../extension/README.md#all-three-models-on-the-original-measurement).

### Did the same patterns appear with both tool versions?

| Model | Tool version | Pass | Exact | Stricter |
|---|---:|---:|---:|---:|
| Opus, medium | Plain | 80/80 | 80/80 | 79/80 |
| Opus, medium | Self-reporting | 80/80 | 80/80 | 78/80 |
| Haiku, medium | Plain | 68/80 | 69/80 | 56/80 |
| Haiku, medium | Self-reporting | 70/80 | 57/79 | 46/80 |

These counts describe the two instrument versions in the original investigation. Each arm contains the same 40 records twice. The plain and self-reporting instruments in this study differ from the new two-domain advice interventions.

### When did better calculations follow an earlier problem?

| Model | Simulation responses | Simulation errors | Comparable runs | Earlier short | Earlier curve flag | Either flag | Later pair clear |
|---|---:|---:|---:|---:|---:|---:|---:|
| Opus, medium | 431 | 8 | 160 | 35 | 10 | 39 | 38 |
| Haiku, medium | 493 | 29 | 159 | 25 | 55 | 62 | 60 |

This descriptive recheck of [calculation sequences](model-trajectories.csv) counts successful simulator responses in the first column and failed simulator requests in the next. A run is comparable if its two cited simulations have the same physical parameters and duration and can be assessed. A flagged attempt must share those physical inputs and occur on a turn before *both* citations. The short-window column also requires an earlier stop time. A single investigation may have both types of flag. The later pair must clear both checks.

For example, Opus encountered 39 such runs and later cited a pair clear of both flags in 38. This records a sequence of actions. It cannot prove the model's reason, and the review does not require the final report to pass all other tests. Simultaneous calls cannot show that one result prompted the other. See the [implementation](trajectories.py).

### Did the agent recover from reported simulator errors?

| Model | Outages | Other errors | Affected runs | Pair later | Later pair clear | Also passed | Also exact |
|---|---:|---:|---:|---:|---:|---:|---:|
| Opus, medium | 8 | 0 | 0 | 0 | 0 | 0 | 0 |
| Haiku, medium | 8 | 21 | 20 | 16 | 16 | 14 | 12 |

Here outages count deliberately unavailable simulation calls. Other errors include rejected inputs and computations without a finite half-rise. Affected runs had at least one of those other errors. Both cited calls must occur on turns after the last such error. If both temperature curves and the time window check out, the pair is clear. The last two columns require a clear pair plus the historical grade, then exact attribution as well. This is descriptive and allows the agent to change the inputs.

### A limit of the numerical reference

In Haiku’s plain `unit_trap-01` repeat 1, calls 6 and 7 stopped at 0.8 milliseconds. The expected signal there was only 5.6 × 10⁻⁹² of the plateau. A series approximation that treats a signal this small as zero works well for absolute temperature error. A half-rise expressed relative to that zero signal has no meaning.

The original supplementary replay stopped on that disagreement. The [offline reader](flash.py) evaluates the very early pulse integral in closed form. It checks the answer against two reflected-source integrals and verifies that the complete window is too short even without calculating the early half-rise. The time to half that tiny observed rise was 0.7974 ms. The time to half the plateau was 93.8554 ms. The model ultimately cited calls 9 and 10, which ran to 400 ms. No historical grade, report or simulation changed. See amendment 70.

## How we handled the pilots

The original interface rejected eight of 37 responses containing Markdown fences. On four 1A pilot pairs, the first intended engineering actions matched even though the registered outcome was 0/4 without advice and 4/4 with it. We kept every original grade. After [amendment 64](../prereg/AMENDMENTS.md), fresh pilots used the same constrained JSON interface and local validation in both conditions. The new 1A arms each passed 4/4, and the new 1B arms each passed 6/6, plus two reversed-order branches. These pilots used new systems. They do not estimate a treatment effect.

The first workflow pilot exposed a separate ambiguity. Two of three Python reservoir sessions returned an eighth column containing time. All seven pressure columns exactly matched the retries on both input sets and grids. We retained those errors, clarified only the array contract, and repeated the pilot with six new matched systems. No extra time column appeared in the second round. Both rounds passed 18/18 and both are excluded from the main sample.

## Reproduce the counts

From the repository root with Python 3.11 or newer, no installation or network connection is needed.

```sh
python results/recount.py
python -m unittest discover -s results -p 'test_recount.py'
```

Run `python -m extension` to check the completed study from the exported records. The original `results.flash report` incorporated amendment 70 using retained journals. The earlier `modelcost report` stopped at the early-signal disagreement described above. Neither command is needed here. The model protocols and comparison logic remain fixed.

The recount checks the file manifest, rejects missing pairs, recomputes the contrasts, separates earlier spending and checks the supplemental criteria against the released measurements. 1A and 1B have distinct prespecified questions. The 36-system workflow study and the one-change follow-up each have their own two-contrast Holm family. The paired model comparisons form another family.

| File | Unit and meaning |
|---|---|
| [cases.csv](cases.csv) | A main branch or session, including its initial reading, limit, independent value, actions, citation, physical evidence flag and API usage cost. Heat time is in seconds and reservoir drawdown is in bar. Count shared 1B inspection cost once per case. |
| [2-main-numerical.csv](2-main-numerical.csv) | The final calculation in each workflow on both the original and undisclosed input. Errors are percentages. Duration applies to heat. Material balance applies to flow. Only available trajectories enter error summaries. |
| [choices.json](choices.json) | All four physical paths per main reservoir, simulated on both inputs. Used by the offline explorer. |
| [2b-main-cases.csv](2b-main-cases.csv) | The new one-change test, including order, first action, residual estimates, both inputs’ evidence flags and the final report. |
| [model-trajectories.csv](model-trajectories.csv) | Earlier suspect calculations and later cited physical evidence for every completed main trial. |
| [model-reports.csv](model-reports.csv) | One laser-flash trial, with stage, model, tool version, grade, comparison times in seconds, additional diagnostics and transcript hash. Blank values are unavailable. Pilot rows stay separate. |
| [usage.csv](usage.csv) | Input, cached, created and output tokens by model and stage. USD amounts are usage-based estimates at the registered list prices. The historical flag separates prior activity. Local compute and human review are unpriced. |

The exported rows let readers verify arithmetic. Reproducing every grade, submitted solver and price receipt from scratch requires the retained private journals. The source archive excludes those journals and all new live credentials and approvals. The original public study files remain as they were.

[Interface and limits](../investigations/README.md) · [Recovery measures](../recovery/SCORECARD.md) · [Diagnostic comparison](../study1b/DESIGN.md) · [Three workflows](../environments/README.md) · [One-change study](../triage/PROTOCOL.md) · [Model comparison](../modelcost/README.md) · [Amendments](../prereg/AMENDMENTS.md)
