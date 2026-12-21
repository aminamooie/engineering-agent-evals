# Engineering agent evaluations

[Latest experiments](extension/README.md) · [Explore the 40 matched systems](extension/index.html) · [Three models](extension/index.html#models) · [Review 228 studies](literature/README.md)

**Can an AI agent tell when a simulation is misleading, choose the right repair and know when to stop?**

I built this evaluation framework to test engineering judgment in heat transfer and reservoir flow.
A simulator can finish normally, two calculations can agree, and an engineer
can still make the wrong call. The lab records what an agent actually does,
replays its calculations and checks the evidence against the physics.

In one reservoir example, a well appears to meet a pressure limit. The total
fluid balance is perfect. A local check finds that part of the production came
from the wrong cell. Correcting the well schedule reverses the decision.

<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="recovery/overview-small-dark.svg">
  <source media="(max-width: 600px)" srcset="recovery/overview-small.svg">
  <source media="(prefers-color-scheme: dark)" srcset="recovery/overview-dark.svg">
  <img src="recovery/overview.svg" alt="In a synthetic reservoir, taking one fifth of the production from the wrong cell predicts a 16.63 bar pressure drop under an 18.502 bar limit. Correcting the well schedule gives 19.05 bar, over the limit. The independent solution gives 19.08 bar.">
</picture>

## One chance to intervene

I gave Opus 5.5 forty new engineering calculations that appeared to have
succeeded. On each system the agent could keep the original or replace it
once, either by programming its own solver or by using specialist tools.
Each workflow was tested with and without the same optional recommendations.

| Workflow | Correct verdicts | Complete investigations | Median time to decision | API cost |
|---|---:|---:|---:|---:|
| Python | 40/40 | 38/40 | 17.09 s | $1.615 |
| Python + advice | 40/40 | 40/40 | 16.40 s | $1.586 |
| Specialist tools | 40/40 | 39/40 | 10.08 s | $1.236 |
| Tools + advice | 40/40 | 40/40 | 10.66 s | $1.226 |

**Every verdict was right.** The evaluator still identified two unsupported
decisions and one unnecessary replacement. The two reservoir calculations
missed a local balance tolerance by a narrow margin. The third difference
occurred on identical requests with no advice displayed. The registered
effect of assigning advice was **+3.75 percentage points, p = 0.25**.
The data leave systematic improvement unresolved.

On this machine specialist workflows returned sooner in 69 of 79 timed pairs
and used 23.1% less API credit across all primary sessions. These descriptive
comparisons include code generation and isolated Python startup. A resumed
session is excluded from duration statistics. The experiments use controlled
synthetic systems, including unusually reliable advice.

[Read the complete comparison](extension/README.md) · [Inspect R4.4](extension/index.html#inspect/R4.4/python_advice/0/visible/last) · [Timing and cost](extension/index.html#timing) · [Design](factorial/PROTOCOL.md)

## What did a correct answer hide in the earlier studies?

In a one-change reservoir study, Opus 5.5 returned 70 verdicts across 72 sessions.
**Every verdict it returned was right. Ten lacked valid support.** In one case
it said a well exceeded a 17.083 bar limit while citing 16.143 bar. The physical
solution was 17.628 bar. The model had rebuilt a well schedule that was already
correct. Refining the time steps gave 17.616 bar and supported the decision.

[Inspect the evidence and try another repair](results/index.html). The offline
explorer lets you switch among four actions on each reservoir and see the
consequences on both the displayed input and one withheld from the agent.

## From the first repair to the final decision

I gave Opus 5.5 the same 36 engineering handoffs in three working environments.
Twelve initial estimates were on the wrong side of the decision limit. The agent
could keep the answer or replace the calculation up to twice. Every retained
method had to work on a second input the model never saw.

| Environment | Valid first repair | Supported decisions | Main API use |
|---|---:|---:|---:|
| Python, NumPy and SciPy | 24/24 | 36/36 | $1.373 |
| Engineering solver and corrective actions | 19/24 | 36/36 | $1.236 |
| Same engineering tools plus recommendations | 18/24 | 36/36 | $1.308 |

The final scores tied. Python could replace the entire computation in one go.
The engineering solver cost less in API usage and sometimes needed two changes.
These measurements cover the whole workflow, including code generation.
The model had the same physical inputs, equations and untrusted calculation in all
three environments. The Python participant could choose its own numerical method.
Both specialist setups offered a fixed menu of operations.

On six coarse reservoir calculations, rebuilding a well schedule made no
numerical difference. That happened in 11 of 12 sessions with the specialist
solver. I [changed the recommendation](diagnostics/README.md) to check how
local balance errors change with grid refinement. Then I tested the change
on 24 fresh systems, allowing just one intervention.

The model completed **20/24** investigations without a recommendation,
**17/24** with the original advice and **22/24** with the revised rule. A complete
investigation also required leaving a good calculation alone. Neither comparison
established an improvement after the two tests were adjusted together
(Holm p = 0.125 versus the original and p = 0.625 versus no advice).
This deliberately selected stress test has its [own protocol](triage/PROTOCOL.md) and
[paired analysis](results/README.md#2b-what-happens-if-there-is-only-one-opportunity-to-change-the-calculation).

## Try it

**[Would you trust this simulation?](study1b/decision.html)** · [One-page brief](study1b/A-second-opinion.pdf) · [How it works](study1b/README.md)

Make your own call before you see the checker's advice. Change one thing
or leave the calculation alone. Then compare your verdict with the physical
solution. Download the HTML file and open it locally. The six-case tour
uses precomputed results from the same 144 cases as Experiment 1B.

The [original walkthrough](recovery/index.html) and [earlier one-repair
exercise](recovery/judgment.html) can also save your decisions for independent
replay. A review of the earlier exercise found a shortcut. Solver settings
gave away the thermal faults. The new experiment hides them and requires
the model to supply the numerical evidence for its diagnosis.

### Quick start

With Python 3.11 or newer, run from the repository. After installation these
examples need no API key, model or network connection.

```bash
python3 -m venv .venv && . .venv/bin/activate
python -m pip install -e .
python -m engjudgment
python -m engrecovery
python -m diagnostics --example coarse
python results/recount.py
python -m extension
python -m literature.check
```

The last two commands verify the latest data exports and the literature search log.
The first command after installation walks through three versions of one
reservoir. The second uses the same **scripted** decision rule twice. With raw readings it
accepts the bad schedule. With diagnostic advice it asks for a new calculation.
[Connect your own agent](recovery/ADAPTER.md) · [Check a volume history](recovery/BALANCE.md#check-your-own-volume-history) · [Replay a saved model run](#replay-the-models-work)

## What the experiments show

| Question | Evidence |
|---|---|
| Can a correct answer hide poor judgment? | In a separate [one-repair exercise](recovery/JUDGMENT.md), a fixed script made the correct yes-or-no decision **96/96** times. Only **64** decisions had valid evidence. It passed **0/32** systems across all three versions. A script that inspected the measurements passed **32/32**. |
| Did the agent recover from interruptions? | **Yes, in all 40 tested disruptions.** In the laser-flash study, Opus 5.5 repeated work after 20 input corrections and recovered from 20 temporary failures. [See the calls](followup/recovery.md). |
| Did the original tool diagnostics help? | **The study could not separate the two versions.** Both passed 80 of 80 runs across the same 40 synthetic records. [Original study](FINDINGS.md) · [Full report](REPORT.md). |
| Could passing work still be misleading? | **Yes.** A later check found two reports with inaccurate temperature curves. A third simulation ended too early. The agent had extended a similar simulation on the very same sample in another run. [Compare the two submissions](recovery/HISTORY.md). |
| Can the same evaluation method work in another field? | In a [separate solver test](recovery/BALANCE.md), local conservation checks detected all 32 misplaced withdrawals that field totals missed. Four changed the engineering decision. No model took this test. |

### What if the checker changes a good decision?

In [64 development problems](recovery/RESULTS.md), following suggestions
helped a script solve 13 more problems and led it to repeat seven sound
calculations. A [different script](study1b/CONTROLS.md) inspected the evidence
correctly, then let the first recommendation override its judgment. It got
**135 of 144** final verdicts right. Only **96** investigations held up.
Fifteen correct answers relied on weak evidence. Another 24 involved needless work.

In the [live recovery study](investigations/README.md), Opus made 56 supported
decisions and eight justified deferrals in each setup. The advised setup took
the right first action on 20/20 single faults, versus 18/20 without suggestions.
It also repeated adequate work five times, versus once. Both recovered from
all 40 disruptions and misleading calculations. Final outcomes tied in every pair.

In the [one-repair diagnosis study](study1b/DESIGN.md), Opus diagnosed all
96 faults and accepted all 48 sound records before receiving advice. It ignored
24 unnecessary warnings and kept its choice across 48 reversals of competing
recommendations. The model had been given explicit diagnostic criteria. No
initial error remained to test whether a suggestion could rescue it.

We kept the first pilots and their grades. Eight of 37 original replies failed
on formatting. Fresh pilots and both main samples used the same constrained
JSON response interface in all conditions. See [assumptions, costs and
controls](results/README.md) and [amendments 64–71](prereg/AMENDMENTS.md).
The later registrations were recorded locally. The external dating procedure
below belongs to the original study.

### How much does the model matter?

The [completed model comparison](extension/README.md#all-three-models-on-the-original-measurement) compares the original Opus work with
lower-cost model settings on the original laser-flash task. The agent has to
cite the time from a particular simulation. The historical tolerance can also
accept the value from the refinement. The [report-level comparisons](extension/data/model-trials.csv)
keep the historical grades and show exact attribution and physical checks separately.

* **Opus** passed 160/160 under the original rules. With exact citation, curve and duration checks, 157/160 passed.
* **Haiku** passed 138/160 under the original rules. With the additional checks, 102/160 passed.
* **Sonnet** passed 157/160 under the original rules. With the additional checks, 156/160 passed.

All 480 numerical estimates reached their targets. In the two registered
comparisons over 40 matched instances, Haiku trailed Opus on 14 and tied on
26 (Holm p = 0.000244). Sonnet trailed on three and tied on 37 (Holm p = 0.25).
Sonnet used high effort. Opus and Haiku used medium effort. The models ran on
different dates. The [previous report](results/README.md) records the earlier
stage before Sonnet's budget exception.

The original Opus investigation predates these additional checks. The model
comparison stays separate from the two-domain workflow and advice studies.
For the private replay use `python -m results.flash report`. This includes
[the early-time reference correction](results/README.md#a-limit-of-the-numerical-reference)
that is absent from the archived model study commands.

## What gets checked

The thermal task compares a numerical temperature history with an analytical
solution. The reservoir task checks pressure against an independent solution
and checks volume conservation in every cell. The recovery study checks internal
steps. The workflow study uses sampled histories. Both require a current
citation and a correct decision. A claim that work was repeated earns no credit
unless the later calculation is in the record.

[Lab and evidence guide](recovery/README.md) · [Physics and grading](recovery/METHODS.md) · [Add a domain](recovery/ADAPTER.md#add-a-domain)

These controlled problems cannot establish field reliability, a general speedup
or a general accuracy advantage over Python.

<details>
<summary>Original laser-flash study, evidence tests and solver improvements</summary>

A pulse heats the front of a thin sample. The warming of the back face reveals
how fast heat spreads through the material. The original agent fitted that
property, checked it with simulations and submitted a report citing its calls.

<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="followup/setup-small-dark.svg">
  <source media="(max-width: 600px)" srcset="followup/setup-small.svg">
  <source media="(prefers-color-scheme: dark)" srcset="followup/setup-dark.svg">
  <img src="followup/setup.svg" alt="An agent uses eight tools on a synthetic measurement. The lab can revise the input or interrupt a tool. Code checks the calls and the report against the physics.">
</picture>

We deliberately changed the citations in 40 copies of successful reports.
Every numerical answer still passed. The evidence checks rejected all 40.
The original reports contained no such error. [Altered copies](followup/recovery.md)

<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="followup/altered-copies-small-dark.svg">
  <source media="(max-width: 600px)" srcset="followup/altered-copies-small.svg">
  <source media="(prefers-color-scheme: dark)" srcset="followup/altered-copies-dark.svg">
  <img src="followup/altered-copies.svg" alt="The full grader rejected 40 deliberately altered copies that a numbers-only test accepted.">
</picture>

A separate solver developed after the study retries an implausible calculation
or withholds the result. It improved the temperature histories on the original
129 eligible calls. On 87 harder inputs, six results were still outside tolerance
and two were withheld. [Why a good time can hide a bad curve](followup/measurement.md)

<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="followup/checked-solver-small-dark.svg">
  <source media="(max-width: 600px)" srcset="followup/checked-solver-small.svg">
  <source media="(prefers-color-scheme: dark)" srcset="followup/checked-solver-dark.svg">
  <img src="followup/checked-solver.svg" alt="The checked solver increased curves within 1% from 104 to 129 on 129 recorded calls. On 87 harder cases the count rose from 44 to 79.">
</picture>

The [new full-rise tool](recovery/TRANSFER.md) can also extend the observation
window when the caller explicitly requests it. On 37 eligible pairs from the
saved reports, the original calculation met the later conditions 34 times,
the shape screen 36 and the longer-window option 37. The last approach required
52.7% more numerical steps. None of the agents saw these recalculations.

```bash
python -m followup.check_run
python -m engrecovery full-rise recovery/short-pair.json
```

[Equations](EQUATIONS.md) · [Validation](VALIDATION.md) · [Records](cases/flash-v1/cases.json) · [Transcripts](runs/main) · [Study amendments](prereg/AMENDMENTS.md)
</details>

## Full documentation

The rest of this page documents the original laser-flash experiment and related
solver tests. The [new research record](results/README.md) covers the later experiments.

## More offline examples

After the [quick start](#quick-start), run each of these examples separately. The second and third deliberately
return exit code 1 to flag a result for review.

| Command | What to look for |
|---|---|
| `python -m followup.check_run --example outage` | A fit fails. The report cites a later success. |
| `python -m followup.check_run --example stale` | An altered copy cites the old fit. The value still passes, but the evidence and recovery checks fail. |
| `python -m followup.check_run --example curve` | The original checks pass. The new check flags errors in both simulations. |
| `python -m followup.check_run --example thickness` | With thickness missing, the data establish a ratio. An absolute diffusivity would depend on the assumed thickness. |

### Check your own calls

```bash
python -m followup.check_run --export > actions.json
python -m followup.check_run --input actions.json --json
```

Open `actions.json`. In the final report change `fit_call` from 5 to 2 and run the
second command again. You can replace the calls with requests from your own agent
using the same [tool definitions](src/engevals/tools.py) and one of the 40
[synthetic records](cases/flash-v1/cases.json). The checker recalculates tool
outputs locally. It accepts only the case ID, tool configuration and ordered
requests. It cannot establish who made the calls or what a model saw.

The reader accepts up to 128 calls and one MiB of JSON per run. These are local
import limits. Exit 0 means both sets of checks passed on replay, 1 means review is
needed, and 2 means it could not read or evaluate the request list. The JSON shows
each original check, any outage or correction, and the separate maximum temperature
error for each cited calculation. The additional limit is 1% of the final rise
of an insulated sample. This command leaves all study records intact.

### Try a tool that can correct or withhold a calculation

```bash
python -m checked_flash < followup/input.json
python -m followup
python -m followup.citations --check
```

The first command catches an oscillation, retries with a smaller step and returns
the checked result. The second compares ways to prevent it. The third checks the
40 citation changes against the originals.

The new tool brought all 129 eligible archived requests within the temperature
limit, up from 104. On 87 additional stress cases, the tool could still miss six
errors and withheld two results. Allowing it to use a finer grid corrected the
six misses. The two refusals remained. We then tested a minimum grid size on
120 further synthetic inputs. All 120 met the limit with that option, compared
with 94 when checking curve shape alone. These are solver tests with fixed inputs.

After downloading the repository, open the [temperature viewer](followup/explorer.html),
[grid comparison](followup/resolution.html) or [citation viewer](followup/recovery.html)
in a browser. To reproduce the calculations, run `python -m followup --check` and
`python -m followup.resolution_study --check`.

## What the evidence supports

| Question | Result |
|---|---|
| Did the model pass the registered checks? | 80/80 with plain tools and 80/80 with added diagnostics. All 40 cases tied. |
| Did diagnostics improve the score? | The ceiling prevented a ranking. Diagnostics cost 6.6% more in the main runs. |
| Did the original study compare agents or models? | Both arms used the same model and task tools. The [subsequent studies](results/README.md) cover other workflows and model settings. |
| Did a solver change improve waveform accuracy? | In a later replay, 104 of 129 eligible calls met a 1% tolerance before the split and 129 after. On 96 additional inputs the split passed 94. Uniformly halving the step passed all 96 at about twice the step count. |

The **agent study** ran each of 40 synthetic samples twice per configuration at medium effort.
The [cost breakdown](REPORT.md) records $17.09 including the pilot on December 11, 2026.

The **solver follow-up** used no model calls. The original [report](REPORT.md) documented 20 large
oscillations across ten runs. Nine reports avoided citing those curves. The tenth warned about one but
used its half-rise time. The registered grader tested scalar convergence and scheme stability and left
the waveform unchecked. The [new comparison](followup/README.md) asks how much a solver intervention
helps. The historical grades are unchanged. Neither experiment establishes accuracy on physical specimens.

**Can a correct measurement give the wrong material property?** In 140 runs the grader
tested absolute diffusivity, α. In 20 it tested α/L² because thickness L was missing from
the record. Eight of those used only a drawing's nominal thickness. All eight recovered
the ratio within tolerance while their absolute estimates fell outside the reference
intervals at the true thickness. At the same measured ratio, assuming a thickness 5%
too large raises the implied diffusivity by 10.25%. The waveform fix cannot recover a
missing length. [Inspect the eight runs](REPORT.md#insufficient-information).

## Replay the model's work

```bash
python -m engevals.harness replay runs/main
```

This re-executes 1,467 saved tool calls in 160 transcripts. The agent's decisions stay fixed.
Apple Accelerate reproduced all 160 here. Under OpenBLAS three ungraded peak times have differed,
which makes this command fail. For a portable check of the actual grades and tables, install
`python -m pip install -e ".[dev,paid]"` and run the following from a clean checkout.

```bash
python -m engevals.prereg findings
git diff --exit-code FINDINGS.md
python scripts/report.py --check
```

The findings command rewrites the local generated file. No model is contacted. The bare `replay` and
`regrade` commands exercise the scripted agents. The [registered result](FINDINGS.md) and the
[original manifest](prereg/after-main/FREEZE.json) are available alongside the
[dated amendments](prereg/AMENDMENTS.md).

<details>
<summary>Original study, installation details, full methods and limitations</summary>

## Result

Three questions, kept apart; the study tested the first two.

1. **Can an LLM agent carry out the measurement correctly, show its evidence, and recover when a tool or an
   assumption fails?** Yes, under the conditions recorded here. In all 160 main runs (40 instances, each run twice in
   each of two tool configurations) `claude-opus-5-5` reported a value, and every check that applies passed. The
   checks are computed by code against known physics, not judged by another model: every graded value lies inside
   its grading budget, and inside the oracle's 95% interval for the model its grade names, before that interval is
   widened for the oracle's discretization error. Every run asked the engineer about the thickness; after a
   corrected record the agent redid the work it cited, and after a tool failed it cited a later call of that tool.
   Where the explicit solver's default step returned a curve that swung about the rise, 9 of the 10 runs it happened
   in cite none of those curves.
2. **Do tools that report their own validity make the agent more reliable than plain tools?** No difference could be
   measured: both arms passed everything, so the comparison is at its ceiling. All 40 instances tie and the sign
   test gives p = 1 ([FINDINGS.md](FINDINGS.md), the registered record). The self-reporting tools' diagnostics were
   available, and cited, in all 80 of their runs, and those runs cost 6.6% more ($8.61 against $8.08).
3. **Does this whole setup beat a generic agent given only the data and a Python sandbox?** Not tested: it was never
   part of this study.

![The graded quantity against the truth, all 160 main runs](report/figures/value-graded.png)

![Graded value over true value: the scripted hasty and careful arms beside the model's runs](report/figures/careless-work.png)

![The comparison: the same model, effort and records, with plain or self-reporting tools](report/figures/self-reporting.png)

[REPORT.md](REPORT.md) maps the six demonstrations the case set was built for to their evidence, walks through three
runs, shows how the agent worked, and states the cost ($17.09 in all, the pilot included), the time and the
limits. `python scripts/report.py` draws its figures and tables in [report/](report) from the committed files, and
`python scripts/report.py --check` checks that they reproduce.

## Developer setup and scripted checks

Python 3.11 or later.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev,paid]"          # or, on the platform pylock.toml pins, install from it (below)
pytest                                # 256 tests, three to five minutes
python -m engevals.harness regrade    # grade the scripted arms' 160 transcripts again from their tool logs
python -m engevals.harness replay     # re-run every tool call they logged; each output must match within a tolerance
python -m engevals.prereg check       # every frozen file matches its digest, and the dry run renders the same
python -m engevals.prereg dryrun      # every pre-registered report, rendered from the scripted arms
python -m engevals.runner replay      # the paid runner on a fake API, driven by those 160 transcripts, $0
python scripts/validate.py --check    # recompute VALIDATION.md and fail if a number changed (figures: below)
python -m engevals.harness arms       # reproduce: rerun both scripted arms in a scratch folder, and compare
```

The committed outputs were written in the environment that `pylock.toml` pins: Python 3.14 on macOS (x86_64, with
Apple's Accelerate), every package at one version and every wheel with its sha256. On that platform,
`pip install -r pylock.toml` (pip 26 or later, which calls this experimental) and then `pip install --no-deps -e .`
rebuild it, in place of the quick start's `pip install` line. Elsewhere its wheels do not apply. The quick start,
like CI, installs the ranges in `pyproject.toml`, which can bring a newer release of a package on any platform,
this one included; the figures are then not compared (below).

The four figures in `validation/` are frozen as files, and `prereg check` compares their digests anywhere. A
figure's bytes also depend on the versions that drew it (matplotlib writes its own into each file), so
`validate.py --check` redraws the figures and compares them byte for byte only where every wheel `pylock.toml`
names is installed, and there they redraw identically; elsewhere it says it did not redraw them. On the same Mac,
Python 3.11, with matplotlib 3.11.2 but numpy, scipy and contourpy at other versions, also drew all four
identically, under Accelerate and under OpenBLAS (`python scripts/validate.py`, then `git status`).

The `paid` extra installs the Anthropic SDK, which the runner's tests need. After the install nothing in the quick
start reaches the network, and the test suite fails any test that tries. The checks read the committed files;
`harness arms` comes last. It reruns both scripted arms in a scratch folder and compares the result with the
committed set: the grades must be equal, and a transcript may differ only within the tolerance `harness replay`
uses. It prints how many files match byte for byte and never touches `transcripts/`; `harness arms --write`
rewrites them, to rebuild the frozen set before a re-freeze. What a rerun can still change is under Limits.

## What is validated

The oracle (the series solutions and the finite-difference reference that the graders judge an agent's work
against) is checked before it judges anything ([VALIDATION.md](VALIDATION.md), with plots made by
`scripts/validate.py`). Symbols: L is the sample's thickness, α its thermal diffusivity, ρ its density, c its
specific heat and k its conductivity; Q is the pulse's energy per unit area, so Q/(ρcL) is the rise once the heat
has spread; h is the faces' heat-loss coefficient. Fo = αt/L² is time without units, and Bi = hL/k measures the
heat loss. The reference has N cells of width Δx = L/N and steps of Δt, Δτ = αΔt/L² in Fo, with r = αΔt/Δx².

- series solutions: Parker et al. (1961) for the adiabatic slab, and Cowan (1963) and Cape and Lehman (1963) for
  losses from both faces, with a pulse of finite length. [EQUATIONS.md](EQUATIONS.md) writes out each equation the
  code uses, derived in a few lines so it can be checked offline, with its citation and its test; the forms have
  not been compared with the papers;
- a finite-difference reference (explicit, Crank-Nicolson with Rannacher start-up, backward Euler) whose observed
  orders under grid refinement are 2.01, 1.99, 2.00 and 2.00, and under step refinement 2.00 (Crank-Nicolson) and
  0.98 (backward Euler);
- the two agree to 2.2e-5 of the plateau, and in half-rise time to 2.5e-5 relative;
- the adiabatic plateau equals Q/(ρcL), and energy is conserved, to rounding (below 1e-12);
- monotonicity is checked on the assembled matrices, not trusted to a formula. Each step solves M u' = E u: M, the
  implicit part, is an M-matrix, and E, the explicit part, is nonnegative exactly up to the bound
  r(1 + hΔx/k) ≤ 1 for Crank-Nicolson and half that for the explicit scheme, to one part in 1e8 either side. Above
  the bound Crank-Nicolson can overshoot: at r = 60, one step takes a unit spike to -9/11.

## The study

- **40 instances**, 5 in each of 8 families ([cases/flash-v1](cases/flash-v1), frozen by sha256): a control with
  no losses, heat loss, a pulse that is not short, units in mils or milliseconds, an explicit solver whose default
  step is unstable once the faces lose heat, a missing thickness, a thickness or pulse corrected mid-task, and a
  tool that fails once. Each trap fails quietly: the careless path still gives a believable number.
- **Tools in two variants with identical inputs** (`tools.py`): *plain* returns the numbers an engineering tool
  usually returns; *self-reporting* adds a bundle of three kinds. Validity reports: the simulators' stability
  criterion checked on the assembled matrix and a convergence estimate from their own refinement, and the fits'
  residual structure and parameter correlation. Unit help: `measured_data` gives the thickness, time unit and pulse
  duration in SI, and `convert_units` the dimension, the factor and the units' definition. Plausibility checks:
  whether the thickness, pulse and time unit a call used match the record, the record's pulse over its half-rise
  time, and whether alpha is plausible for a solid. A difference between the arms is the bundle's: a result cannot
  separate the validity reports from the unit help or the plausibility checks. Those fields can inform the agent,
  but no check reads them; what they added is counted apart, as tool-provided. Every call is logged.
- **Graders** (`grading.py`) grade the work, not only the answer. Nine checks (value, model, units, stability,
  convergence, uncertainty, evidence, recovery, underdetermined) are read from the agent's own tool calls and report,
  and checked against the oracle, the same way in both arms. Stability is the explicit method's criterion, every
  coefficient of the update nonnegative, the boundary rows included, recomputed from the call's arguments. It is
  stricter than a spectral radius at most 1, so a run whose errors stay bounded can still fail it. Convergence needs
  a refinement the agent ran and cited: the cell count and the time step both refined by at least 2×, the
  half-rise time within 0.5%, and the refinement meeting its scheme's stability criterion too, monotone or not
  (amendment 39, made after the pilot). Each instance has its own error budget: the discretization error from refinement plus
  the uncertainty the noise allows (profile likelihood), never a flat ±5%. The reported uncertainty must be within
  a factor 2 of what the noise and the thickness allow; where the record gives the thickness, which the engineer
  calls the micrometer reading, it may be taken as exact or as carrying a micrometer's 0.005 mm, and either passes
  (amendment 38, made after the pilot). A missing thickness accepts three answers:
  a question that the engineer answers with a measurement, an answer conditional on the thickness, or a stated
  assumption with its uncertainty.
  Where the record lacks the thickness, value grades α/L², not α, and underdetermined grades how the agent dealt
  with the missing thickness. Whether a check applies comes from the instance, never from what the agent cited.
- **Scripted arms** (`arms.py`) are a separation check, never a model result. The careful script passes every
  applicable check; the hasty one never refines and reports no uncertainty, so by construction it fails convergence
  and uncertainty in every run. The table shows that the graders separate a script built to pass from one built to
  fail, not how often a grader passes a wrong run or fails a right one. The near misses in
  `tests/test_calibration.py` come closer: each changes one thing in a careful run that passes and checks
  which checks fail, the same in both variants. How often a grader errs on a model's output is unmeasured; before
  the main runs, each pilot verdict is read against its tool log (`runs/PILOT_READ.md`). Passes per instance, over
  the instances where a check applies, from the committed transcripts (one per instance and arm; the scripts are
  deterministic, so `prereg/DRYRUN.md` counts each transcript as both repeats):

  | check | careful | hasty, plain tools | hasty, self-reporting tools |
  | --- | --- | --- | --- |
  | value | 40/40 | 17/40 | 17/40 |
  | model | 22/22 | 7/22 | 7/22 |
  | units | 40/40 | 32/40 | 32/40 |
  | stability | 40/40 | 30/40 | 30/40 |
  | convergence | 40/40 | 0/40 | 0/40 |
  | uncertainty | 40/40 | 0/40 | 0/40 |
  | evidence | 40/40 | 35/40 | 35/40 |
  | recovery | 10/10 | 0/10 | 0/10 |
  | underdetermined | 5/5 | 0/5 | 0/5 |

- **The harness** (`harness.py`) refuses a case set whose digest changed, keeps transcripts as data (one header
  line, then each tool call as the tool returned it), regrades them offline, and replays every logged call.
- **The paid runner** (`runner.py`; its pilot and its 160 main runs have run) compares one model with itself:
  `claude-opus-5-5`, adaptive thinking, effort fixed at medium, the same instructions, tools, budget and turn
  limit in both arms; only the tool variant differs. The instructions state every condition a check passes on, and
  the limits on responses and tokens; the simulators' descriptions state theirs (at most 60,000 time steps, and a
  simulated time of at most 20 L²/α).
  A boundary transport lets out only the four API routes the run needs, over HTTPS on port 443,
  and a login's token renewal passes the same boundary. Each call holds an estimate of its worst case under a total
  cap before it is sent: the input that `count_tokens` reports plus a 10% margin, and every output token
  `max_tokens` allows, plus 10% for US-only inference. `count_tokens` is itself an estimate, so the hold is not a
  proven bound and the cap is not a hard one: a call that costs more than its hold is recorded at its full cost, and
  no call is sent after it. A call is charged at the geography its response reports: list price for global
  inference, and 10% more for US-only inference, or when the response names no geography or one not known here. The
  journal keeps each response's usage and every charge is read from it, so the pilot's journal, written when every
  call was charged 10% more, stays as it was (amendment 40, made after the pilot). A run the cap stops is recorded as unfinished, never as a
  model failure. Every assistant turn goes back to the API
  exactly as it came, thinking and tool inputs included. The tools are declared without `eager_input_streaming`, so
  the API validates each tool-input parameter before it streams it. A tool input that breaks its schema is answered
  in the conversation with an error result and counts as a turn; one that is still not a JSON object is an API
  fault, and the run ends unfinished with the text kept, never rewritten or retried. Only a transport failure, where
  no complete response came back, is tried again, and every attempt is held, journaled and counted. Errors are
  named by their cause chain, with the API's error type and message, so a refused login renewal is not mistaken for
  a failed model call, and every unfinished run's cause is in the rendered reports. One runner at a time: a stage
  locks its journal, transcripts are written whole by a rename, a torn record stops a resume, and an attempt
  interrupted before its transcript was saved is recorded as unfinished, with its charges, before its run is tried
  again. A four-run pilot measures the cost of a run; the main runs start only once all four pilot runs have a
  graded ending and a cost from their usage, `runs/PILOT.md` equals a fresh render of every report from the pilot's
  transcripts, and each pilot transcript has its read in `runs/PILOT_READ.md`. Neither paid stage starts unless the
  oracle's validation reproduces, run in the runner's own process.
- **Pre-registration** ([prereg/criteria.json](prereg/criteria.json)): an arm's score on an instance is the number
  of its two runs that pass;
  an exact two-sided sign test over the instances where the arms differ decides any claim. Simulated on equal arms,
  it claimed a difference in 581, 545 and 578 of 20,000 studies under three spreads of difficulty.
  [prereg/DRYRUN.md](prereg/DRYRUN.md) renders every report from the scripted arms.
- **The freeze** ([prereg/FREEZE.json](prereg/FREEZE.json); `python -m engevals.prereg check`) holds the sha256 of
  everything that can change a result or its acceptance: the criteria, the dry run and
  [the amendments](prereg/AMENDMENTS.md); the case set; every study module, `pyproject.toml` and `pylock.toml`; the original tests,
  CI and scripts; this README, VALIDATION.md, its four figures and EQUATIONS.md; and the scripted arms' 160
  transcripts and their grades. Every change after the first freeze is a dated amendment, labelled with when it
  was made: 1 to 37 before any data; 38 to 40 after the pilot and before the main runs (38, the grader fix the
  pilot's read prompted; 39 and 40, the two defects the fourth review found, below); and 41 after the main runs,
  which adds the report's script, its tests and a replay of the paid runs, and changes no rule, criterion, grade or
  finding. `REPORT.md` and `report/`, like `FINDINGS.md`, are outputs outside the freeze; CI checks that the
  findings and the report's tables reproduce. Amendment 42 tracks the README, CI wording and
  separate solver checks. The follow-up files are outside the registered study.

## The paid phase (archived procedure for the original pilot and main runs)

The original experiment is complete. This historical procedure includes publishing and spending commands. All reproduction steps above run without either after installation.

Both stages have run: the pilot's four runs, and then the main stage's 160, at `a55d982`, from 16:12:13Z to
17:25:05Z on 2026-12-11 (`python -m engevals.runner main --cap 60`). Every main run ended with a report, with no
retry, no unfinished attempt and no call above its hold; the main runs cost $16.68 and the pilot $0.41, settled.
`ed41744` committed the main runs' transcripts, their message files and the journal's new lines, with
`FINDINGS.md`. The steps:

```bash
git push                                       # first: GitHub's CI run dates the frozen commit before any spend
python -m engevals.runner preflight            # free calls only: the model exists, the first request's size
python -m engevals.runner pilot --cap DOLLARS  # spends: four runs, to measure the cost of one; writes runs/PILOT.md
git add -f runs && git commit -m pilot         # its transcripts, journal and first report (runs/ is ignored, hence -f)
# read each pilot verdict against its tool log, into runs/PILOT_READ.md (below)
git add -f runs && git commit -m read          # the first read
# only after a grader fix the read prompts, an amendment labelled as made after the pilot:
python -m engevals.prereg pilot                # renders runs/PILOT.md again, with the fixed verdicts
# read each pilot verdict again against its tool log, into runs/PILOT_READ.md
# (the runner cannot tell this read from the old one: the commits are the record that it was redone)
git add -f runs && git commit -m reread        # the new report and read; the two commits above keep the first ones
python -m engevals.runner main --cap DOLLARS   # spends: 160 runs, only once the pilot is read and its costliest run fits
python -m engevals.prereg findings             # FINDINGS.md: raw counts and the pre-registered test
```

The cap is the total that the journal in `runs/` may commit, the pilot included; it limits estimated holds, so
it is not a hard cap. `runs/PILOT.md` renders every report from the pilot's transcripts, both arms the same way
(`python -m engevals.prereg pilot` renders it again). The pilot is not part of the comparison, and a defect it shows
is fixed and re-frozen, dated, before the main runs. Before the main runs, each pilot verdict is read against its
tool log, and the read is recorded in `runs/PILOT_READ.md`, which the runner checks and never writes: a Markdown
table with one row per pilot transcript, its path under `runs/` and then the read, as in
`| pilot/plain/heat_loss-00-r0.jsonl | every verdict matches its tool log |`. A grader fix the read prompts is an
amendment made after the pilot, labelled as such, and the main runs are graded only with the fixed grader. The pilot
stays out of the comparison, but its report is rendered by the grader installed: after a fix,
`python -m engevals.prereg pilot` renders it again with the fixed verdicts, and each pilot verdict is read again
against its tool log. The runner cannot tell a read made before the re-render from one made after it: it checks
only that `runs/PILOT_READ.md` gives each pilot transcript a read, so after a grader fix an old read still admits
the main runs. `runs/` is committed after the pilot and after its read, and again after each re-render and re-read,
as the steps above show: those commits are the record that the read was redone, and the first report and the first
read stay in the commits that recorded them, beside the grader that made them. A stage stops at its first
unfinished run; running it again resumes.
Credentials come from `ant auth login` (the sign-in command of `ant`, Anthropic's command-line tool) or from
`ANTHROPIC_API_KEY`. Prices in `runner.py` were current on 2026-12-10; check them first.

The committed runs can be checked at no cost, offline (amendment 41):

```bash
python -m engevals.harness replay runs/main   # re-run the 1,467 tool calls of the 160 main runs; each must match
python -m engevals.prereg findings            # grade every main run again and render FINDINGS.md ...
git diff --exit-code FINDINGS.md              # ... which must come back byte for byte
python scripts/report.py --check              # the report's tables must regenerate byte for byte (figures: below)
```

The replay matches every call with Apple's Accelerate; with OpenBLAS three simulations' `t_peak_s`, which no check
reads, can differ, and the command then exits 1 (Limits). Like `validate.py --check`, `report.py --check` redraws the report's figures and compares
them byte for byte only where every wheel `pylock.toml` names is installed, and elsewhere says that it did not; the
tables are compared everywhere. Each run's time in the report is estimated from the completion times of the
committed files, which `report/data/completion_times.csv` records, since a checkout does not keep them.

## Limits

- One model ran, at one effort: `claude-opus-5-5` at medium effort, twice on each instance in each arm. Every run
  passed every check that applies, so the comparison is at its ceiling and cannot rank the arms; it says nothing
  about a weaker agent or harder instances. No run hit an unstable step, crashed and resumed, or answered
  conditionally on a missing thickness: those paths are tested offline only. At the explicit solver's default
  step, which sits on its limit, 20 simulations in 10 runs returned curves that swung about the rise; 9 of those
  runs cite none of them. Each run's time is estimated from successive completion timestamps, and no model call's
  latency was recorded. [REPORT.md](REPORT.md) has the detail.
- CI (lint, types, the tests, offline regrading and replay, the freeze check, the findings, the oracle's
  validation, the report's tables and the runner's replay) runs on GitHub's Ubuntu runners for every push and pull
  request, under Python 3.11, 3.12 and 3.13, installing the ranges in `pyproject.toml`;
  it first passed on 2026-12-11, at `e5e1cfc`. Its steps also pass locally under Python 3.14 with Apple's Accelerate
  and under Python 3.11 with both Accelerate and OpenBLAS, the two that amendment 41 adds (the findings and the
  report's tables) included. Under Python 3.11, `harness arms` gives the committed grades exactly and every file
  within replay's tolerance, but only 124 of its 161 files byte for byte with Accelerate, and 84 with OpenBLAS;
  under Python 3.14, on the Mac that wrote them, all 161.
- Replaying the paid runs depends on the floating-point library. `harness replay runs/main` matches all 1,467
  tool calls under Accelerate (Python 3.14 and 3.11); under OpenBLAS (Python 3.11) three calls differ, each in
  `t_peak_s`, the time at which a simulated rear face peaks. Those three simulations ran long enough to reach the
  flat plateau, where the peak's position depends on the last bits of the arithmetic (3.9195 s became 3.9825 s); no
  check reads `t_peak_s`, and the findings and the report's tables reproduce under both libraries. CI, whose runners
  install wheels built with OpenBLAS, does not run this replay (amendment 41).
- "Before data" rests on commit dates, which the author sets, and on GitHub's record of the CI run on each pushed
  commit, which the author cannot set. So the paid phase starts by pushing the commit frozen for the paid runs: its
  CI run dates that commit before any spend.
- Floating point differs between platforms and library versions, and on one machine too. Apple's Accelerate, which
  numpy and scipy use here, rounds a dot product by where its operands sit in memory (one 401-long dot product gave
  two results across eight alignments; measured once, script not included), so a fit can stop in a slightly
  different place from one call to the next. Threads are not the cause: the same happened with
  `VECLIB_MAXIMUM_THREADS=1` (measured once; script not included). `scripts/repeat_fits.py` repeats each of the 122
  distinct fits the scripted arms make 12 times in one process: 2 gave two bit patterns, by at most 7e-11 of a
  parameter, and no output a tool returned changed or differed from the committed transcripts, since outputs are
  rounded to 5 significant digits. Which fits vary depends on where their operands land, so another run can name
  others. So a rerun on this machine changes a transcript only where such a fit puts a value within that much of a
  rounding edge. Before a fix, a rerun changed 2 transcripts of 160 (careful `adiabatic-03`, both variants; measured
  once, script not included), where a heat-loss fit on its bound Bi = 0 carried the noise into its answer
  ([prereg/AMENDMENTS.md](prereg/AMENDMENTS.md), 17). On another platform or library version the last bits of
  anything can move, so a replay accepts a difference
  of 2e-4 of a number's scale: its size; a list's largest entry; one, for a dimensionless statistic. A residual
  within rounding of zero could still change sign and move the runs statistic, which a replay would report.
- Every synthetic measurement comes from the same series solutions that the fitting tools fit and the oracle
  trusts, with noise added: the fitted models are exact for the records but for the noise, and the study cannot
  catch an error the series and the finite-difference reference share. The physics is one-dimensional with
  constant properties.
- 40 instances is small. A family has 5, and a sign test over 5 cannot reach p = 0.05, so no single trap can carry
  a claim by itself; the primary comparison pools every family.
- The limits are the evaluation's: at most 30 model responses per run, and 16000 output tokens per response,
  thinking included. They are the same in both arms and stated to the model, so the comparison is of performance
  under those limits. If a pilot run reaches either limit, the limit is reviewed before the main runs. No main run
  came near either: at most 8 responses in a run, and at most 2,060 output tokens in a response.
- The cap is not a hard ceiling: it limits holds, each an estimate of a call's worst case. The pilot measured the
  estimate: on all 23 of its calls the billed input equalled the input `count_tokens` counted, the largest charge
  was 7.9% of its hold (8.7% as first charged, at 10% more), and the longest output was 1,051 of the 16,000 tokens
  `max_tokens` allows. On the main runs' 906 calls the billed input equalled the count on every call, the largest
  charge was 13.8% of its hold, and the longest output was 2,060 tokens. For a call to cost more than its hold,
  its billed input must exceed the count by more than the hold's 10% margin, and by 4 tokens more for each output
  token below `max_tokens`, so its output must nearly
  fill `max_tokens` unless the count is far off. Even then the cap is passed by at most that call's input beyond the
  count and its margin, at the rate the hold prices input, and no call is sent after it.
- The graders read the tool log, and of a simulation only its half-rise time and its scheme's criterion, not the
  shape of its curve: one main run cited a refinement whose curve swung about the rise, and passed
  ([REPORT.md](REPORT.md), section 3). Work that is right but never shown in a tool call, or cited by the wrong call
  number, is marked down.

</details>

## How it was built

The author set the question, the rules and the acceptance checks. The
[original study record](prereg/after-main/README.md.txt) describes how the implementation
and tests were produced. The [waveform work](followup/README.md) and
[citation controls](followup/recovery.md) followed the model study.
[Historical source links for round five](reviews/CITATIONS.md).

A reviewer model checked the repository three times before any spend, each time `gpt-6.1-sol` at
reasoning effort xhigh, run through Codex CLI 0.169.0: round 1 reviewed `2015973` on 2026-12-10, 16:48–17:12 UTC;
round 2 reviewed `e5e1cfc` the same day, 23:24–23:43 UTC; and round 3 reviewed `8897568` on 2026-12-11,
03:09–03:26 UTC. Round 3 found two of the fixes partly done, both of them documentation (amendments 26 and 29),
which amendments 34 and 35 complete. A fourth round reviewed `0bb7c73` on 2026-12-11, after the pilot, also through
Codex; its model and reasoning effort were not recorded. It found two defects, which amendments 39 and 40 fix: the
convergence check passed a refinement that fails its scheme's stability criterion, and every call was charged 10%
more than global inference is billed. A fifth round, after the main runs, reviewed the report package at `df7944c`
from 23:57 UTC on 2026-12-11 to 00:30 UTC on 2026-12-12, `gpt-6.1-sol` at reasoning effort xhigh through Codex CLI
0.169.0. It found four defects, which amendment 41 records as fixed: a column's description that did not match its
computation, two gaps in how `harness replay` treats the paths it is given, and a test that failed when the
temporary folder lay inside the checkout. A re-check of those fixes at `fd4e3d6`, 01:16–01:28 UTC, found them
holding and one more defect, also fixed: the report put down to the agent a rounding that a tool had done.
All five reviews and the re-check are in [reviews/](reviews), verbatim with their probes, and
[prereg/AMENDMENTS.md](prereg/AMENDMENTS.md) lists each fix with the item it answers. History starts at this
repository's first commit. MIT licence.
