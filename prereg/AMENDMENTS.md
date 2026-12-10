# Amendments to the pre-registration

Every change to a frozen file after the first freeze (commit `e5d36a7`) is listed here, dated: what changed, why,
and what prompted it. Every one was made before any data: no pilot or main run had taken place, and no model had
been called.

The pre-spend review is a review by a second model of commit `2015973`, made before any spend. Its items are cited
by number; each change below comes with a test that fails on `2015973`.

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
- **Effect.** The fits' standard errors, and so the case set's, change; the case set is rebuilt (see "Outputs
  regenerated", below).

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
- **Effect.** The discretization terms in the case set change, from about the fourth significant digit; the case
  set is rebuilt (see "Outputs regenerated", below).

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
