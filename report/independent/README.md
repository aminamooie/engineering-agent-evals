# What a correct answer can hide

I’m Amin Amooie. I started this independent investigation with a fairly ordinary question about a heat transfer test. Could an AI agent measure how quickly a material spreads heat and show enough work for another engineer to check it?

My first grader gave the agent full marks. In one report, two calculations agreed on the heating time to within **0.04 milliseconds**. When I looked at how the temperature changed, the agreement fell apart. One simulation jumped past the temperature the material should ever reach. The agent had spotted the oscillations and used the result anyway. My grader had missed that distinction.

## When Should an AI Agent Repair a Simulation?

*Amin Amooie · December 2026 · Independent technical paper and companion report*

[One-page guide](Guide.pdf) · [10-page paper](Paper.pdf) · [72-page report](Report.pdf) · [LaTeX sources](Source.zip)

| Question | Paper | Full report |
|---|---|---|
| Why trust a warning that contradicts the agent’s own calculation? | [p. 1](Paper.pdf#page=1) | [The flow investigations](Report.pdf#page=15) |
| What did the evaluator measure? | [pp. 2–3](Paper.pdf#page=2) | [Methods and physical checks](Report.pdf#page=5) |
| Did the agent repair faulty evidence or replace sound work? | [pp. 4–5](Paper.pdf#page=4) | [The matched experiment](Report.pdf#page=17) |
| Could the model finish its program? What changed with advice? | [pp. 6–7](Paper.pdf#page=6) | [Four studies with Haiku](Report.pdf#page=58) |
| What would justify deferring a decision? | [pp. 8–9](Paper.pdf#page=8) | [The error bound](Report.pdf#page=63) and [its limits](Report.pdf#page=71) |
| What can another engineer reproduce? | [p. 10](Paper.pdf#page=10) | [Appendix guide](Report.pdf#page=26) and [study records](Report.pdf#page=70) |

Download the repository and open the [original cases](What-the-checks-caught.html) or the [new tests of agreement](limits.html) in a browser. They work offline. The PDFs link to the intended repository paths. To rebuild them, extract the source ZIP, then run `bash build.sh` with pdfLaTeX installed.

## When the warning and the number disagree

A pump draws fluid from the last of seven connected cells. The question is whether the pressure there will drop by more than **17.083 bar**. In one run an agent concluded that it would. It cited **16.143 bar**.

Would you reverse the verdict? That would put the report in agreement with its own number. It would also give the wrong answer.

| What I checked in case B5 | What I found |
|---|---|
| Did that number come from a calculation the agent actually ran? | Yes. The agent rebuilt a pumping schedule that was already correct. |
| Does the calculation support the warning? | No. The pressure drop it predicts is below the limit. |
| What happens if we solve the same problem independently? | The drop is **17.628 bar**, above the limit. |
| Could the agent fix it? | Yes. In two other runs it shortened the time steps and got **17.616 bar**. One received revised advice. The other worked without advice. |

In the [72 recorded sessions](../../results/2b-main-cases.csv), the agent returned 70 decisions. All 70 were right. One contradicted its citation and nine others failed physical checks. Of the 60 supported decisions, one involved an unnecessary repair. That left **59 complete investigations**. Two sessions ended without a report.

Where did the advice come from? On B5 the pressure estimates differed by **4.248%**. The allowed discrepancy was 0.5%, so pressure alone put shorter steps first. A decrease in the local imbalance from 14.95% to 7.81% was additional evidence. On A5 the pressure gap was only **0.485%**. The trend in local imbalance changed the action list on A5 and five related cases. [Toggle the local trend check](What-the-checks-caught.html#suggestions), [reconstruct the lists](trace_advice.py) or [read the trace](advice-trace.csv). A4 passed every physical check except the reconstructed balance in one cell. That check integrates flow from the saved pressures. The solver conserved fluid under its own time integration rule.

## When an answer stays the same

In a [separate experiment](../../extension/README.md) I gave the agent two ways to work. It could write Python or use specialist tools. I offered each setup with and without advice. All four tried the same 40 problems.

Of the 40 starting calculations, 23 had a fault that left the answer on the correct side of the limit. That made 92 opportunities to repair the evidence. The agent succeeded in **90**. A final-answer score would give it exactly the same credit for doing nothing. This grouping is a retrospective analysis.

For example, a withdrawal came partly from the wrong cell in [R2.2](../../lab/README.md). After repair, the estimated pressure margin fell from **1.912 to 0.212 bar**. The decision stayed the same. An engineer considering an increase in pumping would have good reason to care about that difference.

On those 23 systems the agent repaired 44 of 46 without advice and 46 of 46 with advice. Across all 40 systems the registered counts were 77/80 and 80/80 (p = 0.25). A silent control accounted for one of the three differences. The repairs establish useful work. The comparison leaves the effect of advice on Opus unresolved.

### Precision and resources

The specialist workflows were faster in 69 of the 79 pairs with valid timing and used 18% fewer tokens and 23.1% less model credit across all 80 pairs. Python had the smaller maximum error in all 32 matched repairs with advice. Both met the requested 1% quantity tolerance. Rechecking the same calculations against 0.1% leaves 31 Python repairs and 16 specialist repairs. [Compare precision and time](../../lab/accuracy.html). The tighter cutoff was never given to the agents.

## What the thermal displays changed

Each column counts 80 investigations per model and display. The 40 source records recur across displays and repetitions. Each model ran at its registered default effort, medium for Opus and Haiku, high for Sonnet. These settings represent the practical configurations. Labels do not establish equal computation.

| Model | Registered, plain → diagnostics | With physical and exact citation checks, plain → diagnostics |
|---|---:|---:|
| Opus 5.5 | 80 → 80 | 79 → 78 |
| Sonnet 5.5 | 78 → 79 | 77 → 79 |
| Haiku 5.5 | 68 → 70 | 56 → 46 |

Every model reached the numerical target 160 times. Among Haiku’s registered passes, eight plain and 21 diagnostic reports missed the exact confirmation value, leaving 60 and 49 before the physical checks. Of those 29 misses, 21 matched the finer run and eight matched neither. These are two different ways of grouping the same 29 reports. We cannot infer the author’s intention from either count.

The [new Haiku studies](../../advice/README.md) test the one-repair recommendations on new cases, the maximum response length and the use of an explicit error bound. The thermal instrument displays and the later action recommendations are distinct interventions. Sonnet has no matched Python trial here.

## Try your own problem

The live experiments cover one-dimensional heat conduction and pressure diffusion. The second model specifies how much fluid each cell stores per unit change in pressure and how quickly fluid flows between neighboring cells. It takes these coefficients as given. The equations represent one-dimensional pressure diffusion with injection and withdrawal. They do not separately specify permeability, porosity, viscosity or rock geometry.

A [scripted circuit example](../../examples/circuit.html) reuses the same recording and replay functions. A duplicate capacitor changes the voltage after one second from 3.17 to 1.97 V. If your limit is 3.5 V, both calculations lead to the same decision. Lower the limit to 2.5 V and they disagree. This example uses a programmed policy. It adds no AI trials to the study.

To adapt the method, supply a calculation, an independent way to check it and a physical reason one plausible result could be misleading. The framework records the agent’s actions, limits retries and checks the calculations it used.

## Did the advice change the result?

For Opus, three of the assigned pairs contributed to the difference between 77 and 80 completions. Under the no-effect hypothesis, two of eight equally weighted assignments put all three on the same side. [Reverse the assignments](../../advice/assignment.html) and inspect the recorded sessions.

I ran separate [Haiku comparisons](../../advice/README.md). One varied the space available to return a Python program. Completion rose from 36/80 to 58/80 at the larger allowance. To test whether advice helped Python at that setting, I held the reply limit fixed on 120 new systems and registered that prediction before running the model. Completion went from **87/120 to 97/120**. The Python sessions with advice returned one fewer correct decision, yet ten more investigations passed. Neither this test (p = 0.176) nor the earlier Opus comparison (p = 0.25) established a systematic gain from advice.

All four workflows reached the right answer on 103 of 120 systems. On **41 of those 103**, at least one answer lacked adequate evidence. There were five systems with just one supported answer, 17 with two, 19 with three and 62 with all four. Four of the last group involved unnecessary work. That leaves 58 systems where every investigation was complete. The [case selector](limits.html#agreement) reads one row per system. The [source table](systems-2g.csv) gives correctness, support and completion for each workflow in that order.

[Look at a separate subset of 65 of those new systems](../../advice/agreement.html). Each faulty calculation initially suggested the right answer and every workflow returned it. The agent repaired the underlying calculation in 194 of 260 sessions. In the remaining 66 an answer-only score would have counted an unsupported verdict as a success. The subset illustrates what the score conceals. The comparison above uses all 120 systems.

In [one of the sound controls](../../advice/window.html), the agent introduced a problem by replacing a calculation that was already adequate. Try transferring the same one-second observation window to a slower sample.

## When the evaluator asks too much

A 1.45% increase in withdrawal at R2.2 left two acceptable calculations on the wrong side of the engineering limit. At 1.50% they straddled it. No specialist action could support a complete grade at either setting. All 40 original systems had a feasible answer. [Explore the 51 retrospective settings](../../lab/well.html). No model participated in that sweep.

In [the new decision task](../../advice/precision.html), the agent can request one more calculation and then withhold judgment. We provide a bound on the numerical error. On 24 of the 96 new questions the available bound still requires withholding after refinement. A [tighter reference calculation](../../advice/reference.csv) resolves those 24 evenly, twelve on each side of the limit. The investigator did not have access to that calculation.

Haiku followed this rule on all 96 questions under both displays. I also tried a script that always asks for a finer calculation and issues a verdict. Its 96 verdicts agreed with the physical reference. Only 48 investigations passed. Half the failures involved unnecessary work and half involved a decision beyond the precision of the available measurement. These [post-study controls](../../advice/pressure-controls.csv) use the same questions and no model.

**A check on my own decision rule.** Every fixed multiplier from 67% through 109% of the supplied radius reproduced all 96 action paths, in either display. I compared the distance to the limit with the supplied radius. The largest ratio for refinement or deferral was 2/3 and the smallest for a firm decision was 9077/8252. The gap covers every value in that range, including fractions of a percentage point. A perfect result on these examples cannot identify the exact rule used.

I placed additional limits at approximately 0.90 and 1.05 radii on either side of each estimate, on each of two grids for twelve systems. On these [96 scripted questions](controls-2f.csv), both 75% and 109% matched only 48 prescribed paths each. [Change the multiplier](limits.html#threshold) or inspect the [76 integer settings](multipliers-2f.csv). No agent saw these new limits.

I brought the same bound back to [the earlier well](../../lab/well.html#confidence). At +1.45%, a calculation with 512 steps already gives the correct warning. Of six grids, the first that supports it with this bound uses 2,048 steps. At +1.40%, even 4,096 steps leave the decision unresolved. These extra calculations are [the closing illustration](Report.pdf#page=72). No model saw the answers.

Would an agent know it needed such a bound before anyone offered it one?

## Reproduce the exhibit

After downloading the repository, open [What-the-checks-caught.html](What-the-checks-caught.html) in a browser. It runs from disk. GitHub shows the HTML source. To check the exhibit against the six recorded tables, run these commands at the repository root with Python 3.11–3.13. For the advice trace, first [install the project](../../README.md#quick-start).

```bash
python3 report/independent/recount.py . report/independent --check
python3 -m lab
python3 -m report.independent.trace_advice --check
python3 -S -m report.independent.limits --check
```

The first command recounts observations and checks the embedded data. The second reconstructs physical quantities and checks them against the available records. The third recreates all 72 advice lists. The fourth checks the system counts, action paths, new limits and the data embedded in the second exhibit. The [full replay](../../README.md#quick-start) runs the original specialist solvers too. The [source notes](../../docs/provenance.md) explain which data are available.

This is an independent technical report. I’m sharing it to make the methods usable and the results open to scrutiny. My aim is to help people ask the same questions of an agent working in a field they know well.
