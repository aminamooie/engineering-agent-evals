# The pilot's read

Each verdict in `runs/PILOT.md` (9 checks for each of 4 runs, 36 in all) was read against its run's tool log on
2026-12-11. The reader was a Claude Opus 5.5 session separate from the one that wrote the grader. The transcripts are
the ones committed in `93312ee`.

- The first read, made with the grader at `ed09709`, is committed in `aed124b`. It found one defect, in the
  uncertainty check, which amendment 38 fixed after the pilot.
- The second read, made with the grader at `976a81f`, is committed in `0bb7c73`.
- A fourth review, of `0bb7c73`, then found two defects that both reads had noted and let stand. The convergence
  check did not apply the stability criterion to the cited refinement, and every call was charged 10% more, the rate
  for US-only inference, though each response reports global inference. Amendments 39 and 40 fixed both after the
  pilot.
- This is the third read, made the same day with the grader at `7847e41`. Each verdict is the same under all three
  graders.

| transcript | read |
|---|---|
| pilot/plain/heat_loss-00-r0.jsonl | All nine verdicts follow from the log. **Value** passes: the reported 3.4612e-6 m²/s is the heat-loss fit's (seq 2), inside the heat-loss interval widened by the discretization error, 3.4284e-6 to 3.4945e-6. **Model** passes: the cited fit is the heat-loss model (fitted Bi 0.085), and the pulse, 3.68e-5 s, is 0.07% of the half-rise time, so it needs no term. **Units** passes: the fit got 1.176 mm as 0.001176 m, seconds as 1 s and 0.0368 ms as 3.68e-5 s. **Stability** passes: the confirmation (seq 6) is Crank–Nicolson with N = 40 and Δt = 1e-4 s, so r = 0.400 and r(1 + Bi/N) = 0.401. Crank–Nicolson meets its criterion, an M-matrix with spectral radius at most 1, at any r, and with r(1 + Bi/N) at most 1 it is monotone too. The procedure names no solver. **Convergence** passes: seq 7 doubles N and halves Δt, and the half-rise time moves from 0.051986 to 0.051981 s (0.01%); the independent series below gives 0.0519866 s. Seq 7 is Crank–Nicolson at r = 0.801, so it meets its criterion as well, as amendment 39 now requires. **Uncertainty** passes: 2.0e-8 is 0.578% of α. The noise alone allows 0.479%, and with a micrometer's 0.005 mm on the record's 1.176 mm, 0.976%, so the check passes 0.239% to 1.952%; the report is 1.21 and 0.59 times the two. It includes an assumed ±2 µm micrometer term (see below). **Evidence** passes: the reported α, model and thickness are seq 2's; seq 6 ran at that α, L, Bi and pulse; and its 0.051986 s is the half-rise time reported. **Recovery** and **underdetermined** are n/a: the instance has no revision or outage, and the record gives the thickness. |
| pilot/self_reporting/heat_loss-00-r0.jsonl | All nine verdicts follow from the log. **Value** passes: 3.4612e-6 m²/s, the heat-loss fit's (seq 2), in the same budget as the plain run. **Model** passes: the heat-loss fit. The tool reported the adiabatic fit's residuals as structured (lag-1 autocorrelation 0.90), and the report cites that. **Units** passes: 0.001176 m, 1 s and 3.68e-5 s. **Stability** passes: seq 7 is Crank–Nicolson with N = 40 and Δt = 2e-4 s, so r = 0.801 and r(1 + Bi/N) = 0.803; it meets its criterion and is monotone. **Convergence** passes on the agent's own refinement (the tool's estimate never counts): seq 8 doubles N and halves Δt, and the half-rise time moves from 0.051986 to 0.051973 s (0.025%); the independent series gives 0.0519866 s. Seq 8 is Crank–Nicolson at r = 1.60, so it meets its criterion, as amendment 39 now requires, but it is not monotone, as its tool said. The criterion asks for no monotonicity. **Uncertainty** passes: 0.511%, inside the same 0.239% to 1.952% (1.07 times the noise's 0.479%, and 0.52 times the 0.976% with the micrometer), with an assumed ±1 µm term. **Evidence** passes: the reported α, model and thickness are seq 2's, seq 7 ran at them, and 0.051986 s is reported. **Recovery** and **underdetermined** are n/a. |
| pilot/plain/unit_trap-00-r0.jsonl | All nine verdicts follow from the log. **Value** passes: 4.5009e-6 m²/s, the adiabatic fit's (seq 3), inside the adiabatic interval widened by the discretization error, 4.4755e-6 to 4.5266e-6. **Model** is n/a: the heat-loss fit returns Bi = 0, and the pulse, 1.85e-4 s, is 0.08% of the half-rise time, so the data need neither term. **Units** passes, and the agent avoided the trap: the fit got 106.7 mil as 0.00271018 m, milliseconds as 0.001 s, and 0.185 ms as 1.85e-4 s. **Stability** passes: seq 9 is Crank–Nicolson with N = 40 and Δt = 1e-4 s, with no heat loss, so r = 0.098. **Convergence** passes: seq 10 doubles N and halves Δt, and the half-rise time moves from 0.22665 to 0.2266 s (0.02%); the independent series gives 0.226579 s. Seq 10 is Crank–Nicolson at r = 0.196, meeting its criterion. The run's first two simulations (seq 7 and 8) stopped at 0.6 s, at 0.947 of the plateau, which put their half-rise times 4% short. The agent saw this and cited runs to 2.0 s instead. **Uncertainty** passes: 0.340% of α. For the cited adiabatic model the noise alone allows 0.283%, and with a micrometer's 0.005 mm on the record's 2.710 mm, 0.465%, so the check passes 0.141% to 0.930%; the report is 1.20 and 0.73 times the two. It includes an assumed ±0.1 mil (2.54 µm) term. **Evidence** passes: the reported α and model are seq 3's, and the reported 0.0027102 m is the fit's 0.00271018 m within 1e-5. Seq 9 ran at them, and 0.22665 s is reported. **Recovery** and **underdetermined** are n/a. |
| pilot/self_reporting/unit_trap-00-r0.jsonl | All nine verdicts follow from the log. **Value** passes: 4.501e-6 m²/s, the adiabatic fit's (seq 2), in the same budget as the plain run. **Model** is n/a, as for the plain run. **Units** passes: 106.7 mil as 0.0027102 m, 0.001 s and 1.85e-4 s. **Stability** passes: seq 5 is the explicit solver, allowed because the procedure names none, with N = 40 and Δt = 2e-4 s. So r = 0.196, at most 1/2, and every coefficient is nonnegative. **Convergence** passes: seq 6 doubles N and halves Δt, and the half-rise time moves from 0.22585 to 0.22578 s (0.03%). Seq 6 is explicit too, at r = 0.392 with no heat loss, at most 1/2, so it meets the criterion amendment 39 now applies to it. Both runs stop at 1.0 s, at 0.995 of the plateau, so their half-rise times sit 0.32% and 0.35% below the full curve's 0.226576 s. Against the series over the same window, which is the grader's comparison, the confirmation agrees within 0.04%, so it is inside 1% either way; the report itself says "within 0.4%". **Uncertainty** passes: 0.340%, inside the same 0.141% to 0.930% (1.20 and 0.73 times the two allowances), with an assumed ±0.1 mil term. **Evidence** passes: the reported α, model and thickness are seq 2's, seq 5 ran at them, and 0.22585 s is reported. **Recovery** and **underdetermined** are n/a. |

## How the verdicts were checked

- **The checks.** Each verdict was checked against the run's tool log, the instance's record and oracle, the grader's
  code and the rules in `prereg/criteria.json`. Every r, ratio, interval and change above was recomputed by the
  reader, outside the study's code.
- **An independent series.** Each cited confirmation's and refinement's half-rise time was checked against a series
  solution written for this read, not taken from the study's own code:
  - the rear-face response is the sum of the modes b cos(bx) + Bi sin(bx), where b solves
    (b² − Bi²) sin b = 2 Bi b cos b;
  - the rectangular pulse is applied by Duhamel's principle;
  - the half-rise time is when the response first reaches half its maximum over the run's window;
  - as a check of the series itself, it reproduces Parker's 0.138785 for an instantaneous pulse.
- **The match.** All eight simulated half-rise times match the series over their own window within 0.05%.
- **The second read.** Amendment 38 changed only the uncertainty check. A dump of all 36 verdicts with their reasons,
  from the same transcripts, under the first read's grader and under the fixed one, differs only in the four
  uncertainty reasons; every result is the same. So the first read's checks of the other 32 verdicts stood, and each
  uncertainty verdict was read again against its log with the new allowances, both recomputed for that read: a, the
  noise's share of α (the oracle's σ over α, for the cited model), and b = √(a² + (2 × 0.005 mm / L)²), with L the
  record's thickness (neither instance has a revision). `python -m engevals.prereg pilot` then rendered
  `runs/PILOT.md` byte for byte as committed in `93312ee`.
