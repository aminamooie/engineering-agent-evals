# Results of the Haiku studies

This folder holds the results, analysis code and interactive pages for four studies with Claude Haiku 5.5. They ask whether suggested repairs help a smaller model, whether it needs more room to reply, and whether it can tell when the evidence is too weak for an answer. A fifth study, 2H, follows up on the last question. Its data and code are in [boundary/](../boundary), and its result is described [below](#close-limits-2h).

| Study | Code | What varied | Problems and sessions |
|---|---|---|---|
| [Short replies](#short-replies-2d) | 2D | Advice or no advice, in Python and with tools, at 4,096 tokens per reply | 120 problems, 480 sessions |
| [Reply length](#reply-length-2e) | 2E | 4,096 or 12,288 tokens per reply in Python, with and without advice | 40 problems, 160 sessions |
| [Withholding](#withholding-judgment-2f) | 2F | How an estimate and its error bound are displayed | 12 problems, 8 limits each, 192 sessions |
| [Long replies](#long-replies-2g) | 2G | Advice or no advice, in Python and with tools, at 12,288 tokens per reply | 120 problems, 480 sessions |

In studies 2D, 2E and 2G, the agent receives a finished simulation, may replace it once, and must say whether a design limit is met. *Advice* is an ordered list of suggested repairs. A fixed rule in the software derives it from the numbers that the agent also sees. On a faulty calculation the first suggestion always worked, and for a sound one the list was empty. These studies therefore test good advice, not resistance to bad advice. The [glossary](../docs/glossary.md) defines the other terms, and [the findings page](../docs/findings.md) sets these studies next to the earlier ones.

Each study used new problems, a plan recorded before its pilot, and fresh conversations with no shared history. Haiku ran at medium effort with adaptive thinking. Every table counts all assigned sessions, including those that returned no report. Pilots and repeats are reported separately.

**Pages to open from a local copy:** [all sessions](index.html), [65 problems with four right answers](agreement.html), [would you sign off?](precision.html), [how long to record](window.html) and [how the test works](assignment.html). [Detailed tables](Tables.md) cover timing, cost and accuracy for every workflow.

## Short replies (2D)

Haiku completed 142 of 240 sessions without advice and 148 of 240 with it. The difference is 2.5 percentage points (95% interval −2.5 to 7.5, exact two-sided p = 0.49), which is not evidence of an improvement. Neither workflow showed one on its own.

| Workflow | Reports | Correct | Supported | Complete | Cut off |
|---|---:|---:|---:|---:|---:|
| Python | 78 | 77 | 54 | 54 | 42 |
| Python with advice | 74 | 72 | 55 | 55 | 43 |
| Tools | 118 | 110 | 90 | 88 | 2 |
| Tools with advice | 116 | 114 | 94 | 93 | 4 |
| **All 480 sessions** | **386** | **373** | **293** | **290** | **91** |

The larger difference is between the workflows. Haiku completed 181 of 240 sessions with tools and 109 of 240 with Python. In 85 Python sessions a reply reached the token limit before the agent had finished. Eighty right answers were not supported.

The next table groups the sessions by the starting calculation. Each entry counts complete sessions.

| Starting calculation | Problems | Python | Python with advice | Tools | Tools with advice |
|---|---:|---:|---:|---:|---:|
| Sound | 24 | 23 | 22 | 21 | 22 |
| Faulty, pointing to the right answer | 66 | 18 | 21 | 45 | 43 |
| Faulty, pointing to the wrong answer | 30 | 13 | 12 | 22 | 28 |

**An example.** On [problem 018](index.html#2D.018), the simulation took fluid from the wrong cell and predicted a pressure drop of 12.560 bar against a limit of 14.587 bar. With tools and no advice, Haiku accepted it and said that the limit was met. With advice it rebuilt the pumping schedule, got 14.811 bar and gave the opposite answer, which was right. The independent solution is 14.829 bar. Both Python replies were cut off before they reached an action.

**Which programs arrived?** The two Python workflows met 72 faulty heat calculations and 120 faulty flow calculations.

| Problem type | Faulty starts | Reply cut off | Kept the calculation | Sent a program | Complete |
|---|---:|---:|---:|---:|---:|
| Heat | 72 | 52 | 19 | 1 | 1 |
| Flow | 120 | 30 | 24 | 66 | 63 |

**Repeats.** I ran 32 sessions a second time on eight problems chosen in advance. The first action was of the same kind in 21 of them, the answer was the same in 24 and the complete grade was the same in 23.

*Data:* [sessions](data/main-sessions.csv), [replies](data/main-messages.csv), [opening messages](data/main-openings.json.gz) and [simulated histories](data/main-curves.json.gz). *Plan:* [2D](../replication/PROTOCOL.md).

## Reply length (2E)

The pilot for the previous study had already shown replies being cut off, so I planned a direct test. Each pair of sessions had identical opening messages and differed only in the limit on each reply.

| Python workflow | Complete | Sent a program | First reply cut off | Correct but not supported |
|---|---:|---:|---:|---:|
| 4,096 tokens | 18 of 40 | 10 | 15 | 6 |
| 4,096 tokens, with advice | 18 of 40 | 11 | 18 | 3 |
| 12,288 tokens | 23 of 40 | 22 | 0 | 14 |
| 12,288 tokens, with advice | 35 of 40 | 28 | 0 | 5 |

The longer limit raised complete sessions from 36 to 58 of 80, a gain of 27.5 percentage points (95% interval 20 to 35, exact two-sided p = 0.000168). Of the 80 pairs, 24 were complete only with the longer limit and two only with the shorter one.

More room also exposed more weak answers. The longer limit produced 79 reports, 19 of them right but not supported. The shorter limit produced 47 reports with nine of that kind. Counting every assigned session keeps silence from looking like caution.

**An example.** On [problem 07](index.html#2E.007), the simulation stopped recording too early and put the half-rise time at 0.2095 s, below the limit of 0.2149 s. With the shorter limit both replies were cut off. With the longer limit, the session without advice accepted the old value. The session with advice wrote a new program, got 0.2192 s and gave the opposite answer, which was right.

At the longer limit, 13 problems were complete only with advice and one only without it. I saw this split after the results were in, so I treated it as a prediction to test in study 2G.

*Data:* [sessions](data/allowance/main-sessions.csv), [replies](data/allowance/main-messages.csv), [opening messages](data/allowance/main-openings.json.gz) and [simulated histories](data/allowance/main-curves.json.gz). *Plan:* [2E](../allowance/PROTOCOL.md).

## Withholding judgment (2F)

Here the agent receives an estimate of the pressure drop and a bound on its error. Together they give an interval, and the instructions say how to use it. If the whole interval is at or below the limit, allow the pumping rate. If the whole interval is above the limit, reject it. Otherwise, ask for the one available refinement, and withhold judgment if that does not settle the question. Twelve flow problems with eight limits each give 96 questions, and each question was shown in two formats.

| What the evidence allowed | Estimate and bound shown | Interval ends also shown |
|---|---:|---:|
| Answer at once | 24 of 24 | 24 of 24 |
| Refine, then answer | 48 of 48 | 48 of 48 |
| Refine, then withhold judgment | 24 of 24 | 24 of 24 |
| **All** | **96 of 96** | **96 of 96** |

Haiku followed the rule in all 192 sessions, and all 144 of its yes-or-no answers were right. The two formats gave identical results. The study does not show whether Haiku would have looked for a bound if none had been supplied.

**An example.** On [one problem](precision.html#s1-false_comfort), two estimates both fell below the limit of 11.345867 bar. After the refinement, the *lower* end of the interval was 11.350767 bar, already above the limit, so the agent could say with support that the limit was exceeded. [Raise the limit to 11.354048 bar](precision.html#s1-unresolved_high) and the refined interval contains it. Haiku withheld judgment. A more precise solution gives 11.353115 bar, which would meet that limit, but the agent did not have that evidence.

### A right answer is not enough here either

I compared four scripts on the same 96 questions. No model took part.

| Scripted rule | Right answers | Unnecessary refinements | Answers the bound could not justify | Complete |
|---|---:|---:|---:|---:|
| Answer from the first estimate | 72 of 96 | 0 | 72 | 24 of 96 |
| Always refine, always answer | **96 of 96** | 24 | 24 | **48 of 96** |
| Refine when needed, always answer | **96 of 96** | 0 | 24 | 72 of 96 |
| Follow the stated rule | 72 of 72 | 0 | 0 | **96 of 96** |

Two of these scripts answer every question correctly and still fail the standard. The rule with the best evidence gives the fewest yes-or-no answers.

### Would a slightly different rule have passed?

Yes. Scripts that multiply the error bound by any fixed factor from 67% to 109% take the same actions on all 96 questions. The questions left a gap. Measured in units of the bound, the largest distance from the limit that called for refining or withholding was 0.67, and the smallest that allowed an answer was 1.10.

So I wrote 96 more questions closer to the boundary. Scripts using 75% and 109% of the bound each match only 48 of them. Study 2H put these questions to Haiku.

*Data:* [sessions](data/decision/main.json.gz), [scripted comparisons](pressure-controls.csv) and [independent bounds](reference.csv). *Plan:* [2F](../decision/PROTOCOL.md).

## Close limits (2H)

This study asks the 96 closer questions, with the limits at 0.90 and 1.05 error bounds from an estimate. The problems, the instructions and the two formats are those of 2F. Haiku again followed the rule in all 192 sessions, and all 144 of its yes-or-no answers were right.

The table below counts every estimate that Haiku saw in the two studies. The distance is measured in error bounds, so the rule changes at 1.

| Distance from the estimate to the limit | The rule says | Haiku answered, 2F | Haiku answered, 2H |
|---|---|---:|---:|
| Up to 0.67 | Refine or withhold | 0 of 192 | 0 of 96 |
| 0.90 | Refine or withhold | not tested | 0 of 96 |
| 1.05 | Answer | not tested | 96 of 96 |
| 1.10 | Answer | 48 of 48 | not tested |
| More than 3 | Answer | 96 of 96 | 48 of 48 |

Of the whole percentages of the error bound, only 91 to 104 give the same actions on all the closer questions. On these problems, then, Haiku's decisions fit a rule close to the one it was given. This does not show how the model reaches its decision, or what it would do with a limit even closer to the edge. [Try other factors](../report/independent/limits.html#threshold).

*Data:* [sessions](../boundary/data), [counts](../boundary/results.json), [answers by distance](../report/independent/distances.csv) and [the 96 questions](../report/independent/controls-2f.csv). *Plan:* [2H](../boundary/PROTOCOL.md).

## Long replies (2G)

This study tested the prediction from 2E on 120 new problems with 12,288 tokens per reply. The planned comparison was advice against no advice in Python. The two tools workflows were included for context.

| Workflow | Reports | Correct | Correct but not supported | Supported | Complete |
|---|---:|---:|---:|---:|---:|
| Python | 119 | 113 | 26 | 87 | 87 |
| Python with advice | 114 | 112 | 15 | 97 | 97 |
| Tools | 120 | 115 | 15 | 100 | 98 |
| Tools with advice | 120 | 120 | 15 | 105 | 102 |

Python sessions were complete on 97 problems with advice and on 87 without it. On 21 problems only the session with advice was complete, and on 11 only the one without it. The gain of 8.3 percentage points is uncertain (95% interval −1.7 to 18.3, exact two-sided p = 0.176). It is also much smaller than the 30 points that suggested the test.

With advice, Haiku sent 82 programs instead of 67 and left 15 faulty calculations in place instead of 29. It returned one fewer right answer and ten more complete sessions. Six sessions with advice ended without a report, against one without advice.

**Why there were seven missing reports.** Three programs ran out of time, three had errors and one returned unusable output. All seven count as failures. Of the 32 repeated sessions, 29 had the same complete grade as the first time.

### Agreement between the four workflows

On 103 of the 120 problems, all four sessions gave the same answer, and it was always right. On 41 of those, at least one answer lacked adequate support. All four were supported on 62 problems and complete on 58.

| Problem | Limit | Starting calculation | Independent solution | The only workflow that repaired it |
|---|---:|---:|---:|---|
| [004](index.html#2G.004) | 18.828 bar | 16.345 bar | 18.526 bar | Python with advice |
| [078](index.html#2G.078) | 10.935 bar | 10.549 bar | 10.654 bar | Python without advice |

On both problems every workflow said that the limit was met, which is right. Only two of those eight answers rested on a sound calculation. On problem 004 the apparent margin was 2.483 bar and the repaired one 0.302 bar. I chose these examples after seeing the results.

On 65 problems the starting calculation was faulty but pointed to the right answer, and all four sessions returned that answer. Of those 260 sessions, 194 repaired the calculation, 62 kept it and four tried a repair that still failed a check. See [the 65 problems](agreement.html) or [all 120](../report/independent/systems-2g.csv).

### When a repair makes things worse

On [heat problem 024](index.html#2G.024), the starting calculation was sound and the advice list was empty. In one Python session Haiku replaced it anyway, with a program that recorded for one second. On the slab the agent saw, the back had completed 99.06% of its warming by then. On the second slab, used only for grading, it had completed 95.57%, and the half-rise time came out 3.34% too early. [Change the recording time](window.html) to see the effect. The other recording times on that page are my own calculations and not model results.

### Speed, cost and precision

Tools finished first in 202 of 239 timed pairs. They used 1,106,825 tokens against 1,754,489 for Python, and cost $0.292 against $0.594 in model charges. One interrupted session has no valid time.

| Repairs with advice on 96 faulty calculations | Python | Tools |
|---|---:|---:|
| Within 1% on both problems (the limit the agent was given) | 80 | 93 |
| Within 0.1% on both problems (applied afterwards) | 66 | 36 |

*Data:* [sessions](data/confirmation/main-sessions.csv), [replies](data/confirmation/main-messages.csv), [opening messages](data/confirmation/main-openings.json.gz) and [simulated histories](data/confirmation/main-curves.json.gz). *Plan:* [2G](../confirmation/PROTOCOL.md).

## Reproduce the counts

These checks need only Python 3.11 to 3.13. Run them from the top folder of the repository.

```bash
python3 -S -m advice.tally
python3 -S -m advice.certificate --check
python3 -S -m advice.agreement --check
python3 -S -m advice.window --check
```

| Command | What it checks |
|---|---|
| `advice.tally` | Recounts every outcome from the session tables and recomputes the three exact tests |
| `advice.certificate` | Recomputes the [precise pressure bounds](reference.csv) in exact fractions |
| `advice.agreement` | Rebuilds the [table of agreeing answers](agreement.csv) |
| `advice.window` | Rebuilds the [recording-time experiment](heating-window.csv) |

With [the package installed](../README.md#quick-start), these commands recheck the numerical records. They run offline.

```bash
python -m advice
python -m advice.controls
python -m advice.well_bounds --check
python -m advice.site --check
python -m advice.tables --check
```

The first rebuilds every recorded grade from the simulated histories. The second runs the scripted rules. The third checks [306 error bounds](well-bounds.csv) and [three ways of choosing the number of steps](well-work.csv) on the earlier flow problem R2.2. The last two confirm that the interactive pages and [tables](Tables.md) match the data.

### Reading the session tables

Each row of a session table is one session. Keep the rows with `repeat` equal to 0 to reproduce the counts above.

| Column | Meaning |
|---|---|
| `system` | The problem. Its four sessions share this value. |
| `arm` | The workflow |
| `limit`, `initial_visible_primary`, `initial_visible_truth` | The limit, the starting value and the independent solution |
| `initial_ok` | Whether the starting calculation was sound. A faulty calculation can still point to the right answer. |
| `first` | What the agent did first, such as `submit`, `python`, `refine`, `extend` or `rebuild` |
| `submitted` | The value cited in the report. Blank means that no usable report arrived. |
| `formats` | Whether each reply was usable, for example cut off at the token limit |
| `correct`, `supported`, `complete` | The three grades |

The records for study 2F are in a [compressed file](data/decision/main.json.gz). Each entry in `records` has one or two calls, and `request_sha256` points to the message that the agent received.

### Evidence and limits

The [manifest](manifest.json) lists every released file with its fingerprint. The files contain the opening messages, actions, computed values, simulated histories, times, token counts and grades. They do not contain the full provider transcripts, the text of the agents' programs or the billing records.

During verification I ran the submitted programs again in isolation. Of 616 runs, 613 matched on the first attempt. Two runs from 2E timed out only in the repeat, and matched when tried again. One program from 2G had timed out during the experiment and finished in both repeats. I kept its original grade.

I inspected the program text separately. Every flow program in 2D and 2E, and 101 of the 102 in 2G, calls SciPy's matrix exponential. Because the programs are not released, readers cannot check that statement from this copy.

Studies 2D to 2G used 1,312 main sessions, 64 pilot sessions and 64 repeats. Their 2,239 replies cost about $2.22 in model charges. Study 2H added 192 main and 16 pilot sessions, with 364 replies, for about six cents. Three sessions were interrupted and resumed from saved work. Their results count, and their times do not. The plans of 2D to 2G were recorded in local commits `ca8b817`, `d30fb43`, `165884d` and `b258418` before each pilot. The plan of 2H was fixed by a digest in the [log](../prereg/AMENDMENTS.md) and was not committed before its run. None of them has an independent timestamp.

## Open question

Haiku applied an error bound correctly when it was given one, even with the limit close to the edge. Can an agent notice on its own that two agreeing calculations leave a decision in doubt, work out a bound and stop at the right time?
