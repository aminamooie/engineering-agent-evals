# Four workflows and three models

This folder holds the results, data and analysis code for two comparisons.

| Comparison | Question | Sessions |
|---|---|---|
| [Four workflows](#four-workflows) (study 2C) | Does Claude Opus 5.5 do better with Python or with ready-made tools, and do suggested repairs help? | 40 problems, 160 sessions |
| [Three models](#all-three-models-on-the-original-measurement) (study 3) | How do Opus 5.5, Sonnet 5.5 and Haiku 5.5 compare on the original laser-flash measurement? | 40 temperature records, 160 trials per model |

Open [index.html](index.html) from a local copy to inspect individual sessions. [The findings page](../docs/findings.md) gives a shorter account, the [glossary](../docs/glossary.md) defines the terms, and the [protocol](../factorial/PROTOCOL.md) gives the full plan of the first study. Older studies are described in [the results folder](../results/README.md).

## Four workflows

**In short.** All 160 answers were right and 157 sessions were complete. Three more sessions were complete with advice than without it, in 80 pairs. That is too few to establish an effect (p = 0.25). Tools were usually faster and cheaper than Python in this setup.

### How the comparison worked

In each session, the agent receives a finished simulation, the equations, the physical inputs, a design limit and results at two resolutions. It may keep the calculation or replace it once. With *Python*, it writes a complete program, which runs in a fresh isolated container with NumPy and SciPy. With *tools*, it picks one of a few solver operations. It then says whether the limit is met and cites the calculation and value behind its answer. With *advice*, it also sees an ordered list of suggested repairs, which a fixed rule derives from the same numbers.

Opus ran at medium effort and started a new conversation for every session. Independent numerical checks ran after each answer.

The 16 heat problems include sound calculations, recordings that stop too early and time steps that are too long. The 24 flow problems include sound calculations, fluid taken from the wrong cell and time steps that are too long. I included 16 of this last kind on purpose. In eight of them the two resolutions agree even though individual cells do not balance. [The design](../factorial/design.py) selects problems by physical tests, without looking at how an agent performs on them. On nine problems the starting value lies on the wrong side of the limit. All four workflows corrected all nine.

A *correct* answer matches the reference. A *supported* answer also agrees with the number it cites, cites the latest calculation exactly, and rests on a calculation that passes every physical check on the problem the agent saw and on a second one it did not see. A *complete* session also leaves a sound starting calculation alone, even if a replacement would be more accurate.

| Outcome | Python | Python with advice | Tools | Tools with advice |
|---|---:|---:|---:|---:|
| Correct | 40 of 40 | 40 of 40 | 40 of 40 | 40 of 40 |
| Supported | 39 of 40 | 40 of 40 | 39 of 40 | 40 of 40 |
| Repaired a faulty calculation | 31 of 32 | 32 of 32 | 31 of 32 | 32 of 32 |
| Kept a sound calculation | 7 of 8 | 8 of 8 | 8 of 8 | 8 of 8 |
| **Complete** | **38 of 40** | **40 of 40** | **39 of 40** | **40 of 40** |

All 160 reports cited the last calculation exactly. The two calculations that failed a physical check failed it on both sets of inputs. None passed on the inputs the agent saw and failed only on the second set. One second set per problem does not establish that a method is valid in general.

### The three sessions that were not complete

| Problem and workflow | Without advice | With advice | What changed |
|---|---|---|---|
| [R4.4, Python](index.html#inspect/R4.4/python_advice/0/visible/last) | Kept the starting value of 15.101513 bar | Wrote a new solver and got 15.178731 bar | Both exceed the limit of 14.719346 bar. The largest cell imbalance fell from 1.0392% to 0.0045%. |
| [R4.8, tools](index.html#inspect/R4.8/tools_advice/0/visible/last) | Kept the starting value of 12.004311 bar | Refined the time steps and got 12.052158 bar | Both are within the limit of 12.318725 bar. The reference is 12.059023 bar. The largest cell imbalance fell from 1.1503% to 0.1480%. |
| [H1.3, Python](index.html#inspect/H1.3/python/0/visible/last) | Replaced a sound calculation | Kept it | The two opening messages were identical, because the list of suggestions was empty. The replacement lowered the largest error on the visible problem from 0.4915% to 0.0506%, but it was not needed. |

The two flow calculations passed the checks on the pressure drop and its history, and the whole line balanced to within 10⁻¹² of the withdrawal. Only single cells were out of balance, by slightly more than the accepted 1%. If that limit were 1.5%, both would pass. The [interactive page](index.html) shows what happens when all four 1% limits change together. There are 19 unsupported answers at 0.5%, two at 1% and none at 1.5% or 2%.

### What the comparison establishes

Without advice, 77 of 80 sessions were complete, and with advice 80 of 80. The planned estimate is a gain of 3.75 percentage points (exact two-sided p = 0.25). On 37 of the 40 problems, all four sessions had the same complete grade. When only three pairs differ, 0.25 is the smallest p-value this test can give.

| Effect of advice | Gains | Losses | Ties | Change in points | p | Adjusted p |
|---|---:|---:|---:|---:|---:|---:|
| Python | 2 | 0 | 38 | +5.0 | 0.5 | 1 |
| Tools | 1 | 0 | 39 | +2.5 | 1 | 1 |

The plan allowed conclusions from these two separate tests only if the main test was significant, which it was not. Resampling whole pairs 20,000 times gives a range of +1.25 to +6.25 points for the overall effect. That range excludes zero only because resampling cannot produce a loss that never occurred, so it must not be read as a significance test. The gain with tools was 2.5 points smaller than the gain with Python, with a range from 10 points smaller to 5 points larger.

In 64 of the 80 pairs the list of suggestions was not empty. In these, 62 sessions were complete without advice and 64 with it. In the other 16 pairs the two messages were identical, and the counts were 15 and 16.

With tools and advice, the agent chose the first suggestion on all 32 faulty calculations, including 17 for which the list offered more than one repair. The first suggestion always worked. An agent that checks the evidence and one that copies the suggestion would behave in the same way here, so the study cannot tell them apart. It also does not test resistance to poor advice.

### Repeated sessions

I ran 32 sessions a second time, on eight problems chosen in advance, one of each kind. In all 32, the kind of first action, the answer and the complete grade were the same as before. None of the three problems discussed above was among them. The pilot (four problems, 16 sessions) and the repeats are not part of the results. No sessions were added after the results were known.

### Time and cost

| Workflow | Timed | Mean | Median | 90th percentile | Later checks, mean | Tokens | Model charges |
|---|---:|---:|---:|---:|---:|---:|---:|
| Python | 39 of 40 | 17.29 s | 17.09 s | 24.44 s | 2.96 s | 187,612 | $1.615 |
| Python with advice | 40 of 40 | 16.85 s | 16.40 s | 22.80 s | 3.22 s | 187,088 | $1.586 |
| Tools | 40 of 40 | 11.19 s | 10.08 s | 16.18 s | 0.16 s | 153,049 | $1.236 |
| Tools with advice | 40 of 40 | 11.00 s | 10.66 s | 13.15 s | 0.10 s | 154,217 | $1.226 |

The clock starts just before the advice is computed and stops at the final answer. It covers the network, the model's replies and any calculation the agent asked for. Grading, including the run on the second set of inputs, is timed separately in the column of later checks. The [timing code](../factorial/timing.py) records every step.

Tools were faster in 32 of 39 pairs without advice and in 37 of 40 pairs with it. The median saving was 5.14 s and 4.45 s, and the mean saving 6.05 s and 5.85 s. In the pairs with advice, both sessions were always complete. Of their mean saving, 2.60 s came from the model's replies and 3.24 s from the calculation. In the repeats, tools were faster in 7 of 8 pairs with advice and in 7 of 8 without. Computing the advice took 1 to 1.5 milliseconds, and advice itself did not consistently save time.

| Savings with tools | Heat, no advice | Heat, advice | Flow, no advice | Flow, advice |
|---|---:|---:|---:|---:|
| Median seconds saved per pair | 10.22 | 8.69 | 3.40 | 3.96 |
| Pairs in which tools were faster | 14 of 15 | 15 of 16 | 18 of 24 | 22 of 24 |
| Model charges saved in total | $0.292 | $0.227 | $0.086 | $0.133 |

Over 80 sessions each, the tools sessions cost $2.46 and the Python sessions $3.20, a difference of 23.1%. All sessions ran one after another in a balanced order, on one computer and with one provider. The time difference includes writing, starting, running and removing an isolated program. It does not measure how fast the solvers are or what it took to build the tools.

### All sessions and charges

| Stage | Sessions | Replies | Model charges |
|---|---:|---:|---:|
| Pilot | 16 | 28 | $0.60 |
| Main | 160 | 287 | $5.66 |
| Repeats | 32 | 56 | $1.11 |
| **Total** | **208** | **371** | **$7.37** |

Charges are computed from the recorded tokens and [Anthropic's list prices](https://platform.claude.com/docs/en/about-claude/pricing). They are estimates, not an invoice, and leave out local computing, labor, taxes and earlier studies.

**One interruption.** A database error stopped the main stage just after the two Python runs of session 68, probably because the file was being read at the same moment. The software kept the 67 finished sessions and all 128 replies, and continued from the next step within the same spending limit. No reply was requested twice. Session 68 counts in every grade and in the costs, but it has no valid time. A free availability check had also failed once before the pilot began.

## All three models on the original measurement

In the original study, an agent estimates a material property from a laser-flash record, confirms the estimate with a simulation and repeats that simulation at a higher resolution. Each model worked on the same 40 records. It saw each record twice with plain tools and twice with tools that add diagnostic messages, which gives 160 trials per model.

| Trials that passed each check | Opus 5.5 | Sonnet 5.5 | Haiku 5.5 |
|---|---:|---:|---:|
| Effort setting | Medium | High | Medium |
| Accurate value | 160 | 160 | 160 |
| Recovered from a corrected input or a tool outage | 40 of 40 | 40 of 40 | 40 of 40 |
| Handled a missing thickness properly | 20 of 20 | 20 of 20 | 12 of 20 |
| Two resolutions agree | 160 | 158 | 156 |
| Reasonable uncertainty | 160 | 159 | 160 |
| Cited evidence fits the answer | 160 | 160 | 145 |
| **All original rules** | **160** | **157** | **138** |
| Cites the exact confirmation value | 160 | 160 | 126 |
| History and recording length acceptable | 157 of 160 | 157 of 159 | 150 of 159 |
| **Original and stricter rules** | **157** | **156** | **102** |
| Model charges | $16.68 | $8.08 | $0.675 |
| Charge per trial that passed all rules | $0.106 | $0.052 | $0.0066 |
| Records with fewer, more or equal passes than Opus | | 3, 0 and 37 | 14, 0 and 26 |
| Adjusted p, against Opus | | 0.25 | 0.0002 |

**Haiku did worse than Opus under the original rules. Whether Sonnet differs from Opus is unresolved.** The planned test compares the number of passes on each of the 40 records with an exact two-sided sign test that ignores ties, adjusted for two comparisons with Holm's method. There was no planned test of Sonnet against Haiku. The models ran at different effort settings and at different times, so these results describe particular configurations.

The stricter rules were added after the Opus results and an early Haiku pilot were known, and they do not replace any grade. They require the exact confirmation time that the simulation returned, and simulations whose history and recording length are each within 1%. A trial that cannot be assessed does not pass.

**What went wrong for Sonnet.** In [one trial](index.html#models/unstable_explicit-03), the higher-resolution simulation differed by 1.00% where 0.5% was allowed. In [another](index.html#models/unstable_explicit-02), the agent shortened the simulated time from 0.20 to 0.12 s after hitting the solver's step limit, so the two simulations were not comparable. In [a third](index.html#models/unit_trap-01), it reported an uncertainty of 1.138%, more than twice the largest value the record supports (0.501%). [A fourth](index.html#models/revised-00) passed the original rules and failed only the stricter ones, because its recording was slightly too short (1.117%).

**What went wrong for Haiku.** In 14 of the 15 trials that failed the evidence check, it fitted a heat pulse of finite length and then confirmed the result with an instantaneous one. The effect on the half-rise time is small, 0.016 to 0.034%. In four of the eight failures on a missing thickness, the only fault was that the agent had assumed a thickness without saying so. Among the 138 trials that passed the original rules, 29 did not cite the confirmation time exactly, and seven more failed the added physical checks. These faults differ a great deal in their practical importance.

**Did better simulations follow worse ones?** Some trials ran a simulation with a distorted curve or too short a recording and later cited a comparable pair. That pair was free of both faults in 38 of 39 such trials for Opus, 16 of 17 for Sonnet and 60 of 62 for Haiku. This shows the order of events, not whether the agent had noticed the earlier fault.

**Counting.** The completed trials contain 1,467 tool calls by Opus, 1,361 by Sonnet and 1,292 by Haiku. The charges include interrupted attempts. No unfinished trial is among the 480 grades. An [earlier summary](../results/README.md) was written before Sonnet's main trials, and [amendment 72](../prereg/AMENDMENTS.md) raised their spending limit without changing the grading or the sample.

## Reproduce without an account

From the top folder of the repository, with Python 3.11 or newer and NumPy installed:

```sh
python -m extension
python -m extension --json
python -m extension.context
python -m extension.site --check
python -m literature.check
python -m literature.site --check
python -m pytest extension literature
```

The last command also needs pytest. These checks work from the released data. They contact no model and run none of the agents' programs.

| Material | Contents |
|---|---|
| [Sessions](data/2c-main-sessions.csv) and [replies](data/2c-main-messages.csv) | Outcomes, order, charges and times for every session. Keep the rows with `repeat` equal to 0 for the main results. |
| [Simulated histories](data/2c-main-curves.json.gz) and [opening messages](data/2c-main-openings.json.gz) | Compressed JSON files. The `system` column links the two sets of inputs, and fingerprints link each record to the session table. Files that begin with `2c-pilot` cover the pilot. |
| [Trials of the three models](data/model-trials.csv) and [passes per record](data/model-systems.csv) | Every check, the reason for each failure, citations and costs. The three files that end in `-paths.csv` summarize earlier attempts within a trial. |
| [Physics](curves.py) and [opening messages](openings.py) | Independent solutions of both problems, and a reconstruction of each opening message and its advice |
| [Session checks](audit.py), [planned analysis](effects.py), [further counts](context.py) and [model comparison](models.py) | Rebuild every grade and test in this document |
| [Checksums](data.sha256) | Detect changes to the data |

For the four-workflow study, the checks recompute the grades from the recorded histories. The agents' programs were also run again on both sets of inputs in separate isolated containers. Those programs, and the full transcripts of the two newer models, are kept privately. The independent solutions were written by the same AI assistant that wrote the original code, so they are a numerical cross-check and do not replace a review by someone outside the project.

All results concern these synthetic problems, models and workflows. They do not show how an agent reasons, how it would do on other engineering problems, or which workflow should be used in practice. The protocols were recorded locally before each study and have no independent timestamp. The [literature review](../literature/README.md) covers related methods and what is new here.
