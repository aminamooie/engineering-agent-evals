# Engineering Agent Evals

**Can an AI agent tell when a simulation gives the right answer for the wrong reason?**

I built this framework to test how agents investigate an engineering calculation they inherit. The agent can keep it, repair it or, when a required input is missing, explain why it cannot decide. The evaluator replays the work and checks the evidence against independent physics in **heat transfer** and **reservoir flow**.

In one study, 23 defective simulations already pointed to the right decision. Across four workflows, the agent repaired the evidence in [90 of 92 investigations](#what-the-model-actually-repaired). An answer-only score would miss those repairs.

[Two-page illustrated introduction](results/Engineering-judgment.pdf) · [Try the offline lab](#try-it-in-two-minutes) · [Reproduce the findings](#reproduce-the-findings) · [Add a discipline](docs/architecture.md)

## Would you trust this measurement?

A flash of heat hits the front of an insulated slab. The back should warm smoothly. Two calculations put its half-rise time at **226.55 ms** and **226.59 ms**. The original timing check passed. Here is what happened to the temperature.

<picture>
  <source media="(max-width: 640px)" srcset="lab/data/heat-small.svg">
  <img src="lab/data/heat.svg" alt="In the 41 returned samples, temperature overshoots the physical plateau. Near the half-rise time, the reconstructed simulation jumps from 31.04 to 68.91 percent while the physical reference is near 50 percent.">
</picture>

<details>
<summary><strong>How could the timing agree?</strong></summary>

The solver timed half of its own peak. Its peak was 137.8% of the expected final rise, putting its halfway mark at 68.9%. One numerical jump crossed that inflated target just as the physical curve approached 50%.

The first panel connects the 41 samples returned to the model. The second reconstructs 17 individual steps from the same inputs. The smooth reference was added for comparison. On the 80-cell grid the maximum error in temperature was [37.821% of the plateau](followup/reports.md#find-the-two-exceptions). Opus flagged the oscillation and still cited this calculation. In nine other affected runs it set all such curves aside. The original grade stands.

[See how Opus fixed a different slab](lab/README.md#the-oscillation-behind-a-good-time) · [Original report](REPORT.md#an-unstable-time-step) · [Examine call 10](runs/main/self_reporting/unit_trap-00-r1.jsonl) · [Numerical check](lab/heat.py) · [Try the checked simulator](followup/README.md#try-the-agent-tool)

</details>

## Try it in two minutes

**Stay on this page for a second case.** A well draws fluid from cell 7 of a seven-cell reservoir. Its simulated pressure drop is **11.902 bar**, below the **13.815 bar** limit. Total fluid balances. Yet 31.30 m³ more fluid flowed into cell 5 than out of it, and its stored volume **fell** by 38.09 m³. Cell 7 has nearly the opposite discrepancy.

You have one repair. Would you keep the result, reduce the time step or rebuild the well schedule?

<details>
<summary><strong>Check your diagnosis</strong></summary>

Rebuild the schedule. The imported calculation took 16% of the withdrawal from cell 5. Adding up the cells concealed the error because the total withdrawal was correct. A smaller time step still solves the wrong problem.

After repair the pressure drop is **13.603 bar**. An independent solution gives **13.622 bar**. The decision still stands, but the margin is about one tenth as large as the original calculation suggested.

What if production rises by **1.45%**? The repaired calculations at 128 and 256 steps now both predict a drop below the limit. The reference and an extra 512-step calculation put it above. This was a retrospective numerical test. No model saw the increased rate.

[Check the 51 rates](lab/data/rates.csv) · [See the changeover points](lab/data/crossings.svg)

</details>

**For the interactive version**, download and extract this repository with **Code → Download ZIP** or use a local checkout. Open [`lab/index.html`](lab/index.html) in a browser. GitHub’s file viewer shows HTML source. The lab runs directly from disk, with no server, installation, API key or Docker.

| In the lab | What to try |
|---|---|
| [The well](lab/index.html) | Choose a repair, inspect the local fluid balance and compare all four recorded workflows. |
| [Heat and flow](lab/simulations.html) | Move through a slab, follow pressure through rock and diagnose three different calculations on the same sample. |
| [The oscillation](lab/trace.html) | Switch between the returned samples and all 11,766 reconstructed steps. Split one step and watch the error change. |
| [The operating limit](lab/well.html) | Vary production and see when two agreeing calculations can still give the wrong verdict. |
| [Precision, time and cost](lab/accuracy.html) | Change the error cutoff or inspect any of 96 matched pairs, including 16 repeats. |

## What the model actually repaired

In [Experiment 2C](factorial/PROTOCOL.md), Claude Opus 5.5 received **40 deliberately selected systems**. It worked on each in Python and with specialist engineering tools, each with and without advice. It could intervene once. All workflows received the objective, physical inputs, governing relationships and an existing calculation.

| Starting calculation | Systems | Complete investigations |
|---|---:|---:|
| Already adequate | 8 | 31 / 32 |
| Inadequate, but pointing to the correct verdict | 23 | **90 / 92** |
| Pointing to the wrong verdict | 9 | 36 / 36 |
| **Total** | **40** | **157 / 160** |

The middle row is the reason to look beyond the answer. In **90 of 92** sessions, the agent replaced a defective calculation and produced valid evidence **without changing which side of the limit the answer fell on**. The grouping is retrospective. It describes four matched observations per system, excluding pilots and repeats.

- All **160** verdicts were correct. **158** had adequate support. In R4.4 and R4.8 the agent kept pressure histories that narrowly failed the local balance check. The solver balanced fluid under its own integration rule. The discrepancy appeared when reconstructing flow from saved pressures.
- **157** investigations were complete. In H1.3 the agent replaced work that was already adequate. The score separates correct decisions, defensible evidence and restraint.
- With advice, 80 of 80 were complete, compared with 77 of 80 without. The registered test was inconclusive (**p = 0.25**). The first suggestion worked on every advised fault here. This comparison alone cannot distinguish good diagnosis from following recommendations.

<details>
<summary><strong>See all 92 investigations and the actions the agent took</strong></summary>

<picture>
  <source media="(max-width: 640px)" srcset="lab/data/repairs-small.svg">
  <img src="lab/data/repairs.svg" alt="The evidence was repaired in all 36 heat sessions and 54 of 56 flow sessions. Without advice, Python kept the original calculation on R4.4 and specialist tools did the same on R4.8.">
</picture>

Each row is one physical system. A plus sign means that advice was enabled. A solver is a replacement program written by the agent. [See the underlying records by system](lab/data/repair-map.json).

</details>

[Inspect the 40 systems](lab/index.html#cases) · [Read the registered analysis](extension/README.md) · [Download the session rows](extension/data/2c-main-sessions.csv)

### What did specialist tools buy?

They finished first in **69 of 79 timed pairs** and used **23.1% less API credit** in aggregate across the 80 primary pairs. One restarted session lacks usable timing. Elapsed time includes code generation and visible execution on this setup. API costs exclude local compute and tool development.

Python had the smaller maximum numerical error in **all 32 matched advised repairs**. At the registered 1% quantity threshold, both workflows met that requirement in 32 of 32. At 0.1%, Python met it in 31 and specialist tools in 16. This [retrospective check](lab/README.md#precision-and-cost) holds the calculations fixed and considers two resolutions on each of two inputs. It does not predict how agents would respond to a tighter instruction.

## Where the other studies fit

| Investigation | Main result | Reproduce or inspect |
|---|---|---|
| Original laser flash | Opus passed 160/160. The oscillation above exposes a limit of the original rubric. | [Report](REPORT.md) · [Tool logs](runs/main) |
| 1A · Recovery | Both arms passed 64/64. Suggestions improved targeted first repairs from 18/20 to 20/20 and increased unnecessary recalculations from one to five. | [Results](results/README.md#1a-did-advice-help-the-agent-recover) · [Protocol](recovery/STUDY.md) |
| 1B · Diagnosis | With diagnostic criteria supplied, Opus identified 96/96 faults and accepted 48/48 controls before advice. Reversing recommendations changed none of 48 thermal repairs. | [Design](study1b/DESIGN.md) · [Try a diagnosis](study1b/decision.html) |
| 2 · Python versus tools | All three workflows supported 36/36 decisions. First repairs succeeded in 24/24 with Python, 19/24 with specialist tools and 18/24 with tools plus advice. | [Design](environments/README.md) · [Numerical evidence](results/2-main-numerical.csv) |
| 2B · One repair | On 24 new reservoirs, 20 investigations were complete unaided, 17 with the original advice and 22 with revised advice. Neither adjusted comparison established an improvement. | [Protocol](triage/PROTOCOL.md) · [All 72 sessions](results/2b-main-cases.csv) |
| 3 · Model settings | All three met 160/160 numerical targets. Registered passes were 160 for Opus, 157 for Sonnet and 138 for Haiku. The stricter retrospective counts were 157, 156 and 102. | [Completed comparison](extension/README.md#all-three-models-on-the-original-measurement) · [480 trials](extension/data/model-trials.csv) |

Experiment 3 used each model’s registered default effort, medium for Opus and Haiku and high for Sonnet. It compares practical configurations. The design cannot isolate effort or equalize computation. All results concern synthetic problems under specified constraints. They do not establish field performance or access to private reasoning.

<details>
<summary>See a reservoir where repairing the calculation reverses the decision</summary>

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
```

It checks 14 source tables, reconstructs 164 temperatures from four original tool calls, verifies 80 physical targets, recounts the matched sessions, checks the recorded menu of specialist actions and rebuilds the numerical inputs to the exhibits in memory. It also verifies 1,171 original files byte for byte. The [reproduction guide](lab/README.md) identifies what each command can verify and which original execution records are outside this repository.

For the numerical solvers, install into a clean environment. The installation needs package access unless dependencies are already available locally. All commands below run offline after installation.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
python -m lab --full
python -m examples.circuit
```

The full lab check runs the registered specialist solvers and grades **364 choices under both possible verdicts**. The circuit is a scripted example of extending the framework, separate from the registered studies. For the developer environment, complete test command and CI checks, see [verification](docs/verification.md).

## Build your own evaluation

Start with a [participant](recovery/ADAPTER.md) or [implement a domain](docs/architecture.md) using the [working circuit example](examples/circuit.py).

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

## Author and provenance

**Amin Amooie** developed the research questions, directed the experimental design and revisions, set the validation standards and interpreted the results. Claude and Codex assisted with implementation, testing, analysis and writing. Model participants are identified by study. Deterministic code evaluates their recorded actions and numerical evidence.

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
