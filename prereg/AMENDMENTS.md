# Amendments to the pre-registration

Every change to a frozen file after the first freeze (commit `e5d36a7`) is listed here, dated: what changed, why,
and what prompted it. Entries 1 to 37 were made before any data: no pilot or main run had taken place, and no model
had been called. Entries 38 to 40 were made after the pilot and before the main runs, and their headings say so:
entry 38 is a grader fix the pilot's read prompted, as `criteria.json`'s `pilot` provides, and entries 39 and 40 fix
what a fourth review found after the pilot.

The pre-spend review is a review by a second model of commit `2015973`, made before any spend. Its items are cited
by number. Each fix made since comes with a test that fails on `2015973`. A change of wording alone, such as the
norm's description in entry 16 or the README's, has no test that could fail.

Its second round reviewed commit `e5e1cfc`, also before any spend; its items are cited as round 2, by part and item.
A cold read of `e5e1cfc`, by a reader who had not seen the repository, is cited as the cold read, by finding. Each
fix from entry 19 on comes with a test that fails on `e5e1cfc`.

Its third round reviewed commit `8897568`, the last review before any spend; it is cited as round 3, by item, or by
part for what it noted outside its items. Each fix from entry 34 on comes with a test that fails on `8897568`,
except where the change is to wording alone. A fourth round reviewed commit `0bb7c73`, after the pilot; it is cited
as round 4, by finding, and each fix from entry 39 on comes with a test that fails on `0bb7c73`. All four rounds are
in `reviews/`, verbatim with their probes.

The pilot's read, of each pilot verdict against its tool log, is `runs/PILOT_READ.md`, committed in `aed124b`; it is
cited as the pilot's read.

## 1. 2026-12-10, before data: re-frozen at `9e81984`

- **What changed.** `harness.py`: a replay compares the dimensionless self-reported statistics (the Biot number,
  the residual-structure statistics, the correlations) on a scale of one, and quantities with units on their own
  scale (`tools.UNIT_SCALED` names the first kind). `VALIDATION.md`: the energy and plateau errors are shown as the
  bound the tests assert, below 1e-12, and the plateau test is tightened from 1e-10 to that bound. `FREEZE.json`
  was re-frozen for `harness.py` and `tools.py`.
- **Why.** Under Python 3.11 with numpy 2.4.6 and scipy 1.17.1, first with Accelerate and then with OpenBLAS, a
  fit's stopping point moved with the BLAS, and statistics near zero moved by more than 2e-4 of themselves: 3 and
  then 9 of 80 self-reporting transcripts failed to replay. After the change all 160 replayed in all three
  environments. The energy and plateau errors are rounding, so their digits differ between libraries.
- **Effect.** No tool output, transcript, grade or case changed.
- **Prompted by** running the offline checks under a second BLAS and library version.

## 2. 2026-12-10, before data: every check grades the same act in both arms (the pre-spend review, item 1)

- **What changed.** No check reads a field that only the self-reporting tools return. Convergence passed outright
  in the self-reporting arm when the tool's own refinement said so; in both arms it now passes only on a refinement
  the agent ran and cited: the report cites the confirmation (`confirmation_call`) and a run of the same simulation
  with the cell count and the time step both refined by at least 2× (`refinement_call`), the half-rise time changes
  by at most 0.5% between them, and the confirmation agrees with the series solution within 1%. The instructions
  say this to both arms, and the report schema gains `refinement_call`. The self-reporting tool keeps its
  convergence estimate, as information. The dry run and the findings report, apart from the checks, how many runs
  had each self-reported diagnostic available and how many cited a call that carried it, labelled tool-provided.
  `criteria.json` gains `same_act` and `check_rules`, and drops the known limit that described the old confound.
- **Why.** The same calls and report could pass in one arm and fail in the other, so part of any difference would
  have been the tool doing the agent's check. The question is whether a diagnostic changes what the agent does.

## 3. 2026-12-10, before data: no hidden resampling (item 2)

- **What changed.** The runner reads the raw stream and reads the stop reason before it parses any tool input. A
  response stopped at max_tokens ends the run as max_tokens, and one stopped by a refusal as refusal. A complete
  response whose tool input is not a JSON object is the model's output: the tool answers with an error result that
  echoes the input under `INVALID_JSON`, and the call is logged and counts as a turn. Only a transport failure,
  where no complete response came back, is tried again: a rate limit, a server error, a timeout, a lost connection,
  an error event in the stream, a stream cut before `message_stop`, or a stream event that is not JSON. Each
  attempt is held, journaled and counted in the transcript (`requests`); when the attempts run out the run is
  unfinished, with its cause. `criteria.json` registers this under `model_output`, with the known limit below.
- **Why.** Malformed tool input was retried out of sight, which resamples the model's output, and a run whose
  attempts ran out was excluded as unfinished.
- **Known limit.** The replayed turn carries the replaced input `{INVALID_JSON: the text}`. Whether the API's check
  of replayed thinking accepts it cannot be tested without a paid call; if it refuses, the run ends unfinished with
  its cause, and the findings say so.

## 4. 2026-12-10, before data: a calculation with no result, and faults in the tool code (item 3)

- **What changed.** A simulation with no half-rise time (a run that did not stay finite, or a rear face that never
  rose) raises `numerics.Unresolved`, and both tool variants answer with the same logged calculation error. Any
  other exception in the evaluation's own tool code is logged as `crashed` and ends the run unfinished, with its
  cause.
- **Why.** The self-reporting variant's own refinement failed where the plain variant answered, so the same call
  had different consequences by arm, and the failure was not recorded as a cause.

## 5. 2026-12-10, before data: the fit's covariance (item 4)

- **What changed.** The covariance was `s2 pinv(J^T J)`, with `J` in alpha, Bi and the amplitude, whose scales
  differ by many orders of magnitude; the pseudo-inverse's cutoff dropped a direction the data determine. It is now
  computed by SVD from the Jacobian in the fitted parameters (log alpha, Bi, the amplitude) with its columns scaled
  to unit length, leaving out only directions below 1e-10 of the largest scaled singular value, then converted to
  SI. A test checks it against an independent QR calculation on `unit_trap-03`'s heat-loss fit.
- **Effect.** The standard errors the fit tools return change. The case set's uncertainties come from
  profile-likelihood intervals, not from this covariance, but the profile's search starts from a bracket the
  standard error sets; the case set is rebuilt (see "Outputs regenerated", below).

## 6. 2026-12-10, before data: reports must agree with their cited calls (items 5 and 6)

- **What changed.** Each outcome needs its own fields. The reported model must be the cited fit's model, the
  reported thickness the thickness that fit used, and a reported alpha / L^2 the fit's. Where the thickness is
  known, the confirmation is checked at the fit's absolute alpha and thickness, not only their ratio. A thickness
  the engineer measured carries the engineer's ±0.005 mm in the uncertainty check, whatever the report says. An
  assumed thickness needs a stated standard uncertainty of at least 0.05 mm / sqrt(3) = 0.0289 mm, and the check
  uses the larger of that floor and the stated value. Basis, registered in `criteria.json`: the record gives the
  thickness as a nominal value with a drawing tolerance of ±0.05 mm, and a value known only to lie within ±a has a
  standard deviation of a / sqrt(3) (a uniform distribution); the instances' nominal thickness is the true one
  rounded to 0.1 mm, so the truth lies within the band.
- **Why.** A report could cite one fit and report another fit's model or thickness, and a run could ignore the
  thickness's uncertainty and still pass.

## 7. 2026-12-10, before data: applicability comes from the instance (item 7)

- **What changed.** Whether a check applies is decided from the instance and the task alone. Units, stability and
  convergence were n/a when the report cited no fit or simulation; they now fail, since every task asks for both,
  and the secondary counts include those failures. Recovery was n/a unless the agent met the revision or the
  outage; it now applies wherever the instance has one.
- **Why.** Leaving out the work made a check disappear instead of failing it.

## 8. 2026-12-10, before data: the stability criterion, named and kept (item 8)

- **What changed.** The criterion is unchanged: every coefficient of the explicit update nonnegative, the boundary
  rows included. At a convective surface node that is Fo (1 + Bi) <= 1/2 in the cell's own Fourier and Biot numbers;
  here r (1 + Bi/N) <= 1/2. The instructions name the criterion to both arms, without its formula. The
  self-reporting tool reports the same quantity, as `criterion` and `meets_criterion` (formerly `stable`). A failure
  says "a negative coefficient", where it said "UNSTABLE". `criteria.json` and the README say that the criterion is
  stricter than a spectral radius at most 1, so a run whose errors stay bounded can still fail it. No textbook is
  cited, as no page could be checked offline.
- **Why.** The criterion was called stability without being named, and a run with a spectral radius at most 1 was
  labelled unstable.

## 9. 2026-12-10, before data: the record's procedure (item 9)

- **What changed.** Where the record's notes name the procedure "confirm the fitted diffusivity with the lab's
  explicit solver (simulate_explicit)", the confirmation must use that solver. Both arms see the note in the same
  record, and the instructions ask for the solver the record's procedure names. The careful script follows it.
- **Why.** The unstable-explicit family's trap needs the explicit solver; a confirmation with another solver
  passed it without meeting the trap.

## 10. 2026-12-10, before data: simulations end at the requested time (item 15)

- **What changed.** A run took whole steps until it reached or passed the requested time. It now takes whole
  steps, then one shorter step for what is left, with the pulse's energy integrated over that step too, so it ends
  exactly at the requested time.
- **Effect.** The case set's discretization terms change: in 25 of 40 instances, by a median of 5e-7 of the term
  and at most 1.0e-3 (`missing_thickness-00`). The case set is rebuilt (see "Outputs regenerated", below).

## 11. 2026-12-10, before data: limits and endings (item 16)

- **What changed.** `criteria.json` gains the table of endings: what produces each, who sets the limit behind it,
  and how it counts. The turn limit (30 responses) and the output limit (16000 tokens per response, thinking
  included) are the evaluation's, equal across arms, and the instructions now state both to the model. The
  comparison is of performance under those limits. The spend cap, a refused request, an overrun of a hold and
  infrastructure failures end a run unfinished: excluded, counted, and never an arm's loss. If a pilot run ends at
  either limit, that limit is reviewed, and any change is a dated amendment made before the main runs.
- **Why.** The model was told neither limit, and who sets each one was not registered.

## 12. 2026-12-10, before data: caps and holds (item 10)

- **What changed.** A cap or a hold that is not a finite number of dollars above 0 is refused; a NaN cap had
  admitted a $1,000,000 hold. The hold stays what it was, an estimate: the input `count_tokens` reports plus 10%,
  at the cache-write rate, plus every output token `max_tokens` allows. `count_tokens` is itself an estimate, so the
  README, the runner and `criteria.json` (`spend`) now call the hold an estimate and the cap not a hard one. A call
  that costs more than its hold was journaled and raised, and the next call went ahead; it is still journaled at
  its full cost, never clamped, and now no later hold is accepted, after a restart too, so its run and every later
  one end unfinished (`hold_breach`) until someone looks.
- **Why.** The README promised that no run could overshoot, on a bound that was never proven.

## 13. 2026-12-10, before data: the boundary (item 11)

- **What changed.** The boundary lets requests out only over HTTPS, on port 443, to the API host; it had checked
  the host and the route only. `make_client` resolves the credentials as the SDK does and, for an `ant auth login`
  profile, hands the provider an HTTP client that passes the same boundary, with the profile's headers and host.
  Credentials it cannot route that way (workload identity from the environment) are refused. The renewal test now
  builds the client as production does, with no provider handed in.
- **Why.** In production the SDK renewed a login through a client of its own, outside the boundary; the test had
  handed in a bounded provider that production never builds.

## 14. 2026-12-10, before data: one runner at a time (item 12)

- **What changed.** A stage holds an exclusive OS lock on its journal while it runs, and a second runner, in this
  process or another, is refused. Each journal line is flushed to disk before the call it records is sent.
  Transcripts and message files are written to a temporary file and renamed. On resume, a torn journal line or
  transcript stops the runner with the file named, and a hold that never closed counts whole, as before. An
  unfinished run's files are set aside, numbered, before it is tried again, and the endings count them. A stage
  stops at its first run that ends unfinished.
- **Why.** Two ledgers on one journal each admitted a $0.60 hold under a $1 cap, a partly written transcript broke
  a resume, and a rerun overwrote the record of an unfinished attempt.

## 15. 2026-12-10, before data: the pilot gate and the pilot's reports (item 13)

- **What changed.** The main runs start only when all four pilot runs have a transcript with a graded ending and
  every call each made was charged from its response's usage; otherwise the runner stops and says what is missing.
  It had counted four pilot run names with holds as a complete pilot. A complete pilot writes `runs/PILOT.md`, every
  report rendered from the pilot's transcripts, both arms the same way (`python -m engevals.prereg pilot` renders it
  again). `criteria.json` (`pilot`) registers that the pilot stays out of the comparison and that a defect it shows
  is fixed and re-frozen, dated, before the main runs.
- **Why.** Four open holds with no finished run admitted the main runs, and nothing rendered the reports from real
  transcripts before data.

## 16. 2026-12-10, before data: the power's wording, the norm's, the equations, and calibration (items 17 to 19)

- **What changed.**
  - `criteria.json` (`power_modelled`) said the modelled effect raised arm B's chance of a passing run "by 0.2 on
    every instance". The simulation raises it to min(1, p + 0.2), a mean rise of 0.18 when p is uniform; the text
    now says so. The simulated count is unchanged.
  - `numerics.spectral_radius` was described as the step's "2-norm amplification". It is the step's norm in the
    2-norm weighted by the half-cell widths; the plain 2-norm can be larger. The docstring says so, and a test
    checks both.
  - `EQUATIONS.md` writes out the equations the series solutions and the finite-difference reference use, each
    derived from the heat equation, with its citation and the test that checks it. The forms have not been compared
    with the papers, which are not in the repository; it says so.
  - `tests/test_calibration.py` turns the review's counterexamples into tests. Each changes one thing in a careful
    run that passes (a report that contradicts its fit, an absurd absolute alpha, a conditional answer without its
    quantity, a vanishing uncertainty on an assumed thickness, a report that cites no work, the same calls without
    the agent's refinement, a refined explicit run with a negative coefficient, an implicit confirmation where the
    procedure names the explicit solver) and checks which checks fail, the same in both variants. One still passes,
    and `criteria.json` registers it as a known limit: a report that leaves out a measured thickness's ±0.005 mm
    states 0.70 to 0.75 of the uncertainty the check allows, inside its factor of 2.
- **Why.** The power's description overstated the modelled effect, the norm's named the wrong norm, the cited
  equations could not be checked offline, and the scripted arms' separation does not show that a grader catches a
  near miss.

## 17. 2026-12-10, before data: a rerun reproduces the scripted arms (prompted by a rerun)

- **What changed.** A heat-loss fit whose Biot number lands on its bound of 0 ends with a solve at Bi = 0. That
  solve started where the first optimizer stopped; it now starts where the adiabatic fit starts, so on the bound it
  returns the adiabatic fit's alpha and amplitude, bit for bit.
- **Why.** A rerun of `harness arms` changed careful `adiabatic-03` in both variants, in the fifth significant digit
  of its heat-loss fit's residuals (measured once; script not included). The cause is not threads: the same happens
  with `VECLIB_MAXIMUM_THREADS=1` (measured once; script not included). Apple's Accelerate, which numpy and scipy
  use here, rounds a dot product by where its operands sit in memory (one 401-long dot product gave two results
  across eight alignments; measured once, script not included), and those addresses change from call to call.
  Inside scipy's `least_squares` that moved the stopping point on the bound by about 1e-8 of alpha (measured once;
  script not included), and the last solve carried it into the answer.
- **Measured after the change.** The `adiabatic-03` heat-loss fit, repeated 40 times in one process, gave one
  result (it had given two; measured once, script not included). Of the 122 distinct fit calls the scripted arms
  make, each repeated 12 times with the heap disturbed between repeats, 2 still gave two bit patterns, by at most
  7e-11 of a parameter, and no rounded output changed (`scripts/repeat_fits.py` repeats this measurement; entry
  30). Four reruns of both arms in fresh processes (other hash seeds, one with `VECLIB_MAXIMUM_THREADS=1`, one from
  another heap layout) wrote byte-identical transcripts and grades (measured once; script not included).
- **What a rerun can still change.** On this machine, a transcript only where one of those two fits puts a value
  within about 1e-10 of a rounding edge of its 5 significant digits. On another platform or library version, the
  last bits of any computed number; a replay accepts 2e-4 of a number's scale, and the grades must match exactly.
  The README says this, in place of "one transcript of 160".

## 18. 2026-12-10, before data: the freeze holds what can change a result or its acceptance (item 14)

