# Results of the earlier studies

This folder holds the results, data and recount code for the studies completed by 18 December 2026. The agent is Claude Opus 5.5 at medium effort, and the last comparison adds Claude Haiku 5.5.

| Study | Question | Problems |
|---|---|---:|
| [Recovery (1A)](#1a-did-advice-help-the-agent-recover) | Does advice help the agent recover from faulty calculations, missing data and tool outages? | 64 |
| [Diagnosis (1B)](#1b-could-the-agent-diagnose-a-problem-and-reject-misleading-advice) | Can the agent name a fault before it sees any advice? | 48 |
| [Two repairs (2)](#2-do-ready-made-tools-improve-on-python) | Do ready-made tools improve on Python? | 36 |
| [One repair (2B)](#2b-what-happens-if-there-is-only-one-opportunity-to-change-the-calculation) | What happens when the agent can change the calculation only once? | 24 |
| [Two models (3)](#3-how-do-opus-and-haiku-compare-on-the-original-measurement) | How does Haiku compare with Opus on the original measurement? | 40 |

Later results are in [extension/](../extension/README.md) (four workflows, and the completed comparison of three models) and [advice/](../advice/README.md) (the studies with Haiku). [The findings page](../docs/findings.md) summarizes all of them.

Open [index.html](index.html) from a local copy to inspect individual cases, or read the [illustrated guide](Engineering-judgment.pdf) of 18 December, in which I have since corrected one sentence. In every study, the agent receives a finished simulation, may repair it, and says whether a design limit is met. *Advice* is an ordered list of suggested repairs that a fixed rule derives from the same numbers. The [glossary](../docs/glossary.md) defines the other terms. Pilots, scripted controls and deliberately altered reports are not part of the results.

## 1A. Did advice help the agent recover?

Opus succeeded on all **64 problems** with and without advice. In each setting, 56 sessions ended with a supported answer and eight with a justified request for missing data. The problems include 24 misleading calculations, eight corrected inputs and eight tool outages. All 64 pairs tied (exact two-sided sign test, p = 1). A tie on this sample does not show that the two settings are equivalent.

| | First repair fixed the planted fault | Unnecessary recalculations | All recalculations |
|---|---:|---:|---:|
| Without advice | 18 of 20 | 1 | 47 |
| With advice | 20 of 20 | 5 | 49 |

In 32 pairs, the advised agent saw a suggestion at the start. In two of these it rebuilt a faulty schedule at once, which saved one repair each time. In four others, only the advised agent recalculated something that was already sound. The other 32 pairs had identical opening messages, and two of them still began differently. These comparisons describe behavior and were not planned tests.

**An example.** In `main-flow-misplaced-0`, the simulation predicted a pressure drop of 10.586 bar, below the limit of 11.295 bar. The line as a whole balanced to within 0.01 m³, but the last two cells were off by −62.65 and +62.65 m³. One fifth of the fluid had been withdrawn from the wrong cell. With and without advice, the agent rebuilt the schedule and got 12.232 bar, above the limit. The independent solution is 12.246 bar.

## 1B. Could the agent diagnose a problem and reject misleading advice?

Each of 48 problems appeared three times, once with a sound calculation and twice with different faults. Opus had to say what was wrong before it saw any suggestion, and cite a number as evidence. The diagnostic criteria were part of its instructions. For example, a final temperature rise below 0.99, with no drop larger than 0.005 along the way, meant that the recording had stopped too early.

* The agent named all 96 faults and accepted all 48 sound calculations. For 30 of the 96 faults, trusting the starting value would have given the wrong answer.
* Each diagnosis was then continued twice, once without advice and once with it. All 144 continuations in each setting were complete, so the planned comparison is a tie (p = 1).
* In 48 heat cases, I also reversed the order of the suggestions. The agent's repair did not change in any of them. In 24 sound cases with an unnecessary warning, it left the calculation alone.

There were 336 continuations in all. They share their opening diagnoses, so they are not 336 independent sessions. Since the agent made no mistake in the first step, the study could not show whether advice would have rescued one.

**An example.** In `c635030a61a20ab2678c`, the recording stopped when the slab had completed 91.13% of its warming. The solver measured the time to half of the highest temperature it had seen, which is too early. The list of suggestions put finer time steps first, but Opus extended the recording. The half-rise time moved from 0.17567 s to 0.18735 s, past the limit of 0.18431 s.

In studies 1A and 1B, every session had numbers chosen for the task and a fixed set of actions. The results show how the agent judged with criteria that it was given. They do not show that it would find such criteria on its own.

## 2. Do ready-made tools improve on Python?

Each of 36 new problems appeared three times, with the same equations, inputs, starting calculation and limit. The agent could keep the calculation or replace it up to twice. In workflow A it wrote Python programs, which ran in an isolated environment. In workflow B it used ready-made tools, and in workflow C the same tools with advice. Every final calculation also had to work on a second set of inputs that the agent never saw.

| Workflow | Supported | First repair worked | Replaced sound work | Recalculations | Model charges |
|---|---:|---:|---:|---:|---:|
| A. Python | 36 of 36 | 24 of 24 | 5 of 12 | 29 | $1.373 |
| B. Tools | 36 of 36 | 19 of 24 | 2 of 12 | 31 | $1.236 |
| C. Tools with advice | 36 of 36 | 18 of 24 | 5 of 12 | 35 | $1.308 |

All 36 problems tied in both planned comparisons, with adjusted p-values of 1. The workflows differed in how they got there and in what they cost.

* **Python needed fewer attempts.** The agent wrote 29 programs, with Fourier series for 13 heat problems and matrix exponentials for 16 flow problems. The median error of the final calculations was 0.019% with Python, 0.220% with tools and 0.177% with tools and advice, counting each session's largest error. I ran all 58 program executions again in isolation.
* **Tools cost less overall.** Model charges were 9.96% lower than with Python, and lower on 22 of 36 problems. The saving came from the heat problems. On the flow problems, tools cost $0.690 and Python $0.641. Local computing and the work of building the tools are not included.
* **The first suggestion could waste a repair.** On six flow problems the time steps were too long, and single cells did not balance. The original rule suggested rebuilding the schedule before refining the time steps. In 11 of the 12 sessions with tools the agent rebuilt first, five times without having seen any advice. The schedule was already correct, so none of these repairs changed the result. Finer time steps alone would have worked on all six. With two repairs allowed, every session still recovered.

In the Python workflow, the agent also received the equations, the starting calculation, accuracy targets and a precise output format. The study compares three well-equipped workflows. It does not measure a model's general engineering ability.

### Why rebuilding the schedule can change nothing

The software estimates the flow between cells from the saved pressures by the trapezoidal rule. The solver itself uses the backward Euler method, which depends only on the pressure at the end of each step. When the steps are long, the two can disagree even though exactly the right amounts were injected and withdrawn. An imbalance in a cell can therefore point to a wrong schedule or to time steps that are too long.

I added a [diagnostic that compares the two resolutions](../diagnostics/README.md). An imbalance that is the same at both points to the schedule. One that shrinks with smaller steps points to the time steps. With only two resolutions, this remains a rule of thumb.

I tested the new rule offline, without an agent. A script followed the first suggestion for up to two repairs. It reached a sound calculation in 162 of 192 flow cases with the original rule and in all 192 with the revised one. The cases are six related variants of each of 32 problems. A separate solver reproduced all 1,536 simulations. In an [earlier test with 288 cases](../diagnostics/FIRST.md), the rule for heat problems had suggested nine unnecessary extensions.

### When is a heat experiment long enough?

In the diagnosis study, a recording counted as long enough once the slab had completed 99% of its warming. In a separate offline test, I measured two times on each simulated curve. One is the time to half of the highest temperature rise seen so far. The other is the time to half of the known final rise of an insulated slab. Comparing the two shows whether stopping early has shifted the result. The agents in these studies never received the second time.

A [revised rule based on this comparison](../diagnostics/PLATEAU.md) avoided all nine unnecessary extensions. On 32 new slabs with six related calculations each, a script using it made 19 fewer repairs and took 8.6% fewer numerical steps than a script using the old rule. Both ended with 192 of 192 sound calculations. The interactive page includes a curve that I altered on purpose. It gives both times correctly and still fails the check on the full history.

## 2B. What happens if there is only one opportunity to change the calculation?

After the previous study, I planned a [separate test](../triage/PROTOCOL.md) with 24 new flow problems. Each appears in three sessions with the same inputs and starting calculation, and the agent may replace the calculation once. The sessions differ only in their advice. One has none, one has the original rule and one has the revised rule.

Six starting calculations are sound, six take fluid from the wrong cell and twelve use time steps that are too long. In six of those twelve, the two resolutions agree within 0.5% although a cell is out of balance by more than 1%. Five starting values lie on the wrong side of the limit. The order of the three settings is balanced within every group of six problems.

| Advice | Correct | Supported | Complete | Replaced sound work | Repaired a faulty calculation | Model charges |
|---|---:|---:|---:|---:|---:|---:|
| None | 23 of 24 | 21 of 24 | 20 of 24 | 1 | 15 of 18 | $0.969 |
| Original | 23 of 24 | 17 of 24 | 17 of 24 | 0 | 11 of 18 | $0.966 |
| Revised | 24 of 24 | 22 of 24 | 22 of 24 | 0 | 16 of 18 | $0.963 |

| Planned comparison | Only the revised rule complete | Only the other complete | Ties | Change in points | p | Adjusted p |
|---|---:|---:|---:|---:|---:|---:|
| Revised against original | 5 | 0 | 19 | +20.8 | 0.0625 | 0.125 |
| Revised against none | 3 | 1 | 20 | +8.3 | 0.625 | 0.625 |

Neither difference is statistically significant after adjustment. [All 72 sessions](2b-main-cases.csv) are in one table.

| Complete sessions, six problems in each row | No advice | Original | Revised |
|---|---:|---:|---:|
| Sound | 5 | 6 | 6 |
| Fluid taken from the wrong cell | 6 | 6 | 6 |
| Time steps too long, resolutions disagree | 5 | 3 | 4 |
| Time steps too long, resolutions agree | 4 | 2 | 6 |

The revised rule changes the list in three ways. When the resolutions disagree, it gives the same repairs in the opposite order. When they agree, it adds finer time steps to the list. On three sound problems, it drops an unnecessary suggestion to rebuild. The problems were chosen to include these cases, so the table does not estimate how common each fault is in practice.

The pilot (four problems, 12 sessions) is not part of these results.

### When the answer and the calculation disagree

All 70 answers were right, and ten of them rested on inadequate calculations. Of the other 60 sessions, one had replaced a sound calculation, which leaves 59 complete.

* **A right answer that contradicts its evidence.** On `04be40215f721d4b18ae`, the original advice put rebuilding first, and Opus rebuilt the pumping schedule. It then said that the pressure drop exceeds the limit of 17.083 bar while citing 16.143 bar. The independent solution is 17.628 bar. The other two sessions refined the time steps and cited 17.616 bar. The two lists of advice differed only in their order.
* **A right answer that its calculation cannot support.** On `6dbed1148b88599f3773`, the two starting resolutions differed by 0.485% and the whole line balanced to better than 0.001%, but single cells were off by up to 1.734%, beyond the accepted 1%. Two sessions rebuilt the schedule, which changed nothing. Only the session with revised advice refined the time steps. All three said that the limit was exceeded, and only the refined calculation supports that.
* **No answer.** On `c40ba93dc68776081a76`, two final replies were cut off at the limit of 4,096 tokens. Both sessions had already used their one repair to rebuild a correct schedule, and their calculations were still faulty. A complete reply could not have changed the grade. Both count as failures. Counting pilots, 1,514 of 1,516 Opus replies were usable, and these were the two exceptions.

### Did the advice change what the agent did first?

Apart from the list of suggestions, the three opening messages were identical on every problem. I confirmed this from the fingerprints of the messages as they were sent.

* **Original against revised.** On the six problems where the revised rule added a repair, the first action changed in four, each time in favor of the revised rule. On the six where only the order changed, it changed once, again in favor of the revised rule. It never changed on the three problems where a warning was dropped or on the nine with identical messages.
* **Revised against none.** There were three gains and one loss. One of the gains, on `b4e7fe8204f6f5da2b6b`, came from two sessions with identical opening messages. The other five pairs with identical messages were complete both times.

The same message can lead to different outcomes. A single gain therefore cannot be credited to a particular suggestion with certainty.

### What if a script always followed the first suggestion?

I ran this comparison after the study, without a model. For each of the 24 problems I computed the result of all four possible actions on both sets of inputs. Each script below takes one fixed action, or follows the first suggestion and keeps the calculation when the list is empty. It then cites the last value and compares it with the limit.

| Script | Correct | Supported | Replaced sound work | Complete |
|---|---:|---:|---:|---:|
| Always keep | 19 | 6 | 0 | 6 of 24 |
| Always repeat | 19 | 6 | 6 | 0 of 24 |
| Always rebuild | 22 | 12 | 6 | 6 of 24 |
| Always refine | 21 | 18 | 6 | 12 of 24 |
| First suggestion of the original rule | 22 | 12 | 3 | 9 of 24 |
| First suggestion of the revised rule | 24 | 24 | 0 | 24 of 24 |

With the original rule, the script is complete on nine problems and Opus on 17. On the other eight, Opus chose a different first action, and each time that solved the problem. With the revised rule, the script is complete on all 24 and Opus on 22. Twice Opus passed over a useful suggestion and rebuilt a schedule that was already correct.

The script always cites its result exactly, which an agent may not. The comparison does not show how a model would respond to different instructions, or whether the rule would help on other problems. To recompute all 96 choices, run `python -m results.choices --check`. The [saved results](choices.json) include the errors for both sets of inputs.

## 3. How do Opus and Haiku compare on the original measurement?

In the original laser-flash study, the agent fits a material property, confirms it with a simulation and repeats the simulation at a higher resolution. Each of 40 records appears twice with plain tools and twice with tools that add diagnostic messages. Both models received the same instructions and tolerances.

| Trials, out of 160 unless stated | Opus 5.5 | Haiku 5.5 |
|---|---:|---:|
| Returned a report | 160 | 160 |
| **Passed the original rules** | **160** | **138** |
| Cited the exact confirmation time | 160 | 126 of 159 |
| Cited only the time from the other simulation | 0 | 23 |
| Distorted temperature history | 2 | 4 of 159 |
| Recording too short | 1 | 6 of 159 |
| **Passed the original and stricter rules** | **157** | **102** |
| Model charges | $16.68 | $0.675 |

* **Exact confirmation.** The reported time must equal the one returned by the cited confirmation, at the precision that the simulator gives. All 23 Haiku values that matched only the other simulation came from the finer one. A match cannot show which number the agent meant to quote.
* **Distorted history.** Somewhere on a cited curve the error is more than 1% of the slab's final temperature rise.
* **Recording too short.** Ending the simulation early shifts the half-rise time by more than 1%. For slabs that lose heat, the physical peak is the reference.
* **Stricter rules.** A trial must pass the original rules, cite the exact time and use a pair of simulations free of both physical faults. I developed these checks after seeing the Opus results and an early Haiku pilot. They do not replace the original grades.

Of the 138 Haiku reports that passed the original rules, 21 cited a number that matched only the finer simulation and eight matched neither exactly. Seven more cited the exact time but failed a physical check. Those 36 reports account for the whole difference between 138 and 102.

| Model | Replies | Tool calls | Charge per trial | Per trial passing the original rules | Per trial passing all rules |
|---|---:|---:|---:|---:|---:|
| Opus 5.5 | 906 | 1,467 | $0.1043 | $0.1043 | $0.1063 |
| Haiku 5.5 | 880 | 1,292 | $0.0042 | $0.0049 | $0.0066 |

The charges cover the whole main stage, including two interrupted Haiku trials that were repeated. Local computing is not included.

**Sonnet.** When this page was written, Sonnet 5.5 had completed only a pilot, in which it passed three of four trials. Its main trials were on hold, because the planned cost rule projected $11.99 against a limit of $9.80. After [amendment 72](../prereg/AMENDMENTS.md) raised the limit, Sonnet passed 157 of 160 trials. The [completed comparison](../extension/README.md#all-three-models-on-the-original-measurement) includes all three models and the statistical tests.

### Results by tool version

| Model | Tools | Passed the original rules | Exact time | Passed all rules |
|---|---|---:|---:|---:|
| Opus 5.5 | Plain | 80 of 80 | 80 of 80 | 79 of 80 |
| Opus 5.5 | With diagnostics | 80 of 80 | 80 of 80 | 78 of 80 |
| Haiku 5.5 | Plain | 68 of 80 | 69 of 80 | 56 of 80 |
| Haiku 5.5 | With diagnostics | 70 of 80 | 57 of 79 | 46 of 80 |

The diagnostic messages in this study are different from the suggested repairs in the other studies.

### Did better simulations follow worse ones?

| Model | Successful simulations | Failed requests | Trials with a comparable pair | Earlier recording too short | Earlier curve distorted | Either fault | Final pair free of both |
|---|---:|---:|---:|---:|---:|---:|---:|
| Opus 5.5 | 431 | 8 | 160 | 35 | 10 | 39 | 38 |
| Haiku 5.5 | 493 | 29 | 159 | 25 | 55 | 62 | 60 |

This count follows the [order of simulations within each trial](model-trajectories.csv). A pair is comparable if its two simulations have the same physical inputs and duration. An earlier fault counts only if that simulation had the same physical inputs and came before both simulations that the report cites. In 38 of the 39 affected Opus trials, the final pair was free of both faults. This records what happened and not why. The [code](trajectories.py) gives the exact rules.

### Did the agent recover from simulator errors?

| Model | Planned outages | Other errors | Trials with other errors | Later pair | Pair free of faults | Also passed the original rules | Also exact |
|---|---:|---:|---:|---:|---:|---:|---:|
| Opus 5.5 | 8 | 0 | 0 | 0 | 0 | 0 | 0 |
| Haiku 5.5 | 8 | 21 | 20 | 16 | 16 | 14 | 12 |

Planned outages are simulation calls that I made unavailable on purpose. Other errors include rejected inputs and simulations that never reached half of the rise. A later pair consists of two cited simulations that both came after the last such error.

### A limit of the numerical reference

In one Haiku trial (plain tools, `unit_trap-01`, repeat 1), calls 6 and 7 stopped after 0.8 milliseconds. At that time, the expected signal was only 5.6 × 10⁻⁹² of its final value. A series that treats such a signal as zero is accurate for the temperature itself, but half of a zero rise has no meaning, and my original recheck stopped there.

The [offline reader](flash.py) now evaluates this early stage in closed form and compares it with two independent integrals. The time to half of that tiny rise is 0.7974 ms. The time to half of the final rise is 93.8554 ms. The agent went on to cite calls 9 and 10, which ran for 400 ms. No grade, report or simulation changed. Amendment 70 has the details.

## What the pilots changed

The first interface rejected eight of 37 replies because they wrapped their JSON in Markdown. In four pilot pairs of study 1A, this alone turned identical first actions into a score of 0 of 4 without advice and 4 of 4 with it. I kept those grades, changed the interface for both settings ([amendment 64](../prereg/AMENDMENTS.md)) and ran new pilots on new problems. All of those sessions passed in both settings.

The first pilot of study 2 showed another ambiguity. In two of three Python sessions on flow problems, the program returned an extra column with the time. Its seven pressure columns were identical to those of the corrected version. I kept these errors on record, clarified the required format and repeated the pilot on six new problems. The extra column did not come back. Both rounds passed all 18 sessions, and neither is part of the results.

## Reproduce the counts

From the top folder of the repository, with Python 3.11 or newer. Nothing needs to be installed, and no network connection is used.

```sh
python results/recount.py
python -m unittest discover -s results -p 'test_recount.py'
```

The recount checks the file list, looks for missing pairs, recomputes every comparison and applies the stricter checks to the released results. Studies 2, 2B and 3 each have two planned comparisons, adjusted within the study. To check the completed three-model comparison, run `python -m extension`.

| File | Contents |
|---|---|
| [cases.csv](cases.csv) | One row per session or continuation, with the starting value, limit, independent solution, actions, cited value, physical checks and charges. Heat times are in seconds and pressure drops in bar. In study 1B, the cost of the shared diagnosis should be counted once per case. |
| [2-main-numerical.csv](2-main-numerical.csv) | The final calculation of each session in study 2 on both sets of inputs. Errors are percentages. |
| [2b-main-cases.csv](2b-main-cases.csv) | Every session of study 2B, with its order, first action, balance errors, checks on both sets of inputs and final report |
| [choices.json](choices.json) | The results of all four possible actions on every problem of study 2B |
| [model-reports.csv](model-reports.csv) | One laser-flash trial per row, with the model, tools, grade, times, additional checks and transcript fingerprint. Blank values are unavailable. |
| [model-trajectories.csv](model-trajectories.csv) | Earlier faulty simulations and later cited ones in every completed trial |
| [usage.csv](usage.csv) | Tokens by model and stage. Charges are estimates at list prices. |

These files let you check the arithmetic. Rebuilding every grade, program and charge from scratch needs the private session logs, which are not part of this repository.

*Plans and methods:* [interface and its limits](../investigations/README.md), [recovery measures](../recovery/SCORECARD.md), [diagnosis study](../study1b/DESIGN.md), [three workflows](../environments/README.md), [one-repair study](../triage/PROTOCOL.md), [model comparison](../modelcost/README.md) and [amendments](../prereg/AMENDMENTS.md).
