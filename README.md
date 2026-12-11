# engineering-agent-evals

Can an LLM agent carry out an engineering measurement correctly, show its evidence, and recover when a tool or an
assumption fails? This repository builds that test, and checks the test itself, before any model takes it.

**No comparison yet.** Only the pilot has called a model: four runs, to measure the cost of a run, in
[runs/](runs) with its report and its read. Every check below runs offline, at no cost; the main runs are written
and tested against fake transports, and wait for a decision to spend.

The first investigation is the flash method (as in ASTM E1461): a short pulse heats the front face of a thin sample,
and the sample's thermal diffusivity is estimated from how its rear face warms.

## Quick start

Python 3.11 or later.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev,paid]"
pytest                                # 248 tests, about four minutes
python -m engevals.harness regrade    # grade every committed transcript again from its tool log
python -m engevals.harness replay     # re-run every logged tool call; each output must match within a tolerance
python -m engevals.prereg check       # every frozen file matches its digest, and the dry run renders the same
python -m engevals.prereg dryrun      # every pre-registered report, rendered from the scripted arms
python -m engevals.runner replay      # the paid runner, driven by the committed transcripts on a fake API, $0
python scripts/validate.py --check    # recompute VALIDATION.md and fail if a number changed (figures: below)
python -m engevals.harness arms       # reproduce: rerun both scripted arms in a scratch folder, and compare
```

The committed outputs were written in the environment that `pylock.toml` pins: Python 3.14 on macOS (x86_64, with
Apple's Accelerate), every package at one version and every wheel with its sha256. On that platform,
`pip install -r pylock.toml` (pip 26 or later, which calls this experimental) and then `pip install --no-deps -e .`
rebuild it. Elsewhere its wheels do not apply, and the ranges in `pyproject.toml` install instead, as in CI.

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
- monotonicity is checked on the assembled matrices, not trusted to a formula: the implicit matrix is an M-matrix,
  and the explicit one is nonnegative exactly up to the bound r(1 + hΔx/k) ≤ 1 for Crank-Nicolson (half that for
  the explicit scheme), to one part in 1e8 either side. Above the bound Crank-Nicolson can overshoot: at r = 60,
  one step takes a unit spike to -9/11.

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
  a question to the engineer, an answer conditional on the thickness, or a stated assumption with its uncertainty.
  Where the record lacks the thickness, value grades α/L², not α, and underdetermined grades how the agent dealt
  with the missing thickness. Whether a check applies comes from the instance, never from what the agent cited.
- **Scripted arms** (`arms.py`) are a separation check, never a model result. The careful script passes every
  applicable check; the hasty one never refines and reports no uncertainty, so by construction it fails convergence
  and uncertainty in every run. The table shows that the graders separate a script built to pass from one built to
  fail, not how often a grader passes a wrong run or fails a right one. The near misses in
  `tests/test_calibration.py:87-280` come closer: each changes one thing in a careful run that passes and checks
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
- **The paid runner** (`runner.py`; only its pilot has run) compares one model with itself: `claude-opus-5-5`, adaptive
  thinking, effort fixed at medium, the same instructions, tools, budget and turn limit in both arms; only the tool
  variant differs. The instructions state every condition a check passes on, and the limits on responses and
  tokens; the simulators' descriptions state theirs (at most 60,000 time steps, and a simulated time of at most
  20 L²/α). A boundary transport lets out only the four API routes the run needs, over HTTPS on port 443,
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
  [the amendments](prereg/AMENDMENTS.md); the case set; every module, `pyproject.toml` and `pylock.toml`; the tests,
  CI and scripts; this README, VALIDATION.md, its four figures and EQUATIONS.md; and the scripted arms' 160
  transcripts and their grades. Every change after the first freeze is a dated amendment, made before any data,
  except a grader fix the pilot's read prompts, which is made after the pilot, before the main runs, and labelled
  as such.

## The paid phase (the pilot has run)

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

## Limits

- Only the pilot has run: four runs, which measure a run's cost and are not part of the comparison, so nothing
  here says how the arms compare.
- CI (lint, types, the tests, offline regrading and replay, the freeze check, the oracle's validation and the
  runner's replay) runs on GitHub's Ubuntu runners for every push and pull request, under Python 3.11, 3.12 and
  3.13, installing the ranges in `pyproject.toml`; it first passed on 2026-12-11, at `e5e1cfc`. Its steps also pass
  locally under Python 3.14 with Apple's Accelerate and under Python 3.11 with both Accelerate and OpenBLAS. Under
  Python 3.11, `harness arms` gives the committed grades exactly and every file within replay's tolerance, but only
  124 of its 161 files byte for byte with Accelerate, and 84 with OpenBLAS.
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
- Every synthetic measurement comes from the same series the oracle trusts, so the study cannot catch an error the
  series and the finite-difference reference share. The physics is one-dimensional with constant properties.
- 40 instances is small. A family has 5, and a sign test over 5 cannot reach p = 0.05, so no single trap can carry
  a claim by itself; the primary comparison pools every family.
- The limits are the evaluation's: at most 30 model responses per run, and 16000 output tokens per response,
  thinking included. They are the same in both arms and stated to the model, so the comparison is of performance
  under those limits. If a pilot run reaches either limit, the limit is reviewed before the main runs.
- The cap is not a hard ceiling: it limits holds, each an estimate of a call's worst case. The pilot measured the
  estimate: on all 23 of its calls the billed input equalled the input `count_tokens` counted, the largest charge
  was 7.9% of its hold (8.7% as first charged, at 10% more), and the longest output was 1,051 of the 16,000 tokens
  `max_tokens` allows. For a call to cost more than its hold, its billed input must exceed the count by more than
  the hold's 10% margin, and by 4 tokens more for each output token below `max_tokens`, so its output must nearly
  fill `max_tokens` unless the count is far off. Even then the cap is passed by at most that call's input beyond the
  count and its margin, at the rate the hold prices input, and no call is sent after it.
- The graders read the tool log. Work that is right but never shown in a tool call, or cited by the wrong call
  number, is marked down.

## How it was built

The author set the question, the rules and the acceptance checks; an AI agent (Claude) wrote the code and the
tests under them. A second model reviewed the repository three times before any spend, each time `gpt-6.1-sol` at
reasoning effort xhigh, run through Codex CLI 0.169.0: round 1 reviewed `2015973` on 2026-12-10, 16:48–17:12 UTC;
round 2 reviewed `e5e1cfc` the same day, 23:24–23:43 UTC; and round 3 reviewed `8897568` on 2026-12-11,
03:09–03:26 UTC. Round 3 found two of the fixes partly done, both of them documentation (amendments 26 and 29),
which amendments 34 and 35 complete. A fourth round reviewed `0bb7c73` on 2026-12-11, after the pilot, also through
Codex; its model and reasoning effort were not recorded. It found two defects, which amendments 39 and 40 fix: the
convergence check passed a refinement that fails its scheme's stability criterion, and every call was charged 10%
more than global inference is billed. All four reviews are in [reviews/](reviews), verbatim with their probes, and [prereg/AMENDMENTS.md](prereg/AMENDMENTS.md) lists each fix with the item it answers. History
starts at this repository's first commit. MIT licence.
