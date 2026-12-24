# Interactive lab

This folder holds five interactive pages, the code and data behind them, and several calculations that I made after the main studies had ended. No model took part in those calculations.

To use the pages, download the repository and open [index.html](index.html) in a browser. They run from a local folder, without Python, a server or an account. GitHub shows only their source code.

| Page | What you can do |
|---|---|
| [index.html](index.html) | Pick a problem from the four-workflow study, judge the starting calculation, and see what the agent did in each workflow |
| [simulations.html](simulations.html) | Learn the physics in four short lessons on fluid flow, heating, time steps and the choice to repair |
| [trace.html](trace.html) | Step through the temperature curve that gave the right time for the wrong reason |
| [well.html](well.html) | Raise the pumping rate until two agreeing calculations point to the wrong answer |
| [accuracy.html](accuracy.html) | Tighten the accepted error and compare Python with ready-made tools |

Pages for the Haiku studies are in [advice/](../advice/README.md), and a circuit example is in [examples/](../examples/circuit.html). The [glossary](../docs/glossary.md) defines the terms used below. A code such as R2.2 names one problem of the [four-workflow study](../extension/README.md#four-workflows).

## Right answer, wrong margin

Problem R2.2 is a line of seven connected cells. Fluid is injected into cell 1 and withdrawn from cell 7, and the pressure at cell 7 may drop by at most 13.815 bar. The starting calculation predicts a drop of 11.90 bar, so the limit appears to be met with room to spare.

![Pressure changes in the seven cells of R2.2, with injection on the left and withdrawal on the right.](data/rock.svg)

Cell 5 shows that something is wrong. According to the saved pressures, 31.30 m³ more fluid entered it than left it. Its falling pressure means that it lost 38.09 m³ of stored fluid. About 69.4 m³ is therefore unaccounted for. Cell 7 has nearly the same discrepancy with the opposite sign, so the total for the whole line looks right.

The cause is a pumping schedule that takes 16% of the fluid from cell 5 instead of cell 7. Smaller time steps would only compute the wrong schedule more precisely. Rebuilding the schedule gives **13.603 bar**, and the independent solution is **13.622 bar**. The limit is still met, but the true margin is 0.19 bar, a tenth of the 1.91 bar that the starting calculation suggested.

[Open R2.2 in the lab](index.html#case-R2.2) or [see the original numbers and the second set of inputs](../extension/index.html#inspect/R2.2/tools_advice/0/visible/last).

## What 90 of 92 means

In the four-workflow study, Opus 5.5 attempted each of 40 problems in four separate sessions. It wrote Python or used ready-made tools, with and without advice, and could replace the starting calculation once. All 160 answers were right. After the study, I grouped the problems by what their starting calculations suggested.

| Starting calculation | Problems | Complete sessions |
|---|---:|---:|
| Sound | 8 | 31 of 32 |
| Faulty, pointing to the right answer | 23 | **90 of 92** |
| Faulty, pointing to the wrong answer | 9 | 36 of 36 |

<picture>
  <source media="(max-width:640px)" srcset="data/repairs-small.svg">
  <img src="data/repairs.svg" alt="The calculation was repaired in all 36 heat sessions and 54 of 56 flow sessions. Without advice, the agent kept the original calculation on R4.4 in Python and on R4.8 with tools.">
</picture>

The middle group shows what an answer key would miss. On 21 of its 23 problems, all four workflows repaired the calculation. On [R4.4](index.html#case-R4.4) and [R4.8](index.html#case-R4.8), one workflow each kept a calculation whose cell balance was just outside the accepted 1%. The solver conserves fluid under its own time-stepping rule, and the imbalance appears when the flow is worked out from the saved pressures. It is a numerical error and not a sign of a physical leak. In the first group, one session replaced a sound calculation on [H1.3](index.html#case-H1.3).

The 160 sessions come from only 40 problems, and this grouping was not planned. The planned comparison concerns advice, which raised complete sessions by 3.75 percentage points (p = 0.25). The first suggestion worked on every faulty calculation in this study. [Study 1B](../results/README.md#1b-could-the-agent-diagnose-a-problem-and-reject-misleading-advice) varied the order of the suggestions.

*How the count is made.* [lessons.py](lessons.py) matches the four sessions on each problem and checks four things. Was the starting answer right? Did the simulated history change? Did the report cite the returned value? Do both sets of inputs pass? The [repair map](data/repair-map.json) lists the workflows in the order Python, Python with advice, tools, tools with advice. The [session table](../extension/data/2c-main-sessions.csv) also contains 32 repeats, which are left out here, as are the 16 pilot sessions.

## The oscillation behind a good time

A pulse heats one face of a slab, and the time the other face takes to reach half of its final rise reveals how quickly the material conducts heat. In an insulated slab the far face warms smoothly to a steady value.

<picture>
  <source media="(max-width:640px)" srcset="data/heat-small.svg">
  <img src="data/heat.svg" alt="The explicit simulation oscillates around the smooth physical solution. A single step carries the back of the slab from 31.04% to 68.91% of the expected rise.">
</picture>

This simulation used the longest time step that its solver allows. At that step, the new temperature of each interior point is exactly the average of its two neighbors, and its own old value has no influence. A short pulse heats odd and even points unequally, and every step swaps the two groups, so the computed temperature jumps back and forth.

The software then took half of the highest *simulated* temperature as its target. The peak was 137.8% of the final rise, so the target was 68.9%. Near that moment, every second reading is too high by almost the same factor, so one of them reaches the target just as the true curve passes 50%. The two errors nearly cancel, and the time is off by only 0.01%. The two simulations that the agent cited agree within 0.02% on the time, while the temperature in one of them is wrong by up to 37.8% of the final rise.

- The [recorded session](../runs/main/self_reporting/unit_trap-00-r1.jsonl) holds 41 temperatures for this simulation. Opus described the oscillation and cited the time anyway, because it agreed with the exact solution. My reconstruction reproduces all 41 and shows every step in between.
- In [another session](../runs/main/self_reporting/adiabatic-02-r1.jsonl), Opus rejected the distorted curves. It kept the 40 cells and halved the time step from about 99 to 49.5 microseconds. The [original report](../REPORT.md#an-unstable-time-step) shows how often each happened, and a [follow-up](../followup/reports.md) checked all 320 cited simulations.
- A smooth curve can also mislead if the recording stops too soon. [Compare two recording lengths](simulations.html#heat).

<picture>
  <source media="(max-width:640px)" srcset="data/recovery-small.svg">
  <img src="data/recovery.svg" alt="On S-122 the first set of 41 reported temperatures oscillates. The second rises smoothly to the plateau. The vertical scale is percent of the final rise.">
</picture>

The figure above shows the second session, record S-122. Halving the time step moved the half-rise time by only 0.18 ms, but the largest temperature error fell from 99.61% to 0.081% of the final rise. The [table of four simulations](data/flash-checks.csv) links both curves to the returned values, and [heat.py](heat.py) checks all 164 recorded temperatures and computes the reference at every step.

## Precision and cost

For each repair made with advice, I took the largest relative error of its reported values, over both resolutions and both sets of inputs. The table counts how many of the 32 repairs per workflow stay within a given error.

| Largest accepted error | Python | Tools |
|---|---:|---:|
| 1% (the limit in the study) | 32 | 32 |
| 0.5% | 32 | 32 |
| 0.25% | 32 | 23 |
| 0.1% | 31 | 16 |
| 0.05% | 28 | 0 |
| 0.01% | 21 | 0 |

Python had the smaller error in all 32 pairs. It matters that both sets of inputs count. On [H2.1](accuracy.html#pair-H2.1-1-0), tools were slightly more accurate on the second set alone (0.24464% against 0.24672%), and Python over both (0.24672% against 0.25094%). The table changes one requirement after the fact. It does not predict what an agent would do if it were asked for more precision.

Tools were faster in 69 of 79 timed pairs, counting both advice settings and all 40 problems. The median saving was 5.14 s without advice and 4.45 s with it. Tools cost $2.46 in model charges and Python $3.20. The times include the model's replies, starting the container and running the calculation, on one computer. They leave out grading, local computing and the work of building the tools. One pair has no valid time because a session was interrupted.

*Data and code:* [all 96 pairs, including 16 repeats](data/paired-precision.csv), [summaries](data/paired-precision.json), [the calculation](compare.py) and [the plan for time and cost](../factorial/PROTOCOL.md#time-and-expense).

## How much precision does a decision need?

R2.2 was the flow problem closest to its limit in relative terms. I kept everything about it fixed except the pumping rate, which I raised in steps of 0.05% up to an increase of 2.50%. That gives 51 rates, including the original one. **No model saw these variations.**

| Increase in rate | Faulty schedule | Repaired, 128 steps | Repaired, 256 steps | Repaired, 512 steps | Independent solution |
|---|---:|---:|---:|---:|---:|
| 0 | 11.902482 | 13.602576 | 13.612480 | 13.617437 | 13.622397 |
| +1.45% | 12.076776 | **13.801522** | **13.811536** | 13.816548 | 13.821563 |
| +1.50% | 12.082786 | **13.808382** | 13.818400 | 13.823414 | 13.828431 |
| +2.00% | 12.142887 | 13.876984 | 13.887040 | 13.892073 | 13.897109 |

All values are pressure drops in bar, and the limit is **13.814748 bar**. Bold values lie on the wrong side of it. At +1.45%, the two resolutions of the tool (128 and 256 steps) agree on the wrong answer. At +1.50% they lie on either side of the limit, although they differ by only 0.073%. In both cases the independent solution is above the limit. The 512-step calculation was not available to the agents.

![The independent solution crosses at +1.4004%. The 512, 256, and 128 step estimates cross later, at 1.4369%, 1.4734% and 1.5464%.](data/crossings.svg)

A supported answer has to match both the cited value and the reference. In these two examples none of the ready-made repairs allows that. None of the 40 problems in the study had this defect. The [next study](../decision/PROTOCOL.md) let Haiku ask for more precision or withhold judgment, and gave it a bound on the error. Whether an agent would notice by itself that it needs such a bound is an open question.

*Data and code:* [all pressures](data/rates.csv), [every repair and both possible answers](data/interventions.csv), [the variation of the rate](rates.py) and [the solver and grades](specialist.py).

### When does the error bound justify an answer?

An engineer usually has no independent solution to compare with. I therefore applied the [error bound](../decision/PROTOCOL.md) from the later study to the same 51 rates, using the repaired schedule. The bound covers the error from the time steps and from the arithmetic, for the stated equations. An answer is justified if the **whole interval** around the estimate is at or below the limit, or if all of it is above. You can [compare six step counts](well.html#confidence) on the page.

| Time steps | Estimate on the right side | Answer justified by the bound | Still open |
|---:|---:|---:|---:|
| 128 | 49 of 51 | 34 | 17 |
| 256 | 50 of 51 | 43 | 8 |
| 512 | 51 of 51 | 47 | 4 |
| 1,024 | 51 of 51 | 49 | 2 |
| 2,048 | 51 of 51 | 50 | 1 |
| 4,096 | 51 of 51 | 50 | 1 |

At +1.45%, the estimate with 512 steps is already on the right side, but its interval of 13.801483 to 13.831613 bar still contains the limit. With 2,048 steps the lower end reaches 13.816542 bar, and the answer is justified. At +1.40%, even 4,096 steps leave the question open. A [more precise solution](../advice/reference.csv) puts the drop only 0.00005 bar below the limit.

I also counted the computing needed to reach a justified answer, starting from nothing at each resolution.

| Rule | Simulations | Time steps in total | Answers justified |
|---|---:|---:|---:|
| Start at 128 steps and double when needed | 83 | 27,264 | 50 |
| Start at 128 steps, then go straight to 4,096 | 68 | 76,160 | 50 |
| Always use 4,096 steps | 51 | 208,896 | 50 |

Doubling needs the fewest steps and the most separate simulations. These are counts for one problem, made after the fact, and I did not measure the time.

*Data and code:* [all 306 intervals](../advice/well-bounds.csv), [work for each rule](../advice/well-work.csv), [an independent check against the original equations](../advice/test_well_bounds.py) and [the figure in the report](../report/independent/Report.pdf#page=75).

## Reproduce offline

Run these commands from the top folder of the repository. They need only Python 3.11 to 3.13. The last one creates a new folder called `lab-output`. Choose another name if it already exists.

```bash
python3 -S -m lab.provenance
python3 -S -m lab
python3 -S -m lab --export lab-output
```

The first command checks that the historical files are unchanged. The second recomputes 80 independent solutions, checks the fingerprints of the saved simulations, and follows 768 links from the 192 sessions to their starting and final calculations. The third also writes the tables, page data and plots.

After [installing the package](../README.md#quick-start), `python -m lab --full` also recomputes all 364 results that the tools can produce and grades both possible answers for each. It does not run the agents' programs, call a model or need an account. The [verification guide](../docs/verification.md) covers the other studies.
