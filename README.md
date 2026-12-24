# Engineering Agent Evals

**Can an AI agent tell when an engineering simulation is wrong, repair it and support its answer?**

This repository contains tests for AI agents that work with engineering simulations, the recorded results for three Claude models, and the software that checks those results. You can reproduce the findings on your own computer without an account, an API key or any model calls.

In a typical test, an agent receives a finished simulation of heat conduction or fluid flow and must decide whether a design limit is met. Some of the simulations contain a fault. In most of the studies, the agent may keep the calculation or replace it once. It then reports its answer with the number that supports it. Software reruns the agent's work, compares it with an independent solution and assigns three grades.

| Grade | What it requires |
|---|---|
| **Correct** | The yes-or-no answer is right. |
| **Supported** | The answer is correct, the report quotes the latest calculation accurately, and the quoted number agrees with the answer. The method also passes the physical checks, both on this problem and on a second one that the agent never sees. |
| **Complete** | The answer is supported, and the agent did not replace a calculation that was already sound. |

[Paper (14 pages)](report/independent/Paper.pdf) · [Technical report (76 pages)](report/independent/Report.pdf) · [One-page guide](report/independent/Guide.pdf) · [Findings](docs/findings.md) · [Glossary](docs/glossary.md)

## Why grade more than the answer?

A pump draws fluid from the last of seven connected cells. Will the pressure there drop by more than 17.08 bar? Claude Opus 5.5 answered yes, and an independent solution of 17.63 bar shows that it was right. But the calculation it cited gives a drop of 16.14 bar, which is below the limit. The evidence contradicts the answer. The time steps of that calculation were too long. The software had suggested a different repair first, and the agent had spent its only repair on it.

<picture>
  <source media="(max-width: 560px)" srcset="report/independent/pressure-small.svg">
  <img src="report/independent/pressure.svg" alt="The agent cited a pressure drop of 16.14 bar, below a limit of 17.08 bar. The independent solution was 17.63 bar, above the limit.">
</picture>

A grader that looks only at the answer would give full marks. It would also miss the opposite case, in which an agent repairs a faulty calculation and the answer stays the same.

## Main findings

- **Right answers can lack support.** In 72 sessions on fluid flow, Opus gave 70 answers. The other two replies were cut off. All 70 answers were right, and ten of them were not supported by the calculation they cited. [Data](results/2b-main-cases.csv)
- **Useful repairs can leave the answer unchanged.** On 23 of 40 problems, the starting calculation was faulty but pointed to the right answer. Opus worked on each of them four times and repaired the calculation in 90 of these 92 sessions. [Data](extension/data/2c-main-sessions.csv)
- **A smaller model needed longer replies.** Claude Haiku 5.5 often reached the limit on the length of a reply before its Python program was finished. When I raised this limit from 4,096 to 12,288 tokens, complete sessions rose from 36 to 58 of 80 (p = 0.0002). [Data](advice/data/allowance/main-sessions.csv)
- **Suggested repairs gave no statistically clear gain.** In half of the sessions the agent received *advice*, a list of suggested repairs from a fixed rule in the software. With advice, Opus completed 80 of 80 sessions, and without it 77 of 80 (p = 0.25). Haiku, working in Python, completed 97 and 87 of 120 (p = 0.18). [Data for Haiku](advice/data/confirmation/main-sessions.csv)
- **With Opus, ready-made tools were faster and cheaper, and Python was more precise.** Tools finished first in 69 of 79 timed pairs and cost 23% less. Python had the smaller error in all 32 repairs made with advice. [Data](lab/data/paired-precision.csv)
- **Four right answers do not mean four sound calculations.** Haiku gave the right answer in all four sessions on 103 of 120 problems. On 41 of those 103, at least one of the four answers was not supported. [Data](report/independent/systems-2g.csv)
- **One of my tests was too easy.** Haiku was told to withhold judgment if the possible numerical error left the answer open even after one refinement. It followed this rule in all 192 sessions. But a script that uses anywhere from 67% to 109% of the stated error bound takes exactly the same decisions, so the perfect score did not show that Haiku used the bound it was given. I asked again with limits much closer to the edge. Haiku made no mistake in another 192 sessions, and of the whole percentages only 91 to 104 still give the same decisions. [Data](report/independent/multipliers-2f.csv)