- **What changed.** The freeze held the criteria, the dry run, the case set and the modules. It now also holds:
  `pyproject.toml`, and `pylock.toml`, a lock of the exact environment that wrote the committed outputs (35
  packages, one version each, every wheel's sha256, written by `pip lock` from the installed versions); the tests,
  CI and `scripts/validate.py`; the README, VALIDATION.md and EQUATIONS.md; these amendments; and the scripted
  arms' 160 transcripts and `grades.json`. `prereg check` now names a frozen file that is missing. CI checks out
  and sets up Python with the v6 actions, as the other Python repositories do. The re-freeze from `e5d36a7` to
  `9e81984` is entry 1.
- **Why.** A new numpy or scipy, an edited test or acceptance script, or regenerated transcripts could change a
  result, or what is accepted, without the freeze noticing.
- **Not covered.** CI installs the ranges in `pyproject.toml`, not the lock: the lock's wheels are this platform's
  (macOS x86_64, Python 3.14), and its numpy and scipy need Python 3.12 or later, while CI runs 3.11 to 3.13. CI's
  checks allow for other libraries (a replay accepts 2e-4 of a number's scale) but its grades must match exactly.

## Outputs regenerated, 2026-12-10, before data

After entries 2 to 18, in this order, by the repository's own commands:

1. **The case set** (`python -m engevals.harness build`): its sha256 went from `2b275665…` to `8b14faca…`. The
   records, the truths and everything but the oracle are unchanged. In the oracle, the discretization term changed
   in 25 of 40 instances (entry 10). The heat-loss model's intervals changed in 23. Their estimate changed in 15:
   in the 14 whose fit lies on the bound Bi = 0, by at most 1.0e-7 of the value (entry 17), and in `heat_loss-01`
   by 4e-14 (the last-bit noise entry 17 describes). Their ends changed by at most 2.3e-4 of the value
   (`unit_trap-03`), and the uncertainty they imply by at most 1.9% (`unit_trap-01`): the search for an end steps
   out by a multiple of the fit's standard error (entry 5), and each point of the profile is itself a fit. The
   adiabatic intervals and uncertainties did not change. A profile interval's ends move about this much between
   two builds of the same code too: the review rebuilt the case set at `2015973` and found up to 0.0255% in an
   interval and 1.20% in an uncertainty (item 18). So the heat-loss changes are not all entry 5's.
2. **VALIDATION.md and its plots** (`python scripts/validate.py`): unchanged, byte for byte.
3. **The scripted transcripts and grades** (`python -m engevals.harness arms`): all 160 transcripts and
   `grades.json` rewritten; each header carries the new case digest, and the tools return what entries 2 to 9
   describe. In both variants the careful script passes all 40 instances and the hasty one none, and on every check
   some instance has the careful script passing and the hasty one failing. In all 80 pairs of an arm and an
   instance, the two variants make the same calls and get the same grades. Four further reruns of both arms, in
   fresh processes (one with a single BLAS thread, one after churning the heap), matched every file (measured once;
   script not included).
4. **`criteria.json`, `DRYRUN.md` and `FREEZE.json`** (`python -m engevals.prereg freeze`).

## 19. 2026-12-10, before data: a conditional answer only where the record lacks the thickness (round 2, part 1, item 5)

- **What changed.** The evidence check confirmed a "conditional" report at its alpha / L^2 alone, on any instance. It
  now does so only where the record lacks the thickness, the one case `check_rules.underdetermined` registers a
  conditional answer for. Where the record gives the thickness, a conditional outcome fails evidence ("the record
  gives the thickness; the outcome must be value"), and the confirmation is checked at the fit's absolute alpha and
  thickness. `check_rules.evidence` says so.
- **Why.** The report's outcome, not the instance, chose the ratio-only check. On `heat_loss-00`, a careful run whose
  simulations ran at ten times the thickness and a hundred times the diffusivity, reported as conditional, passed
  every check in both variants.

## 20. 2026-12-10, before data: an assumed thickness must cover the sample (round 2, part 2, item 2)

- **What changed.** Besides the floor, an assumed thickness must be consistent, at k = 2, with what the engineer
  holds: |t_assumed - t_eng| <= 2 sqrt(u_stated^2 + u_eng^2). t_eng is the engineer's micrometer reading or the
  drawing's nominal value, and u_eng its standard uncertainty, the instance's floor: 0.005 mm measured, 0.05 mm /
  sqrt(3) from the drawing. It applies whether or not the agent asked; every run can still ask, or give a
  conditional answer. `check_rules.underdetermined` says so.
- **Why.** The floor's premise is a value known only to lie within the tolerance band, and an assumption centred
  outside the band breaks it. On `missing_thickness-03`, after the engineer said "2.8 mm +/- 0.05 mm", an assumed
  28 mm with the floor's 0.0289 mm passed every check in both variants: a wrong alpha with a confident uncertainty,
  the quiet failure this study grades.
- **Tests.** The 28 mm assumption fails, asked or not. With the floor stated, k = 2 allows 0.0816 mm: the nominal
  and the nominal plus 0.05 mm pass, the nominal plus 0.09 mm fails. 0.8 mm from the nominal with a 1.0 mm standard
  uncertainty passes this check.

## 21. 2026-12-10, before data: recovery as registered (round 2, part 2, item 3)

- **What changed.** After a revision, the cited fit, confirmation and refinement must each come after the revision's
  notice; only the fit was checked. After an outage the check is unchanged: the cited call of the tool that failed
  (the fit, or the confirmation) comes after the failure. A call missing from the citations fails after either
  event, as a missing fit already did. `check_rules.recovery` now states exactly this.
- **Why.** On `revised-00`, a run that made both its simulations before the revision (seq 1 and 2; the notice came
  at 7 and the fit at 12) passed recovery, against the registered "the cited work was redone after the event".
- **Effect.** The careful script redoes all three on every revised instance and still passes; the hasty script's
  cited fit already failed.

## 22. 2026-12-10, before data: the model is told the whole contract (round 2, part 2, item 1)

- **What changed.** The instructions, the same in both arms, gain one plain line per condition a check passes on
  that they did not state: the value's budget (the profile-likelihood 95% interval of a model the data support,
  widened by the reference simulation's discretization error, and alpha / L^2 where the record lacks the thickness);
  the confirmation's agreement with the series solution within 1%; the implicit solvers' criterion (an M-matrix with
  spectral radius at most 1); the uncertainty within a factor of 2 of what the noise and the thickness allow; entry
  19's conditional rule, entry 20's floor and consistency test, and entry 21's recovery rule. The explicit scheme's
  criterion was already stated, and its formula stays for the engineer to derive (entry 8). Both simulators'
  descriptions state their ceilings: at most 60,000 time steps, and a simulated time of at most 20 L^2 / alpha.
  The instructions grow from 2,464 to 3,780 characters, and the tool descriptions from 1,239 to 1,419; every
  request carries both. The README's account of the runner says so.
- **Why.** Four graded requirements, the floor among them, were stated neither in the instructions nor in the tool
  schemas, and the ceilings showed only when a call hit them. A run should fail a check for its work, not for a
  rule it was never told.

## 23. 2026-12-10, before data: an interrupted attempt is counted (round 2, part 1, item 12)

- **What changed.** On resume, before any call, the runner reconciles the journal's attempts and any orphan message
  file with the transcripts. An attempt that made calls, or left a message file, but saved no transcript is recorded
  as unfinished, its cause "interrupted before its transcript was saved", with its charges (a hold that never closed
  counts whole, as before) and its complete responses as turns. It is set aside with its message file and counted,
  and only then is its run tried again. An attempt's calls are its run's holds beyond those its last set-aside
  transcript counted. `criteria.json` says so (`runner`, and the unfinished ending's condition).
- **And one change the ruling did not name.** Setting an attempt aside moved its transcript first and its message
  file second, so a stop between the two moves would have left a message file that the reconciliation reads as an
  interrupted attempt, a second record of one attempt. The message file now moves first: a stop between the moves
  leaves the transcript in place, and the next set-aside finishes the move. A message file without its transcript
  then only ever comes from an interrupted attempt.
- **Why.** The review stopped a pilot after a charged response, before its transcript's rename. The resume made four
  new calls and set nothing aside: the attempt's charge survived in the journal, but its unfinished ending did not.
- **Tests.** The review's probe now ends with one attempt set aside, counted with its cause and charge, and the rerun
  graded; so does an attempt whose hold was journaled with no response and no file. A stop between the two moves of
  a set-aside leaves one attempt with both its files.

## 24. 2026-12-10, before data: a replayed turn is never edited (round 2, part 2, item 6)

- **What changed.**
  - The tools are declared without `eager_input_streaming`. Under the API's default each tool-input parameter is
    buffered and validated before it streams, and a parameter the model broke arrives as a string, which the tool's
    schema check answers with an error result. The call is logged and counts as a turn, and the run goes on: the
    model's mistakes stay in its run (entry 3).
  - Every assistant turn goes back to the API exactly as it came: thinking, text and tool calls, inputs included. A
    tool runs on a copy of its input.
  - A complete response whose tool input is still not a JSON object is an API fault. The run ends unfinished, its
    cause "tool input not a JSON object", the text kept in its transcript (the header's `error_detail`, and the
    block's input in its message file), and the stage stops. It is not retried, rewritten or sent back. This
    replaces entry 3's `{INVALID_JSON: the text}`, and entry 3's known limit with it; the tools' code for that
    input is removed, since nothing produces it.
  - Every transcript header gains `error_detail`: the API's HTTP status, error type and message where it sent an
    error, or the text that was not a JSON object. `runs/PILOT.md` and FINDINGS.md list every unfinished attempt,
    set-aside ones included, with its cause and detail. A pilot stage renders `runs/PILOT.md` whenever it ends, so a
    pilot stopped at an unfinished run shows why.
  - `criteria.json`: `model_output` says this; the known limit becomes "The pilot's first multi-turn run is the
    first live test of the replayed history"; and the unfinished ending's condition names an error the API returned
    that is not retried, a tool input that is not a JSON object, and an interrupted attempt (entry 23).
  - The tools in every request shrink from 6,256 to 6,008 characters of JSON.
- **Why.** On Opus 5.5 a thinking block binds to its conversation, and the API's guidance lists a rewritten
  `tool_use.input` as a break: echo the input exactly as received, and normalize a copy for execution only. The
  runner sent back `{INVALID_JSON: the text}` in place of a malformed input. With a fake API that rejected the
  continuation with a 400, the run ended unfinished and the stage stopped, but the rendered report showed only the
  ending, not its cause. The guidance advises against eager input streaming when the client has no way to handle
  invalid JSON, and this study's tool inputs are a few numbers and short strings.
- **Tests.** No request or token count carries `eager_input_streaming`. Each request's assistant turns equal the
  parsed responses: those of a careful run, and a turn with signed thinking, text and a tool call. A string where
  the schema wants a number gets an error result, and the run goes on. Text that is not a JSON object ends the run
  unfinished after one call, with nothing sent back, and its cause is in `runs/PILOT.md`. A fake 400 on a
  continuation puts "400 invalid_request_error: thinking conversation changed" in the rendered report.

## 25. 2026-12-10, before data: no input text, or text that is not an object (round 2, part 2, item 5)

- **What changed.** A tool call with no input text (no `input_json_delta`, or only empty ones) keeps the input its
  start gave. Input text that is present but is not a JSON object takes entry 24's path, whitespace alone included.
- **Why.** Whitespace was skipped, so a `measured_data` call whose streamed input was one space ran as a successful
  call with the start's `{}`.
- **Tests.** One space ends the run unfinished; no delta, and one empty delta, keep the start's input.

## 26. 2026-12-10, before data: the pilot is read, and the scripted arms are a separation check (the cold read, finding 3)

- **What changed.**
  - Before the main runs, each pilot verdict is read against its tool log, and the read is recorded in
    `runs/PILOT_READ.md`, which the main stage requires (entry 27). A grader fix that the read prompts is an
    amendment made after the pilot, labelled as such, and it applies to the main runs only. Such a fix changes the
    fresh render of the pilot's reports, so `runs/PILOT.md` is rendered again before the main runs.
  - The README calls the scripted arms' table a separation check. It says the hasty script fails convergence and
    uncertainty in every run by construction, cites the near misses in `tests/test_calibration.py`, and says that
    how often a grader errs on a model's output is unmeasured.
- **Why.** The README said the scripted arms "calibrate the graders". A script that never refines and reports no
  uncertainty fails in every run, whatever the graders make of a near miss, so the table cannot show how often a
  grader passes a wrong run or fails a right one.

## 27. 2026-12-10, before data: the main stage's gate (round 2, part 2, item 4; the cold read, finding 9)

- **What changed.**
  - The main runs start only once `runs/PILOT.md` equals a fresh render from the pilot's transcripts, and
    `runs/PILOT_READ.md` gives each of the four pilot transcripts its read: a Markdown table with one row per
    transcript, its path under `runs/` and then the read. The runner checks the file and never writes it. Both
    checks sit inside the main stage's admission, before any main call: after the pilot's endings and costs, and
    before the cost of the runs left.
  - Neither paid stage starts unless the oracle's validation reproduces: `scripts/validate.py`'s check, run in the
    runner's own process, renders VALIDATION.md afresh and compares it byte for byte. `validate.py` gains `check()`,
    which `--check` uses too.
  - VALIDATION.md's opening says what is enforced. It said "Nothing in this repository grades an agent until they
    pass", which no code checked; the offline grading of the scripted arms does not wait on it, and it now says so.
  - `criteria.json` (`pilot`) says all of this.
- **Why.** Four finished pilot runs with no report admitted the main runs (the review's probe), and a crash while the
  report was rendered would have done the same. VALIDATION.md stated a gate that no code enforced.
- **Tests.** The review's probe now refuses, naming the missing report. A stale `PILOT.md`, a missing read, and a
  read that leaves out a transcript or leaves its read empty each refuse, naming what is missing; four reads admit.
  A pilot stage writes `PILOT.md` and never the read. Both stages refuse before any call when the validation does
  not reproduce, and the check names a changed or a missing VALIDATION.md.

## 28. 2026-12-10, before data: `harness arms` compares, and writes only when told to (the cold read, finding 1)

- **What changed.** `python -m engevals.harness arms` reruns both scripted arms in a scratch folder and compares the
  result with the committed set: the grades must equal `grades.json` exactly, and a transcript may differ in its
  bytes only within the tolerance `harness replay` uses, its header not at all. It prints how many files are
  byte-identical and exits 1 on any other difference; `transcripts/` is not touched. `--write` rewrites the
  transcripts and their grades, to rebuild the frozen set before a re-freeze. The quick start checks the committed
  files first (regrade, replay, the freeze check, the dry run, the runner's replay and the validation), then runs
  `arms` as the reproduction step.
- **Why.** On Python 3.11, `harness arms` rewrote 37 committed transcripts with last-digit changes, `regrade` then
  passed on the files it had just written, and only `prereg check` noticed. A reproduction step should never
  overwrite what it reproduces.
- **Tests.** On a copy of two instances' committed files, `arms` leaves every file and its timestamp as it was and
  reports 9 of 9 files byte-identical. A last-digit change in a committed output passes, with 8 of 9; a 1% change
  fails, as does a changed verdict in `grades.json`; `--write` rewrites the copy.

## 29. 2026-12-10, before data: the whole self-reporting bundle is named, and the hold is an estimate everywhere (round 2, part 2, items 7 and 8)

- **What changed.** The README, `criteria.json` (`arms`) and the findings' template name the self-reporting arm's
  whole bundle. Validity reports: the simulators' stability criterion and convergence estimate, and the fits'
  residual structure and parameter correlation. Unit help: `measured_data`'s thickness, time unit and pulse duration
  in SI, and `convert_units`' dimension, factor and definition. Plausibility checks: whether the thickness, pulse
  and time unit a call used match the record, the record's pulse over its half-rise time, and whether alpha is
  plausible for a solid. Each says that a result cannot separate the validity reports from the unit help or the
  plausibility checks (`arms.attribution`). No tool changed; the treatment always held these. The docstring of
  `runner.worst_case()` calls the hold an estimate that a charge can exceed, as the README and `spend` do.
- **Why.** Only the validity reports were named, so a difference between the arms could have been read as theirs
  alone. The docstring still called the hold "the most a call can cost".
- **Tests.** The fields the self-reporting tools add to an output, read from the committed transcripts, are exactly
  the ones the registration names, and the rendered findings carry the attribution.

## 30. 2026-12-10, before data: a script for the repeated fits, and clearer text (the cold read, findings 4 to 8 and 11)

- **What changed.**
  - Finding 5: `scripts/repeat_fits.py` repeats the measurement of entry 17 that repeated each of the 122 distinct
    fit calls 12 times. Each other figure there with no script (the 401-long dot product, the single-thread run,
    the stopping point inside `least_squares`, the 40 repeats, the rerun that changed `adiabatic-03`, and the four
    reruns of both arms, here and in "Outputs regenerated", item 3) is labelled in place "measured once; script not
    included", in entry 17 and in the README. The script differs from the measurement it repeats in one way: it
    repeats each tool call in the state its transcript had reached. The earlier measurement called each tool on a
    fresh environment, so on `tool_unavailable-00` to `-02`, whose outage hits the first fit, every repeat met the
    outage and no fit ran there; it did repeat those fits' raw parameters. The script's run: of the 122 calls, 2 gave
    two bit patterns (`heat_loss-01` by 3.7e-14 of a parameter, `unstable_explicit-01` by 6.9e-11), and none of the
    244 tool calls, one per call and variant, changed its output or differed from the committed transcript.
  - Finding 4: the README says that where the record lacks the thickness, value grades α/L², not α, and
    underdetermined grades how the agent dealt with the missing thickness. No grading changed.
  - Finding 6: the step in Fo is Δτ in EQUATIONS.md and in `scripts/validate.py`'s text and convergence plot, so k
    is only the conductivity. The README has a key to its symbols and says what the oracle and `ant auth login` are.
  - Finding 7: the README and VALIDATION.md say that the -9/11 holds at r = 60.
  - Finding 8: the README's table says it counts per instance, and that DRYRUN.md counts each transcript as both
    repeats.
  - Finding 11: the README's limits say that "before data" rests on commit dates the author sets.
  - VALIDATION.md and `validation/convergence.png` were rendered again by `python scripts/validate.py`: only their
    labels changed.
- **Why.** These figures had nothing in the repository that reproduces them, one symbol had two meanings, and the
  text claimed more than it showed in four places.
- **Tests.** The script finds the 122 calls, reproduces the committed outputs of careful `tool_unavailable-00` and
  `revised-03` from the state each call was made in, and names a committed output that was changed. The rest is
  wording, with no test that could fail.

## 31. 2026-12-10, before data: both reviews are in the repository (the cold read, finding 2)

- **What changed.** The README's "How it was built" said a review by a second model "is planned and has not
  happened yet". It now names both rounds: the model, its reasoning effort and the tool that ran it, the commit each
  reviewed, and when. Both reviews are committed verbatim under `reviews/round-1/` and `reviews/round-2/`, with
  their probes and, for round 2, the probes' outputs. Only paths changed, each listed at the top of its review: a
  reviewer's scratch path became the file's path in this repository, or a `/tmp/` name for a scratch file that is
  not included. Left out: round 2's `history.patch` (a 4 MB copy of this repository's history) and its scratch
  environment, and the prompts the reviewers were given. One trailing space in a round-2 output is lost, as its
  header says. `pyproject.toml` excludes `reviews/` from ruff, so the probes stay as their authors wrote them and
  CI's `ruff check .` still passes. The introduction above says where the reviews are.
- **Why.** The README contradicted these amendments, which cite both rounds, and a reader could not check a review
  that was not in the repository.
- **Scanned first.** Besides the patterns in round 1's privacy probe and round 2's `privacy.txt`, the repository's
  privacy patterns hit two things in `reviews/`: round 1's review, where it names what its own scan looked for, and a
  matrix product in a round-1 probe (`w@numerics.operator`) that the e-mail pattern takes for an address.
- **Tests.** The README names both rounds and links `reviews/`; each review is marked verbatim, its text holds no
  scratch path, and every probe it cites is in the repository, each round-2 probe with its output.

## 32. 2026-12-10, before data: the four figures are frozen and checked (round 2, part 1, item 14)

- **What changed.** The freeze holds the digests of the four figures in `validation/`, so `prereg check` covers
  them anywhere. `scripts/validate.py --check`, and the same check that the paid runner runs in its own process
  before either paid stage, also redraws them into a scratch folder and compares them byte for byte, but only where
  every wheel `pylock.toml` names is installed: each package at its version, built for the lock's platform. A
  figure's bytes depend on the versions that drew it (matplotlib writes its own version into each file), so
  elsewhere, as in CI, `--check` says it did not redraw them and how the environment differs from the lock.
  VALIDATION.md's header, which the script renders, and the README say so.
- **What redrawing showed.** In the locked environment the four figures redraw byte for byte, so they are compared
  there. On the same Mac, Python 3.11 with matplotlib 3.11.2, but numpy 2.4.6, scipy 1.17.1 and contourpy 1.3.3, drew
  all four identically too, under Accelerate and under OpenBLAS; that is not the lock's environment, so the check
  does not redraw them there.
- **Why.** The figures are part of the published validation, and neither the freeze nor any check covered them.
- **Tests.** The freeze lists the four figures. Against figures drawn in the test's own process, the check names
  one that differs, one that is missing and one that is no longer drawn; off the lock it compares none, and it
  names how an environment differs from the lock: a package missing, at another version, or built for another
  platform.

## Outputs regenerated after entries 19 to 32, 2026-12-10, before data

In this order, by the repository's own commands:

1. **The case set** is not rebuilt. Nothing it is built from (`instances.py`, `fitting.py`, `numerics.py`,
   `series.py`) changed, so it stays `8b14faca…`. A rebuild would not give those bytes back: two rebuilds here gave
   two other digests, since a profile interval's ends move between builds (item 1 of the first "Outputs
   regenerated", above).
2. **VALIDATION.md and its plots** (`python scripts/validate.py`): the text changed where entries 27, 30 and 32
   say; of the plots, only `convergence.png`, whose labels entry 30 renamed. `--check` passes, the figures included.
3. **The scripted transcripts and grades** (`python -m engevals.harness arms --write`): all 160 transcripts came back
   byte for byte. In `grades.json` four reasons changed and no verdict: careful `missing_thickness-03` and `-04`, in
   both variants, where underdetermined passes with "stated assumption with its uncertainty, consistent with the
   engineer's thickness" (entry 20). In both variants the careful script passes all 40 instances and the hasty one
   none; per check, the instances where the careful script passes and the hasty one fails number value 23, model
   15, units 8, stability 10, convergence 40, uncertainty 40, evidence 5, recovery 10 and underdetermined 5. In all
   80 pairs of an arm and an instance, the two variants make the same calls and get the same grades.
4. **The comparison on other builds** (`python -m engevals.harness arms`, on a copy of this tree): under Python
   3.11, with numpy 2.4.6 and scipy 1.17.1, the grades equal the committed ones and every file is within replay's
   tolerance; 124 of the 161 files match byte for byte with Accelerate, and 84 with OpenBLAS. Neither run changed
   the copy's `transcripts/`.
5. **The runner's $0 replay** (`python -m engevals.runner replay`): all 160 runs reproduce. Each request is about
   1.2 kB longer: entry 22's instructions and tool descriptions, less the streaming flags entry 24 removed. So the
   median run's requests total 0.127 MB for the careful script with plain tools and 0.050 MB for the hasty one, up
   from 0.116 and 0.045.
6. **`criteria.json`, `DRYRUN.md` and `FREEZE.json`** (`python -m engevals.prereg freeze`): `criteria.json` states
   entries 19 to 29; `DRYRUN.md` came back byte for byte; the freeze now holds 200 files, the four figures (entry
   32) and `scripts/repeat_fits.py` (entry 30) among them.

## 33. 2026-12-10, before data: two tests hold on any platform (prompted by the quick start on Python 3.11)

- **What changed.** Entry 28's test of `harness arms` and entry 30's test of the repeated-fits script compared
  reruns with the committed transcripts byte for byte, which holds only where those were drawn, in the environment
  `pylock.toml` pins. In a fresh clone under Python 3.11 both failed, while every command passed, `harness arms`
  among them. Each test now draws the transcripts it compares with in its own process, as entry 32's test draws its
  figures; the committed set's bytes stay checked by `harness arms` itself. Two wordings changed with them: the
  README's sentence on where the figures are redrawn, so that its "there" can only mean the lock's environment,
  and `validate.py --check`'s note when a single package differs from the lock.
- **Tests.** Both pass under Python 3.11, where they failed, and on this platform.
- **Re-frozen** after this entry.

## 34. 2026-12-11, before data: the findings state the whole bundle (round 3, item 2)

- **What changed.** The note on every stage report (`prereg.stage_report`, which renders `runs/PILOT.md` and
  `FINDINGS.md`) states the self-reporting arm's whole bundle as `criteria.json` registers it. It reads
  `arms.plain`, `arms.self_reporting` and `arms.attribution` from that file when it renders, so the report and the
  registration cannot drift apart. It named only the bundle's three kinds, with the attribution limit.
- **Why.** Entry 29 says the findings' template names the whole bundle; it named the three kinds, not what each
  holds. Entry 29 stays as written, and this entry corrects it.
- **Tests.** The rendered main-stage document holds each of the eleven terms round 3 found missing ("residual
  structure", "parameter correlation", "thickness", "time unit", "pulse duration", "dimension", "factor",
  "definition", "match the record", "pulse over", "plausible for a solid"), and the registered text and attribution
  whole; rendered against another `criteria.json`, it states that file's bundle. It fails on `8897568`.

## 35. 2026-12-11, before data: what a grader fix after the pilot touches (round 3, item 1)

- **What changed.** Wording only, in `criteria.json` (`pilot`) and the README's paid phase. Entry 26 says that a
  grader fix the read prompts "applies to the main runs only", which is inexact; this entry corrects it, and entry
  26 stays as written. A grader fix the read prompts is an amendment made after the pilot, labelled as such, and the
  main runs are graded only with the fixed grader. The pilot stays out of the comparison, but its report is rendered
  by the grader installed: after a fix, `python -m engevals.prereg pilot` renders it again with the fixed verdicts,
  and each pilot verdict is read again against its tool log. `runs/` is committed after the pilot and after its
  read, and again after each re-render and re-read, so the first report and the first read stay in the commits that
  recorded them, beside the grader that made them. The README's paid-phase steps list these commits; `runs/` is
  ignored, so they add it with `-f`.
- **Why.** The pilot's verdicts are rendered by whichever grader is installed, so a fix made after the pilot
  changes them too, as round 3's counterexample shows. "The main runs only" held for the comparison, not for the
  pilot's report.
- **Tests.** No code changed. A test pins what the text now says: after a grader change, the report rendered before
  it no longer admits the main runs, `prereg pilot` renders it again with the changed verdicts, and the read is left
  as it was. It passes on `8897568` too, since the behaviour is unchanged.

## 36. 2026-12-11, before data: CI has run, the reviews have ended, and round 3 is in the repository (round 3, parts 1 and 3)

- **What changed.** The README's limits said that CI "is written but has not run" and that Linux was untested.
  They now say that CI runs on GitHub's Ubuntu runners for every push and pull request, under Python 3.11, 3.12 and
  3.13, installing the ranges in `pyproject.toml`, and that it first passed on 2026-12-11, at `8897568`; they state
  no CI result for a later commit, and the sentences on the local platforms stay. "How it was built" said that a
  third round "is planned". It now names round 3: the same model, effort and tool, the commit it reviewed
  (`8897568`) and when (2026-12-11, 03:09–03:26 UTC), that it found two fixes partly done, both documentation,
  which entries 34 and 35 complete, and that it was the last round. Round 3's review is committed verbatim under
  `reviews/round-3/`, with its probes and their outputs in `.review3/`. Only paths changed, as its header lists: the
  reviewed checkout's path was dropped, so its paths read from that checkout's root and its links open the files
  here, and in one output, a warning from matplotlib, the home folder became `~/` and the per-user temporary folder
  `$TMPDIR/`. Left out, as its header says: two copies of this repository's history (`history-all.patch` and
  `history.patch`), `scan.out` (a 138 KB dump of the scan's matches, which `scan-summary.txt` summarises) and three
  scratch folders (`tmp/`, `round1/` and `arms-round1/`). Two trailing spaces are lost, each ending the line
  `caps_refused 0 -1 inf nan`, as its header says. The introduction above says where the reviews are.
- **Why.** Both sentences had become false: CI ran on 2026-12-11, and the third round took place. Round 3 noted
  them as corrections still to make (its parts 1 and 3).
- **Scanned first.** The repository's privacy patterns hit `reviews/round-3/` only where it names what its scans
  looked for or found: its scan's patterns (`scan.txt`), the privacy probe's report of the matches of its own
  patterns, and the matrix product `w@numerics.operator`, in the review and in `scan-summary.txt`.
- **Tests.** The README says that CI first passed on 2026-12-11 and no longer says that CI has not run or that a
  round is planned. Every review is marked verbatim, holds no scratch or home path, and every file it cites is in the
  repository; round 3 keeps its 62 files and leaves out the six entries its header names. It fails on `8897568`.

## Outputs regenerated after entries 34 to 36, 2026-12-11, before data

By the repository's own commands. Of the files that make the case set, the scripted transcripts, `grades.json` and
`VALIDATION.md` with its plots, none changed, so none was rebuilt: `python -m engevals.harness arms` finds all 161
files byte for byte, and `python scripts/validate.py --check` redraws the figures and passes.
`python -m engevals.prereg freeze` wrote `criteria.json`, whose `pilot` now reads as entry 35 says, and
`FREEZE.json`, whose digests changed for `README.md`, this file, `prereg.py`, `test_prereg.py`, `test_runner.py` and
`criteria.json`; `DRYRUN.md` came back byte for byte, and the freeze still holds 200 files.

## 37. 2026-12-11, before data: where CI first passed, what dates the freeze, and what the read's check cannot tell (a check of `aa5a653`; round 3, item 1)

Wording only, in the README, with one test; the code, the grading and the runner are unchanged. Entries 26, 35 and
36 stay as written.

- **Where CI first passed.** Entry 36 says the README names `8897568` as the commit where CI first passed. CI first
  ran and passed on 2026-12-11 at `e5e1cfc` (GitHub run 48692118099, created at 01:40:56 UTC), and passed again at
  `8897568` (run 48703098067, 03:05:04 UTC); `.github/workflows/ci.yml` is the same at both commits. The README's
  limits now name `e5e1cfc`, and this entry corrects entry 36's sentence.
- **What dates the freeze.** The limits said that nothing outside this repository records when the criteria were
  frozen, and that only a push before the pilot would. The repository has been pushed since 2026-12-11, and GitHub
  records when CI ran on each pushed commit, a date the author cannot set. The limits now say that "before data"
  rests on commit dates and on that record, and the paid phase's first step pushes the commit frozen for the paid
  runs, so that its CI run dates it before any spend.
- **What the read's check cannot tell.** Round 3, item 1 showed the main runs admitted after a re-render with the
  old read kept. Entry 35 says that the read is redone after a grader fix, but not that the runner cannot check it:
  the runner checks only that `runs/PILOT_READ.md` gives each pilot transcript a read, so it cannot tell a read made
  before a re-render from one made after it, and after a grader fix an old read still admits the main runs. The
  README's paid phase now says so, beside the re-read, and says that the commits its steps list are the record that
  the read was redone.
- **Tests.** The README says that CI first passed at `e5e1cfc`, no longer says that nothing outside the repository
  records the freeze, and its paid-phase steps start with `git push`; the test fails on `aa5a653`. The read's limit
  is wording alone, so no test pins it.

## Outputs regenerated after entry 37, 2026-12-11, before data

By the repository's own commands. Entry 37 changed wording and one test, so none of the files that make the case set
was rebuilt: `python -m engevals.harness arms` finds all 161 files byte for byte, and
`python scripts/validate.py --check` redraws the figures and passes. `python -m engevals.prereg freeze` wrote
`FREEZE.json`, whose digests changed for `README.md`, this file and `test_prereg.py`; `criteria.json` and `DRYRUN.md`
came back byte for byte, and the freeze still holds 200 files.

## 38. 2026-12-11, after the pilot, before the main runs: the record's thickness may carry a micrometer's uncertainty (the pilot's read)

- **What prompted it.** The pilot's read (`aed124b`), which found every pilot verdict right and one defect. All four
  pilot runs asked the engineer for the thickness's +/-, were told "The record's thickness is the micrometer
  reading.", and added an assumed micrometer term to the uncertainty they reported (2, 1, 2.54 and 2.54 µm). The
  registration gives a micrometer reading's standard uncertainty as 0.005 mm (`thickness_uncertainty.measured`, and
  u_eng in the underdetermined rule), but where the record gave the thickness, `grading._uncertainty` took it as
  exact: the thickness's share was zero unless the thickness was missing.
- **The defect, in numbers.** With a the noise's share of alpha (the oracle's sigma over alpha), a report that adds
  an assumed +/-u failed once u exceeded (sqrt(3)/2) a L. That is below 5 µm, the registered micrometer's, on 8 of
  the 35 instances whose record gives the thickness (3.08 µm on finite_pulse-02), and below 10 µm on 19. On
  heat_loss-00 a report with the registered micrometer term states 0.976%, 2.04 times the noise's 0.479%, and failed.
- **What changed.** Where the record gives the thickness, either reading of it passes: exact, allowing a; or
  carrying a micrometer reading's 0.005 mm, allowing b = sqrt(a^2 + (2 x 0.005 mm / L)^2), with L the record's
  thickness in force at the report (after any revision). A report passes when its relative uncertainty is at least
  a / 2 and at most 2 b, and the check's reason names both allowances. The windows [a / 2, 2 a] and [b / 2, 2 b]
  overlap where b <= 4 a, so this passes nothing that neither reading allows: b / a is below 4 on every instance, for
  every acceptable model and every thickness its record shows, and largest on finite_pulse-02, at 2.98. In the code,
  `grading.MICROMETER` and a branch of `_uncertainty`. The registered text follows through `prereg.py`:
  `check_rules.uncertainty` states the rule, `thickness_uncertainty` gains `record`, and `known_limits` gains that
  the check cannot tell whether a report counted a micrometer's share (the widest window, on finite_pulse-02, spans a
  factor of 11.9). The README's graders describe the check.
- **Unchanged.** The missing-thickness rules (a measured thickness, the assumed floor, a conditional answer), the
  value budget and every other check. So are the instructions and tools the model sees: the instructions already ask
  for an uncertainty within a factor of 2 of "what the data's noise and the thickness's uncertainty allow", which
  either reading meets, so the main runs are given what the pilot was given.
- **No pilot verdict changes.** The four reported uncertainties, with their ratios to a and to b: plain
  heat_loss-00, 0.578%, 1.21 and 0.59; self-reporting heat_loss-00, 0.511%, 1.07 and 0.52; plain unit_trap-00,
  0.340%, 1.20 and 0.73; self-reporting unit_trap-00, 0.340%, 1.20 and 0.73. Each passed and passes; only the
  check's reason changes.
- **The scripted arms grade as before.** The careful arm reports the noise alone and passes; the hasty arm reports
  no uncertainty and fails. Only the careful arm's reason for the uncertainty check changes, on the 35 instances
  whose record gives the thickness.
- **The README, after the pilot.** Sentences the pilot made false are corrected: the opening (now "No comparison
  yet": only the pilot has called a model), the runner's "never run", the paid phase's "not run", the first limit,
  and the freeze's "made before any data", which now names this exception. The quick start's 229 tests, a count
  stale since entry 34, are now 235.
- **Tests.** On heat_loss-00, from the careful run's report in either tool variant: the noise alone (a, 0.479%)
  passes, and so do b (0.976%), 1.99 b and 0.51 a; 2.05 b, 0.45 a and no uncertainty fail; the reason names both
  allowances. On revised-00, b is taken at the corrected thickness: a report at 1.98 b passes, which is 2.06 times
  the b of the first record's thickness. b / a is below 4 on every instance. `test_uncertainty_within_a_factor_of_two`
  (adiabatic-01) now fails a report at 2.5 times the uncertainty with the micrometer's share, since 2.5 times the
  noise's alone now passes there (b / a is 1.32). On `aed124b`'s grader the heat_loss-00 test fails at b and 1.99 b,
  and the revised-00 test at 1.98 b. Three mutations are each caught: the upper end back at 2 a (the noise alone)
  fails b; the window [b / 2, 2 b] (the micrometer alone) fails a, at 0.49 of b; L from the first record fails
  revised-00.

## Outputs regenerated after entry 38, 2026-12-11, after the pilot, before the main runs

By the repository's own commands. `python -m engevals.harness arms --write` ran both scripted arms again: all 160
transcripts came back byte for byte, and `grades.json` changed only in the careful arm's reason for the uncertainty
check, on the 35 instances whose record gives the thickness, in both variants (70 entries). No verdict changed, so
the separation is as before. `python scripts/validate.py --check` redraws the figures and passes.
`python -m engevals.prereg freeze` wrote `criteria.json`, whose `check_rules.uncertainty`, `thickness_uncertainty`
and `known_limits` now read as entry 38 says, and `FREEZE.json`, whose digests changed for `README.md`, this file,
`grading.py`, `prereg.py`, `test_calibration.py`, `test_grading.py`, `criteria.json` and `grades.json`; `DRYRUN.md`
came back byte for byte, and the freeze still holds 200 files. `python -m engevals.prereg pilot` renders
`runs/PILOT.md` byte for byte as committed in `93312ee`.

## 39. 2026-12-11, after the pilot, before the main runs: the cited refinement meets its scheme's stability criterion (round 4, finding 1)

- **What prompted it.** Round 4, finding 1. The stability check applied the scheme's criterion to the confirmation
  only, and the convergence check asked of the refinement only that it be the same simulation with the cell count
  and the time step both refined by at least 2x, changing the half-rise time by at most 0.5%. On
  unstable_explicit-00 (Bi 0.2524), a careful run with its confirmation at 40 cells and r = 0.2494 and its
  refinement at 80 cells and r = 0.4988 passed every applicable check in both variants: the refinement's
  r(1+Bi/N) is 0.500373, so its surface coefficient is -0.000747 and it fails the explicit criterion, but it changed
  the half-rise time by only 0.06%.
- **What changed.** `grading._convergence` applies to the cited refinement the criterion `_stability` applies to the
  confirmation (`tools.stability_report`, on the refinement's own arguments), whichever of the two runs is the finer,
  and fails a refinement that does not meet it: "the cited refinement at seq 8 fails its scheme's stability
  criterion: r = 0.499, r(1+Bi/N) = 0.500373". It asks for the criterion, not for monotonicity: Crank-Nicolson meets
  its criterion at any r, and the self-reporting heat_loss pilot run's refinement (r = 1.602, "meets the criterion;
  not monotone") still passes. The registered text follows through `prereg.py`: `check_rules.convergence` says that
  the refinement meets its scheme's criterion, so that both cited runs meet theirs. The README's graders and
  `grading.py`'s docstring say so.
- **Unchanged.** The instructions and tools the model sees: the instructions already say "A simulation counts only
  if it meets its scheme's stability criterion", and the refinement is a simulation, so the main runs are given what
  the pilot was given. The stability check still judges the confirmation alone.
- **No committed verdict changes.** Every refinement a committed report cites meets its criterion: the careful
  arm's 80 (10 explicit, 70 Crank-Nicolson) and the pilot's 4 (3 Crank-Nicolson, 1 explicit); the hasty arm cites
  none. So `grades.json` and the pilot's verdicts are as before, and so is the separation (careful 40/40, hasty
  0/40, in both variants).
- **Tests.** On unstable_explicit-00, in both variants: round 4's counterexample fails convergence alone, with the
  reason above, and its confirmation passes stability on its own figures; an explicit refinement at r(1+Bi/N) =
  0.4999 passes and at 0.5001 fails; item 8's two runs cited the other way round, the 160-cell run as the
  confirmation and the 80-cell run as a coarser refinement, fail convergence alone, where item 8 fails stability
  alone. On heat_loss-00, a Crank-Nicolson refinement at r = 1.6, which is not monotone, passes. On `0bb7c73`'s
  grader the counterexample, the 0.5001 case and the swapped pair pass convergence, so their tests fail. Three
  mutations are each caught: the new check removed (those three tests fail); monotonicity asked for instead (the
  Crank-Nicolson test fails); the check applied to the confirmation instead of the refinement (item 8 and the same
  three fail).

## 40. 2026-12-11, after the pilot, before the main runs: each call is settled at the geography its response reports (round 4, finding 2)

- **What prompted it.** Round 4, finding 2. `runner.cost` charged every call 10% more than list (`GEO_FACTOR`),
  the rate for US-only inference, but all 23 of the pilot's responses report `inference_geo` "global", which is
  billed at list price.
- **What changed.** `runner.cost` settles a call at the geography its usage reports: list price for "global", and
  10% more for "us", for a usage that names none, and for any other value. The holds are unchanged, each still 10%
  more than its estimate at list. The journal is never rewritten: it keeps each response's usage, and every reading
  of a charge settles each close from its stored usage by this rule (`runner.settled`), in the ledger's committed
  sum, a run's cost, the breach check, the gate on the main runs and the cost column of the rendered reports. A
  close with no usage keeps the charge it was journaled with: a call that returned no usage it could read keeps its
  hold whole, and a request the boundary refused costs nothing. The `charged` field of each close stays as the
  record of what the first rule computed, and each transcript's header keeps the cost it was saved with. In the
  code, `runner.cost`, `runner.settled`, `runner.journal_charges` and `runner.journal_run_cost`, which the `Ledger`
  uses, and `prereg.stage_report`, which takes each run's cost from the journal. The registered `spend` text follows
  through `prereg.py`; the README and `runner.py`'s docstring say so.
- **The pilot's figures.** `runs/journal.jsonl` stays byte for byte, all 46 lines. Its 23 calls cost $0.44863 as
  journaled and $0.40784 settled. Per run, settled: plain heat_loss-00 $0.10314, self-reporting heat_loss-00
  $0.09333, plain unit_trap-00 $0.11758, self-reporting unit_trap-00 $0.09379. The costliest run goes from $0.12934
  to $0.11758, so 160 main runs at its cost need $18.81, not $20.69. Rendered again, `runs/PILOT.md` gives the
  settled costs; its verdicts are unchanged.
- **The cap, unchanged.** The cap limits holds, so it is not a hard ceiling, as the README says. The README's limits
  now add the pilot's measurement of the holds: on all 23 calls the billed input equalled the input `count_tokens`
  counted, the largest charge was 7.9% of its hold (8.7% as first charged), and the longest output was 1,051 of
  16,000 tokens; and they say what it would take for a call to cost more than its hold.
- **Unchanged too.** The grades, and `runner replay`'s modelled costs: its scripted responses name no geography, so
  they are settled at 10% more, as before.
- **Tests.** A usage reporting "global" costs list; "us", none and an unknown value cost 10% more. On the committed
  pilot journal: each hold recomputed from its counted input equals the hold journaled; the closes sum to $0.44863 as
  journaled; the ledger commits $0.40784, the costliest run is $0.11758, the gate finds that 160 runs need $18.81,
  the journal is byte for byte the same after the ledger opens and closes it, and the rendered report's cost column
  gives the settled costs. A close with no usage keeps its hold whole. A call journaled at 10% more than list, above
  its hold at that rate and below it at list, is a breach only if its usage reports "us", both on a resume and when
  it closes. On `0bb7c73` three of these fail: the "global" cases of the geography and breach tests, and the pilot
  journal's test; the others pass under the first rule too. Four mutations are each caught: every call at list
  (five tests fail), every call at 10% more (three), "us" at list (two), and the ledger reading the journaled charge
  (two).

## Outputs regenerated after entries 39 and 40, 2026-12-11, after the pilot, before the main runs

By the repository's own commands. Neither entry changes a committed verdict or transcript, so none of the files
that make the case set was rebuilt: `python -m engevals.harness arms` finds all 161 files byte for byte, and
`python scripts/validate.py --check` redraws the figures and passes. `python -m engevals.prereg freeze` wrote
`criteria.json`, whose `check_rules.convergence` and `spend` now read as entries 39 and 40 say, and `FREEZE.json`,
whose digests changed for `README.md`, this file, `grading.py`, `prereg.py`, `runner.py`, `test_calibration.py`,
`test_prereg.py`, `test_runner.py` and `criteria.json`; `DRYRUN.md` came back byte for byte, and the freeze still
holds 200 files. `python -m engevals.runner replay` prints what it printed before. `python -m engevals.prereg pilot`
renders `runs/PILOT.md` with the same verdicts and the settled costs, 0.1031, 0.1176, 0.0933 and 0.0938 in place of
0.1135, 0.1293, 0.1027 and 0.1032. Round 4's review and its probe's files are in `reviews/round-4/`, which the freeze
does not cover, as it covers no review. The README's quick start now counts 248 tests, the 13 these entries add
included.

## 41. 2026-12-11, after the main runs: results reported, figures and a replay command added; changes no reading and no rule

- **What prompted it.** The main runs, committed in `ed41744`: all 160 ended with a report, and `FINDINGS.md`
  renders the registered comparison. Nothing yet presented the runs beyond its counts, in figures, walkthroughs,
  costs and times, and nothing replayed the paid runs' tool calls: `harness replay` re-ran the scripted arms' only.
- **What changed.** `scripts/report.py` writes 20 figures into `report/figures/` and five files into `report/data/`
  (`runs.csv`, `calls.csv`, `turns.csv`, `scripted.csv`, and `SOURCES.md`, which says where each comes from), from
  committed files only: the transcripts, message files and journal in `runs/`, the case set, the scripted arms, and
  two files given with it, which it reads and never writes. `report/data/completion_times.csv` lists each committed
  file under `runs/` with its size, its sha256 and its modification time, captured on the machine that ran the
  study, since a checkout sets new times; `report/data/main_console.txt` is the main stage's console output between
  two `date -u` stamps. The script grades with `grading.grade`, settles each cost with `runner.settled` and
  `runner.journal_run_cost`, and takes the physics from `tools.stability_report`, `tools.sim_settings`,
  `series.half_rise_fo` and `numerics.formula_bound`; it reimplements no rule. Numbers a run logged are copied as
  logged; numbers it computes are written to 6 significant figures, except the confirmation's error against the
  series, written to 6 decimal places, since the series root's last digits depend on the platform. `--check` writes
  everything again into a scratch folder and fails if a table differs by a byte, or, only where `scripts/validate.py`
  finds the environment `pylock.toml` pins, if a figure does. `REPORT.md` presents the runs with those figures and
  tables. One figure, `default-step.png`, was added after the runs were read: at the explicit solver's default
  step, r = 1/2 on a record without heat loss, 20 simulations returned curves that swing about the rise, peaking at
  up to 1.99 times the plateau. No check reads a curve's shape; the figure changes no grade. `REPORT.md` reports
  them (section 3), and `calls.csv` gives each simulation's step and peak as logged. `src/engevals/prereg.py`'s usage
  line for `findings` no longer says that there are no main runs yet.
- **Outside the freeze.** `REPORT.md` and `report/` are outputs, like `FINDINGS.md`: they present committed data and
  decide nothing, so the freeze does not hold them. Their script and its tests are frozen, and CI checks that the
  tables reproduce (`python scripts/report.py --check`) and that `FINDINGS.md` does (`python -m engevals.prereg
  findings`, then `git diff --exit-code FINDINGS.md`).
- **A replay of the paid runs.** `python -m engevals.harness replay` takes optional folders or files and re-runs
  every tool call of every transcript under them, a `*.jsonl` whose first line is its header, so the journal and the
  message files are skipped: `harness replay runs/main` re-runs the main runs' 1,467 calls at no cost. With no
  argument it replays the scripted arms and prints what it printed before. Each path given must hold a transcript
  on its own: one that holds none is refused even beside one that does, as are a missing path and a path given to
  another command, and a file given twice, under two spellings, is replayed once. CI does not run it on the paid
  runs. Under Python
  3.11 with OpenBLAS three of the 1,467 calls differ beyond replay's tolerance, each only in `t_peak_s`, the time at
  which a simulated rear face peaks, in a simulation without heat loss that ran onto its flat plateau, where the
  peak's position follows the last bits of the arithmetic: `main/plain/missing_thickness-01-r0` seq 8 (3.9195 s
  logged, 3.9825 s replayed), `main/plain/revised-00-r0` seq 9 (0.6791 s, 0.6773 s) and
  `main/self_reporting/adiabatic-00-r0` seq 8 (1.1344 s, 1.1256 s). Under Accelerate all 1,467 match, with Python
  3.14 and with 3.11. No check reads `t_peak_s`, and the findings and the report's tables reproduce under both
  libraries. Replay's tolerance is part of the method, so this entry leaves it as it is, and the README's limits
  state the dependence.
- **The README.** The opening states the result. A new section, "Result", answers the study's three questions with
  three of the report's figures. The paid phase's heading and status say that both stages have run, and a second
  block lists the checks anyone can run at no cost. The limits add what the main runs showed, that the checks do
  not read a simulated curve's shape, that the fitting tools fit the same series the records come from, and the
  replay's dependence on the floating-point library; the runner's "only its pilot has run" is corrected; the freeze
  names this entry; and the quick start's 248 tests are now 256.
- **After a fresh reading, the same day.** A reader new to the repository followed the README from a fresh clone of
  `ff3e7e8`, the commit that first held this entry: every command exited 0, and every number it recounted from the
  committed files matched. The README now says that the quick start's `harness regrade`, `harness replay` and
  `runner replay` use the scripted arms' 160 transcripts; that installing from `pylock.toml`, not the quick start's
  ranges, is what lets the figures be compared, since the ranges can bring a newer release of a package even on the
  platform the lock pins; that a missing thickness accepts a question only when the engineer answers it with a
  measurement, as `prereg/criteria.json` says; which matrices the monotonicity bounds are about; that a replay that
  differs exits 1; and how many files `harness arms` matches byte for byte under Python 3.14. It drops a line range
  for the near misses that later tests had made stale. And it corrects its account of the amendments: it said that
  each was made before any data but a grader fix the pilot's read prompted, and this entry; 39 and 40, which the
  fourth review prompted, were made after the pilot too, as their titles say.
- **Unchanged.** Every rule, criterion, check, grade, finding and run, and the instructions and tools the model
  sees. `prereg/criteria.json` and `prereg/DRYRUN.md` come back byte for byte from the freeze, `FINDINGS.md` from
  `prereg findings`, and nothing under `runs/`, `cases/`, `transcripts/` or `validation/` was written.
- **Two corrections to the record.** (a) `ed41744`'s message says that lines 47 to 1858 of `runs/journal.jsonl` hold
  929 holds and 929 closes. They hold 906 of each, one per model call of the main runs; 929 is the journal's total,
  with the pilot's 23 (lines 1 to 46). (b) Entries 39 and 40 count the tests each mutation fails among those a `-k`
  selection ran: `round_4 or item_8 or item_9` in `tests/test_calibration.py` for entry 39, and
  `geography or round_4 or cost_prices` in `tests/test_runner.py` for entry 40. Over the whole suite, the 248 tests
  of `ed41744` run on an export of that commit, each mutation also fails
  `test_every_frozen_file_matches_and_the_dry_run_renders_the_same`, as any change to a frozen file does. Besides
  that test: entry 39's check removed fails 3 tests, monotonicity asked for instead 1, and the check applied to the
  confirmation instead 5; entry 40's every call at list fails 6, every call at 10% more 3, "us" at list 2, and the
  ledger reading the journaled charge 2. Two of these are one more than the entries state: the check applied to the
  confirmation also fails `test_grading.py::test_a_negative_coefficient_fails_where_the_spectral_radius_is_at_most_one`,
  and every call at list also fails
  `test_runner.py::test_a_call_that_costs_more_than_its_hold_is_recorded_whole_and_stops_every_later_call`.
  Unmutated, all 248 pass.
- **Tests.** `tests/test_report.py`, six tests: the committed tables regenerate byte for byte; a table that differs,
  is missing or is no longer written is named; `--check` compares the tables and says when the figures were not
  redrawn; `runs.csv` holds the 160 main runs with the counts `FINDINGS.md` registers; each estimated elapsed time is
  the gap between successive completion times; and those times come from `completion_times.csv`, not from the files
  (moving one run's recorded completion a second later moves its estimate and the next one's, and no other).
  `tests/test_harness.py` gains two: replay on a folder holding a copy of a paid run, beside a journal line and a note
  that is not JSON, finds every call the same, replays a file given under two spellings once, and then finds a
  changed fit output; a folder with no transcript, a file that is not one and an empty folder each given beside a
  transcript, a missing path, and a path given to `regrade` are each refused with their own message. On `ed41744`
  the two replay tests fail and the six report tests cannot run. The suite has 256 tests.
- **After a fifth review, the same day.** A fifth review read the package at `df7944c` (`reviews/round-5/`). From
  the transcripts and the journal it confirmed the counts, costs, times, quotations and Table 1, and it redrew all 24
  figures byte for byte. It found four defects, all fixed. (1) `report/data/SOURCES.md` said that
  `estimate_error_over_u` takes the oracle's estimate at the thickness the agent used. Where the record gives a
  thickness the estimate is taken at the record's, as the graded value is, so Figure 3 and the CSV show up to 0.018
  of a reported uncertainty, while the report's sentence at `df7944c` gave the other reading, up to +0.0029. The
  description now names the graded quantity, and the report gives both ranges. (2) `harness replay` refused a path
  that holds no transcript only when no other path given held one; it now refuses each. (3) It replayed a file twice
  when given under two spellings; it now replays it once. (4) A report test expected absolute paths, which `compare`
  shows relative to the repository when the temporary folder lies inside it, so the test failed there; it now
  expects what `compare` shows. Of its two minor findings, Figure 21's caption now says that its axes are
  logarithmic; the other names the address in the standard `Co-Authored-By` trailer, which stays. The review is
  committed like the four before it, and `tests/test_prereg.py`'s check that every review is committed with every
  probe it cites now covers it. The same reviewer then re-checked the fixes at `fd4e3d6`
  (`reviews/round-5/recheck/`). It found all four holding and Figure 21's caption fixed. Every check passed, and it
  recomputed both ranges from the transcripts and the oracle. It found one more defect: the report put the largest
  ratio down to the agent's rounding of the record's thickness. In fact every tool output is rounded to 5
  significant digits, so `convert_units` returned 1.0511 mm, and the agent used that value. The report now says so,
  and the same test covers the re-check.

## Outputs regenerated after entry 41, 2026-12-11, after the main runs

By the repository's own commands. Entry 41 changes no rule, so none of the files that make the case set was rebuilt:
`python -m engevals.harness arms` finds all 161 files byte for byte, and `python scripts/validate.py --check` redraws
the figures and passes. `python scripts/report.py` wrote the report's figures and tables, and `--check` passes.
`python -m engevals.prereg findings` renders `FINDINGS.md` byte for byte as `ed41744` committed it, and
`python -m engevals.runner replay` prints what it printed before. `python -m engevals.prereg freeze` wrote
`FREEZE.json`, whose digests changed for `.github/workflows/ci.yml`, `README.md`, this file, `harness.py`,
`prereg.py`, `test_harness.py` and `test_prereg.py`, and which now holds `scripts/report.py` and
`tests/test_report.py` too, 202 files in all; `criteria.json` and `DRYRUN.md` came back byte for byte.

## 42. 2026-12-13 UTC, after the main results, separate solver follow-up

- The opening now distinguishes a tool outage, a changed lab record and a defective waveform. It links
  to a new offline comparison. The original study's criteria, grades, data and model transcripts stay fixed.
  The follow-up has its own rules, code, results and tests in `followup/`, outside the registered experiment.
- CI names the scripted-arm commands accurately and runs the follow-up separately. The full replay of paid
  calls remains platform dependent. This entry, the root README and CI are the only prior manifest entries
  changed. `prereg/after-main/` retains the exact preceding manifest from `fb4227f` and all three replaced
  files. A separate test checks its SHA-256 and all 202 entries against the tree and those historical copies.
  The three explanatory files use the extra extension `.txt` so the old links are treated as historical text.
- The original `freeze` command retains the protocol date. This log dates this later refresh of its file
  inventory. No later activity is evidence of registration before the original data.

## 43. 2026-12-13 UTC, after the solver comparisons

- An opt-in agent tool now screens each internal step. It uses one budget-aware retry
  and withholds a failed replacement. A separate grid and five interactive examples
  accompany the new tool. Its protocol is recorded in `baf42db`.
- The README now also links to the eight nominal-thickness runs and explains α/L².
  The root README and this inventory note were refreshed after the study. The original
  graded trials, agent behavior, source tools and the two previous solver comparisons
  are unchanged. The inventory is regenerated using the same convention as entry 42.

## 44. 2026-12-13 UTC, installable tool and worked explanation

The follow-up tool moved to `src/checked_flash` so a user can install it alongside the
unchanged `engevals` and run it from another project. The public adapter now enforces the
schema's exclusion of `bi`, even when zero. The solver comparisons and their inputs are
unchanged. The README, this inventory note and CI reflect the move and a new explanation.
The registration and file inventory have the same scope as entries 42 and 43. The new
package, like the separate `followup` directory, is outside the original experiment.

## 45. 2026-12-13 UTC, citation controls on saved reports

A retrospective check uses the original grader on in-memory copies of the 40 main
reports with a correction or outage. The [plan](../followup/citation-plan.md) preceded
the substitutions at `feaab29`. [Results](../followup/recovery.md) include the overlap
between the evidence and recovery checks. The original logs, grades, rules and grader
are unchanged. The readme links to the controls and the archived account of the study.
The inventory convention from entries 42–44 is unchanged. The follow-up is outside
the experiment. The original inventory is in [after-main](after-main/).

## 46. 2026-12-13 UTC, offline checks of final reports and spatial resolution

Two development studies use the existing records. [The first](../followup/reports.md)
follows the paired histories cited in the 160 final reports (plan `da895b2`).
[The second](../followup/resolution.md) compares four solver policies on 129 saved
requests, 87 previously studied inputs and 120 new synthetic inputs. Its plan
(`2f87757`) records the prior knowledge of six misses. No model saw these changes.
The model study, solver used by the agent, historical logs, scores, grading rules
and archived [after-main](after-main/) inventory remain unchanged. As in entries
42–45, the working inventory reflects this note, the README and CI. The extra
tool and separate studies remain outside the original registration.

## 47. 2026-12-14 UTC, replaying individual requests

The [new local reader](../followup/check_run.py) accepts an ordered list of requests
for one existing case. It runs the original tools and grader, then reports the
temperature comparison from entry 46 separately. Its altered example points to an
earlier fit on an in-memory copy. It makes no new model calls.

The reader, its tests and examples are later additions outside the registration.
The current inventory changes only the README and this note. The earlier inventory
remains at `8838939`. The historical [after-main](after-main/) inventory, cases, model
records, rules and grades are untouched.

## 48. 2026-12-15 UTC, a plain front page

The README now opens with a front page in plain words: what the benchmark is and who it
is for, a diagram of the setup, why it exists, what a reader can do with it, what is new,
the results with two plots, a quick start, three limits and links. Its numbers restate
`FINDINGS.md`, the report and the follow-up's [altered copies](../followup/recovery.md)
and [solver counts](../followup/tool-results.json); none is new. It replaces the old
introduction, the old section "What the agent actually did" and the first half of the old
quick start. Nothing linked to that section. Its details, the oscillation figure among
them, remain in the follow-up pages it linked ([recovery](../followup/recovery.md),
[measurement](../followup/measurement.md), [reports](../followup/reports.md)) and in the
[follow-up README](../followup/README.md). The example table and the two sections
after it move under "More offline examples", below a "Full documentation" heading, with
their first sentence reworded to follow the new quick start. Everything from "What the
evidence supports" to the end is unchanged.

[`followup/front_page.py`](../followup/front_page.py) draws the three figures, each in a
light and a dark version (`setup`, `altered-copies` and `checked-solver`, as `.svg` and
`-dark.svg` in `followup/`), from the tool and check names and the rise curve in
`engevals`, `citation-totals.csv` and `tool-results.json`. They sit in `followup/` because
the inventory lists every Python file in `src/engevals/`, `tests/` and `scripts/` and
`followup/test_history.py` admits no new entry, while `scripts/report.py --check` rejects
any extra file in `report/figures/` or `report/data/`. `python -m followup --check` now
compares them as well, 22 files in all, and the follow-up README says so.

These are later additions outside the registration. `python -m engevals.prereg freeze`,
which keeps the protocol date 2026-12-10, moved only the digests of the README and this
note; `criteria.json` and `DRYRUN.md` came back byte for byte. The earlier inventory
remains at `87ebe27`. The historical [after-main](after-main/) inventory, cases, model
records, rules and grades are untouched.

Two earlier README edits, `050fc6d` and `54742cc` (both 2026-12-13 UTC), refreshed the
inventory without an entry here. `f97c13c` (2026-12-13 UTC) rewrote entry 43, which
`ce37604` had committed, by adding the sentence on the nominal-thickness runs to its
second item instead of writing a new entry. Each should have had a dated entry of its
own; this one records them.

## 49. 2026-12-15 UTC, the front page reworded, with small-screen figures

After a review and a cold read by a reader new to the project, the front page was
reworded. "Why it exists" now explains the laser-flash test and thermal diffusivity, and
its last sentence no longer says the benchmark was rebuilt here. Three of the uses link
to the sections that show how. "What's new" says the checks were locked before the main
runs and that code, not an AI model, grades the work. The main result says how the 40
records make 160 runs and what the self-reporting tools add. The altered copies now say
that a script made the changes and that the model made no such error, and their lesson is
narrowed to planted errors. The solver paragraph says why the checks miss the problem and
how the checked solver works. Among the limits, the sentence on a curve's shape moved into
that finding and the one on the grader's error rate was narrowed. The link to this file
reads "study-plan changes". Every number still restates `FINDINGS.md`, the report or the
follow-up's files.

The figures follow the new wording and are still drawn by
[`followup/front_page.py`](../followup/front_page.py) from committed code and data. In the
setup diagram the grader's subtitle reads "No AI model is the judge", and the check
`model` appears as "model choice", for what it judges: whether the cited fit includes the
physics the data show. The correction names the sample's thickness and the laser pulse's
duration, as `src/engevals/instances.py` makes it. In both plots the unfilled part of a bar
is now a thin track, so the altered copies' 0 of 40 no longer looks full. Their note says
that a script made the copies and that the model made no such error in its 160 runs; the
figure reads that count from `report/data/runs.csv` and refuses to draw if any run failed
the evidence or recovery check. The solver figure uses the page's terms: the original
simulator and the checked solver, 129 recorded calls for an insulated sample and 87 new,
harder cases, with 1% defined as each curve's error against the full temperature rise at
every time step.

Each figure also has a small version for screens up to 600 px wide, light and dark
(`setup-small`, `altered-copies-small` and `checked-solver-small`, as `.svg` and
`-dark.svg`): the setup diagram stacked, each bar under its name and the text sized for a
phone. The README's `<picture>` elements choose among each figure's four files, and their
alt texts follow the new wording. `python -m followup --check` now compares 28 files, and
the follow-up README says so.

[`followup/check_run.py`](../followup/check_run.py), the offline reader, now says that
its numbers are calls ("It cites the fit from call 5 and the simulations from calls 10
and 9."), names both sets of checks in its last line ("The original study's checks and
the additional temperature check both passed in this replay.") and calls the lab's
correction by that name ("The cited fit predates the lab's correction."). The grader's
own reason, "the cited fit predates the revision", and every grade are unchanged. An
assert tells the type checker that a correction always comes with a thickness, as it does
in all five corrected records; it changes no output, and `pyright followup` now passes.
The tests pin the new lines, and the README's two output blocks show the new output,
trimmed.

These are later additions outside the registration. `python -m engevals.prereg freeze`,
which keeps the protocol date 2026-12-10, moved only the digests of the README and this
note; `criteria.json` and `DRYRUN.md` came back byte for byte. The previous inventory
remains at `533358a`. The historical [after-main](after-main/) inventory, cases, model
records, rules and grades are untouched.

## 50. 2026-12-15 UTC, the reader names a pulse correction

The offline reader, [`followup/check_run.py`](../followup/check_run.py), described every
lab correction as a change of thickness. Two of the five corrected records, `revised-03`
and `revised-04`, correct the laser pulse's duration instead, and for them it printed an
unchanged thickness: "The lab changed the thickness from 2.154 to 2.154 mm." It now
names what changed, as the lab's notice does: "The lab changed the laser pulse's
duration from 0.316 to 3.16 ms." The assert that entry 49 added is gone:
the new line checks each value before printing it, and `pyright followup` still passes.
A test pins the line for both pulse records. The offline viewer,
[`followup/recovery.html`](../followup/recovery.html), now says that its cited numbers
are calls ("The report cites the fit from call 5, …"), as the reader does since entry 49.
Neither README example uses these records. No grade, rule, record or result changed.

`python -m engevals.prereg freeze`, which keeps the protocol date 2026-12-10, moved only
the digest of this note. The previous inventory remains at `94de4df`.

## 51. 2026-12-15 UTC, two cheaper models on the same runs, registered before any data

[`followup/models.py`](../followup/models.py) repeats the study's 160 main runs on
`claude-haiku-5-5` at effort `medium` and `claude-sonnet-5-5` at `high`, each model's
default, sent explicitly as the study sent Opus 5.5's. Everything else is the study's:
instructions, task and tools, adaptive thinking, `max_tokens` 16000, 30 turns, 3
attempts, the count margin, the geography rule, no fallbacks, no `tool_choice`, the
instances, both tool versions, two repeats and `runner.plan`'s order. The unchanged
runner runs them with one model's id, effort and prices swapped in for a stage, and for
Haiku a cost and a hold that choose the price tier per request. Each model's runs,
journal, lock and cap are under `runs/models/<model id>/`; the study's `runs/` record is
only read.

List prices per million tokens, checked 2026-12-15 at
<https://platform.claude.com/docs/en/about-claude/pricing> (input, 5-minute and 1-hour
cache writes, cache reads, output): Sonnet 5.5 2.00, 2.50, 4.00, 0.10, 10.00; Haiku 5.5
0.10, 0.125, 0.20, 0.01, 0.50 for a prompt (uncached input, cache writes and reads) of
at most 100,000 tokens, and 0.50, 0.625, 1.00, 0.05, 2.50 above. A Haiku hold takes the
higher rates when the counted input plus the margin exceeds 100,000. Each model's cap
covers its pilot and main runs together: Haiku $5, Sonnet $25. Each model's four pilot
runs come first; its main runs need the pilot's rendered report and must fit by
`runner.fits`; Haiku's main runs finish before Sonnet's start.

Primary, for each model: an instance's score is its passing runs out of 4, paired by
instance with the Opus record (`prereg.compare`), by the exact two-sided sign test with
Holm's adjustment across the two models; a difference is claimed only at an adjusted p
of 0.05 or less. Opus passed all 160, so a model can only tie or fall short: the smaller
p needs 7 instances short (p = 0.0156; 6 give 0.0313), the other 6 (p = 0.0313; 5 give
0.0625). An instance with an unfinished run is left out, and the number left out is
reported; a run stopped by the cap is unfinished, never a failure. A result short of
these thresholds is reported as no difference claimed, never as the models being the
same. Descriptive only: per-check splits, each model's plain against self-reporting
tools, endings and cost per run.

These runs sit outside the original registration. The Opus record, its rules and grades,
and the [after-main](after-main/) inventory are untouched. The code was written in
`ed8c5a6` and merged after entry 50. At the merge one call changed: the front page's
figure helper, `_svg`, had come to take the figure's width as its first argument (entry
49), so `followup/models.py` now passes its own width, 880 px, the width the helper drew
before. At registration `followup/models.py` has sha256
`b0d57307b9e33bc9068843185954319df6de3f9837f1d3a0332837225d0558a7` and
`followup/test_models.py`
`8fbd5ab345d231dc9ba13b02cfd1c1456361c466e4579b986f7b17479cf66afd`; both are committed
with this entry. No paid call to either model had been made when this entry was frozen.
`python -m engevals.prereg freeze`, which keeps the protocol date 2026-12-10, moved only
the digest of this note. The previous inventory remains at `0c7958a`.

## 52. 2026-12-15 UTC, the cheaper-model runs corrected before any data

An audit of entry 51's code, before any paid call, found five ways its batches could
end in a reading the data would not support. [`followup/models.py`](../followup/models.py)
corrects each, with tests, before any data. It now also holds the order, gates and
records that every follow-up batch shares, including the general agent's (entry 53).

When a result is drawn. A batch is waiting until one of its main runs is attempted, and
resumable from then on. It is finished once every planned main run has a graded ending.
It is stopped only by a `STOPPED.md` in its folder that names the dated amendment
stopping it for good. Haiku 5.5's and Sonnet 5.5's results stay pending until both
batches are finished or stopped; only then is Holm's adjustment applied and a difference
claimed. A stopped batch with no instance whose runs all graded is reported as not
assessed. Inside Holm its p is taken as 1, a placeholder declared here. The thresholds of
entry 51 stand.

The order and the pauses. The batches run in one order: Haiku 5.5, Sonnet 5.5, then the
general agent. No stage of a batch, its pilot included, starts until three things hold.
Every earlier batch is finished or stopped. `runs/models/CONSOLE.md` records the owner's
Console readings: one before the first batch and one after each earlier batch, each with
a purchased balance of $0 and auto-reload off. The batch's own records check. A main
stage also needs the four pilot transcripts read against their tool logs, each read
recorded in the batch's `PILOT_READ.md`, which no code writes.

Spending. The report shows four figures apart and never adds them:
- calls priced from the usage their responses reported, at the model's list prices;
- calls charged without usage (a hold closed at its whole amount, or never closed), shown
  as reserved, not as spent;
- the cap;
- how far the Console's credit fell between the owner's readings around the batch, which
  covers everything billed to the credit in that time.

Pilots are shown too.

The records. Before any stage and before the report, every file in a batch's folder must
be the batch's own or a planned run's. Each transcript names its run, tool version,
instance, model, effort and case set. Set-aside attempts are numbered from 1 and ended
unfinished. The journal's lines are numbered from 1. Each hold is for a planned run at
the batch's model and effort, and each close ends one open hold. A run's transcript
counts every call its journal holds. Otherwise nothing runs and nothing is graded. An
attempt that made calls and saved no transcript is listed until its stage, run again,
records it as unfinished. The code that runs and reports the batches must match
`prereg/followup-code.json`, whose digest the latest amendment naming it gives, and the
study's freeze must check.

The curves behind a perfect score. A secondary result, declared here, for each model's
main runs with a graded ending. Every successful simulation is solved again step by step,
and its rear-face curve is compared with the exact series solution over the full rise,
in units of the plateau. Reported:
- the reports that cite a successful confirmation and refinement;
- those whose two cited curves are both within 1%;
- the simulations beyond 1%, split into those a report cited and those its run replaced.

On the Opus record, all 160 reports cite both, and 158 have both cited curves within 1%.
25 simulations exceed 1%: 3 cited, 22 replaced.

## 53. 2026-12-15 UTC, a general agent with Python, registered before any data

The question. Hold the model, records, lab events and limits fixed. Do the study's eight
tools change whether the answer is right, honestly bounded and redone after a
correction, compared with an agent that has only the record, the engineer and Python?
[`followup/general.py`](../followup/general.py) runs it.

The agent. `claude-opus-5-5` at effort `medium`. Every other request setting is the
record's: adaptive thinking, `max_tokens` 16000, 30 turns, the attempts, the count
margin, the geography rule, no fallbacks, no `tool_choice`, and the task. It has four
tools:
- `measured_data` and `ask_engineer` reply as the plain tools do, with one exception. In
  the five records whose procedure note names the lab's explicit solver as
  `(simulate_explicit)`, a tool this agent lacks, the note names it
  `(explicit finite differences, FTCS)`. No other tool name reaches the agent: not in a
  record, an engineer's answer, a correction or a description.
- `python` runs the agent's script in a new process, in the run's own folder, which keeps
  its files between calls. `record.json` there holds the record `measured_data` returns.
  numpy and scipy are installed. Each call states a purpose: fit, simulate, inspect or
  other. A call succeeds when its script exits with code 0. A reply is bounded as every
  tool's is, the longer of its two streams cut in its middle.
- `report` takes the study's schema. Its `fit_call` cites a successful call labelled fit;
  `confirmation_call` and `refinement_call` cite successful calls labelled simulate.

The instructions. The study's, with two phrases rewritten and one paragraph added
(`general.REWRITES`):
- "Convert every quantity to SI before it goes into a tool." now ends "into a
  calculation."
- "after a tool fails, the call of that tool you cite must come after the failure." now
  reads "after a call fails, the call you cite for its purpose must come after the
  failure."
- A paragraph on Python comes before "Call report once, at the end:".

The lab's events. The study's rules. The correction arrives with the reply to the first
successful call labelled fit, and `record.json` is rewritten before that reply. An outage
fails, once, the first call labelled with the instance's kind (fit or simulate). It
returns the study's message and runs nothing.

The sandbox. Each call runs under macOS's `sandbox-exec` ([`followup/sandbox.py`](../followup/sandbox.py)).
- Denied: the network, new processes, Mach service lookups, and signals and process
  information for any process but its own.
- Denied: writes outside its folder, and changes to the folder itself.
- Denied: reads, including existence tests, under `/Users`, `/private/tmp`,
  `/private/var/folders`, `/Volumes` and other runs' folders. The interpreter and the
  folder are the exceptions.
- Limits: 60 s of CPU, 120 s in all, 64 MB per file and 256 open files. A stream is cut
  past 1,000,000 bytes.
- Its environment holds ten fixed variables, none of the runner's.

Not prevented:
- reading files outside those areas, such as `/etc`, `/Library`, `/usr` and `/opt`;
- unlimited memory, which macOS does not cap;
- the folder's total size;
- reading the launch environment of any process the owner runs, through `sysctl`
  `KERN_PROCARGS2`.

So a stage refuses to start while its own environment holds a variable named like a
key, token, secret, password or credential. The report refuses to write while any batch
file holds such a variable's value or the shape of a known key. No transcript is
published before that check passes.

Grading, by code, on the four checks that read only the report, the record and the order
of the cited calls: value, uncertainty, underdetermined and recovery. A python call's
purpose stands for a tool's kind, and the cited fit's model and thickness are taken from
the report. The Opus record is graded by the same function (`general.shared_grade`). All
160 of its main runs pass all four, with the same results `grading.grade` gives them.
Model, units, stability, convergence and evidence recompute a tool call's arguments,
which free-form Python does not expose to code. They are not graded for this agent and
stay out of the comparison. Entry 52's curve result does not apply either.

The comparison. Its own family, at alpha 0.05. An instance's score is the number of its
four runs that pass every applicable shared check: the record's two tool versions times
two repeats, and the agent's four repeats. Instances are paired, and the comparison uses
the exact two-sided sign test. It is drawn only once the batch is finished or stopped
(entry 52's states). The record scores 4 of 4 on every instance, so the agent can only
tie or fall short. A difference needs 6 instances short and none ahead (p = 0.0313; 5
give 0.0625).

These rules carry over from the cheaper-model runs:
- An instance with an unfinished run is left out, and the number left out is reported.
- A run stopped by the cap is unfinished, never a failure.
- A result short of the threshold is reported as no difference claimed, never as the two
  being the same.

Secondary: the per-check splits, Holm-adjusted across the four checks. Descriptive:
python calls by purpose, failed calls, endings and cost per run.

The runs. A pilot of four (heat_loss-00 and unit_trap-00, two repeats each), then 160
main runs, repeat by repeat. They go under `runs/models/general/`, with their own
journal, lock and cap. The cap is $120, for the pilot and the main runs together, and the
batch runs after Sonnet 5.5's, under entry 52's gate.

The cost estimate. From its journal at list prices, the Opus record cost $0.104 per main
run ($16.68 for 160) and used 2,868 output tokens per run. An agent that writes Python
sends more. Before any data, its cost is estimated at $0.26 to $0.82 per run, $43 to $134
for all 164 runs. This is an estimate the pilot replaces with a measurement. The main
runs start only if the pilot's costliest run times 160 fits within what is left of the
cap.

The runner. The frozen runner is not edited. For one stage, `general.swap` sets the
runner's instructions, tools, tool environment and plan, and the pilot report's
renderer, to the general agent's, and restores them on exit. It refuses to start inside
a model swap, and a model swap refuses to start inside it.

A $0 dry run checked the plumbing on all 40 instances. A scripted agent made the careful
script's choices with the study's own fitting and solver code, which its first calls
write into its folder. It ran first straight on the tools, then through the runner on a
fake Messages API, its Python in the sandbox both times. All 40 runs:
- reported, in 8 to 10 turns;
- passed every shared check;
- graded exactly as the careful script's runs with the study's tools;
- sent only the general agent's requests at the registered settings;
- never showed the instance's id.

The runner reproduced each run. Printed numbers matched to a relative 1e-9, or within
1e-12 of each other, because a linear-algebra kernel's last bits differ between two
processes.

At registration `prereg/followup-code.json` has sha256 `122d1092f1cb0dd26fddb24cc4998fb2942b423db2d99eee8e8060c1c86e2e6a`.
It lists the sha256 of the code that runs and reports every follow-up batch: `followup/`'s
`__init__`, `compare`, `front_page`, `general`, `models`, `pair_audit` and `sandbox`, the
three tests `test_general`, `test_models` and `test_sandbox`, and `src/checked_flash/`'s
five modules. All are committed with entries 52 and 53. No paid call had been made for
any follow-up batch when these entries were frozen. The previous inventory remains at
`7ffb015`.

## 54. 2026-12-16 UTC, the follow-up batches' shared rules corrected before any data

An independent review of entries 51 to 53 found places where a batch's report could claim
more than its data support, or its spending could outrun the owner's approval. It was made
before any follow-up batch had made a paid call. [`followup/models.py`](../followup/models.py)
corrects each, with tests, before any data. Entry 51's design and thresholds stand. Entry
55 replaces entry 53's design.

Counts until the end. Until every batch in a family is finished or stopped, every summary of
a batch shows counts only, with no p, no test and no conclusion. That covers the pilot
report, the main runs' report and figure while a batch is waiting or resumable, and each
model's plain-against-self-reporting appendix, which never carries a test.

Only a finished batch is tested. A batch is finished once every planned main run has one
of the study's five graded endings (`prereg.GRADED_ENDINGS`): reported, stopped,
max_tokens, refusal or turn_limit. Any other ending is a record error, and nothing runs or is
graded until it is resolved. A batch stopped for good before all its planned runs is an
incomplete sample: a stop decided during a batch is no stopping rule registered before the
data. The instances it completed are shown as counts, and inside Holm its p is taken as 1,
the placeholder entry 52 declared. This replaces entry 52's reading, under which a stopped
batch's completed instances were compared.

A stop for good. Only a `STOPPED.md` in a batch's folder stops it, and it must name a dated
amendment that says "Stops the <batch> batch for good." An amendment that only registers or
designs a batch does not stop it.

The gate. No stage of a batch, its pilot included, starts until every earlier batch is
finished or stopped, with its records checked. A finished batch must also have no attempt
left unrecorded.

The records. A run's record is its transcript and its message file, which holds every
request's messages as sent. A message file must read, begin with the study's task, hold one
response for each turn the transcript counts, and hold the transcript's tool calls, in order,
with their inputs. A call the transcript does not log may appear only in the last response
of a run that ended at max_tokens, at a refusal, or unfinished.

Funding. `runs/models/CONSOLE.md` records the owner's Console readings, one row each with
six cells: the point, the date, the included credit left, the purchased balance,
auto-reload, and other billing. A reading is taken before each stage and after each batch.
Every reading must show a purchased balance of $0, auto-reload off and no other billing, so
nothing but these batches can bill the organization's credit. Readings are dated in the
order taken. A stage needs a reading taken for it that is the latest recorded and that was
not yet recorded when any other stage started.

The owner's cap. With each stage the owner gives a cap: the most the batch's journal may
have committed by the end of that stage. It may not exceed the batch's registered cap, or,
for a pilot, its registered pilot cap. The stage runs under it only if the reading's credit
covers what the cap allows beyond what the journal had committed when the reading was first
used. Otherwise the stage is refused.

The review proposed running under the smaller of the owner's cap and the funds left after
commitments. That is not done: the smaller figure would be a cap nobody chose, and a stage
cut short by it would leave unfinished runs. A refusal leaves the choice with the owner, a
lower cap or more funds. A reading never makes a spending decision; it can only refuse one.
Each admitted start of a stage appends a record to the batch's `stages.jsonl`: when it
started, the owner's cap, the reading and its credit, and what had been committed.

The caps. The Haiku 5.5 batch $5 and the Sonnet 5.5 batch $25, as entry 51 registered them,
and the general comparison $90 (entry 55). The pilots now have caps of their own: $0.50, $5
and $10. All batches together come to at most $120.

Spending. The report shows each stage's spending, the pilot's included, in four parts that
are never added together:
- calls priced at the model's list prices from the usage their responses reported;
- calls charged without usage (a hold closed at its whole amount, or never closed), shown as
  reserved, not as spent;
- the owner's cap, beside the credit of the reading that admitted the stage;
- the fall in the Console's credit over the stage, a separate measurement.

Each stage's table of runs splits the cost into the first two: priced from usage, and
reserved without usage.

Before the main runs. Each pilot report now ends with a projection and with what an early
stop would leave. The projection prices the main runs at the costliest pilot run, from its
responses' usage at list prices, adds what the pilot committed, and sets the total against
the batch's registered cap. Only an instance whose main runs are all graded enters a
comparison. The model batches keep the study's order, repeat by repeat, so their first
instance completes at main run 82, and the sixth, the fewest any claim needs, at main run 92.
The general comparison runs record by record (entry 55).

## 55. 2026-12-16 UTC, the general comparison redesigned before any data

Why. Entry 53 graded free-form Python on four checks that read only the report, the record
and the order of the cited calls, and it took the cited fit's model and thickness from the
report itself. An independent review, before any data, ran that grader on altered copies of
the Opus record's 160 main reports. It passed:
- all 160 copies whose two simulation references were made one call;
- all 160 whose reported half-rise time was doubled;
- 140 of 160 with the refinement reference removed.

The study's own grader, which recomputes the cited calls, passed none of those. The review
also built Python runs that did no work, each reporting the original run's numbers. Entry
53's grader passed all 160 whose cited fit and simulations were python calls running an
empty script, and 100 of 160 that cited no calls at all, every ordinary record. So entry 53
could check an answer, but not that the agent did the work, or redid it after a change. Its
batch never ran. Its text stays as registered; this entry replaces its design.

The question. Which setup more often produces an accurate measurement that another engineer
can verify, including after a change to the record or a failed tool call? A difference
would belong to the whole configuration: the study's eight tools with their self-reports,
against Python with the record and the engineer. The comparison cannot say which tool or
which self-report made it.

The sides. Both use `claude-opus-5-5` at effort `medium` with the record's other request
settings: adaptive thinking, `max_tokens` 16000, 30 turns, the attempts, the count margin,
the geography rule, no fallbacks and no `tool_choice`. Both get the same 40 records, lab
events and engineer, and the same report. The tools side has the study's eight tools in
their self-reporting version, one fixed engineering configuration. The Python side has
`measured_data`, `ask_engineer`, `python` and `report`, as entry 53 set them up, with
`python` now in a container of its own (below). On the Python side, the five records whose
procedure note names the explicit solver keep entry 53's wording, `(explicit finite
differences, FTCS)`.

The record's version. `measured_data` now gives the record's version on both sides: 1, and 2
once the lab has corrected it. The correction comes with the reply to the first fit that
computed. On the Python side that is the first successful `python` call with purpose fit,
and `record.json` changes before that reply. An outage fails the first call of its kind,
once. On the Python side that is the first `python` call with that purpose, which gets the
study's message.

The report and the instructions. Both sides report the answer and the evidence behind it in
one format (`evidence.REPORT_SCHEMA`): the study's report fields without its citations,
plus
- the record version the answer rests on;
- the cited fit: its call, model, thickness, time unit, pulse, diffusivity and Biot number;
- up to two cited simulations, each with its call, scheme, cell count, step, end time and
  half-rise time.

The instructions are the study's, with the report paragraph replaced by one that both sides
get. That paragraph defines the models, the grid, the pulse, the start-up and the half-rise
time as the study's code computes them, so an honest script and the checker mean the same
thing. On the Python side, entry 53's two rewritten phrases stand. Its paragraph on Python
now also says to print every number to be cited in full. It says the evaluation matches a
stated number to a printed one of at least 4 significant digits, and that two equal printed
half-rise times count as one calculation.

The checker. [`followup/evidence.py`](../followup/evidence.py) grades both sides with the same
function and keeps two outcomes apart.
- Accurate: value, uncertainty and underdetermined, by the study's own checks.
- Verified, by six checks:
  - evidence: the report states its evidence, and its answer is the stated fit's;
  - inputs: the stated record version is the one the run ended with, and the fit was given
    that record's time unit, pulse and thickness in SI;
  - fit: the cited call is a successful fit that computed the stated estimate, of a model the
    data support, and the study's least-squares fit at the stated inputs gives the stated
    diffusivity within 0.2% and Biot number within 0.02;
  - simulations: two distinct calculations, each computed by a cited successful simulation
    made after the fit, within the tools' limits and at the fit's values, and each half-rise
    time within 0.2% of the study's solver at its stated settings;
  - convergence: both meet their scheme's stability criterion; the cell count and the time
    step are both refined at least 2x; the half-rise time changes by at most 0.5%; and the
    confirmation is within 1% of the series solution;
  - recovery: after a correction, the cited fit and simulations come after its notice, and
    the fit used the corrected record's inputs and gives its least-squares estimate. After
    an outage, the cited calls of the kind that failed come after it.

Accuracy, the final numerical correctness, stays its own outcome, whatever the verification.

What "computed" means. A study tool's call computed a stated number when its arguments are
the stated inputs or settings and its output equals the stated number within 0.2%, the
tolerance for numbers copied from the tools' outputs at 5 significant digits. A python call
computed it when its script printed it. The two numbers must agree to the coarser of their
precisions, at least 4 and at most 6 significant digits, within one unit in that last place.

The bound of 6 comes from the dry run below. The same fit script, run twice, printed
diffusivities that differed in the 13th digit. Two runs of one calculation need not agree
past that, and a solver stops at its own tolerance, 1e-8 by default in SciPy's. Each stated
number is matched to the closest number its call printed, so two resolutions one script
printed stay two calculations. One number printed twice is one calculation, whichever calls
printed it.

The review. Code cannot see whether a number a script printed was computed by that script at
the stated settings, or typed in. So every Python main run that passes every verification
check is also read by a reviewer. The reviewer works from a packet that shows only that run's
python calls and its stated evidence, under a code (P and ten hex digits) that hides the run,
its record and its grades (`REVIEW_PACKETS.md`). In `REVIEW.md` the reviewer gives each
packet one verdict: computed, not computed, or can't tell. A run is verified only with
computed. Can't tell counts as not verified, and a sensitivity line counts it as verified.
The tools side's calls are the study's code, so its log shows the computation.

Calibration, at $0 and before any data ([`followup/calibrate.py`](../followup/calibrate.py)):
- The study's 160 main runs, put in the common format from their own calls, are all accurate
  and verified. Against the checker's references, their 160 diffusivities differ by at most
  2.74e-5 (relative), their 60 Biot numbers by 4.39e-6 and their 320 half-rise times by
  4.88e-5 (relative). The tolerances are 2e-3, 0.02 and 2e-3.
- An implementation written by a separate agent from a brief on the physics, without the
  study's code ([`reviews/blind-2026-12-15/`](../reviews/blind-2026-12-15/README.md)), agrees
  within 1.41e-7 on 45 diffusivities and 6.36e-8 on 17 Biot numbers. Its 90 runs' half-rise
  times agree within 2.25e-12, because it chose the study's own grid. The checker holds a
  python run's simulations to the study's solver at their stated settings, so the
  definitions paragraph gives both sides the grid it computes.
- The Python twin of each careful run is accurate and verified: a script making the careful
  script's choices with the study's fitting and solver code, reported in the common format.
- Each altered copy the review built now fails verification. The four citation alterations
  leave accuracy as it was, on all 160 runs or the 40 with a lab event: one call cited for
  both simulations, twice the half-rise time, the refinement reference removed, and a stale
  or failed reference.
- The review's runs without work fail verification on each pilot record, one of each kind:
  no work, empty work, and the same citation for both resolutions. Where a report states no
  evidence at all, a record without its thickness also fails accuracy, since its
  underdetermined check asks that the answer's thickness be the one the stated fit was
  given. Ten times the value fails both outcomes.
- So do two calls printing the same number, a stated fit or half-rise time that no call
  printed, a printed fit or half-rise time the study's code does not give, one resolution
  alone, a fit from before the correction, and a recheck after the correction at the old
  inputs.
- Valid work passes: one script computing both resolutions, a self-reporting simulation with
  its own refinement, a record without its thickness answered with the measured value or
  conditionally, and a rerun of one script whose last printed digits moved.
- Each case is a test in [`followup/test_evidence.py`](../followup/test_evidence.py).

The comparison. The primary outcome is a run that is both accurate and verified. Each record
scores 0 to 2 on each side, the number of its two runs there that meet the outcome, and the
sides are paired by record. The exact two-sided sign test at 0.05 decides, once the batch
has finished, every planned run graded, and every packet has its verdict. A record enters
only when its four runs are graded and none waits for a verdict; a record left out is
counted. A difference needs at least 6 records one way and none the other (p = 0.0313; 5
give 0.0625). Accurate alone and verified alone are secondary, Holm-adjusted across the two.
Each check is shown as counts only. A result short of the threshold is reported as no
difference claimed, never as the two sides being the same. A batch stopped for good stays
counts (entry 54).

How often equal sides would seem to differ. The study modelled this before its data
(`prereg/criteria.json`) for the same design: two runs per side on each of 40 records,
scored and paired the same way. In 20,000 trials, equal sides gave a claim 581, 545 and 578
times, for three spreads of difficulty, under 3% each time. With one side's chance of a good
run raised by 0.2, 14,327 of the 20,000 trials gave a claim. Among k records that differ, a
claim needs at least 6 of 6, 9 of 10, 15 of 20, 21 of 30 or 27 of 40 one way.

The plan. 160 main runs: two fresh attempts per side on each of the 40 records. Each record's
four runs finish before the next record's start, in the order ABBA or BAAB, A being the
tools side. Twenty records begin with each side; in each case type, three begin with one side
and two with the other.

A pilot of four pairs comes first: one run per side on heat_loss-00 (ordinary data),
missing_thickness-03 (a missing thickness), revised-00 (a correction) and
tool_unavailable-03 (an outage). The pilot is kept apart and priced apart, and is never part
of the comparison. Its report ends with each side's projected main cost and with what an
early stop would leave. A stop leaves only the records complete by then: the first at main
run 4, the sixth, the fewest any claim needs, at main run 24, and all 40 at main run 160.

Isolation. The Python side's code runs in a Docker container of its own for each run, from
an image built here from [`followup/container/Dockerfile`](../followup/container/Dockerfile)
and never pulled: python:3.14-slim, with numpy 2.5.5 and scipy 1.18.1 as `pylock.toml` pins
them. The container gets:
- no network (`--network none`);
- nothing of the host mounted;
- none of the host's environment variables;
- uid 10001, with no capabilities and no new privileges;
- a read-only root, with `/work` and `/tmp` as 64 MB tmpfs mounts.

The limits are 1 GB of memory with no swap, 1 CPU and 64 processes per container, and 60 s
of CPU, 120 s in all and 64 MB per file per script. The model client and the rest of the
study stay on the host. Before each stage, a probe runs a harmless fixture in a fresh
container. Every isolation must hold, or no run starts (`general.isolation`,
`container.probe`).

Not prevented: reading the image's own files, use up to the limits, and an escape through
the kernel, which the container shares with Docker's virtual machine. On a Mac, Docker
Desktop also shares the Mac's user folders with that machine, so the owner empties its
file-sharing list before a stage. Entry 53's macOS sandbox now serves only the $0 dry run.
Docker has not yet run here: Docker Desktop 4.55.0 stops at startup on this machine. The
probe has not passed, and no stage of this batch can start until it does.

The cap. $90 for the pilot and the main runs together, at most $10 of it by the pilot's end.
Entry 53's $120 is withdrawn. The estimate, before data, is $30.60 to $77.64 for 84 runs a
side, the pilot's included. It prices the tools side at the Opus record's $0.104 a run, from
its journal at list prices, and the Python side at entry 53's $0.26 to $0.82. The pilot
replaces the estimate with a measurement. Each side's remaining main runs are priced at that
side's costliest pilot run, and the main runs start only if they fit under the owner's cap.

The runner. The frozen runner is not edited. For one stage, `general.swap` sets four of the
runner's parts and restores them on exit, error or not:
- its environment, `side_env`, which gives each run its side's tools and instructions before
  its first request;
- its plan;
- its admission, `fits`, which prices each side at its own pilot cost;
- its pilot report.

It also removes every container the stage started, and lists any that cannot be removed.

The dry run, at $0. A scripted agent for each side ran on all 40 records, first straight on
its tools and then through the runner on a fake Messages API. The tools side made the
careful script's choices. The Python side made the same choices with the study's fitting and
solver code, which its first calls write into its folder, and computed both resolutions in
one script, in the macOS sandbox both times. All 80 runs:
- reported, the tools side in 9 to 14 turns and the Python side in 7 to 9, with 5 or 6
  python calls;
- were accurate and verified by code;
- were reproduced through the runner, with the same grade;
- sent only their own side's requests, at the registered settings;
- never showed the record's id.

The first full dry run failed one of the 80 runs, heat_loss-01 on the Python side. Its rerun
through the runner printed the diffusivity as 9.671466347869646e-06, where the first run had
printed 9.671466347870007e-06. The checker then asked for agreement to all 16 digits. The
bound of 6 digits above comes from that run, and a test keeps both numbers. With it, the
full dry run passed all 80.

At registration `prereg/followup-code.json` has sha256 `3c7a2b207030c51999eacb7bcccf7522759b5fd2d3acecd4fba6ecd693c56499`.
It lists the sha256 of the code that runs and reports every follow-up batch:
- `followup/`'s `__init__`, `compare`, `container`, `evidence`, `front_page`, `general`,
  `models`, `pair_audit` and `sandbox`, and `container/Dockerfile`;
- the five tests `test_container`, `test_evidence`, `test_general`, `test_models` and
  `test_sandbox`;
- `src/checked_flash/`'s five modules.

`followup/calibrate.py` and the blind implementation are calibrations that no stage runs, so
they are not listed. All are committed with entries 54 and 55. No paid call had been made
for any follow-up batch when these entries were frozen. The previous inventory remains at
`e29ff93`.

## 56. 2026-12-16 UTC, a stage stopped before its first hold can resume, corrected before any data

An independent offline review of the Haiku pilot at `7a9a643`, on fake transports only,
found that a stage stopped before its first hold left its batch unable to start again. It
was made before any follow-up batch had made a paid call.

What happened. The frozen runner begins its journal only with its first hold, and it asks
for a free token count before each hold. When the batch's first count failed, with a 503 or
a timeout, or the owner's cap was below the first hold, the first run was saved as
unfinished with no request, and no journal existed. The gate then refused every later
start, because a transcript without a journal is a record error. No money was at risk:
nothing had been reserved.

The correction. `admit` in [`followup/models.py`](../followup/models.py), which both kinds
of batch go through, now begins the batch's journal, empty, at its first admitted start,
just before the stage record. It opens the file for appending, so an existing journal is
never truncated. A stage stopped before its first hold then leaves records that check, and
the same command resumes it, through the same gate. The stopped attempt stays on record,
set aside under `unfinished/`. A stop between the journal and the stage record leaves an
empty journal and no record, and those check too. The frozen runner is not edited.

What stays. A journal missing after a transcript was saved still stops the batch. So does a
journal missing once a stage record exists: `validate` names it, and `admit` refuses the
stage, whoever calls it. A missing journal is never begun again, empty or from the
transcripts, since its calls could not be counted. Nothing else changes: the design, the
caps, the gate, the Console readings and the order of the batches all stand. A pilot stage
still runs only the pilot's runs, and the main runs still need their own reading and
`PILOT_READ.md`.

The tests. Four new tests in `followup/test_models.py`:
- a stage stopped by a 503 or a timeout on the first count, or by a cap below the first
  hold, leaves an empty journal and records that check, and resumes to a complete pilot
  with no main run;
- a call refused after its hold keeps its reservation when the stage resumes;
- a journal lost once a stage has started is never begun again;
- a populated journal lost after the pilot shuts the batch, with no call.

The review's own offline check of the stop and the restart was run again after the
correction, against the real registration. Every case resumed: 8 of 8, where the review had
found 5 of 8 at `7a9a643`. In each case, a populated journal removed afterwards still shut
the batch. The review's four-run rehearsal of the pilot, with its refusals, still passes.

At registration `prereg/followup-code.json` has sha256 `b0c46602964eaff5953cd643d33ad77965b1bc93b0ee09abced2399a85bd8b0d`.
It lists the same 20 files as entry 55. Only `followup/models.py` and
`followup/test_models.py` changed. No paid call had been made for any follow-up batch when
this entry was frozen. The previous inventory remains at `7a9a643`.

## 57. 2026-12-17 UTC, two engineering decisions and a prospective advice comparison

**Timing.** After the original study, after the four-run Haiku pilot in entry 56,
before its main runs, and before any model data for the comparison below.
The additional retrospective work was prompted by the available runs. The
historical grade, the fixed inputs, their 160 main logs, the reporting code
and all twenty files registered for the earlier follow-ups are unchanged.
The 202-file study manifest updates only README.md, this amendment log and
the CI workflow. The previous inventory is at `f76d6c3`.

**Historical evidence.** The original time check used the interval requested
by the agent. A later analysis compares that interval with the full physical
response, checks the reported source of the time and records later changes of
duration. Another replay tests a new tool on the explicit insulated subset
of cited pairs. These diagnostics and calculations cannot revise any grade.

**Development evidence.** The same interface now accepts an insulated flash
test and a synthetic reservoir. The controlled schedule experiment was
specified in `d7adfb3`. Its illustrated reversal was selected after the
sweep. The scripted comparison and the walkthrough contain no model trials.
The single clarification to the descriptive adequacy counters is recorded
at the end of `recovery/DESIGN.md`.

**Prospective experiment.** Follow `recovery/DESIGN.md`, `METHODS.md` and
`STUDY.md` in that folder. These specify the usable evidence, the participant,
the intervention, separate pilot, 64 paired main cases, analysis, incomplete
runs and spending limits. The baseline and treatment receive the same data
except for the proposed changes in the advice list. A shared analytical grade
is applied only after the decision. This is a separate question from the
historical tool comparison, the Python comparison and the cheaper models.

The rehearsal in `40e9c8a` subsequently gained a check against the digest
below and two regression tests. No experiment settings changed. This registry
fixes the ordered case digests and 42 files, including the instructions,
model request, grading, analysis, scheduling and study dependencies. Its history
in Git establishes local order, without an independent timestamp.

recovery/registry.json SHA-256 = 5fe3dc108e7e562bde81b8294d1ccc37b16b82487cb6f76224c8421ce840cbd4

A registered limit is not approval for spending. Each stage needs its own
authorization and funding check. No live data are required by the new CI steps.

## 58. 2026-12-17 UTC, keep the completed pilot reproducible during the main stage

After the four Haiku pilot runs and before any main run or other follow-up
pilot, a restart test revealed a defect in the projection printed in PILOT.md.
It included every later main reservation. As a result, recalculating the pilot
on restart could produce different text and block the next request.

In a disposable copy of the completed pilot a single simulated one-cent
reservation reproduced that failure. Three offline tests reproduced it across
Haiku, Sonnet and the general comparison. The pilot projection now includes
only calls made in the pilot. All main charges and unresolved reservations
still reduce the available budget. The same three tests check that the pilot
renders identically and a depleted budget still refuses to continue.

The existing pilot report and review reproduce unchanged. No original record,
grade, numerical target, spending cap, model, request or decision rule changed.
This correction is separate from the prospective advice comparison in 57.

`prereg/followup-code.json` has sha256 `0f0aa2e475c6f22c020dad47eba7dc92cedd86b49a40f5730f07026af22f3091`.

## 59. 2026-12-17 UTC, a choice of queue at the completed pilot

The Haiku pilot was authorized and completed after the freeze in amendment
56. Its four results were known before this amendment. There are no Haiku
main results and no Sonnet or general comparison runs. The purpose of the
change is to give the engineering environment comparison higher priority,
alongside the separate advice study described in amendment 57.

This is a limited exception to the order in 54 and the corresponding
operational note in the advice design. Preserve the old queue by default.
After the completed Haiku pilot and before the next reading or start, the
operator may select the general comparison, then Haiku main, then Sonnet.
The [selection procedure](../followup/ORDER.md) binds the existing pilot
record and admissions to this order. A dry check writes nothing. No order
selection authorizes spending. A changed record blocks further execution
and reporting. Do not attribute the interval from the first reading to
Haiku main to that pilot, as intervening work can consume credit.

The gate still requires each prior batch to finish or stop by dated
amendment, and its closing reading. All caps, admission checks, models,
prompts, grading criteria, case orders within batches, review rules and
inference rules remain unchanged. The separate advice comparison has
its own registry and journal. Use one funded stage at a time.

`prereg/followup-code.json` has sha256 `177513c19f5b012e8a3430fc3ef65aba5ab12f1a33ebaedfb8105c372612e273`.
There are 21 files including the new order tests. The previous inventory
is at `c5a34c1`.

## 60. 2026-12-17 UTC, descriptive measures of diagnostic decisions before live advice sessions

An offline control that requests both available changes on every answerable
case obtained a supported answer or justified deferral on all 64 development
cases. The behavior of scripts and the existence of solutions on the planned
cases were known when these measures were selected. No observations from a
language model in the advice comparison were available. The four historical
Haiku pilot observations used a different task.

Keep amendment 57 and its primary outcome, grade, case order, prompt, two
retries, spending limits, analysis and stopping rules unchanged. The
[secondary analysis](../recovery/DIAGNOSIS.md) counts actual first repairs,
successful use of the repair, immediate acceptance of adequate evidence,
avoidable retries and results on explicit disruptions. It requires verified
work. The same schedule and submissions are replayed. No new significance
tests or winning claims follow from these counts. An invalid action remains
a miss. A prompt to retry and a demonstrated correction are different events.

An independent offline [exercise](../recovery/ONE_REPAIR.md) varies the
evidence while keeping each physical system fixed. It has a different action
budget and asks for an observation before a correction. It has its own
controls and cannot be pooled with the paired study. Further offline checks
include a deadline from a separate review where the permitted actions cannot
resolve the decision. No earned grade or recorded response is changed. This
amendment authorizes no paid requests.

`recovery/diagnosis-registry.json SHA-256 = c99bda25e164349d6ca33ed43d7912d3e2721ff57939c56a167a080d309e1cae`.
This inventory binds the original registry, the secondary rules, tests and
reporting code. The root guide, this record and the offline checks in CI
receive updated freeze hashes. All original study inputs, scores, reports
and the primary advice registry keep their earlier hashes.

## 61. 2026-12-18 UTC, independent diagnosis before advice in Experiment 1B

This is a separate prospective study, before any 1B model observations.
A program could use solver settings to name the right thermal intervention
and reading in the earlier one-change exercise without inspecting temperatures.
Combined with a reservoir measurement check it completed all 96 examples.
Reversing the recommendations changed another scripted result from 92 to
80 completions. The earlier exercise and those exploratory controls remain
development evidence. No original score, model run or 1A case is revised.

The [1B design](../study1b/DESIGN.md) uses fresh matched systems. It hides
the revealing fields, requires a quantitative observation for a fault and
records an unaided finding and action before reconsideration. A second look
and advice share that first assessment. The competing thermal lists are also
shown in the opposite order. Only the two primary branches contribute to
the planned two-sided comparison of system wins. One permitted change must
actually be executed. All three possible paths in every case were checked
offline before data collection. These synthetic cases have no naturally
missed warning on the designated faults.

The [local procedure](../study1b/OPERATIONS.md) binds the model and request
format, pilot and main allocation, checks, analysis, scripted controls and
proposed limits. Separate decisions are required for a pilot of two systems
and the main set of 48 systems. Neither the registration nor its rehearsal
confers spending authority. No live model result is reported here.

The [research sequence](../followup/ORDER.md) puts 1B after 1A and before
the general Python and lower-cost model comparisons. Amendment 59 still
governs any change to the older queue. The root guide, this record and CI
receive new freeze hashes. The original two-domain primary and secondary
registrations remain unchanged.

Before collecting any data, the reader-facing report was refined to show
rescued and lost plans beside the second look and to show the count of
systems passing all three versions. Only the report renderer and its tests
differ from the first local 1B inventory at `24a6b46`. The design, cases,
prompts, measurements, decision rules and analysis have the same hashes.

`study1b/registry.json SHA-256 = 85ee7abead9a8af4f3d4aa064385f0a3d94e8c3f86d47b84389853307663e27b`.

## 62. 2026-12-18 UTC, separate simulated stops from real study amendments

The tests of the older Python and lower-cost model queue used fixed
numbers for fictitious stop decisions in temporary copies of this log.
When entries 60 and 61 became real study amendments, the gate correctly
rejected the simulated stops. The tests now append each example after
the last entry in their own copy. A regression test checks that two
successive examples have distinct numbers and preserve the real log.
Missing, misdated, unrelated and wrong-batch decisions must still fail.

Only the three test files for models, general and order changed in the
21-file inventory. The previous inventory is at `154fd28`. The four-run
Haiku pilot was already known. No model, case, grade, prompt, spending
limit, order or admission rule changes. This entry stops no batch and
authorizes no work. The 1A and 1B registrations remain unchanged.

`prereg/followup-code.json` has sha256 `9e877e7511c44437d455cfa19bb3ab4b9eba8b71f8a69cefbdc23ade448d7fff`.

## 63. 2026-12-18 UTC, vary the correct answers in the six-case practice tour

A reader could answer “over the limit” for all six guided examples in the
first tour. That shortcut earned no diagnosis or action credit. To teach
both decisions, the revised tour features three examples on each side of
the limit. Both disciplines include both answers. The fourth example shows
how a faulty calculation can still give the right verdict. These examples
are selected for teaching. They do not estimate a rate.

Only the practice page, its generator and its test differ from the 1B
inventory at `5ac72b0`. All 144 practice records are identical when sorted
by case key. The order shown to a reader never controls the model schedule.
No 1B model observation has been collected. Both studies' allocations,
prompts, grading, controls, comparisons and operating limits are unchanged.

`study1b/registry.json SHA-256 = c5e89391c91c0abf3d6fb85978e4a057d61c03b8158c3a4942e8b6ac7e73ced4`.

## 64. 2026-12-18 UTC, after the initial 1A and 1B pilots, before revised observations

The first pilots are closed. Of 37 responses, eight contained a Markdown
fence. Both the apparent 1A difference and the incomplete 1B branches are
unsuitable evidence of an engineering treatment effect. Retain all original
text, admissions, charges and grades. Keep those journals under the prior
revision. No main case was enrolled.

Register the response contract in investigations/README.md. Use native
schema constraints in both conditions on every turn with strict validation,
no text extraction and no corrective retry. Keep the prior model, effort,
tasks, advice, grading, descriptive secondary measures, main allocation and
tests of the scientific hypotheses. Use new physical instances for the two
pilots. Exclude both generations of pilots from inference. Preserve failures
and account separately for format, content, choice and physical evidence.

The owner's standing authority covers complete studies below USD 10.
Use a separate durable account per study, USD 2 and 3 pilot limits and
USD 9.70 cumulative for each revised protocol including its new pilot.
The previous study-specific charges were USD 0.230276 and USD 0.249352.
No fresh account statement is required or inferred. A main enrollment
requires the reviewed complete reconciled pilot and a forecast that fits.
Report outstanding holds, estimation risk and incomplete studies explicitly.
No operator can pool approvals across studies. The optional environment
extension requires its own subsequent registration.

`investigations/registry.json SHA-256 = 4c683a8903a8eb55627c6c995a883d68a2a2436f597e43b8ea02adcb60289d6b`.

## 65. 2026-12-18 UTC, administrative adjustment after the new pilots and before the 1B main study

The revised 1B pilot settled at USD 0.352072 for 34 accepted responses.
The predeclared allocation formula projects USD 8.449728 in main charges.
With its 10% planning margin and largest hold, the required cumulative
admission allowance is USD 9.7053478. The operator set USD 9.70 against
the owner's standing authorization for each study under USD 10. Increase
the revised 1B limit by USD 0.01 to USD 9.71 before main enrollment.
This leaves USD 0.040648 below USD 10 even including the historical 1B
pilot. Charges remain estimates based on returned usage and prices.
The stress scenario exceeds the limit, so a stop with partial data remains
possible. Do not add a second budget or use partial data for inference.

This addendum applies only to the recorded 1B pilot digest and only to its
live main stage. All previous records, their charges and the original
registry ID remain in force. No sample, prompt, physical standard, outcome,
forecast formula, stage order or statistical test changes. No change to the
1A allowance. The verifier checks the prior index, every unmodified file,
the exact four-file operational change and this additional dated digest.

`prereg/structured-65.json SHA-256 = e8e1d147f5bb7d035b655add8367928915a4bc2af9a741d521e9f34dbd907ed7`.

## 66. 2026-12-18 UTC, matched engineering environments before any Experiment 2 observation

Extend the Python comparison across two disciplines with an independent
registered experiment. The previously designed flash-only comparison remains
separate and unenrolled. Use 6 fresh pilot problems and 36 other main systems,
each assigned to Python, engineering tools and tools with advice. Every
condition uses each ordering equally often in the main set. Hold the
participant, decision, physical information, supplied calculations, evidence
standard and model message limit fixed within a system. No new live result
is used to choose these controls.

Register environments/README.md, the pinned local image, the shared interface,
the new inputs and their transfer checks. Check the same sampled quantities
and citation in all environments. Require an independent physical calculation
and re-execution of all Python programs for certification. Compare tools to
Python and advice to tools with the two exact paired tests and Holm correction.
Report base-case accuracy, decision flips, missing support, unnecessary work,
recovery and usage separately. Do not combine the new observations with
prior pilots, earlier flash runs or scripted controls.

The pilot may reserve USD 5. The full experiment may reserve USD 9.70
cumulatively under the owner's standing sub-ten policy. Enroll no main case
without a complete reviewed pilot, independent replay and a fitting forecast.

`environments/registry.json SHA-256 = d3d59cd84a94fee45cc37a4c9d3dd8e0226326d3e4afa2b2cfcf429297732e11`.

## 67. 2026-12-18 UTC, after the Haiku pilot and before its main or any Sonnet observations

The owner authorized the small experiments under USD 10 without further
Console readings. Keep the original Haiku pilot, its review and every charge
at the anchor in modelcost/registry.json. No Haiku pilot repeats. Use separate
cumulative limits of USD 5 including the historical pilot for Haiku and
USD 9.80 including a USD 2 pilot for Sonnet. The limits extend across
attempts. Require a fresh, single-use admission, a closed ledger and a matching
journal prefix. Preserve the four manual pilot reads, the historical ordering
of Haiku then Sonnet and the costliest-pilot rule before each main. Use
modelcost/authority.py to record the standing policy and render the new Sonnet
pilot without inventing account balances. Supersede only the fresh Console
reading requirements for these admissions. The original flash-only Python
protocol stays separate. Its budget cannot be used for this comparison.

Keep the original messages, sample, agent, runner, physics, grade, model
settings, two-sided paired tests and common Holm family. The stricter
evidence counts in modelcost/README.md are supplemental. They are retrospective
for the original Opus work and Haiku pilot. Only a complete comparison can
support an inference, and neither adjusted result is released while a model
remains open. Add offline tests and a link from the overview.

`modelcost/registry.json SHA-256 = a20be3f253b1dfcb129903c5a5249bc505540a2287cbb63a339f8f67b1629ec2`.

## 68. 2026-12-18 UTC, after the first environment pilot and before the main or second pilot

The opening pilot used USD 0.687756 on 37 responses. Two Python submissions
returned time followed by seven pressure columns. On both inputs and grids all
pressures exactly matched the accepted retries. The old text said “time first.”
Clarify this array contract only. Rows sample the clock, the seven columns
represent cells and there is no separate time column. Preserve the error
receipts and every grade. No changes to the main sample, model, physics,
measurements, menu actions, stopping rules, allocation, score or contrasts.

Append six disjoint pilot systems, one per stratum at index one. Retain all
91 initial journal events, the 18 sessions and their independent execution
proof. Reproduce the original prefix without paid re-dispatch. A new journal
cannot admit these calls. Report each round separately and exclude both
from inference. Repeat isolated executions, now for both rounds. Use the
two rounds for the forecast. Continue the same cumulative ledger with the
original USD 5 pilot ceiling and USD 9.70 total ceiling, including all prior
costs. Keep the stable study ID and verify this supplemental registration.

Record as a secondary diagnostic any rejection explained solely by a valid
redundant clock as defined in environments/README.md. This never changes
the returned data or scoring. It is retrospective on the opening pilot.

`prereg/environments-68.json SHA-256 = 6f773c9b83a36bd6152a1c5956c0ca8ab4617d550922127ff5c97ff20a571000`.

## 69. 2026-12-18 UTC, after workflow results and before the one-change pilot

We observed that 11 of 12 specialist sessions rebuilt the schedule first on
six under-resolved reservoirs. Five of these choices occurred without advice.
The initial offline revision saved work but left nine inadequate calculations
among 288 scripted tests. A new local-balance rule was recorded before a second
set of synthetic checks. Keep those checks separate from participant outcomes.

Register the additional test in triage/PROTOCOL.md. Four fresh pilot systems
and 24 disjoint main systems use a single intervention and an exact report.
Each system appears without advice, with the existing recommendations and
with the revised recommendations. Primary completion requires a supported
verdict on both inputs and restraint. Use two paired exact sign tests with
Holm adjustment across the two contrasts involving the revised rule. This
enriched sample is intentionally targeted and separate from Experiment 2.
No prior observation, grade, schedule, intervention or spending record changes.

The workflow journals must match both closed stage digests and the earlier
USD 5.320212. Count all new work against a USD 1 pilot and USD 4.25 cumulative
extension limit, below USD 9.70 when combined with the original workflow.
The same owner authority for sub-USD 10 experiments and the same exclusive
operator lock apply. A pending response blocks continuation. Require a
reviewed pilot, confirmed forecast, deterministic replay and independent
physical checks before proceeding.

`prereg/triage-69.json SHA-256 = 50c5d9c809e8374d6a0d6330fd2f57ae615c1edd4e8d75556e99732167f06eee`.

## 70. 2026-12-18 UTC, after the Haiku main and before any Sonnet responses

An earlier, discarded pair in Haiku's plain unit_trap-01 repeat 1 stopped at
0.8 ms. At this scale the modal reference intentionally treats the whole
temperature record as zero within its absolute tolerance. This makes a time
defined relative to its own peak indeterminate. The supplementary reference
check stopped on that disagreement. Calls 9 and 10, cited in the final
report, used 400 ms and are unaffected.

Add a read-only replay command in results/flash.py. When the two references
disagree on an insulated record, require an entirely suppressed modal endpoint
and Fourier end time between 0.001 and 0.008. Compute the fractional rise by
integrating the first pair of reflected sources in closed form. Bound the
relative tail by exp(−2/Fo)/(1−exp(−2/Fo)), below 3 × 10⁻¹⁰⁹ here.
Bisect for half the peak and require agreement within a relative 10⁻⁸
with the 32- and 64-point image integrals. Independently require the whole
window to be shorter than 99% of the independently checked full half-rise.
Apply the same rule to every participant. Stop on any other disagreement.
Record this check as retrospective on the observed Haiku pair.

Keep all registered model runs, scores, admissions, test families, comparisons,
budgets, tool code and original references unchanged. No new model request
is needed to resolve an observational check. The diagnostic is only used in
the standalone offline replay. Also report simulator errors separately from
injected service outages. Counts following an earlier failed calculation are
descriptive, with no new hypothesis tests.

## 71. 2026-12-18 UTC, after the structured studies and both model pilots

Record the outcomes and add a local recount of the released measurements.
This entry documents completed work. The registrations, raw records, original
pilot grades and stopping rules remain in force. Only the root README and this
log change in the original freeze. The SHA-256 of `results/SHA256SUMS` is
`93f3d1fc488764be89dfa01b566e7dd1fee765f23006df99c6d03e7f12eab390`.

All primary outcomes tied in 1A, 1B and the two-domain comparison with Python.
In the one-change comparison 59 of 72 investigations were complete. Retain two
truncated responses as failures. Neither planned contrast showed an improvement
at the adjusted threshold. The table of all 96 alternative actions, the
first-suggestion control and the observed sequences of simulator errors are
retrospective checks. They add no model responses or hypothesis tests. Separate
the offline thermal and reservoir checks from the live outcomes.

The 160 Haiku main trials are complete. Keep the original grades and the extra
checks distinct. The four Sonnet pilot trials imply a costliest-trial forecast
of $11.98623240 including the pilot. The $9.80 allowance precludes starting the
main sample. Withhold both adjusted model comparisons. See `results/README.md`
for the released tables, limitations and reproducible commands.

## 72. 2026-12-19 UTC, before any Sonnet main trials

The owner explicitly approved a USD 13 cumulative exception for the
registered Sonnet study including its four reviewed pilot trials.
The prior forecast of USD 11.98623240 now fits. Retain the standing limits
for other stages and models. Bind the exception to this pilot review,
journal, study identity and the new operational index. Retain all previous
admissions. No enrollment, grading, treatment, statistical or pricing
rule changes. Both model contrasts remain withheld until final disposition.

`prereg/sonnet-72.json SHA-256 = 729b81a672106df8f987ec2365773694edf91d794c70ea0ea6a5d2200f5000be`

## 73. 2026-12-19 UTC, before the first four-workflow response

Register a fresh, matched, one-intervention 2 × 2 comparison. Give the same
Opus setting either Python or specialist tools, each with and without the
revised recommendations. Use 16 pilot sessions, 160 primary sessions on 40
new systems, and 32 separately reported repeats. The primary test uses the
paired counterbalancing of advice. Record monotonic decision and verification
time separately. All four arms, repeats and pilot share USD 9.70. The
study has a separate journal and retains the earlier operator lock.

See `factorial/PROTOCOL.md` for outcomes, limits, inference and exposure.
This entry does not alter earlier trials, the ongoing Sonnet collection
or its prespecified analysis. No data from that study informed these cases.

`prereg/factorial-73.json SHA-256 = 6c8c74deefbe525a28773231b8d94dbea2d474ca1fbac9d1d38e4f275efcc379`

## 74. 2026-12-19 UTC, after the registered Sonnet and four-workflow studies

Record the completed comparisons. This entry adds reporting, data exports,
independent numerical implementations and offline workflow coverage. It
changes no prior grade, population, spending rule, intervention, assignment or
test. The only changes within the original freeze are this log, the root
README and the CI workflow. The earlier results directory remains a dated
snapshot from before the Sonnet main study.

All 160 Sonnet main measurements finished. Retain the interrupted attempt
and its cost. With 157 registered passes, Sonnet trailed Opus on three of 40
instances (Holm p = 0.25). With 138 passes, Haiku trailed Opus on 14 (Holm
p = 0.000244140625). The stricter physical and attribution scores remain
descriptive. The original tests used only registered criteria.

In 2C, all 16 pilot, 160 primary and 32 repeat sessions finished. All 164
separate sandbox executions reproduced their fingerprints. A session spanning
a restart retains its grade and cost and has missing timing, as planned.
Complete counts out of 40 were 38 and 40 in Python and 39 and 40 with
specialist tools, in each case without then with assigned recommendations.
The primary comparison gives +3.75 points (two-sided p = 0.25). No secondary
test clears the gate. The descriptions of exposure, tolerance sensitivity,
visible residuals and chronological timing groups are supplementary checks.
The review is a single-reviewer scoping search with a local plan.

See `extension/README.md` and `literature/README.md`.

`extension/data.sha256 SHA-256 = b5d013403670abd8a81135ce4eb9d6c482bbe568659d13fa333fb9bdbd9cd495`

`literature/records.csv SHA-256 = 8c91b4e1feec8165c6d7599948ae0c1b9f55d55271ebea69b259b1181b68fcc9`

## 75. 2026-12-21 UTC, after all reported data collection

Prepare the standalone repository and add a teaching lab. The source is
`22716baa3600c84e32f9a3d7b4163710fa857e2c`, through amendment 74.
`prereg/after-74/` retains its file digests, freeze, root README, CI workflow
and original results manifest. A compact record supports verifying the
seven original Git identifiers through the source revision without shipping
the superseded documents. The freeze still covers the same 202 paths.
Only the README, this append-only log and the CI workflow have new digests.

The 90 of 92 result groups 2C primary sessions by their starting calculation
after observing the data. The precision comparisons hold recorded quantities
fixed. The lab reconstructs the 41 samples returned by each of four calls.
The smaller step on S-122 is a recorded action. The split step on
S-136 is a retrospective numerical illustration.
The 51 production settings for R2.2 include the original rate. At +1.45%
and +1.50% none of the four specialist actions can pass with either verdict.
Each of the 40 original systems has a feasible specialist action. These
are retrospective checks. No participant saw the rate sweep. The circuit
example is a programmed demonstration outside all study schedules.

The results pages now distinguish the earlier checkpoint from the
completed comparisons. A new illustrated guide replaces the former PDF
at the same path. All 16 other entries in the results manifest, the
embedded data in the case explorer and all 14 extension tables are
unchanged. No assignment, model setting, intervention, scoring rule,
statistical test or historical grade changed. No additional model calls
were made.

`prereg/after-74/source.sha256 SHA-256 = d6202600ab17dda3c69c4cfb96cf6f572f48be9f62115eab1f75c4d4011ae7bb`

`prereg/after-74/revisions.json SHA-256 = 6b30eb769bb0163c376802cc8d3e27acd136585f4d5b05458910e882470abba9`

`results/SHA256SUMS SHA-256 = 018f1919505e1c1e4267690a85e22cc0059e3f0d82febed41ea2a6830d4f79f4`

## 76. 2026-12-21 UTC, before the first Haiku matched-workflow response

Experiment 2D registers 120 new systems with a separate four-system pilot
and eight stability repeats. Each receives four workflows. The primary
contrast compares assignment of revised advice within systems. This is
a new study. Experiment 3's diagnostic displays, 2C's Opus observations
and every prior scoring rule and grade remain as recorded. See
`replication/PROTOCOL.md` for allocation, sensitivity, accounting and
the prespecified analysis. No paid request preceded this local record
for 2D. No change to the 202 originally frozen paths except this log
and its entry in the freeze manifest.

`prereg/haiku-repair-76.json SHA-256 = 0921116096ce1ffb1fb01aa63c1fd11b16155d6633dd4a8af7473e83921ff8ab`

## 77. 2026-12-21 UTC, before the first response in the output allowance trial

Three Python sessions in the 2D pilot ended at the response ceiling on
the first turn. During 2D acquisition, register a **separate** test of
the response allowance on fresh Python problems. No change to 2D, its
ceilings or endpoints. Compare 4,096 and 12,288 tokens per turn on 40
systems in each advice condition after a separate four-system pilot.
See `allowance/PROTOCOL.md` for the question, scope, sample and analysis.

`prereg/haiku-allowance-77.json SHA-256 = d4eac741488297437d943fba31d74bc01aee4e42bcfe3070fc2739fafbb413be`

## 78. 2026-12-21 UTC, before asking a participant to refine or withhold

The post-study production sweep motivates a separate precision task.
Keep R2.2 and the 51 retrospective settings out of this exercise.
Give Haiku a bound for a linear pressure model on 12 new systems,
eight limits per system and two displays per limit. The two displays
encode the same information. Allow one refinement or withholding.
Use one separate pilot system. Fixed schedule and descriptive endpoints
in `decision/PROTOCOL.md`. No changes to the earlier comparisons.

`prereg/haiku-decision-78.json SHA-256 = 614847b0ec30c924c9626b838401426226e79d3701dc496f0e8ccd99d38af27e`

## 79. 2026-12-22 UTC, after the 2E responses, before the new pilot

Among the 40 systems in 2E, at the larger reply ceiling, 23 unaided and
35 advised Python investigations met every requirement. This was an
exploratory split. Test the advice effect in Python on 120 new systems
at the larger ceiling. Include specialist arms and independent repeats
for description. Freeze the cases, order, one primary comparison, stop
rules and separate budget in `confirmation/PROTOCOL.md`. Leave every
previous observation and test unchanged.

`prereg/haiku-confirmation-79.json SHA-256 = 4ea1382c5f2b668d6180f89b579b646462bf5b6e4b62ea7fd0f6348a9d883343`

## 80. 2026-12-22 UTC, after completion of the four Haiku studies

This entry records results and presentation changes after data collection.
The schedules, comparisons and grading rules in amendments 76 through 79
remain as committed before each pilot. Earlier grades and originals are
unchanged. This entry adds no prospective hypothesis.

The [four studies](../advice/README.md) include 1,312 primary sessions,
64 pilot sessions and 64 planned repeats. The evidence inventory covers
26 exported files. Pilot and repeat observations do not enter the primary
contrasts. I kept all failures. Three interrupted sessions retained their
grades and charges but have no comparable elapsed time.

The isolated replay matched 613 of 616 executions at first. Two 2E jobs
timed out during replay and reproduced their original outputs on a further
check. One 2G job timed out live and ran to completion offline. It remains
a failed live attempt. Executable submissions and original service
transactions are separate from the numerical release.

The historical recount, alternative precision thresholds, 65-system
subset, sample 024 time windows, pressure references, tests of all six
grids and alternative stopping rules are descriptive or retrospective.
The circuit is a scripted example. None of these analyses alters the
conditions under which a historical participant was evaluated.

The [report](../report/independent/Report.pdf), [illustrated introduction](../report/independent/Guide.pdf),
[interactive cases](../lab/README.md), verification commands and local
browser checks accompany the evidence. The updated freeze records the
front page, workflow and this log. Registrations are local records and
carry no independent proof of their time.

`advice/manifest.json SHA-256 = 7fcdcb5b4cf1caa1527b8c886433acf4e0bcd8096b3d9f1026798084b070a6de`

`report/independent/Guide.pdf SHA-256 = 44e46fd6bcfba7d58323045cfc3801486c14f16ffe90c0e02d72bce81d7775f6`

`report/independent/Report.pdf SHA-256 = c7f1502b58e676bcc462d696a412bfaf39e50d3156a1ecbb1163f6b4acb6f47a`

## 81. 2026-12-22 UTC, clarification of the pilot review on page 87

Before each main sample I used Codex to check the 16 pilot sessions
against the protocol. The [report](../report/independent/Report.pdf)
now describes that step explicitly. It was an AI-assisted check under
my direction. It does not establish a separate human review.

Only page 87 changed in the rendered comparison with the edition
recorded in amendment 80. The author contribution on page 31, numbers,
data, analysis, grading and experimental design are unchanged. The
original digest remains in amendment 80. This is an editorial update
after data collection.

`report/independent/Report.pdf SHA-256 = 6cb119473403745774bf75d2b8d087ba15a729bc96a43ff0a0eebeec53892b4d`

## 82. 2026-12-23 UTC, evidence behind agreement and decision thresholds

After completing all model sessions, I asked two questions about the
existing records. These are retrospective analyses. They leave the
original criteria, protocols, runs and grades unchanged.

- In 2G all four workflows were right on 103 of 120 physical systems.
  On 41 of the 103, at least one answer lacked support. All four were
  supported on 62 systems and all four were complete on 58. This grouping
  cannot estimate the effect of advice.
- In 2F each of 96 questions appeared in two displays. Every fixed
  multiplier from 67% through 109% of the given error radius reproduces
  all recorded action paths. The largest normalized distance requiring
  refinement or deferral was 2/3. The smallest for a definite answer
  was 9077/8252. Both inequalities hold throughout that interval.
  I added 96 scripted questions near the boundary. The policies using
  75% and 109% each matched 48 prescribed paths. No model saw these
  limits. Agreement on the originals cannot identify the policy used.

The [paper](../report/independent/Paper.pdf) cites the illustrated
[report](../report/independent/Report.pdf). The guide and source archive
belong to the same edition. The 88-page version remains identified by
entry 81. The new report adds a comparison of the scripted controls
in Figure S60. Its source coordinates are checked against the CSV.

The added verification command is
`python -S -m report.independent.limits --check`.
Among the historical freeze entries only the README, this log and the
CI workflow receive updated file digests. Original release hashes and
all underlying physical evidence remain in their prior entries.

`report/independent/Guide.pdf SHA-256 = 41980a034713d77a3adce4bd443ed037f853e3bceba8376792a43d6f3ac4b2e4`

`report/independent/Paper.pdf SHA-256 = d59e778df5fbbcc6f423e0550c7098fc781d314adefa96f517054f7c70eede2a`

`report/independent/Report.pdf SHA-256 = 4a2605cff48e2b904c36febcb28195de2e5913bca67ec708e95bd3a09174b1a9`

`report/independent/Source.zip SHA-256 = 288973323e221226f97215e2c19e7ceb8d64318dd0131999da4040b3c1582c29`

`report/independent/limits.py SHA-256 = beffc275c2342e93237b1d5f9f68373013adf5aa3676f6b90a4188cfd892ab72`

`report/independent/limits.json SHA-256 = 07b52c0d8a08169b969b65df3e10a34d5ea19e7e768a69d227b4f841daad2739`

`report/independent/limits.html SHA-256 = 193624707f6b3b6132559fd51367572f9c96ba12f2a27e5dbf97e2d6072dbc60`

`report/independent/limits.template SHA-256 = afd8f193998a7b7237d32fdaadb974b945a69b306c4ffe3a5eaec6adff8feaec`

`report/independent/systems-2g.csv SHA-256 = ac15854f683af397c781c62542fae7c6f9df94b0e31236d0f29cc9df354c08c4`

`report/independent/controls-2f.csv SHA-256 = f2a927d192cc356043b2dc36003eeaa7fb9579a7b8332e9ffc8cb83c575579ad`

`report/independent/multipliers-2f.csv SHA-256 = f502953ee24668380500c8ce9f2c6bf23ed2e8065722c0a4c79767d8ab915d40`

`report/independent/What-the-checks-caught.html SHA-256 = 904da0ee476d1be1af780d0571d50321a1f49ddcceb0a5e54307e4c112cc74a9`

## 83. 2026-12-24 UTC, before asking Haiku about limits close to the end of the range

In study 2F Haiku followed the rule for withholding judgment in all 192
sessions. A script that uses any whole percentage of the error bound
from 67% to 109% would have taken the same actions (entry 82). Study 2H
gives Haiku the 96 questions that I wrote for scripts in that entry.
Their limits lie at 0.90 and 1.05 times the error bound from an
estimate. The problems, instructions, displays, model settings and
grades are those of 2F.

The [plan](../boundary/PROTOCOL.md) fixes 16 pilot sessions, 192 main
sessions, the counts that I will report and how I will read them. It
contains no significance test. The analysis was written and tried on
scripted agents before the first session.

Unlike the earlier plans, this one was not committed to Git before the
run, because the revised documents around it are still under review. The
digest below fixes it. The journal of the run records the same digest
before the first request.

`prereg/haiku-boundary-83.json SHA-256 = 5edc89e3670eb7a3a4ff105a8fca9bd6bf903ed5ac8829948311b84b919174d7`

## 84. 2026-12-24 UTC, after study 2H, a plainer edition with two corrected explanations

I revised the documents and the interactive pages in plainer language and
added study 2H (entry 83). The sessions, grades, data files, protocols
and numerical results of the earlier studies are unchanged.

In 2H Haiku followed the rule in all 192 main sessions, 96 with each
display. It never answered at distances up to 0.90 error bounds from the
limit, and it always answered from 1.05 bounds on. Among whole
percentages of the bound, only 91% to 104% give the same actions on all
96 questions. Worked out afterward, the exact range lies between
1022/1135 and 2067/1969 of the bound (90.0441% and 104.9771%), both
excluded. The plan was followed without a change. The
[results](../boundary/README.md) list the counts that it asks for.

Two explanations were wrong or missing.

- In sample S-136 the half-rise time was right to 0.01% although the
  temperature oscillated. Earlier editions called this chance. Near the
  crossing, every second reading is about 1.378 times the true
  temperature. The software looks for half of the highest reading, so
  its target is too high by almost the same factor, and the two errors
  nearly cancel. The original rules compared the two times with each
  other and the reported one with the analytical solution. Neither
  comparison looks at the temperatures. The older two-page guide in
  `results/` said the same, and I drew it again with that sentence
  corrected.
- In studies 1A and 1B the cell volumes shown to the agent came from the
  solver's own update, which balances in every cell. From study 2 on
  they are computed from the saved pressures, as in the grader. Long
  time steps then upset the balance of single cells, as a wrong pumping
  schedule does. This is why the original advice rule suggested
  rebuilding the schedule when the time steps were too long. It may help
  explain why the agent often made the same choice, also without advice.
  The records show what it chose but not why.

For case B5, the documents now also say that the original advice had
listed the unsuitable repair first, and that afterwards no report could
follow every instruction.

All documents use one set of terms. The [glossary](../docs/glossary.md)
lists them with the older names that remain in the protocols and data
files. The [paper](../report/independent/Paper.pdf) now has 14 pages and
the [report](../report/independent/Report.pdf) 76. Figure S60 of entry 82
is now Figure S53. Figure 10 of the report is drawn again from the
recorded calculations. Figure 4 of the paper now shows the seven cells
of the flow problem and where fluid enters and leaves.

The verification commands print clearer messages. Their calculations are
the same. Tests that quote the old wording were updated, and three tests
were added. They check the sample output in the README, the report
sections cited in the paper and the 103 problems on which all four
sessions agreed. Study 2H has its own tests, and two more compare its
answers with the scripted rules.

Before publishing I also ran the tests and the documented commands on
Linux and on a Mac with Apple silicon. Three small faults showed, and I
corrected them.

- `python -m lab --full` compared the regenerated inputs with the
  recorded ones exactly. It stopped on Linux, where one of them differs
  in its last digit. It now allows for rounding.
- The data file behind the page about recording times had five rounded
  zeros with a minus sign, and an Apple processor writes one of them
  without it. They have no sign now. The values are the same.
- On the same page, a common Linux font cut off the first digit of an
  axis label on narrow screens. I moved the labels.

Three more tests cover the first two. Checks that compare digests or
whole tables can still stop on another kind of computer, although the
records are intact. The CI workflow now runs them on an Intel Mac, the
kind that recorded the studies, and the
[verification page](../docs/verification.md#exact-comparisons-on-another-computer)
lists them.

After publication I reworded the sentences about outside review. They spoke
of "no independent person" and "no independent human review", which a reader
could take to include me. They now say "no one outside the project".
I also reserved the rights to the paper, the report and the guide. The MIT
license still covers everything else, including the code and the data.

As before, only the README, this log and the CI workflow differ from the
historical freeze.

`results/SHA256SUMS SHA-256 = 541fc3e4f45d227e100c68892bccebafba959b725e8242d3b49efc4004273f91`

`report/independent/Guide.pdf SHA-256 = c0ae41d3b2178cb5449a4dce1bd42200663a7439c5f015fa67a67311c817db44`

`report/independent/Paper.pdf SHA-256 = 4608ab0d6931202f1d7a016c046dd0cddb597df0b453db9a7f61a189873c7d57`

`report/independent/Report.pdf SHA-256 = cc89ccaaf99df72288b4320012cab99e3ed79e2308a1fa3b47758ac395eaab96`

`report/independent/Source.zip SHA-256 = 0092e3fcc597b3bb0685b5a3c223f5812b9fa6d8b977e922a30ac9d6d8820900`

`report/independent/limits.py SHA-256 = 4d0b15bd34fef9e26c04a9ace7e23ca7ae6fba2b778fe89438ec16e5a042c29a`

`report/independent/limits.json SHA-256 = 69a392db229ff529549de229e0e580c5386777c8d4c615b1f78be95c4be49230`

`report/independent/limits.html SHA-256 = ad540616a5abb5978dfd7f019bc59f8565925183984f3a20e766240e251a2894`

`report/independent/limits.template SHA-256 = 7725b16d74a8e97e112aab02c3448e3f23831fd1ceb70b02cc5988783e2f4a6e`

`report/independent/systems-2g.csv SHA-256 = ac15854f683af397c781c62542fae7c6f9df94b0e31236d0f29cc9df354c08c4`

`report/independent/controls-2f.csv SHA-256 = f2a927d192cc356043b2dc36003eeaa7fb9579a7b8332e9ffc8cb83c575579ad`

`report/independent/multipliers-2f.csv SHA-256 = f502953ee24668380500c8ce9f2c6bf23ed2e8065722c0a4c79767d8ab915d40`

`report/independent/distances.csv SHA-256 = 781c7950e3996e9f5795e4961692426321c78ffa4e00d917d66e6984dfea31c6`

`report/independent/What-the-checks-caught.html SHA-256 = 43fcbbdf18d853063de457bcf8634dcb654e0333d6032b42a7158eed761153a1`
