# Findings

This page explains the main results in plain language and links each one to its data. The [paper](../report/independent/Paper.pdf) presents the same results with the methods and related work. The [technical report](../report/independent/Report.pdf) adds derivations, protocols and further figures. Terms such as *session*, *advice* and *complete* are defined in the [glossary](glossary.md).

1. [An accurate time from an impossible curve](#an-accurate-time-from-an-impossible-curve)
2. [Right answers without adequate support](#right-answers-without-adequate-support)
3. [Repairs that an answer key misses](#repairs-that-an-answer-key-misses)
4. [Did suggested repairs help?](#did-suggested-repairs-help)
5. [Python or ready-made tools?](#python-or-ready-made-tools)
6. [Three models on the same measurement](#three-models-on-the-same-measurement)
7. [A smaller model needed room to reply](#a-smaller-model-needed-room-to-reply)
8. [When all four answers agree](#when-all-four-answers-agree)
9. [When a decision is too close to call](#when-a-decision-is-too-close-to-call)
10. [What the earlier studies taught](#what-the-earlier-studies-taught)
11. [What these results do not show](#what-these-results-do-not-show)

## An accurate time from an impossible curve

The project began with a measurement. A flash heats the front of an insulated slab, and the time the back takes to complete half of its warming reveals how quickly the material conducts heat. Claude Opus 5.5 passed all 160 of these trials.

When I replayed the simulations, I found one that was physically impossible. The agent had cited two calculations whose half-rise times were 226.55 and 226.59 ms, which looks like excellent agreement. But the temperatures behind one of them jumped up and down from step to step and peaked at 137.8% of the final rise. A real slab warms smoothly.

<picture>
  <source media="(max-width: 640px)" srcset="../lab/data/heat-small.svg">
  <img src="../lab/data/heat.svg" alt="In the 41 returned samples, the temperature overshoots its final value. Near the half-rise time, the reconstructed simulation jumps from 31.04 to 68.91 percent, while the reference is near 50 percent.">
</picture>

The time itself was off by only 0.01%, and there is a reason for that. Near the half-rise time, every second reading is about 1.378 times the true temperature. The software takes half of the highest reading as its target, so the target is too high by almost the same factor, and the two errors nearly cancel.

My original rules checked a stability criterion, compared the two times with each other and compared the reported one with an independent solution. None of these checks looks at the temperatures, so the report passed. The agent had noticed the oscillation. It wrote that the curve looked unreliable, and that it relied on the times because they agreed with the exact solution. I kept the original grade and changed the later studies, which check the whole history of a calculation.

*Data:* [the recorded session](../runs/main/self_reporting/unit_trap-00-r1.jsonl), [the reconstruction](../lab/heat.py) and [the original report](../REPORT.md#an-unstable-time-step). *Try it:* `lab/trace.html`.

## Right answers without adequate support

In the one-repair study, Opus worked on 24 flow problems, each in three separate sessions: without advice, with my original advice and with a revised version. It could replace the starting calculation once.

In two of the 72 sessions, both on the same problem, the reply was cut off before the agent had answered. The other 70 answers were all right, and 10 of them were not supported:

- In one session the cited number contradicts the answer. The agent said that the pressure drop would exceed the limit of 17.08 bar, and cited a calculation that gives 16.14 bar. The independent solution is 17.63 bar.
- In nine sessions the number and the answer agree, but the calculation fails a physical check.

All ten have the same history. The time steps were too long, and the agent had spent its only repair on rebuilding a pumping schedule that was already correct.

<picture>
  <source media="(max-width: 560px)" srcset="../report/independent/pressure-small.svg">
  <img src="../report/independent/pressure.svg" alt="The agent cited a pressure drop of 16.14 bar, below a limit of 17.08 bar. The independent solution was 17.63 bar, above the limit.">
</picture>

What happened in the first case? The simulation used time steps that were too long. The original advice put a different repair first, and the agent rebuilt a pumping schedule that was already correct. The result did not change. In the other two sessions on this problem the agent shortened the time steps and got 17.62 bar.

| Session | What the agent changed | Pressure drop | Answer |
|---|---|---:|---|
| Original advice | Rebuilt the schedule | 16.14 bar | Over the limit |
| Revised advice | Shortened the time steps | 17.62 bar | Over the limit |
| No advice | Shortened the time steps | 17.62 bar | Over the limit |

After the failed repair the agent could no longer follow every instruction, because its answer had to agree both with the number it cited and with the physical solution. It gave the answer that is physically right. It may have extrapolated from its two resolutions, 16.14 and 16.86 bar, which points to about 17.6 bar. The report has no field for a reason, so I cannot tell.

Some faults show up only when each cell is checked separately. In problem A4, the two resolutions agreed within 0.31%, and the pressure history and the total volume were both fine. One cell was out of balance by 1.114% of the withdrawal, just over the accepted 1%. The solver had not lost any fluid. It uses the flow rates at the end of each time step, while the check averages the rates at the two ends. With short steps the two give almost the same volumes, and refining this calculation brought the largest gap below 0.15%. A larger gap is therefore a sign that the steps are too long. The agent is told the tolerance and sees the volumes for every cell, so it can make the same comparison.

One of the 60 supported sessions had replaced a sound calculation, which leaves 59 complete.

*Data:* [all 72 sessions](../results/2b-main-cases.csv) (the case above is `04be40215f721d4b18ae`, labeled B5) and [the advice given on each problem](../report/independent/advice-trace.csv). *Plan:* [one repair](../triage/PROTOCOL.md). *Try it:* `report/independent/What-the-checks-caught.html`.

## Repairs that an answer key misses

The four-workflow study gave Opus 40 new problems. It attempted each one with Python and with ready-made tools, with and without advice. All 160 answers were right, so an answer key would have nothing to report. The table groups the sessions by their starting calculation.

| Starting calculation | Problems | Complete sessions |
|---|---:|---:|
| Sound | 8 | 31 of 32 |
| Faulty, pointing to the right answer | 23 | **90 of 92** |
| Faulty, pointing to the wrong answer | 9 | 36 of 36 |
| **All** | **40** | **157 of 160** |

On 23 problems an agent could have repeated the starting answer and been right. In 90 of the 92 sessions on those problems, Opus replaced the faulty calculation with a sound one. In the other two it kept the faulty one. An answer key gives all 92 the same credit.

<picture>
  <source media="(max-width: 640px)" srcset="../lab/data/repairs-small.svg">
  <img src="../lab/data/repairs.svg" alt="The calculation was repaired in all 36 heat sessions and 54 of 56 flow sessions. Without advice, the agent kept the original calculation on R4.4 in Python and on R4.8 with tools.">
</picture>

The 23 calculations were not equally wrong. In 15 of them the value itself was off by 0.8% to 18.5%, and Opus repaired these in all 60 sessions. The other eight are flow problems whose two resolutions agree. Their values were within 1%, but single cells were out of balance by up to 2% of the withdrawal. Opus repaired these in 30 of 32 sessions.

These repairs matter even when the answer stays the same. On problem R2.2 the simulation took 16% of the fluid from the wrong cell and predicted a pressure drop of 11.90 bar, comfortably below the limit of 13.81 bar. After the repair the drop is 13.60 bar. The answer does not change, but the margin shrinks from 1.91 to 0.21 bar. An engineer who planned to pump harder would need to know that.

Three sessions were not complete. On R4.4 and R4.8 the agent kept a calculation that narrowly failed the balance of single cells (1.15% at worst, against a tolerance of 1%). On H1.3 it replaced a calculation that was already sound.

The grouping was made after the results were known. Each problem appears in four sessions, and pilots and repeats are not counted.

*Data:* [session table](../extension/data/2c-main-sessions.csv) and [repairs by problem](../lab/data/repair-map.json). *Plan:* [four workflows](../factorial/PROTOCOL.md). *Try it:* `lab/index.html`.

## Did suggested repairs help?

Advice is an ordered list of suggested repairs, produced by a fixed rule from the same numbers that the agent sees. In these comparisons the first suggestion always worked on a faulty calculation, and the list was always empty for a sound one. A script that simply followed the list would have completed every session, because I planted faults that the rule can recognize. The question is whether an agent uses its one repair better when it sees the list. The setting is as favorable to advice as it can be.

| Model and workflow | Complete without advice | Complete with advice | p-value |
|---|---:|---:|---:|
| Opus, one repair, tools (revised advice) | 20 of 24 | 22 of 24 | 0.625, adjusted |
| Opus, Python and tools together | 77 of 80 | 80 of 80 | 0.25 |
| Haiku, short replies, Python and tools together | 142 of 240 | 148 of 240 | 0.49 |
| Haiku, long replies, Python | 87 of 120 | 97 of 120 | 0.18 |

Every difference favors advice, and none is statistically significant. Opus left little room for improvement. On the 23 problems above it repaired 44 of 46 calculations without advice and 46 of 46 with it. Its third extra success came on a sound calculation. There the list was empty, so the agent had seen exactly the same message with and without advice.

The last row tested a prediction. In the reply-length study, Haiku completed 35 of 40 Python sessions with advice and 23 of 40 without it at the longer limit. I noticed that only after seeing the data, so I repeated the comparison on 120 new problems. The gain was smaller: 8.3 percentage points, with a 95% interval from −1.7 to 18.3. A useful gain and a small loss are both still possible.

The same row shows why the choice of grade matters. With advice, Haiku returned one *fewer* right answer (112 against 113) and completed ten *more* sessions.

*Data:* [Opus](../extension/data/2c-main-sessions.csv), [Haiku with short replies](../advice/data/main-sessions.csv), [Haiku with long replies](../advice/data/confirmation/main-sessions.csv). *Try it:* `advice/assignment.html` shows how the p-values are computed.

## Python or ready-made tools?

For Opus, neither was clearly more reliable. The tools were faster and cheaper, and Python was more precise.

| Opus, four workflows | Complete, without and with advice | Median seconds, without and with advice | Tokens in 80 sessions | Model charges for 80 sessions |
|---|---:|---:|---:|---:|
| Python | 38 and 40 of 40 | 17.09 and 16.40 | 374,700 | $3.20 |
| Tools | 39 and 40 of 40 | 10.08 and 10.66 | 307,266 | $2.46 |

Tools finished first in 69 of 79 pairs and cost 23.1% less. The 80th pair has no valid time, because a database interruption broke the record of one session. Times include writing code and running it on this setup. They leave out the cost of local computing and of building the tools.

Python's precision comes from the method it allows. Opus used a matrix exponential in all 39 of its flow programs, which solves these linear equations without time-stepping error. The tool advances in finite steps. The next table shows how many repairs stay within a given error on the problem the agent saw and on the second one.

| Repairs with advice, faulty starting calculations | Python | Tools |
|---|---:|---:|
| Opus, within 1% (the tolerance the agents were given) | 32 of 32 | 32 of 32 |
| Opus, within 0.1% | 31 of 32 | 16 of 32 |
| Haiku with long replies, within 1% | 80 of 96 | 93 of 96 |
| Haiku with long replies, within 0.1% | 66 of 96 | 36 of 96 |

So the better choice depends on the accuracy that the problem requires. The 0.1% tolerance was applied to the recorded results afterwards. It does not show what the agents would have done if they had been asked for more precision.

*Data:* [all 96 Opus pairs, including repeats](../lab/data/paired-precision.csv) and [tables for Haiku](../advice/Tables.md). *Try it:* `lab/accuracy.html`.

## Three models on the same measurement

Opus rarely failed, so I repeated the flash measurement with Sonnet 5.5 and Haiku 5.5. Every model reported an accurate value in all 160 of its trials. They differed in how well their reports documented it.

| Model | Accurate value | Passed the original rules | Passed the stricter rules |
|---|---:|---:|---:|
| Opus 5.5 | 160 | 160 | 157 |
| Sonnet 5.5 | 160 | 157 | 156 |
| Haiku 5.5 | 160 | 138 | 102 |

The stricter rules were added afterwards. They check the physics of each simulation and require the exact confirmation value. Under the original rules, Haiku did worse than Opus on 14 of the 40 temperature records and tied on the rest (adjusted p = 0.0002).

Two patterns explain most of the difference. In 14 of the 15 Haiku trials that failed the evidence rule, the agent fitted the data with a heat pulse of finite length and then confirmed the result with an instantaneous one. In 29 trials that otherwise passed, the confirmation time in the report was not exactly the one the simulation had returned. In 21 of those it was the value from the finer simulation.

Each model was tested with two versions of the measurement tools. One returned plain numbers, and the other added diagnostic messages. This is different from the advice in the repair studies.

| Model | Original rules, plain and diagnostic | Stricter rules, plain and diagnostic |
|---|---:|---:|
| Opus 5.5 | 80 and 80 of 80 | 79 and 78 of 80 |
| Sonnet 5.5 | 78 and 79 of 80 | 77 and 79 of 80 |
| Haiku 5.5 | 68 and 70 of 80 | 56 and 46 of 80 |

Each model ran at its default effort setting, which is medium for Opus and Haiku and high for Sonnet.

*Data:* [480 trials](../extension/data/model-trials.csv) and [the analysis](../extension/README.md#all-three-models-on-the-original-measurement).

## A smaller model needed room to reply

I then tested Haiku on the repair problems. With a limit of 4,096 tokens on each reply, it completed 181 of 240 sessions with tools but only 109 of 240 with Python, counting sessions with and without advice together. In 91 sessions, 85 of them in Python, a reply was cut off before the agent had finished. An action that never arrives cannot be graded.

The reply-length study tested this directly on 40 new problems. Within each comparison the opening messages were identical, and only the limit differed.

| Python sessions | 4,096 tokens | 12,288 tokens |
|---|---:|---:|
| Returned a report | 47 of 80 | 79 of 80 |
| Complete | **36 of 80** | **58 of 80** |
| First reply cut off | 33 | 0 |

The gain is 27.5 percentage points (95% interval 20 to 35, p = 0.0002). Of the 33 sessions whose first reply was cut off, 26 had spent every token on thinking. With more room, 22 of the 33 were complete. In the other 47 pairs, two sessions gained and two lost.

The longer limit raised the cost of the 80 sessions from $0.150 to $0.200, and the cost per complete session fell from 0.42 to 0.34 cents.

*Data:* [short replies](../advice/data/main-sessions.csv) and [reply length](../advice/data/allowance/main-sessions.csv). *Plans:* [short replies](../replication/PROTOCOL.md) and [reply length](../allowance/PROTOCOL.md). *Try it:* `advice/index.html`.

## When all four answers agree

It is tempting to trust an answer on which several attempts agree. In the long-reply study, all four of Haiku's workflows returned an answer on 113 of 120 problems. On 103 of these the four agreed, and every time they were right. Agreement was a good sign for the answer. The table shows that it was a poor sign for the work behind it.

| Of the four right answers, how many were supported? | Problems |
|---|---:|
| All four | 62 |
| Three | 19 |
| Two | 17 |
| One | 5 |

On **41 of the 103** problems, at least one answer lacked adequate support. On one heat problem, every workflow correctly predicted that the slab would warm in time. Two of them relied on recordings that stopped too soon, a third on two estimates that disagreed by more than the accepted amount, and only one passed every check.

A narrower group shows what agreement can hide. On 65 problems the starting calculation was faulty but pointed to the right answer, and all four workflows returned that answer. Of those 260 sessions, 194 repaired the calculation, 62 kept the faulty one and four tried a repair that still failed a check.

These counts describe the results after the fact. They are not evidence for or against advice.

*Data:* [support for each answer on all 120 problems](../report/independent/systems-2g.csv) and [the 65 problems](../advice/agreement.csv). *Try it:* `report/independent/limits.html` and `advice/agreement.html`.

## When a decision is too close to call

Two calculations can agree and still be wrong together. I took problem R2.2, repaired its pumping schedule and raised the pumping rate in small steps, without any agent. At an increase of 1.45%, both of the tool's resolutions predict a pressure drop below the limit, and the independent solution is above it. At 1.50% the two resolutions disagree, and the one that a report has to cite is still on the wrong side. At both rates, none of the ready-made repairs could have led to an answer that was both right and consistent with its calculation. My evaluation had no way to say "too close to call".

For the flow problem, the error caused by the time steps can be bounded in advance. That gives a simple rule. If the whole interval around the estimate is at or below the limit, the limit is met. If the whole interval is above it, the limit is exceeded. Otherwise, use more time steps. If no more are available, withhold judgment.

I gave Haiku this rule, an estimate and its error bound on 96 questions, each shown in two formats. It followed the rule in all 192 sessions, including the 48 that required withholding judgment. For comparison, a script that always asks for the finest calculation and always answers gets all 96 questions right. Only 48 of its 96 attempts are complete. It refines without need on 24 questions, and on another 24 it answers when the evidence cannot settle the question.

**Does a perfect score show that Haiku used the rule it was given?** I tested scripts that multiply the error bound by a fixed factor. Every factor from 67% to 109% produces the same actions on all 96 questions, so the questions cannot tell these rules apart. I therefore asked 96 more questions about the same problems, with limits at 0.90 and 1.05 error bounds from an estimate. Haiku again followed the rule in all 192 sessions, and of the whole percentages only 91 to 104 produce the same actions. On these problems, then, Haiku's decisions fit a rule close to the one it was given. This does not show how the model reaches its decision. An evaluation that needs to know which rule an agent uses must ask questions on both sides of the boundary, close to it.

The same bound, applied to problem R2.2 at +1.45%, needs 2,048 time steps before it justifies the right answer, although the estimate is already on the right side at 512 steps. At +1.40% even 4,096 steps leave the question open.

*Data:* [51 pumping rates](../lab/data/rates.csv), [error bounds for them](../advice/well-bounds.csv), [Haiku's sessions](../advice/data/decision/main.json.gz), [the factors tested](../report/independent/multipliers-2f.csv), [the closer questions](../report/independent/controls-2f.csv) and [Haiku's sessions on them](../boundary/README.md). *Plans:* [withholding](../decision/PROTOCOL.md) and [close limits](../boundary/PROTOCOL.md). *Try it:* `lab/well.html`, `advice/precision.html` and `report/independent/limits.html`.

## What the earlier studies taught

**Recovery (1A).** Opus could recalculate twice, and some cases also involved missing data, corrected inputs or tool outages. It succeeded in all 64 cases with and without advice. Where a single fault had been planted, the first repair was the right one in 18 of 20 cases without advice and in 20 of 20 with it. Unnecessary recalculations rose from one to five with advice. [Results](../results/README.md#1a-did-advice-help-the-agent-recover)

**Diagnosis (1B).** Success after two attempts does not show that the agent understood the problem. In this study it had to name the fault before it saw any advice, using diagnostic criteria that I supplied. It identified all 96 faults and accepted all 48 sound calculations. Reversing the order of the suggestions changed none of its 48 repairs of heat problems. [Design](../study1b/DESIGN.md)

**Two repairs (2).** With two repairs allowed, every workflow reached a supported answer on all 36 problems. The first repair worked in 24 of 24 sessions with Python, 19 of 24 with tools and 18 of 24 with tools and advice. On six flow problems with long time steps, 11 of the 12 sessions with tools began by rebuilding a schedule that was already correct. From this study on, the cell volumes are computed from the saved pressures, so that Python and the tools are judged alike. Long time steps then upset the balance of single cells, just as a wrong schedule does, so my advice rule suggested rebuilding. That cannot be the only reason why the agent did the same, because five of the 11 sessions showed no suggestion. The records do not say why it chose to rebuild. After this study I revised the advice rule and allowed only one repair. [Data](../results/2-main-numerical.csv)

## What these results do not show

- They describe three Claude models from one generation on synthetic, one-dimensional problems with known solutions. They are not a survey of how agents perform in engineering practice.
- Faulty calculations are much more common here than in ordinary work. The proportions are not failure rates.
- They do not test whether an agent would resist misleading advice, because the first suggestion always worked in the main comparisons.
- Opus and Haiku worked on different repair problems, so those studies do not compare the two models.
- They show what an agent saw, did and cited. They cannot show why it did so.
- The study plans were fixed before the main sessions but have no independent timestamp. No one outside the project has reviewed this work yet. The [provenance guide](provenance.md) explains what can be checked from this copy.
