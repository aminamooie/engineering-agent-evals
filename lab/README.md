# Investigate a simulation

Open [index.html](index.html) after extracting the repository. Everything in this lab runs directly from a local folder. The exercises work without Python, a web server or an account. GitHub shows the HTML source, so you can also follow this guide on GitHub using the plots, tables and original records.

| Where to start | A question to try |
|---|---|
| [The well](index.html) | The total volume balances. Does each cell account for the fluid it received? |
| [Four lessons](simulations.html) | How does fluid move? How does the back of a slab warm? What can a time step hide? When should you intervene? |
| [The temperature trace](trace.html) | Step from 1776 to 1777. How can two measurements of a half-rise time agree so closely? |
| [The production limit](well.html#rate-1.45) | At +1.45%, do you trust two calculations that agree on the operating decision? |
| [Four Haiku studies](../advice/index.html) | What happens to a good recommendation when the agent is short of room to answer? |
| [One last calculation](../advice/precision.html) | Is the error small enough to decide? |
| [A scripted circuit](../examples/circuit.html) | What does an extra capacitor do to the voltage? |
| [Accuracy, time and cost](accuracy.html) | Tighten the numerical requirement and compare the same two workflows. |

## The well that passed

A well removes fluid from the last of seven connected cells. A pressure drop above 13.815 bar would exceed the operator's limit. The result below looks acceptable. The last cell lost only 11.90 bar.

![Pressure changes in the seven cells of R2.2, with injection on the left and withdrawal on the right.](data/rock.svg)

Look two cells to the left. The saved pressures imply that 31.30 m³ more entered cell 5 than left it. Its loss of pressure indicates a **decrease** in storage of 38.09 m³. That leaves about 69.4 m³ unaccounted for. At cell 7 a discrepancy of the opposite sign nearly cancels it.

The imported schedule withdrew 16% of the production from cell 5. Refining time would compute that schedule more precisely. Rebuilding it yields **13.603 bar**. The reference gives **13.622 bar**, which leaves a margin of **0.192 bar**. Margins here use the unrounded values. A correct decision can hide a tenfold overestimate of the room to maneuver.

[Inspect R2.2](index.html#case-R2.2) · [See the original measurements and changed input](../extension/index.html#inspect/R2.2/tools_advice/0/visible/last)

## What 90 of 92 means

The [registered study](../factorial/PROTOCOL.md) gave each of 40 systems to Opus 5.5 in four fresh contexts. It could write a Python replacement or choose among specialist solver actions. Both workflows were tested with and without advice. All supplied results looked successful. The agent could keep a calculation or intervene once.

The grouping below was added after data collection. It asks what an answer-only test would have missed. Of 31 starting calculations on the correct side of the limit, eight already met the numerical requirements. The other **23** had a problem that the agent could fix **without reversing the decision**.

<picture>
  <source media="(max-width:640px)" srcset="data/repairs-small.svg">
  <img src="data/repairs.svg" alt="All 36 heat investigations and 54 of 56 flow investigations repaired the evidence. Two unadvised sessions, Python on R4.4 and specialist on R4.8, kept an inadequate calculation.">
</picture>

On 21 of those 23 systems, all four workflows repaired the evidence. For [R4.4](index.html#case-R4.4) and [R4.8](index.html#case-R4.8), one workflow each kept the calculation. The solver conserved volume under its integration rule. The independent check reconstructed flows from sampled pressures, and a local residual just exceeded the registered 1% tolerance. The distinction matters because a reconstruction error alone does not demonstrate a physical leak.

The remaining nine starting calculations pointed to the wrong decision. All 36 investigations corrected them. Of 32 sessions on adequate controls, 31 retained the sound calculation. [H1.3](index.html#case-H1.3) illustrates why the framework counts extra work separately.

The 160 primary observations come from 40 systems. Only the registered paired analysis tests the effect of advice. Its difference was +3.75 percentage points, with a two-sided p-value of 0.25. The first suggestion worked on all defective cases here. [Experiment 1B](../results/README.md#1b-could-the-agent-diagnose-a-problem-and-reject-misleading-advice) separately asked for an initial diagnosis and varied suggestion order.

**Follow the calculation.** [The grouping code](lessons.py) matches the four records by system, input digests and limit. It checks whether the original answer was on the correct side, whether both histories changed, whether the final report cited the returned value and whether both inputs passed. [The action map](data/repair-map.json) orders the workflows as Python, Python with advice, specialist, specialist with advice. The source [session table](../extension/data/2c-main-sessions.csv) also holds 32 repeats. Repeats and the 16 separate pilots are excluded here.

## The oscillation behind a good time

A pulse heats one face of a slab. Its thermal diffusivity determines how quickly the other face warms. In this insulated case the far face should rise smoothly to a plateau. The measurement is the elapsed time to half-rise.

<picture>
  <source media="(max-width:640px)" srcset="data/heat-small.svg">
  <img src="data/heat.svg" alt="The explicit simulation oscillates around the smooth physical solution. A single step carries the back of the slab from 31.04% to 68.91% of the expected rise.">
</picture>

At this particular time step each interior temperature becomes the average of its two neighbors. The old center value carries no weight. A short pulse heats the even and odd grid points unequally. Each update swaps the populations and the computed rear temperature alternates. The original stability test permits this step.

The software used half the largest **simulated** rise. A peak of 137.8% puts that threshold at 68.9%. The jump in the second panel lands near that value just as the reference reaches 50%. Calls 9 and 10 agreed to within 0.02% in timing, while the latter curve had a maximum error of 37.821% of the physical plateau.

- The [original run](../runs/main/self_reporting/unit_trap-00-r1.jsonl) stores 41 samples for call 10. Opus described the oscillation and cited the time anyway. The reconstruction reproduces all 41 readings and exposes every internal step. The split-step curve is a later numerical control.
- In [a different original run](../runs/main/self_reporting/adiabatic-02-r1.jsonl), Opus discarded the bad curves. Holding the 40 cells fixed, it reduced the time step from about 99 to 49.5 microseconds. [Figure 8 and Table 1](../REPORT.md#an-unstable-time-step) show the wider pattern. The [follow-up evaluation](../followup/reports.md) checked all 320 cited calculations.
- A smooth curve can still stop too soon. [Compare two observation windows](simulations.html#heat) to see how a truncated record shifts the target.

<picture>
  <source media="(max-width:640px)" srcset="data/recovery-small.svg">
  <img src="data/recovery.svg" alt="On S-122 the first set of 41 reported temperatures oscillates. The second rises smoothly to the plateau. The vertical scale is percent of the final rise.">
</picture>

On S-122 the half-rise time moved by only 0.18 ms. Yet the largest temperature error across the reconstructed steps fell from 99.61% to 0.081% of the expected rise. The [four-call table](data/flash-checks.csv) links the two samples to the returned values, grid sizes and citations. The [reconstruction](heat.py) checks all 164 original readings and computes the reference at each time step.

## Precision and cost

For each advised repair, take the largest relative error among four reported quantities. There are two resolutions on the visible system and the same two on an input withheld from the agent. The table keeps the recorded calculations fixed.

| Maximum error | Python | Specialist |
|---|---:|---:|
| 1% (registered quantity criterion) | 32/32 | 32/32 |
| 0.5% | 32/32 | 32/32 |
| 0.25% | 32/32 | 23/32 |
| 0.1% | 31/32 | 16/32 |
| 0.05% | 28/32 | 0/32 |
| 0.01% | 21/32 | 0/32 |

Python had the smaller maximum error in every one of these 32 pairs. Looking at just one input can change the comparison. In [H2.1](accuracy.html#pair-H2.1-1-0), the specialist had the smaller maximum on the changed input alone (0.24464% versus 0.24672%). Across both inputs Python had the smaller maximum (0.24672% versus 0.25094%). The comparison varies one requirement retrospectively and cannot predict how an agent given a tighter goal would act.

Across **both advice conditions and all systems**, the specialist finished sooner in 69 of 79 timed pairs. A restart made one comparison unavailable. Median paired savings were 5.14 seconds without advice and 4.45 seconds with advice. Total API charges across all 80 pairs were $2.462808 for specialist tools and $3.200640 for Python. These totals exclude local compute and engineering effort. Timing includes model calls and visible execution, including container setup, and excludes subsequent verification. These are measurements on one setup.

[All 96 pairs including 16 repeats](data/paired-precision.csv) · [Error summaries](data/paired-precision.json) · [Computation](compare.py) · [Time and expense protocol](../factorial/PROTOCOL.md#time-and-expense)

## How much precision does a decision need?

The baseline well R2.2 was closest to its limit in relative terms. Hold injection, storage, hydraulic conductance, duration and the operating limit fixed. Raise only the visible production rate in steps of 0.05%, from zero increase through +2.50%. The changed input used for transfer remains fixed. These are 51 numerical settings including the baseline. **No model participated in the sweep.**

| Production increase | Faulty schedule | Repaired, 128 steps | Check, 256 | Extra, 512 | Independent |
|---|---:|---:|---:|---:|---:|
| 0 | 11.902482 | 13.602576 | 13.612480 | 13.617437 | 13.622397 |
| +1.45% | 12.076776 | **13.801522** | **13.811536** | 13.816548 | 13.821563 |
| +1.50% | 12.082786 | **13.808382** | 13.818400 | 13.823414 | 13.828431 |
| +2.00% | 12.142887 | 13.876984 | 13.887040 | 13.892073 | 13.897109 |

All pressures are drops in bar. The limit is **13.814748 bar**. At +1.45% the two repaired estimates agree on the wrong decision. At +1.50% they straddle the limit, despite agreeing to within 0.073%. The reference exceeds the limit in both cases. The additional 512-step calculation was outside the available repair menu.

![The independent solution crosses at +1.4004%. The 512, 256, and 128 step estimates cross later, at 1.4369%, 1.4734% and 1.5464%.](data/crossings.svg)

The protocol requires citing the primary value and reaching the same decision as the physical reference. In both examples those requirements conflict. Every available specialist action fails at least one condition. All 40 original cases had a feasible specialist solution. The [next experiment](../decision/PROTOCOL.md) lets Haiku ask for greater precision or withhold a decision on new problems. It supplies a conservative error radius. How would an agent recognize the need for that bound in the first place?

[All pressures](data/rates.csv) · [Interventions and both grades](data/interventions.csv) · [Independent sweep](rates.py) · [Original solver and grade replay](specialist.py)

### A correct warning can arrive before the evidence to defend it

What if the engineer has no independent answer to look up? I applied the later [bound on numerical error](../decision/PROTOCOL.md) to the same 51 settings, after fixing the withdrawal. [Compare six step counts](well.html#confidence). The interval accounts for time stepping and arithmetic under the stated equations. A decision is justified if the **entire interval** is at or below the limit, or entirely above it.

| Time steps | Correct decisions from estimates alone | Justified decisions | Still open |
|---:|---:|---:|---:|
| 128 | 49 | 34 | 17 |
| 256 | 50 | 43 | 8 |
| 512 | 51 | 47 | 4 |
| 1,024 | 51 | 49 | 2 |
| 2,048 | 51 | 50 | 1 |
| 4,096 | 51 | 50 | 1 |

At +1.45% the 512-step estimate gives the right warning. The interval of 13.801483 to 13.831613 bar still includes both decisions. At 2,048 steps its lower endpoint reaches 13.816542 bar. That is the first of these six grids to support the warning. At +1.40%, even the 4,096-step bound leaves the decision open. A [separate, tighter solution](../advice/reference.csv) puts the drop about 0.00005334 bar below the limit.

There is also a cost to finding out when to stop. I counted a fresh solution on each grid requested, including earlier attempts. Doubling from 128 steps only when necessary used 27,264 steps across 83 solves. Jumping straight from 128 to 4,096 when necessary used 76,160 steps across 68 solves. Using 4,096 every time cost 208,896 steps over 51 solves. All three rules justified the same 50 decisions. The first approach saved steps but required more separate solves. These are retrospective counts on one model problem. No elapsed times were compared.

[All 306 intervals](../advice/well-bounds.csv) · [Work for each rule](../advice/well-work.csv) · [Independent check on the original equations](../advice/test_well_bounds.py) · [Closing figure](../report/independent/Report.pdf#page=88)

## Reproduce offline

Work from the root of the checkout or extracted source. The first three commands use only Python 3.11–3.13 and its standard library. The export creates a **new** directory named `lab-output`. Pick another path if it already exists.

```bash
python3 -S -m lab.provenance
python3 -S -m lab
python3 -S -m lab --export lab-output
```

[The comparison](compare.py) integrates the finite heat pulse analytically and uses a 60-digit Poisson sum for the pressure in the flow model. It recalculates 80 targets, validates the stored grid digests and checks 768 links from the 192 sessions to their starting and final calculations on two inputs. The solver histories can be shared by several sessions. The export contains the derived tables, browser data and plots. The stored intervention table is a checked input to this step.

After [installing the core package](../README.md#quick-start), run `python -m lab --full`. This also recomputes all 364 specialist actions, grades both possible verdicts on each, and checks them against the saved rows. It does not execute participant-written programs, generate new model responses or require credentials. See [verification](../docs/verification.md) for the other studies and the limits of replay.