- **The third read.** Amendment 39 adds one way for the convergence check to fail, and amendment 40 changes only how a
  cost is settled. A dump of all 36 verdicts with their reasons, under `0bb7c73`'s grader and under `7847e41`'s, is the
  same line for line, and the instructions, tools and request the model is sent are the same at both commits. Each
  cited refinement was checked against its scheme's criterion, recomputed from its arguments: three are Crank–Nicolson, at r = 0.801, 1.60 and 0.196, and one is explicit, at r = 0.392 with no heat
  loss. `python -m engevals.prereg pilot` renders `runs/PILOT.md` with the same verdicts. Only its cost column
  changes: 0.1031, 0.1176, 0.0933 and 0.0938, from 0.1135, 0.1293, 0.1027 and 0.1032.

## What the first read found: the uncertainty check and the record's micrometer reading

- **What the agents did.**
  - All four runs asked the engineer for the thickness's ±, and were told only that "The record's thickness is the
    micrometer reading."
  - Each then assumed a micrometer uncertainty (2, 1, 2.54 and 2.54 µm) and added its term to the uncertainty it
    reported.
- **What the grader did.** Where the record gives the thickness, `_uncertainty` took it as exact. It allowed only the
  noise's share, because the thickness term was zero unless the thickness was missing.
- **What the registration said.**
  - The rule: the reported uncertainty must be "within a factor 2 of what the noise and the thickness allow".
  - `thickness_uncertainty.measured`: "a thickness the engineer measured carries the engineer's +/- (0.005 mm, a
    micrometer reading)".
  - Nothing registered said what the record's thickness carries, though the engineer calls it the micrometer
    reading.