[The findings page](docs/findings.md) explains each result, with the numbers and records behind it. These are results for particular models on synthetic, one-dimensional problems. See the [limitations](#limitations) before applying them elsewhere.

## Getting started

### Quick start

You need Python 3.11, 3.12 or 3.13. The first three checks use only the standard library, and each takes well under a minute.

```bash
git clone https://github.com/aminamooie/engineering-agent-evals.git
cd engineering-agent-evals
python3 -m lab
python3 -S -m advice.tally
python3 -S -m report.independent.limits --check
```

The first command recounts the Opus results and recomputes the reference solutions. It also confirms that 1,171 files from the earlier studies, including all recorded trials of the flash study, are unchanged since they were archived. If all is well, it ends like this:

```text
Opus on 40 problems, four sessions each. Complete sessions by starting calculation:
  Sound                                  31 of 32
  Faulty, pointing to the right answer   90 of 92
  Faulty, pointing to the wrong answer   36 of 36
  All                                    157 of 160
...
All checks passed. To explore the results, open lab/index.html in a browser.
```

The second command recounts the Haiku studies and their statistical tests. The third checks the last two findings above and prints its counts as JSON. A failed check stops with an error.

To run the simulations as well, install the package in a virtual environment. On Windows, activate it with `.venv\Scripts\activate`. After installation everything runs offline.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
python -m lab --full
python -m examples.circuit
python -m advice
```

The [verification guide](docs/verification.md) lists every check, the full test suite and the steps to rebuild the paper.

### Interactive pages

The pages run in a browser directly from disk. GitHub shows their source code instead of the page, so clone the repository or choose **Code → Download ZIP**, then open [`lab/index.html`](lab/index.html).

| Page | What you can do |
|---|---|
| [One flow problem](lab/index.html) | Choose a repair yourself, then compare it with four recorded sessions. |
| [Heat and flow](lab/simulations.html) | Watch heat cross a slab and pressure spread along the cells. |
| [An oscillating calculation](lab/trace.html) | See how an impossible temperature curve can give the right time. |
| [Close to the limit](lab/well.html) | Raise the pumping rate until two calculations agree on the wrong answer. |
| [Precision, time and cost](lab/accuracy.html) | Compare Python with the ready-made tools at different accuracy limits. |
| [What the checks caught](report/independent/What-the-checks-caught.html) | Regrade the 72 flow sessions under different rules. |
| [When all answers agree](report/independent/limits.html) | See what supports the answers when all four workflows agree. |
| [The Haiku studies](advice/index.html) | Read any recorded session next to its three counterparts. |
| [Four right answers](advice/agreement.html) | Inspect 65 problems where the starting calculation was faulty and all four answers were right. |
| [Would you sign off?](advice/precision.html) | Decide when to answer, when to refine and when to withhold judgment. |
| [How long to record](advice/window.html) | Change how long you watch a slab warm up. |
| [How the test works](advice/assignment.html) | Reverse the random assignments and watch the p-value form. |
| [A circuit example](examples/circuit.html) | See the same method applied to a small electrical circuit. |

Two more pages open every recorded session, one for the [four-workflow study](extension/index.html) and one for the [earlier studies and the flash measurements](results/index.html).

## The studies

An agent's work on one problem, in a fresh conversation, is one session. Unless the table says otherwise, the agent can replace the starting calculation once. In the *Python* workflow it writes its own program, and in the *tools* workflow it chooses from a short menu of ready-made repairs. *Advice* is a short list of suggested repairs that a fixed rule in the software derives from the same numbers the agent sees. In studies 2C to 2G, the first suggestion always repairs the fault, and the list is empty when the calculation is sound. These studies therefore test the effect of good advice.

| Study | Code | Model | Sessions | Main result | Where to look |
|---|---|---|---:|---|---|
| Flash measurement | 3 | Opus, Sonnet, Haiku | 480 | All 480 trials reported an accurate value. Of 160 trials for each model, 160, 157 and 138 also met the rules for procedure and evidence. | [Report](REPORT.md) · [Data](extension/data/model-trials.csv) |
| Recovery | 1A | Opus | 128 | With up to two repairs, all 64 problems were solved with and without advice. Unneeded changes rose from one to five with advice. | [Plan](recovery/STUDY.md) · [Results](results/README.md#1a-did-advice-help-the-agent-recover) |
| Diagnosis | 1B | Opus | 144 | All 144 first assessments were right, before any advice was shown. | [Plan](study1b/DESIGN.md) |
| Two repairs | 2 | Opus | 108 | With up to two repairs, every session ended with a supported answer. With tools, the first repair was often the wrong one. | [Plan](environments/README.md) · [Data](results/2-main-numerical.csv) |
| One repair | 2B | Opus | 72 | 70 right answers, 10 of them unsupported. | [Plan](triage/PROTOCOL.md) · [Data](results/2b-main-cases.csv) |
| Four workflows | 2C | Opus | 160 | All 160 answers were right and 157 sessions were complete. | [Plan](factorial/PROTOCOL.md) · [Results](extension/README.md) |
| Short replies | 2D | Haiku | 480 | 142 of 240 sessions were complete without advice and 148 with it. | [Plan](replication/PROTOCOL.md) · [Data](advice/data/main-sessions.csv) |
| Reply length | 2E | Haiku | 160 | A longer reply limit raised complete sessions from 36 to 58 of 80. | [Plan](allowance/PROTOCOL.md) · [Data](advice/data/allowance/main-sessions.csv) |
| Withholding | 2F | Haiku | 192 | Haiku followed the supplied rule every time. | [Plan](decision/PROTOCOL.md) · [Results](advice/README.md) |
| Long replies | 2G | Haiku | 480 | In Python, 87 of 120 sessions were complete without advice and 97 with it. | [Plan](confirmation/PROTOCOL.md) · [Data](advice/data/confirmation/main-sessions.csv) |
| Close limits | 2H | Haiku | 192 | With limits much closer to the edge of the error range, Haiku again followed the rule every time. | [Plan](boundary/PROTOCOL.md) · [Results](boundary/README.md) |

The codes appear in file names and data tables. For Diagnosis, the count is of first assessments, which led to 336 follow-up decisions. Pilot sessions and repeats are not included.

## Repository layout

| Folder | Contents |
|---|---|
| [`report/independent/`](report/independent) | The paper, technical report and guide, with their LaTeX source |
| [`docs/`](docs) | [Findings](docs/findings.md), [glossary](docs/glossary.md), [architecture](docs/architecture.md), [verification](docs/verification.md) and [provenance](docs/provenance.md) |
| [`lab/`](lab) | Interactive pages for the Opus studies, and the main verification command |
| [`advice/`](advice) | Results, analysis and interactive pages for the Haiku studies 2D to 2G |
| [`extension/`](extension) | Results of the four-workflow study and the comparison of three models |
| [`results/`](results) | Results of the earlier Opus studies |
| [`src/`](src) | The core packages, which run sessions, keep records, replay them and grade them |
| [`environments/`](environments), [`diagnostics/`](diagnostics) | The heat and flow problems, their solvers and the advice rule |
| [`examples/`](examples) | A circuit that shows how to add your own problem |
| [`recovery/`](recovery), [`study1b/`](study1b), [`triage/`](triage), [`factorial/`](factorial), [`replication/`](replication), [`allowance/`](allowance), [`decision/`](decision), [`confirmation/`](confirmation), [`boundary/`](boundary) | The plan and code for each study. For the close-limits study, `boundary/` also holds the data and results. |
| [`runs/`](runs), [`transcripts/`](transcripts), [`cases/`](cases), [`validation/`](validation) | Records and inputs of the original flash study |
| [`investigations/`](investigations), [`followup/`](followup), [`modelcost/`](modelcost) | Supporting studies and tools from the earlier stages |
| [`prereg/`](prereg), [`reviews/`](reviews) | Study plans fixed in advance, the log of amendments and earlier review records |
| [`literature/`](literature) | The literature search and its screening records |

[`REPORT.md`](REPORT.md), [`FINDINGS.md`](FINDINGS.md), [`EQUATIONS.md`](EQUATIONS.md) and [`VALIDATION.md`](VALIDATION.md) belong to the original flash study and are kept as they were written.

## Use it on your own problem

The software that runs, records and grades a session does not depend on the physics. To add a problem you supply a solver, an independent reference and the checks that a sound calculation must pass. The [circuit example](examples/circuit.py) does this in one file. The question is whether a voltage stays below a limit during the first second. In the faulty version a capacitor was entered twice, which lowers the voltage from 3.17 V to 1.97 V. With a limit of 3.5 V the answer is yes in both cases. With a limit of 2.5 V the fault turns a no into a yes.

The package is called `engrecovery`, after the first study that used it. This short program runs one flow problem with a script in place of the agent. `"plain"` means without advice, and `routine` is a script that checks a few totals and accepts the calculation if they add up.

```python
from engrecovery import cases, replay, run
from engrecovery.policies import routine

case = next(c for c in cases() if c.key == "demo-flow-misplaced-0")
session = run(case, "plain", routine)
grade = replay(case, session.record()).result()
print(grade["decision_correct"], grade["supported"])  # True False
```

In this problem, fluid was taken from the wrong cell. The totals still add up, so the script accepts the calculation. Its answer happens to be right, which makes the first grade `True`, but the calculation is faulty and the second grade is `False`.

The same fault can also turn the answer around. In the next picture, a calculation takes 20% of the withdrawal from cell 6 instead of cell 7. The line as a whole still balances, but cells 6 and 7 do not. The faulty calculation, called "imported" in the picture, stays below the limit, and the corrected one is above it. I tried this fault on 32 sets of inputs, without an agent. Checking every cell found it each time, and in four of them it had changed the answer. [Method and numbers](recovery/BALANCE.md)

<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="recovery/overview-small-dark.svg">
  <source media="(max-width: 600px)" srcset="recovery/overview-small.svg">
  <source media="(prefers-color-scheme: dark)" srcset="recovery/overview-dark.svg">
  <img src="recovery/overview.svg" alt="With 20% of the withdrawal taken from the wrong cell, the calculation gives 16.63 bar, under the limit of 18.502 bar. Corrected, it gives 19.05 bar, over the limit. The independent solution is 19.08 bar.">
</picture>

The [architecture guide](docs/architecture.md) explains the interfaces and how to add a problem, and the [adapter guide](recovery/ADAPTER.md) explains how to connect an agent.

## Limitations

- The problems are synthetic, one-dimensional and linear, and their solutions are known. Practical simulations are larger and rarely come with a reference solution.
- Faulty calculations are far more common here than a user would normally meet. The proportions do not predict how often agents or simulations fail in practice.
- All three models come from one provider and one generation.
- In the main comparisons the first suggestion always worked, and I chose problems whose faults the rule can recognize. They do not test whether an agent would resist misleading advice, or notice a fault that no rule anticipates.
- The study plans were fixed before data collection but have no independent timestamp. I cross-checked the calculations with the help of AI tools. No other person has reviewed the work independently.
- The full provider transcripts and the programs written by the agents in the later studies are not included. The [provenance guide](docs/provenance.md) states what can and cannot be checked from this copy.

## Citation

```bibtex
@techreport{amooie2026repair,
  author = {Amooie, Amin},
  title  = {When Should an {AI} Agent Repair a Simulation? Evaluating {AI} Agents in Heat Transfer and Fluid Flow},
  year   = {2026},
  month  = dec,
  url    = {https://github.com/aminamooie/engineering-agent-evals}
}
```

The paper and report can be rebuilt from [their LaTeX source](report/independent/Source.zip).

## Author and use of AI tools

**Amin Amooie** designed the studies, set the validation criteria and interpreted the results. This is independent work, done with personal computing resources and personal Claude and OpenAI Codex accounts. Claude and Codex helped to write the software, run the experiments, analyze the records and draft the documents. Deterministic code assigns every grade, and no language model acts as a judge. The [report](report/independent/Report.pdf) describes these roles in full.

I would be glad to hear from engineers who try this on a problem they know well, especially when a check passes although the evidence is too weak to support the decision. If you find a mistake or have a question, please open an issue.

## License

[MIT](LICENSE)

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
