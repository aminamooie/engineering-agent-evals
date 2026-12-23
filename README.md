# Engineering Agent Evals

**Can an AI agent spot a faulty simulation even when the answer looks right?**

An independent investigation by **Amin Amooie** into the reliability of AI agents doing engineering work.

I started with a heat transfer test that an AI agent passed every time. Then I looked at one of the temperature curves. It swung up and down where the material should have warmed steadily. My test had accepted a good measurement from a bad simulation.

I built Engineering Agent Evals to turn physics into tests for AI agents. It records what the agent saw, which calculations it trusted and what it changed. You can replay those steps, compare the evidence with an independent physical solution and see whether a repair was necessary.

[**Try a decision below**](#try-it-in-two-minutes) · [One-page guide](report/independent/Guide.pdf) · [10-page paper](report/independent/Paper.pdf) · [72-page report](report/independent/Report.pdf) · [Run the checks](#quick-start) · [Add a new problem](#build-your-own-evaluation)

## Would you trust this warning?

In a model of fluid moving through seven connected cells, an AI agent warned that pumping from the last cell would cause too large a pressure drop. The limit was **17.08 bar**. The calculation it cited showed a drop of only **16.14 bar**.

**Would you reverse the warning?** An independent solution put the drop at **17.63 bar**. A grader checking only the verdict would give full credit. A reviewer who changed the verdict to match the calculation would make the wrong call.

<picture>
  <source media="(max-width: 560px)" srcset="report/independent/pressure-small.svg">
  <img src="report/independent/pressure.svg" alt="The agent cited a pressure drop of 16.14 bar, below a limit of 17.08 bar. The independent solution was 17.63 bar, above the limit.">
</picture>

Across [72 fluid flow trials](results/README.md#when-the-answer-and-the-calculation-disagree), Claude Opus 5.5 returned 70 verdicts. Every one was right. **Ten lacked supporting evidence.**

A final-answer score can also miss useful work. In a [separate experiment](#what-the-model-actually-repaired), 23 faulty simulations already pointed to the right decision. I tested four workflows on each. The agent repaired the calculation in **90 of those 92 trials**. Its score for the answer alone would have stayed the same.

<details>
<summary><strong>What went wrong, and what fixed it?</strong></summary>

The agent had one chance to repair the simulation. It rebuilt a pumping schedule that was already correct. The simulation needed shorter time steps to capture how the pressure changed.

| Same well, three separate runs | What the agent changed | Pressure drop | Verdict |
|---|---|---:|---|
| Original advice | Rebuilt the schedule | 16.14 bar | Over the limit |
| Revised advice | Shortened the time steps | 17.62 bar | Over the limit |
| No advice | Shortened the time steps | 17.62 bar | Over the limit |

On **B5**, the two starting estimates differed by **4.25%**, well beyond the allowed 0.5%. That alone put shorter time steps first under my revised rule. The local fluid imbalance also fell from 14.95% to 7.81% on the finer calculation. It was a second clue. The two advised runs offered the same actions in opposite orders. The agent picked the first one each time. It also found the right repair on its own.

On **A5**, the estimates agreed within 0.49%. Here the shrinking imbalance really did change the list of suggested repairs, as it did on all six A cases. Only the revised condition completed A1 and A5. Only the unaided condition completed B3. [Trace each recommendation](report/independent/advice-trace.csv).

All 70 reports quoted the last calculation exactly. One contradicted it. Nine more agreed with their numbers but failed physical checks. Of the 60 supported decisions, one involved replacing an already sound calculation. That left 59 complete investigations. Two runs ended without a report.

In another case, A4, the two pressure estimates agreed within 0.31%. Even the pressure history and total fluid balance passed. Only the check on individual cells exposed a discrepancy. The largest imbalance reconstructed from the saved pressures was 1.114% of production, just over the 1% limit. The solver balanced fluid under its own integration rule. Shorter time steps brought the reconstructed error below 0.15%.

[Inspect the three reports](results/2b-main-cases.csv) for case `04be40215f721d4b18ae` · [Study protocol](triage/PROTOCOL.md)

</details>

The live experiments cover **heat conduction** in a slab and **pressure diffusion** along a line of connected cells. The flow model specifies storage and conductance directly. A [scripted electrical circuit](examples/circuit.html) shows how to reuse the same software in another field.

[Try the interactive investigation](report/independent/What-the-checks-caught.html) after downloading the repository, or [follow the calculations on GitHub](report/independent/README.md).

## The timing looked right. The temperature curve was impossible.

A flash of heat hits the front of an insulated slab. The back should warm smoothly. Two simulations agreed almost perfectly on when the temperature had risen halfway, **226.55 ms** versus **226.59 ms**. The AI agent noticed the oscillation and still cited the result. My original timing check accepted it.

<picture>
  <source media="(max-width: 640px)" srcset="lab/data/heat-small.svg">
  <img src="lab/data/heat.svg" alt="In the 41 returned samples, temperature overshoots the physical plateau. Near the half-rise time, the reconstructed simulation jumps from 31.04 to 68.91 percent while the physical reference is near 50 percent.">
</picture>

<details>
<summary><strong>How could the timing agree?</strong></summary>

The solver timed half of its own peak. Its peak was 137.8% of the expected final rise, putting its halfway mark at 68.9%. One numerical jump crossed that inflated target just as the physical curve approached 50%.

The first panel connects the 41 samples returned to the model. The second reconstructs 17 individual steps from the same inputs. The smooth reference was added for comparison. On the 80-cell grid the maximum error in temperature was [37.821% of the plateau](followup/reports.md#find-the-two-exceptions). In nine other affected runs, the agent set all such curves aside. The original grade stands.

[See how the agent fixed a different slab](lab/README.md#the-oscillation-behind-a-good-time) · [Original report](REPORT.md#an-unstable-time-step) · [Examine call 10](runs/main/self_reporting/unit_trap-00-r1.jsonl) · [Numerical check](lab/heat.py) · [Try the checked simulator](followup/README.md#try-the-agent-tool)

</details>

## Try it in two minutes

**Try a different well.** A well draws fluid from the last of seven connected cells. Its simulated pressure drop is **11.902 bar**, below the **13.815 bar** limit. Total fluid balances. Yet 31.30 m³ more fluid flowed into cell 5 than out of it, and its stored volume **fell** by 38.09 m³. Cell 7 has nearly the opposite discrepancy.

You have one repair. Would you keep the result, reduce the time step or rebuild the well schedule?

<details>
<summary><strong>Check your diagnosis</strong></summary>

Rebuild the schedule. The imported calculation took 16% of the withdrawal from cell 5. Adding up the cells concealed the error because the total withdrawal was correct. A smaller time step still solves the wrong problem.

After repair the pressure drop is **13.603 bar**. An independent solution gives **13.622 bar**. The decision still stands, but the margin is about one tenth as large as the original calculation suggested.

What if production rises by **1.45%**? The repaired calculations at 128 and 256 steps now both predict a drop below the limit. The reference and an extra 512-step calculation put it above. At **+1.50%** the two permitted calculations disagree on the decision. At both rates an agent required to cite the primary value could earn no complete grade with the available specialist actions. All 40 original systems did have a valid solution. No model saw this retrospective sweep.

This exposed a limit in my own test. If the available precision cannot justify a decision, when should an agent request a finer calculation, and when should it withhold judgment? [Try the new decision exercise](advice/precision.html).

[Check the 51 rates](lab/data/rates.csv) · [See the changeover points](lab/data/crossings.svg)

</details>

**For the interactive version**, download and extract this repository with **Code → Download ZIP** or use a local checkout. Open [`lab/index.html`](lab/index.html) in a browser. GitHub’s file viewer shows HTML source. The lab runs directly from disk, with no server, installation, API key or Docker.

| In the lab | What to try |
|---|---|
| [The well](lab/index.html) | Choose a repair, inspect the local fluid balance and compare all four recorded workflows. |
| [Heat and flow](lab/simulations.html) | Move through a slab, follow pressure from cell to cell and diagnose three different calculations on the same sample. |
| [The oscillation](lab/trace.html) | Switch between the returned samples and all 11,766 reconstructed steps. Split one step and watch the error change. |
| [The operating limit](lab/well.html) | Vary production and see when two agreeing calculations can still give the wrong verdict. |
| [A second opinion](report/independent/What-the-checks-caught.html) | Regrade the well reports, vary the tolerances and compare the three models on heat transfer. |
| [Advice for Haiku](advice/index.html) | Compare four investigations on one system and see how much a response limit matters. |
| [Four correct answers](advice/agreement.html) | Inspect 65 systems where every answer was right. Which calculations can you trust? |
| [When to stop](advice/window.html) | Try a program on a second heat sample. Change how long you watch it warm up. |
| [What could happen by chance?](advice/assignment.html) | Reverse the assignment of advice within pairs to see how the comparison works. |
| [Would you sign off?](advice/precision.html) | Ask for more precision, accept a rate, reject it or defer. Then inspect the recorded decisions. |
| [Electrical circuit](examples/circuit.html) | Switch the voltage limit on the same calculation. The participant here is a script. |
| [Precision, time and cost](lab/accuracy.html) | Change the error cutoff or inspect any of 96 matched pairs, including 16 repeats. |

## What the model actually repaired

In [Experiment 2C](factorial/PROTOCOL.md), Claude Opus 5.5 received **40 deliberately selected systems**. It worked on each in Python and with specialist engineering tools, each with and without advice. Each investigation started with the objective, physical inputs, governing relationships and an existing calculation. The agent could intervene once.

**Every final verdict was right.** To see what the agent contributed, I went back to the starting calculations and grouped the 160 investigations by what needed fixing.

| Starting calculation | Systems | Complete investigations |
|---|---:|---:|
| Already adequate | 8 | 31 / 32 |
| Inadequate, but pointing to the correct verdict | 23 | **90 / 92** |
| Pointing to the wrong verdict | 9 | 36 / 36 |
| **Total** | **40** | **157 / 160** |

On 23 systems, an agent that simply repeated the starting verdict would have earned full credit for the answer. Across four workflows that made **92 investigations**. In **90**, the agent replaced the faulty calculation with one that passed the evidence checks. In **two**, it kept the original result. Scoring the verdict alone treats those outcomes alike.

The groupings above are retrospective. Each system appears four times. The counts exclude pilots and repeats.

<details>
<summary><strong>Why did three investigations fall short?</strong></summary>

In R4.4 and R4.8, the agent kept pressure histories that narrowly missed the local fluid balance tolerance. The solver balanced fluid under its own integration rule. The discrepancy appeared when reconstructing flow from saved pressures. In H1.3, the agent replaced a calculation that was already sound. That left **158 supported decisions** and **157 complete investigations**.

</details>

<details>
<summary><strong>See all 92 investigations and the actions the agent took</strong></summary>

<picture>
  <source media="(max-width: 640px)" srcset="lab/data/repairs-small.svg">
  <img src="lab/data/repairs.svg" alt="The evidence was repaired in all 36 heat sessions and 54 of 56 flow sessions. Without advice, Python kept the original calculation on R4.4 and specialist tools did the same on R4.8.">
</picture>

Each row is one physical system. A plus sign means that advice was enabled. A solver is a replacement program written by the agent. [See the underlying records by system](lab/data/repair-map.json).

</details>

[Inspect the 40 systems](lab/index.html#cases) · [Read the registered analysis](extension/README.md) · [Download the session rows](extension/data/2c-main-sessions.csv)

### Did advice help the agent complete more investigations?

The agent often found the repair on its own. In the 92 investigations above where a faulty calculation pointed to the right verdict, it repaired **44 of 46 without advice** and **46 of 46 with advice**.

The [planned comparison](extension/README.md) covered **all 40 systems**, including the sound ones. The agent completed **80 of 80** investigations with advice enabled and **77 of 80** without it. These results leave the overall benefit of advice uncertain (**p = 0.25**). [Reverse the assignments yourself](advice/assignment.html) to see how three gains translate to this probability. Every first suggestion on a faulty case worked here, so these results alone cannot distinguish diagnosis from following the first suggestion.

### What did specialist tools buy?

An **accuracy–efficiency tradeoff** emerged on these Opus runs. The tools saved time and model usage. Python let the agent choose a more accurate method. Neither workflow established a reliability advantage.

| Primary workflow | Complete without / with advice | Median seconds without / with advice | Counted tokens | Model charges |
|---|---:|---:|---:|---:|
| Python | 38/40 · 40/40 | 17.09 · 16.40 | 374,700 | $3.20 |
| Specialist tools | 39/40 · 40/40 | 10.08 · 10.66 | 307,266 | $2.46 |

The tools finished first in **69 of 79 timed pairs** and used **18% fewer tokens and 23.1% less API credit** in aggregate across the 80 primary pairs. One restarted session lacks usable timing. Elapsed time includes code generation and visible execution on this setup. The comparison excludes the cost of local computing and tool development.

Python had the smaller maximum numerical error in **all 32 matched advised repairs**. Both workflows met the requested 1% accuracy in all 32. Applying a tighter 0.1% threshold to the same results, Python met it in 31 and specialist tools in 16. Opus used SciPy’s matrix exponential in all 39 flow programs it wrote in this comparison. That method is especially accurate for these linear flow equations. This [retrospective check](lab/README.md#precision-and-cost) holds the calculations fixed and considers two resolutions on each of two inputs. It does not predict how agents would respond to a tighter instruction.

## Where the other studies fit

| Investigation | Main result | Reproduce or inspect |
|---|---|---|
| Original laser flash | Opus passed 160/160. The oscillation above exposes a limit of the original rubric. | [Report](REPORT.md) · [Tool logs](runs/main) |
| 1A · Recovery | Both arms passed 64/64. With suggestions, the first repair targeted the fault in 20/20 cases versus 18/20 unaided. Unnecessary recalculations rose from one to five. | [Results](results/README.md#1a-did-advice-help-the-agent-recover) · [Protocol](recovery/STUDY.md) |
| 1B · Diagnosis | With diagnostic criteria supplied, Opus identified 96/96 faults and accepted 48/48 controls before advice. Reversing recommendations changed none of 48 thermal repairs. | [Design](study1b/DESIGN.md) · [Try a diagnosis](study1b/decision.html) |
| 2 · Python versus tools | All three workflows supported 36/36 decisions. First repairs succeeded in 24/24 with Python, 19/24 with tools and 18/24 with tools plus advice. On six coarse flow cases, 11 of 12 specialist trials first rebuilt an already correct schedule. | [Design](environments/README.md) · [Numerical evidence](results/2-main-numerical.csv) |
| 2B · One repair | On 24 new flow problems, 20 investigations were complete unaided, 17 with the original advice and 22 with revised advice. The adjusted p-values for revised versus original and unaided were 0.125 and 0.625. | [Protocol](triage/PROTOCOL.md) · [All 72 sessions](results/2b-main-cases.csv) |
| 3 · Model settings | All three met 160/160 numerical targets. Registered passes were 160 for Opus, 157 for Sonnet and 138 for Haiku. The stricter retrospective counts were 157, 156 and 102. | [Completed comparison](extension/README.md#all-three-models-on-the-original-measurement) · [480 trials](extension/data/model-trials.csv) |

Opus participated in Experiments 1A through 2C. The follow-ups below use Haiku. Sonnet participated in the thermal comparison only. The tasks use synthetic inputs. The records establish what was observed, changed and cited. They cannot tell us an agent’s intentions.

<details>
<summary><strong>Five questions behind a passing grade</strong></summary>

1. **Numerical validity.** Is the quantity accurate, and does its history agree with the physics? A good heating time can come from an oscillating temperature curve.
2. **Scientific procedure.** Did the agent check the model it fitted? In 14 of 15 Haiku evidence failures a finite pulse became instantaneous. The timing difference here was only 0.016–0.034%.
3. **Traceability.** Is the cited value the requested one? Among 29 otherwise passing Haiku reports that missed it exactly, 21 matched a finer run and eight matched neither.
4. **Reporting uncertainty.** Does an estimate rely on an assumed thickness? Changing only the classification in copies of four Haiku reports cleared the registered rules. Three also cleared the added checks.
5. **Judgment.** Did the agent intervene when necessary and leave adequate work alone? An accurate replacement can still be unnecessary.

In the original heat study, the [plain and diagnostic displays](report/independent/README.md#what-the-thermal-displays-changed) gave Haiku 68 and 70 registered passes out of 80. Exact citations reduced those counts to 60 and 49. Adding physical checks gave 56 and 46. These diagnostics differed from the revised advice about repairs. The later checks leave all historical grades intact.

</details>

### Would advice help a smaller model?

I tested **Haiku 5.5** on 120 new systems, with one chance to replace the calculation. It completed **142/240 without advice and 148/240 with it** (p = 0.490). The difference leaves the benefit of advice uncertain. All 96 defective systems had an effective first suggestion and the adviser stayed silent on all 24 controls.

With a common limit of 4,096 output tokens per response, Haiku completed 181/240 investigations with specialist tools and 109/240 with Python. The model hit the limit in 85 Python investigations and six specialist investigations. In [one case](advice/index.html#2D.018), the advised specialist corrected an unsafe approval. Neither Python reply got as far as returning an action.

On 40 fresh systems, increasing the Python response ceiling from 4,096 to 12,288 tokens raised completion from **36/80 to 58/80** (p = 0.000168). The number of replies cut off before the agent could act fell from 33 to zero. Among those 33 matched comparisons, 22 more investigations finished successfully at the higher limit. The remaining 47 comparisons gave two gains and two losses. In [one heating test](advice/index.html#2E.007), the extra space let the advised agent return a calculation that reversed an incorrect decision.

I then held the larger allowance fixed on [120 new systems](advice/index.html#confirmation). With advice, Python returned **one fewer right verdict** (112 versus 113) but completed **ten more investigations** (97 versus 87). Only the advised session succeeded on 21 systems, and only the unaided one on 11. This result leaves a benefit plausible and a small loss possible (p = 0.176).

### What if all four workflows agree?

All four workflows gave the right answer on 103 of 120 systems. **On 41 of those 103, at least one answer lacked adequate support.** The first slab illustrates why. Every workflow predicted that the slab would heat in time. Two used simulations that stopped too soon. A third produced estimates that disagreed by more than the permitted tolerance. Only one investigation passed every check.

On 62 systems all four answers had adequate support. On 58 they also met the requirement to leave sound work alone. [Inspect the 120 systems](report/independent/systems-2g.csv) or [open the interactive comparison from a local copy](report/independent/limits.html#agreement). These are descriptive counts after the experiment. They do not establish an effect of advice.

[Inspect a separate subset of 65 faulty simulations that suggested the right answer and drew four correct verdicts each](advice/agreement.html). In those 260 investigations the agent fixed 194 faulty calculations, left 62 alone and tried four repairs that still fell short. An answer-only score gives every one of them full marks.

[Compare the live workflows](advice/index.html) · [Read the outcomes and limitations](advice/README.md) · [Try a pressure decision](advice/precision.html)

<details>
<summary>See a case where repairing the calculation reverses the decision</summary>

<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="recovery/overview-small-dark.svg">
  <source media="(max-width: 600px)" srcset="recovery/overview-small.svg">
  <source media="(prefers-color-scheme: dark)" srcset="recovery/overview-dark.svg">
  <img src="recovery/overview.svg" alt="In a separate control, shifting one fifth of production to the wrong cell predicts 16.63 bar under an 18.502 bar limit. Repair gives 19.05 bar and the independent solution gives 19.08 bar.">
</picture>

This is a [separate numerical control](recovery/BALANCE.md). It illustrates why a global balance check can miss the error.

</details>

## Reproduce the findings

### Quick start

From the repository root with **Python 3.11–3.13**, the fastest check needs only the standard library.

```bash
python3 -m lab
python3 -S -m advice.tally
python3 -S -m report.independent.limits --check
```

The first command checks 14 source tables, reconstructs 164 temperatures from four original tool calls, verifies 80 physical targets, recounts the matched sessions, checks the recorded menu of specialist actions and rebuilds the numerical inputs to the exhibits in memory. It also verifies 1,171 original files byte for byte. The second recounts the Haiku outcomes, including missing reports, and reproduces the three registered comparisons from the saved physical checks. The third checks the 120 systems, both presentations of all 96 pressure questions and the new scripted controls. The [reproduction guide](lab/README.md) identifies what each command can verify and which original execution records are outside this repository.

For the numerical solvers, install into a clean environment. The installation needs package access unless dependencies are already available locally. All commands below run offline after installation.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
python -m lab --full
python -m examples.circuit
python -m advice
```

The full lab check runs the registered specialist solvers and grades **364 choices under both possible verdicts**. The circuit is a scripted example of extending the framework. The final command independently recounts all four follow-ups from saved numerical records. For the developer environment, complete test command and CI checks, see [verification](docs/verification.md).

## Build your own evaluation

The [circuit example](examples/circuit.py) reuses the same session and replay code. A simulated circuit contains a duplicate capacitor. A script reports **1.97 V** after one second. Removing the duplicate gives **3.17 V**, close to the independent solution of **3.16 V**.

Both calculations pass a **3.5 V** limit. [Change only the limit to 2.5 V](docs/architecture.md#follow-a-session) and the faulty circuit gives the wrong decision. This scripted example shows how to add a physical check. The live model studies covered heat transfer and fluid flow.

To try your own problem, [implement a domain](docs/architecture.md#implement-another-domain) or [connect a participant](recovery/ADAPTER.md). Here is a minimal example using a fluid flow case.

```python
from engrecovery import cases, replay, run
from engrecovery.policies import routine

case = next(c for c in cases() if c.key == "demo-flow-misplaced-0")
session = run(case, "plain", routine)
grade = replay(case, session.record()).result()
print(grade["decision_correct"], grade["supported"])  # True False
```

The participant sees observations and available actions. A domain supplies numerical traces, optional advice and an independent assessment. The session owns the budget, versions and transcript. A separate replay checks the evidence before scoring. Study-specific protocols define the action limits and statistical comparisons.

[Interfaces](src/engrecovery/contracts.py) · [Replay](src/engrecovery/session.py) · [Flash adapter](followup/README.md) · [Research map](literature/README.md) · [Registration history](prereg/AMENDMENTS.md)

## When is a decision too close to call?

Two calculations can meet an accuracy requirement and still put an operating point on the wrong side of a limit. In [a new pressure exercise](advice/precision.html) I supplied an error bound and a decision rule. Haiku made the prescribed choices in all **192 live sessions**, including all 48 that required withholding judgment. The 96 questions were each shown twice, using different displays.

**Would another rule have passed?** In an [offline replay](report/independent/Paper.pdf#page=9), every fixed multiplier from **67% through 109%** of the supplied error radius reproduced all 96 original action paths. The original questions could establish how the agent behaved on these examples. They could not identify the exact threshold it used.

I then placed 96 new limits close to the decision boundary. A script using 75% of the stated radius acted too early. Another using 109% sometimes asked for more precision when a decision was already justified. Each matched only **48 of 96** prescribed paths. These were scripted controls. No model saw the new limits. [Vary the radius in the local reader](report/independent/limits.html#threshold) or [inspect the individual paths](report/independent/controls-2f.csv).

[Compare that with a scripted shortcut](advice/index.html#resolution). Always asking for the finest calculation and forcing a yes or no produced 96/96 correct verdicts on those selected questions. Only **48/96 investigations** passed. It did unnecessary work on 24 and gave answers that exceeded the available precision on another 24.

I also took the later error bound back to [the earlier well](lab/well.html#confidence). At **+1.45%**, 512 steps give the right warning. Among six grids I checked, it takes 2,048 to justify it using this bound. At **+1.40%**, even 4,096 leave the decision open. These are [retrospective calculations](advice/well-bounds.csv) with fixed inputs. No agent took part.

The harder test is still open. **Can an agent notice the need for a bound on its own, defend that bound and ask for better evidence when the decision is too close?**

## Paper and supporting evidence

**Amin Amooie. *When Should an AI Agent Repair a Simulation? Evaluating AI Agents in Heat Transfer and Fluid Flow.* December 2026.** Independent technical paper and companion report.

- [One-page introduction](report/independent/Guide.pdf) and [10-page paper](report/independent/Paper.pdf) for the central argument and matched comparisons.
- [72-page technical report](report/independent/Report.pdf) with a [linked appendix index](report/independent/Report.pdf#page=26), protocols, numerical checks and examples. The final [decision about pressure](report/independent/Report.pdf#page=72) revisits the opening case.
- [LaTeX source for all three documents](report/independent/Source.zip) and [reproduction instructions](docs/verification.md#rebuild-the-paper-and-its-companion-report).

## Author and provenance

I pursued this question independently, using my own computing resources and personal Claude and OpenAI Codex accounts. I am sharing my technical report, code and synthetic examples so other engineers can check the calculations and adapt the method to the problems they know best. I would be especially interested in cases where a check passes even though the evidence is too weak to support a decision.

**Amin Amooie** · I designed the studies, set the validation criteria and interpreted the results. The [report](report/independent/Report.pdf) describes my role, how I used these tools and what information each model received. Deterministic code checks the agent’s actions and calculations.

[MIT license](LICENSE) · [Source and evidence provenance](docs/provenance.md) · [Original findings](FINDINGS.md)

<details>
<summary>Historical review record and original study procedure</summary>

The original CI record is documented in the [earlier README](prereg/after-main/README.md.txt). For the original workflow, it first passed on 2026-12-11, at `e5e1cfc`. Three pre-study reviews used Codex CLI 0.169.0. A fourth round reviewed `0bb7c73` after the pilot. A fifth round, after the main runs, reviewed the report package at `df7944c`. A re-check of those fixes at `fd4e3d6` found one further reporting issue. All five reviews and the re-check are in [reviews/](reviews).

## The paid phase (historical procedure only)

The original protocol required a remotely dated commit before data collection. This excerpt records the first step of that procedure. Reproducing the findings above needs no remote, credentials or paid calls.

```bash
# Historical record only. The study operator ran this before the pilot.
git push
```

The [archived instructions](prereg/after-74/README.md.txt) preserve the complete procedure.

</details>