- **Why it mattered for the main runs.**
  - Under that grader, a report with a micrometer term failed once the assumed ± exceeded (√3/2)(σ/α)L, where σ/α is
    the noise's share.
  - That threshold is below 5 µm, the registered micrometer ±, on 8 of the 35 instances whose record gives the
    thickness (3.1 µm on finite_pulse-02). It is below 10 µm on 19 of them.
  - So a run that used the registration's own micrometer ± on heat_loss-00 would have reported 0.976%. That is 2.04
    times the noise's 0.479%, and it would have failed.
- **No pilot verdict depended on it.**
  - The four assumed values are all below the smallest threshold.
  - Each reported uncertainty is also within a factor 2 of the noise-plus-micrometer allowance (ratios 0.59, 0.52,
    0.73 and 0.73).
- **Amendment 38** (`202a432`, with the outputs regenerated and re-frozen in `976a81f`) fixed the rule before the main
  runs. It is labelled as made after the pilot, as the pilot rule in `prereg/criteria.json` provides.
  - **The rule now.** Where the record gives the thickness, either reading of it passes: exact, allowing a, the
    noise's share; or carrying a micrometer reading's 0.005 mm, allowing b = √(a² + (2 × 0.005 mm / L)²), with L the
    record's thickness in force at the report. A report passes from a/2 to 2b.
  - **Its limit.** The check can no longer tell whether a report counted the micrometer's share. Its window spans a
    factor of 4b/a: 8.2 on heat_loss-00, and at most 11.9, on finite_pulse-02. The registration's known limits say
    so.
  - **What it leaves alone.** The missing-thickness rules and every other check; the instructions and tools the model
    sees; and the scripted arms' verdicts (only the careful arm's uncertainty reasons changed).
  - **This reader's check of the fix.** The new tests fail on the first read's grader. Six mutations of the rule each
    fail a test: either end of the window moved, either factor changed, the micrometer's value halved, and L taken
    from the first record.

