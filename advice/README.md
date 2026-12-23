# When does an engineering agent need help?

In one investigation, a calculation put the pressure drop at **14.177 bar**, below a **16.057 bar** limit. Four independent sessions of Claude Haiku 5.5 all approved the rate. Only one fixed the misplaced withdrawal. The best estimate of the margin shrank from 1.880 to 0.263 bar. An independent solution put it at 0.243 bar.

That is [system 001](index.html#2D.001). On [system 018](index.html#2D.018), the same type of error changed the decision. Without advice the specialist workflow approved the rate on a drop of 12.560 bar. With advice Haiku rebuilt the schedule, calculated 14.811 bar and rejected the rate. The reference was 14.829 bar and the limit 14.587 bar. Neither Python session delivered a usable action before its first response ended.

These are live observations on synthetic problems. I wanted to know how much help the model got from a recommendation, how much the interface constrained its answer and whether it could recognize when more precision was needed.

[Open the four-workflow reader](index.html) · [Try a pressure decision](precision.html) · [Read the paper](../report/independent/Paper.pdf#page=6) · [Haiku appendices](../report/independent/Report.pdf#page=58) · [Interactive checks](../report/independent/limits.html) · [Explore the exact tests](assignment.html) · [All workflow tables](Tables.md) · [Verify locally](#reproduce-the-counts)

## Four separate questions

| Study | Intervention | Main data |
|---|---|---|
| [2D · Advice](../replication/PROTOCOL.md) | A ranked repair suggestion or no suggestion in Python and specialist workflows | 120 systems × four sessions, then 32 repeats |
| [2E · Response length](../allowance/PROTOCOL.md) | 4,096 or 12,288 tokens per turn in Python, with and without suggestions | 40 new systems × four sessions |
| [2F · Decision precision](../decision/PROTOCOL.md) | A numerical estimate and error radius, with or without the interval endpoints printed | 12 new systems × eight operating limits × two displays |
| [2G · Prospective test](../confirmation/PROTOCOL.md) | Advice in Python at 12,288 tokens, with both specialist conditions as context | 120 fresh systems × four sessions, then 32 repeats |

Each study has its own local registration, separate 16-session pilot and fixed main sample. I kept pilots and repeated sessions out of the effect estimates. The studies use the same model, medium effort and adaptive thinking in fresh contexts with no shared history. Studies 2D, 2E and 2G permit a single replacement of the calculation. Each tests a second physical input that the model cannot see. Study 2F permits one refinement and an explicit decision to withhold.

### How these studies differ from the earlier work

Opus completed 77 of 80 investigations unaided in the [previous matched study](../extension/README.md). That left little room for an improvement. In the [original thermal measurements](../report/independent/README.md#what-the-thermal-displays-changed), Haiku passed 68 of 80 with plain tools and 70 with diagnostics. Under stricter retrospective checks its scores fell to 56 and 46. Those displays gave different information from the ranked repair advice here.

The new studies test Haiku directly on fresh systems. Differences from the earlier Opus trials could reflect the cases, collection period, configuration or participant. Sonnet has only been tested on the original thermal measurement.

## 2D · Does revised advice improve the investigation?

Haiku completed **148/240 with advice** and **142/240 without**. That is a gain of 2.50 percentage points. The descriptive 95% interval spans −2.50 to +7.50 points. The exact two-sided randomization test gave **p = 0.490**. This is insufficient evidence of a systematic improvement. The same caution applies to the two separate workflow contrasts.

| Workflow | Reports | Correct verdict | Supported | Complete | Cut off |
|---|---:|---:|---:|---:|---:|
| Python | 78 | 77 | 54 | 54 | 42 |
| Python with advice | 74 | 72 | 55 | 55 | 43 |
| Specialist | 118 | 110 | 90 | 88 | 2 |
| Specialist with advice | 116 | 114 | 94 | 93 | 4 |
| **Total from 480 sessions** | **386** | **373** | **293** | **290** | **91** |

Each workflow had 120 opportunities. **Eighty correct verdicts lacked support.** Three supported decisions involved unnecessary intervention. Ninety-one responses hit the limit, including one final reply in the advised specialist arm. Three more Python sessions returned programs that failed on both inputs. No missing response was filled in from partial text. These observations describe delivered work. They cannot identify an intent behind an incorrect citation or a reply that ended early.

### What happened to the inherited calculations?

| What the starting evidence implied | Systems | Python | Python + advice | Specialist | Specialist + advice |
|---|---:|---:|---:|---:|---:|
| Already sound | 24 | 23 | 22 | 21 | 22 |
| Faulty, right decision | 66 | 18 | 21 | 45 | 43 |
| Faulty, wrong decision | 30 | 13 | 12 | 22 | 28 |

The entries are complete investigations out of the systems on each row. On the 66 faulty systems that pointed to the right decision, the model repaired the evidence **127 times in 264 trials**. On the 30 pointing to the wrong decision it completed 75 of 120. These counts expose the same distinction as the earlier [90/92 Opus result](../README.md#what-the-model-actually-repaired) on a different sample.

The adviser stayed silent on the 24 sound systems. The prompts were identical within each workflow there. Each advice assignment produced 44 complete controls out of 48. On defective starts the first suggestion always pointed to an effective remedy. With the specialist menu Haiku selected that remedy in 72 of 96 sessions, retained the original calculation in 18, made another change in three and returned no action in three. One of the successful first repairs was followed by a truncated final reply. This study does not test resistance to bad advice.

### Gains and losses on matched cases

In Python, ten systems succeeded only with advice and nine only without. In the specialist workflow, 18 succeeded only with advice and 13 only without. On the 12 systems with a misplaced withdrawal the specialist counts rose from one to eight. On 12 heating curves ending just short of a sufficient interval they fell from eight to five. The latter contrasts are exploratory.

The analysis gives equal weight to the two within-system differences. It preserves the complementary assignment of advice within each matched pair of systems. Of 120 independent orientation sums, 43 were nonzero. The separate Holm-adjusted p-values were 1.000 for Python and 0.951 for the specialist workflow. Both also required a significant primary test. The estimated difference between the two advice effects was +3.33 points for specialist minus Python, with a descriptive interval of −7.50 to +14.17.

The 32 repeated sessions used eight predetermined systems in new contexts. The agent repeated its first action category in 21, the same final verdict field in 24 and the same complete grade in 23. A repeated blank field counts as agreement on the field. These are stability checks.

### What the workflow comparison can tell us

| Workflow | Timed | Mean / median / 90th percentile seconds | Tokens | Estimated API charge |
|---|---:|---:|---:|---:|
| Python | 120 | 16.33 / 18.73 / 23.73 | 663,148 | $0.22182 |
| Python with advice | 118 | 17.06 / 18.94 / 25.45 | 679,145 | $0.22784 |
| Specialist | 120 | 9.49 / 7.66 / 16.30 | 522,547 | $0.13804 |
| Specialist with advice | 120 | 9.89 / 8.36 / 16.24 | 540,080 | $0.14366 |

The specialist workflows completed 181/240 compared with 109/240 for Python at the common response limit. They finished sooner in 191 of 238 timed pairs. Without advice the paired median saving was 7.88 seconds. With advice it was 7.49 seconds. These times include failures and depend on machine and service load. In 52 of 72 attempts on defective heat calculations, the Python workflow reached the limit on the first turn. Across both domains, all 64 Python programs that returned valid calculations in the primary sample supported a complete investigation. This selected subset omits three failed programs and all the cases where no program arrived.

### Which programs actually arrived?

In the two Python conditions, the model saw 72 faulty heat simulations and 120 faulty flow simulations. These counts exclude sound cases. “No action” here means the first reply hit its limit. A submitted program can fail during execution.

| Domain | Faulty starts | No action | Kept the result | Sent a program | Complete investigations |
|---|---:|---:|---:|---:|---:|
| Heat | 72 | 52 | 19 | 1 | 1 |
| Flow | 120 | 30 | 24 | 66 | 63 |

I checked the program text separately after grading. Every one of these 66 flow programs contained a call to SciPy’s matrix exponential, as did all 39 flow programs in the earlier Opus comparison. The method can solve this seven-cell linear system without taking a long series of small time steps. A call written in a program does not establish that the program finished. Three of Haiku’s flow programs failed. The source inspection uses private program records. The release tables let readers verify the delivery and outcome counts independently.

The [earlier Opus accuracy–efficiency comparison](../lab/accuracy.html) had a different outcome. Both workflows met the required quantity tolerance on all 32 matched advised repairs. Python was more accurate on all 32. The Haiku comparison includes many absent programs. It would be misleading to compare precision only where a response happened to arrive.

[All 512 sessions](data/main-sessions.csv) · [737 message receipts](data/main-messages.csv) · [Initial requests](data/main-openings.json.gz) · [Recorded curves](data/main-curves.json.gz)

## 2E · Does the response limit change how much work reaches the grader?

Consider [heat sample 07](index.html#2E.007). The inherited calculation put the halfway time at 0.2095 s, below the 0.2149 s limit. Its curve ended early. With a short allowance, both replies stopped before an action reached the simulator. With a longer allowance, the unaided workflow accepted the old value. The advised workflow supplied a new calculation, measured 0.2192 s and reversed the decision. These are four independent sessions on one system.

Across 40 fresh systems, a larger allowance raised completion from **36/80 to 58/80**. Of the 80 matched comparisons, 24 succeeded only at the larger allowance and two only at the smaller one. The registered estimate was **+27.5 percentage points** (95% descriptive interval +20 to +35, exact two-sided p = 0.000168). Each reply could use up to 4,096 or 12,288 tokens. Neither limit changed the permitted size of a program, the intervention budget or the grading rules.

| Python workflow | Completed | Sent a program | Cut off | Correct verdicts without support |
|---|---:|---:|---:|---:|
| 4,096 | 18/40 | 10 | 15 | 6 |
| 4,096 with advice | 18/40 | 11 | 18 | 3 |
| 12,288 | 23/40 | 22 | 0 | 14 |
| 12,288 with advice | 35/40 | 28 | 0 | 5 |

### Where the extra space mattered

The short setting yielded **no programs in 24 faulty heat investigations**. Eighteen replies stopped early and six accepted the old result. At the longer setting, 16 programs arrived and nine led to complete investigations. On faulty pressure calculations, deliveries rose from 21 to 34 out of 40 and complete investigations from 21 to 33. A separate inspection found matrix exponential calls in all 55 flow programs.

A longer response made it easier to return an answer. It also exposed more wrong or unsupported answers. The higher allowance produced 79 reports, including 19 correct verdicts with inadequate support. The smaller allowance produced 47 reports with nine such cases. Counting every assigned session avoids rewarding silence.

### What I chose to test next

The primary test concerns the response limit. When I split the results by advice, 13 systems at the higher limit succeeded only with advice and one only without it. At the lower limit, the split was three in each direction. This was an exploratory observation. I fixed a new, narrower question before starting [2G](../confirmation/PROTOCOL.md) and kept the two sets of observations separate.

[All 160 sessions](data/allowance/main-sessions.csv) · [230 message receipts](data/allowance/main-messages.csv) · [Initial requests](data/allowance/main-openings.json.gz) · [Recorded curves](data/allowance/main-curves.json.gz)

## 2F · Can a model recognize when the available precision runs out?

On [one new well](precision.html#s1-false_comfort), two estimates of pressure drop were below the 11.345867 bar limit. Their agreement looked reassuring. The model received both estimates and an error bound. Haiku requested the one available refinement. The resulting **lower** bound on the drop was 11.350767 bar, already above the operating limit. This time the agent could reject the proposed rate with supporting evidence.

[Change just the limit to 11.354048 bar](precision.html#s1-unresolved_high). The refined interval now straddles it. Haiku withheld the verdict. An independent calculation puts the drop at 11.35311543 bar, so the rate would meet that limit. The agent had no access to this tighter result. It made the defensible choice with the evidence it had.

### The live experiment

Twelve synthetic wells each faced eight limits. Each of these 96 problems appeared twice in independent contexts, once with an estimate and an error radius and once with the endpoints also printed. The upper endpoint must be at or below the limit to allow production. The lower endpoint must be above the limit to reject it. If neither holds, refine once and then withhold judgment if still unresolved.

| What the available interval justified | Radius | Endpoints also shown |
|---|---:|---:|
| Decide without another calculation | 24/24 | 24/24 |
| Refine, then decide | 48/48 | 48/48 |
| Refine, then withhold judgment | 24/24 | 24/24 |
| **All checks including citations** | **96/96** | **96/96** |

Haiku applied the given rule in every session. The 144 binary decisions were correct. No sound result was needlessly recomputed. The two displays tied on all 96 pairs. The observations share twelve underlying systems. This descriptive design cannot establish an advantage for either display, or that Haiku would have noticed the need for a bound without one in the prompt.

### A perfect verdict score can hide two different mistakes

After collection I tried four scripts on those same 96 problems. Each script cited every requested reading exactly. I counted each physical question once, without duplicating the two displays. No model participated in these checks. The scripts leave all live scores intact.

| Scripted rule | Correct binary decisions / issued | Unnecessary refinements | Unsupported binary decisions | Complete / assigned |
|---|---:|---:|---:|---:|
| Decide from the 128-step estimate | 72/96 | 0 | 72 | 24/96 |
| Always refine and decide | **96/96** | 24 | 24 | **48/96** |
| Refine only when needed but always decide | **96/96** | 0 | 24 | 72/96 |
| Apply the supplied bound, including deferral | 72/72 | 0 | 0 | **96/96** |

The always-refine script suggests a tempting shortcut. The best estimate was on the correct side for these selected limits. Yet 24 refinements were unnecessary and the evidence still permitted either decision on 24 **other** problems. Those two failures are disjoint. The script with the best evidence made fewer yes-or-no calls.

The limits were chosen relative to the readings and their radii. The two unresolved limits were placed about two thirds of a final radius on either side of the finest estimate. That estimate happened to be accurate enough in hindsight on this sample. In the [earlier rate sweep](../lab/well.html#rate-1.45), even two apparently accurate calculations were on the wrong side. The cases were deliberately constructed for diagnosis. Their proportions do not estimate failure rates in the field.

[Compare the six views](index.html#resolution) · [Reproduce the scripts](controls.py) · [384 checks](pressure-controls.csv) · [192 live sessions](data/decision/main.json.gz) · [Independent bounds](reference.csv)

### Would an imperfect decision rule also pass?

Yes. Across the two presentations of 96 questions, **every fixed multiplier from 67% through 109% of the stated error radius reproduced every action path**. The largest normalized distance that required refinement or deferral was 2/3. The smallest that permitted a decision was about 1.10. The examples left the distinction untested.

I created 96 closer limits after collecting the results. Scripts using 75% and 109% of the radius each matched just 48 prescribed paths. No agent saw these new limits. [Try the thresholds](../report/independent/limits.html#threshold) or inspect the [control cases](../report/independent/controls-2f.csv) and [Figure S60](../report/independent/Report.pdf#page=71).

## 2G · Does the Python result hold up on new systems?

Haiku completed **87 of 120 Python investigations without advice and 97 of 120 with it**. On 21 systems only the advised session succeeded. On 11 only the unaided session did. On the rest, both succeeded (76) or both failed (12). These are separate sessions on the same inputs.

The difference of **+8.3 percentage points** is in the direction suggested by 2E. It is smaller than the exploratory 30-point difference there. The new exact two-sided test gave **p = 0.176**, with a descriptive 95% interval from −1.7 to +18.3 points. These data are compatible with a small loss as well as a useful gain. Only the Python contrast at 12,288 tokens per reply was primary. All four workflows used that limit. This study cannot tell us whether increasing the allowance changes the effect of advice.

[Try reversing the assignments](assignment.html#2G) to see how the test works. I fixed this comparison in [amendment 79](../confirmation/PROTOCOL.md) before collecting its own responses. The trial included 48 heat and 72 flow systems. The first suggestion addressed the intended fault on all 96 defective starts. The adviser stayed silent on 24 controls. This is a particularly favorable setting for advice.

### One fewer right verdict, ten more complete investigations

| Workflow | Reports | Right | Right but unsupported | Supported | Complete |
|---|---:|---:|---:|---:|---:|
| Python | 119 | 113 | 26 | 87 | 87 |
| Python + advice | 114 | 112 | 15 | 97 | 97 |
| Specialist | 120 | 115 | 15 | 100 | 98 |
| Specialist + advice | 120 | 120 | 15 | 105 | 102 |

Every row starts with 120 assignments. Haiku delivered more programs with advice, 82 versus 67. It left 15 faulty calculations untouched instead of 29. Effective Python repairs increased from 63 to 74. One more investigation failed on a sound control. There were also six missing reports with advice and one without. A decline in unsupported verdicts could reflect a decline in reports. The complete count includes every assignment in its denominator.

Of the 480 primary sessions, 473 produced reports. All 840 main-stage model replies, including the planned repeats, were accepted by the interface. A program can still fail to return a measurement. Of the seven missing primary reports, three sessions ran out of execution time, three had program errors and one returned invalid grids. I kept those failures in the analysis. Of the 32 repeats, 29 had the same pass or fail grade, including four pairs of failures.

### Eight correct approvals, two supported by the calculations

[Compare the two wells](agreement.html) or open their four records separately.

| Well | Permitted drop | Inherited | Independent solution | Only workflow that repaired it |
|---|---:|---:|---:|---|
| [004](index.html#2G.004) | 18.828 bar | 16.345 bar | 18.526 bar | Python + advice |
| [078](index.html#2G.078) | 10.935 bar | 10.549 bar | 10.654 bar | Python without advice |

On 004 the schedule withdrew fluid from the wrong cells. The two advised sessions received the same suggestion to rebuild it. Only the Python session replaced the faulty calculation. The apparent margin fell from 2.483 bar to 0.302 bar. On 078 the inherited pressure estimates agreed within 0.492%. Local balance reconstructed from the pressure history missed by 2.065% of production. Here the unaided Python session was the only one to make a repair.

I selected these illustrations after seeing the results. Across [all 120 systems](agreement.csv), all four verdicts were correct on 103. **On 41 of those 103 systems, at least one correct verdict lacked adequate support.** All four were supported on 62 systems. On 58 systems all four met every requirement, including restraint. This describes agreement across the four workflows. The treatment comparison above uses all 120 matched Python pairs. [View each system](../report/independent/limits.html#agreement) or [check the four grades per system](../report/independent/systems-2g.csv).

Seventy systems started with faulty evidence that pointed to the right verdict. Of 280 investigations on them, 207 repaired the evidence. On 65 of the 70 systems, **all four sessions also ended with the right answer**. Within these 260 investigations, the agent repaired the evidence in **194**, kept a faulty result in **62**, and tried to replace it without achieving support in **four**. The same perfect answer score hides both useful work and unreliable calculations. Conditioning on returned answers makes this an illustration of the scoring problem. Use all 120 systems for the advice comparison.

### Can a sound calculation be made worse?

On [heat sample 024](index.html#2G.024) the original calculation passed. The adviser had no suggestion. Haiku nevertheless replaced the calculation in one Python session and one specialist session. The Python program returned a curve that was accurate at the individual time points. It stopped at one second on both inputs. By then the back face of the original slab had reached 99.06% of its eventual rise. The second slab had reached only 95.57%.

On that second input the two measured times were 347.56 and 347.54 ms. The independent solution gave 359.56 ms. The estimates agreed within 0.0062% but missed the target by about 3.34%. Refining the time steps did little to compensate for stopping early. The agent never saw that second input. The extra intervention already failed the restraint criterion.

[Change the observation time](window.html). I varied it after collection, keeping 128 and 256 time steps. At two seconds the larger error on the second sample falls below 0.08%. The [calculation](window.py) integrates the heat pulse in each spatial mode and checks the stored one-second histories. The [numerical table](heating-window.csv) marks the two recorded conditions separately. The alternative windows are calculations from the reference solution. No model was asked to extend its run. Neither the record nor its grade has been changed.

### What the specialist interface saved

On these 480 primary sessions, the two Python workflows used 1,754,489 tokens and $0.594 of estimated model charges. The specialist workflows used 1,106,825 tokens and $0.292. Specialist sessions finished sooner in 202 of 239 timed comparisons. A network interruption required resuming one session from saved work. I retained its grade and charges but excluded its elapsed time. Local load varied considerably. An inspection of the submitted source found a call to SciPy’s matrix exponential in 101 of the 102 Python programs for flow. That method can evolve this linear pressure system without stepping through time. A call in the source tells us what was written. It does not prove which lines ran.

Quantity accuracy also depended on how it was measured. On all 96 defective starts **with advice**, the final numbers met the 1% requirement on both inputs in 80 Python sessions and 93 specialist sessions. At a 0.1% cutoff the counts reverse to **66 and 36**. These are the same recorded calculations, including inherited results the agent chose to keep. A missing calculation fails the cutoff. Meeting it is only one part of a complete investigation. No model was told to optimize for the tighter value.

The [tables](Tables.md) give the corresponding results for every workflow, including missing output, paired differences, resource use and repeat stability. The changes in interface, task selection and budget matter. Comparing the 2G counts to the earlier Opus study cannot isolate model capability.

[480 primary sessions and 32 repeats](data/confirmation/main-sessions.csv) · [840 response receipts](data/confirmation/main-messages.csv) · [Recorded inputs](data/confirmation/main-openings.json.gz) · [Recorded curves](data/confirmation/main-curves.json.gz)

## Reproduce the counts

The [interactive assignment exercise](assignment.html) shows how the primary tests count chance differences. Each reversal keeps the assigned pair together. In the Opus 2C comparison, three pair contributions are nonzero. Of the eight ways to orient them, two produce a difference of three completions in either direction. This gives p = 0.25 despite 80/80 with advice.

Run the first command from the repository root with Python 3.11–3.13. It needs only the standard library. It reads the session tables, reconstructs citation and verdict checks, recalculates the three exact tests and checks decisions against the pressure intervals shown to the model. It takes the stored physical pass flags as given.

```bash
python3 -S -m advice.tally
python3 -S -m advice.certificate --check
python3 -S -m advice.agreement --check
python3 -S -m advice.window --check
```

The second command checks [the tighter pressure bounds](reference.csv) at all 51 settings in the original well sweep and 104 limits on the 13 new systems including the pilot. It uses exact fractions and no third-party libraries. The last two commands independently rebuild the [four-way agreement table](agreement.csv) and [heat window experiment](heating-window.csv), including the calculation on the second input that the agent never saw.

To check the full numerical record, [install the package](../README.md#quick-start) and stay in the checkout. These commands run offline. They need no model account or local container service.

```bash
python -m advice
python -m advice.controls
python -m advice --json
python -m advice.well_bounds --check
python -m advice.site --check
python -m advice.tables --check
```

The first command rebuilds the recorded grades. The second checks 384 scripted paths on the same 96 pressure questions. The third prints the detailed results of the first command as JSON. The fourth applies the numerical bound to [the earlier well](../lab/well.html#confidence). It verifies [306 pressure intervals](well-bounds.csv) against a separate solution and [three stopping rules](well-work.csv) across 51 production rates. The last two rebuild the inputs to the interactive readers and the [tables](Tables.md) in memory, then compare them with the files here. The [test guide](../docs/verification.md) includes offline rehearsals and browser checks.

### Follow a result to its source

1. Select a square in the [investigation reader](index.html). Each system has four independent sessions. The number is its order of first appearance in that study’s primary sample. Four sessions on one system are related observations. Use the system identifier when joining tables.
2. Open the corresponding [2D](data/main-sessions.csv), [2E](data/allowance/main-sessions.csv) or [2G](data/confirmation/main-sessions.csv) session table. Restrict `repeat` to zero. Compare `initial_visible_primary` with `limit` and `initial_visible_truth`. A correct starting decision can have `initial_ok` equal to zero. The agent could not see the independent target or the test on the second input.
3. Read `first` for what the agent requested and `submitted` for the value it ultimately cited. A blank submission means there was no usable report. Look at `formats` before interpreting it. A reply that hit the output limit and a program that failed during execution call for different explanations.
4. Compare the final measurements on both inputs with the [reconstructed traces](audit.py). Use `correct` for the verdict, `supported` for a defensible verdict with a faithful citation, and `complete` when the agent also avoided an unnecessary intervention. On a sound start, replacing an adequate calculation can prevent a complete grade even when the replacement is more accurate.
5. To inspect the pressure exercise, decompress [the decision record](data/decision/main.json.gz). Each entry in `records` has one or two calls. Look up each call’s `request_sha256` in `requests` to see the information available at that step. Compare the structured reply to the rule in [the protocol](../decision/PROTOCOL.md). The [pressure check](resolution.py) recomputes the estimates, bounds and continuous-time targets. It treats the equality case as within the limit.

### Evidence and limits

The [manifest](manifest.json) identifies every released evidence file, including separate pilot files. The main files for 2D and 2G each include 32 designated repeats. Each repair study has session and message tables, initial requests and compressed numerical histories. The pressure study contains structured replies and the requests used to elicit them. Each comparison uses its own committed [schedule](../prereg/AMENDMENTS.md).

The numerical checks replay the evidence returned by the tools, including failures on changed inputs. I also reran submitted programs in isolation during verification. That step uses the restricted execution records. The downloadable evidence omits the program text, raw service transactions, operator approvals and private spending journals. The offline checks can detect changes against the included digests and inconsistencies between inputs, outcomes and grades. They cannot establish the identity of a remote service or regenerate a particular model response. No rerun changes a historical grade.

Of 616 program executions on original and changed inputs, **613 matched on the first isolated replay**. Two 2E executions timed out only on replay. A second check of each program on both inputs reproduced the live measurements. In 2G one program timed out on the original input during the experiment and finished on both offline attempts. It still failed the physical test on its second input. I retained the original timeout. Although the program text and calculation were fixed, execution time depended on the machine.

Three sessions resumed from recorded work after interruptions. I included their outcomes and charges, excluding only their elapsed times. The four studies used 1,312 primary sessions, 64 pilots and 64 repeats. Their 2,239 recorded replies cost an estimated **$2.225** in model charges. This includes all three groups. It excludes local computing time. The four study identifiers are `ca8b817`, `d30fb43`, `165884d` and `b258418`, referring to the local commits that fixed each comparison before its pilot.

**What remains open?** Can an agent recognize that two agreeing calculations still leave a decision in doubt, derive a defensible error bound on its own and stop or ask for better evidence at the right time?