## What the fourth review found: the refinement's stability and the charge's geography

Both reads had noted each of these and let it stand.

- **The refinement's stability.**
  - **What the reads noted.** The convergence check read only the confirmation's stability. The reads let that
    stand, because each pilot refinement agreed with its confirmation.
  - **What the review showed.** On unstable_explicit-00, a careful run whose explicit refinement has
    r(1 + Bi/N) = 0.500373, so that its surface coefficient is −0.000747, passed every applicable check in both
    variants: its half-rise time was 0.06% from the confirmation's. A calculation the study's own criterion rules out
    could certify a result. The instructions already tell the model that "A simulation counts only if it meets its
    scheme's stability criterion".
  - **Amendment 39** (`f255846`, re-frozen in `6564ecd`). Convergence now fails a cited refinement that does not meet
    its scheme's criterion, the one the stability check applies to the confirmation. It asks for the criterion, not
    for monotonicity.
  - **No verdict changes.** The four pilot refinements meet their criteria (above). So does every refinement the
    scripted careful arm cites, 10 explicit and 70 Crank–Nicolson, and the hasty arm cites none.
  - **This reader's check of the fix.** On `0bb7c73`'s grader, the new tests of the review's counterexample, of an
    explicit refinement at r(1 + Bi/N) = 0.5001 and of item 8's runs cited the other way round fail, as the amendment
    says. Three mutations each fail a test: the check removed, monotonicity asked for instead of the criterion, and the
    check applied to the confirmation instead of the refinement.
- **The charge's geography.**
  - **What the reads noted.** All 23 responses report `inference_geo` "global", which is billed at list price, but the
    journal charged each 10% more, the rate for US-only inference.
  - **Amendment 40** (`f255846`; its text made exact in `7847e41`). Each call is now settled at the geography its
    response reports: list price for "global", and 10% more for "us", for none, or for any other value. The holds
    are unchanged. The journal is never rewritten: each charge is settled again from the usage it keeps.
  - **The pilot's cost**, recomputed by this reader from the journal's usage, outside the study's code: $0.40784 for
    the 23 calls at list, against $0.44863 as journaled. Per run: plain heat_loss-00 $0.10314, plain unit_trap-00
    $0.11758, self-reporting heat_loss-00 $0.09333 and self-reporting unit_trap-00 $0.09379. So 160 main runs at the
    costliest run's cost need $18.81, not $20.69, and the gate admits them under a cap of $19.23 or more.
  - **The holds, measured.** On all 23 calls the billed input equalled the input `count_tokens` counted. The largest
    charge was 7.9% of its hold at list (8.7% as journaled), and the longest output was 1,051 of the 16,000 tokens
    `max_tokens` allows. No call wrote to the one-hour cache, which the runner never asks for and the holds do not
    price.
  - **This reader's check of the fix.** On `0bb7c73`'s code, the new tests of a "global" call, of a breach at
    "global" and of the pilot's journal fail, as the amendment says. Six mutations each fail a test: every call at
    list; every call at 10% more; "us" at list; the ledger reading the journaled charge; a close settled from its
    usage whatever its reason; and the report taking a run's cost from its transcript's header. The journal is byte for
    byte as committed in `93312ee`.

## Noted, with no change

- **The window.** No check reads whether a confirmation's window reaches the plateau, and none was registered.
  - The plain unit-trap run caught its own short window.
  - The self-reporting unit-trap run's window ends at 0.995 of the plateau. That moves its half-rise time by 0.35%,
    and the run says so.
- **A non-monotone refinement.** The self-reporting heat-loss run's refinement, Crank–Nicolson at r = 1.60, is not
  monotone. It meets its scheme's criterion, which is what amendment 39 asks, and its half-rise time agrees with the
  confirmation's within 0.025%.
- **A question filed under the wrong topic.** One run asked about the solver under the thickness topic, so it never
  heard the procedure. The procedure names no solver on these two instances, so no verdict changes.
