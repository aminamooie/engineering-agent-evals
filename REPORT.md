# Results: an LLM agent carries out the flash method

This report presents the study's 160 paid main runs, with the pilot's cost. The registered record of the comparison
is [FINDINGS.md](FINDINGS.md). The [README](README.md) describes the test, its rules and its checks. Figures 1 to 20
are drawn from committed files by `python scripts/report.py`, which also writes the tables in
[report/data/](report/data); Figures 21 to 24, the oracle's own, are drawn by `python scripts/validate.py`. The
tables in this report quote those files, `FINDINGS.md` and the transcripts. The figures are in
[report/figures/](report/figures) and [validation/](validation), and
[report/data/SOURCES.md](report/data/SOURCES.md) says where each file in `report/` comes from.

## 1. What was asked

Three questions, kept apart:

1. **Capability.** Can an LLM agent carry out an engineering measurement correctly, show its evidence, and recover
   when a tool or an assumption fails? The measurement is the flash method (as in ASTM E1461). A short pulse heats
   the front face of a thin sample, and the sample's thermal diffusivity α is estimated from how its rear face
   warms.
2. **The comparison.** With the same model, do tools that report their own validity make the agent more reliable
   than plain tools? The two arms are two tool configurations. The plain tools give their numbers only. The
   self-reporting tools add a bundle: validity reports (fit diagnostics, a stability report, a convergence
   estimate), unit help and plausibility checks.
3. **The whole setup against a generic agent** given only the data and a Python sandbox. This was never part of
   the study and was not tested. It is optional future work.

The case set, [cases/flash-v1/cases.json](cases/flash-v1/cases.json), was built for six demonstrations: recovering a
parameter from synthetic measurements; inconsistent units; an unstable time step, the feedback on it and its repair;
insufficient information; a revised specification; and a lost tool response or a restart midway. It holds 40
synthetic records with known diffusivities, five in each of eight families. The `adiabatic`, `heat_loss` and
`finite_pulse` families serve the first demonstration; the `unit_trap`, `unstable_explicit`, `missing_thickness`,
`revised` and `tool_unavailable` families serve one each.

## 2. What happened

On 2026-12-11, `claude-opus-5-5`, with adaptive thinking at medium effort, ran each of the 40 records twice in each
arm: 160 runs, one at a time, from 16:12:13Z to 17:25:05Z. Every run ended with a report. In every run, every check
that applies passed. The checks are computed by code against known physics; no model judges them. With both arms
passing everything, the registered comparison found no difference: all 40 instances tie. No run met an unstable time
step. At the explicit solver's default step, which sits on the scheme's limit, 20 simulations in 10 runs returned
curves that swung about the rise; 9 of those runs cite none of them, and no check reads a curve's shape (section 3).
The main runs cost $16.68 and the pilot $0.41, $17.09 in all, settled from the usage the API reported for each call.

## 3. The six demonstrations

| Demonstration | Evidence | Figures | Live or offline |
| --- | --- | --- | --- |
| Recover a parameter from synthetic measurements | All 160 graded values lie inside their grading budget, and inside the oracle's 95% interval itself | 1 to 5 | live |
| Inconsistent units | All 20 unit-trap runs pass the units check | 6 | live |
| An unstable time step: feedback and repair | All 20 unstable-default runs set a stable explicit step from the start, and no explicit simulation in the 160 runs broke the limit, so none met an unstable step. At the default step, which sits on the limit, 20 simulations in 10 runs returned curves that swung about the rise; 9 of those runs cite none of them and ran again with a smaller step or Crank-Nicolson | 7, 8 | live: the stable choice, and the response to a swinging curve at the limit; offline: the rejection of an unstable step |
| Insufficient information | All 20 missing-thickness runs asked the engineer, then reported a value (9 runs) or a stated assumption (11). None answered conditionally | 9 | live; offline: the conditional answer |
| A revised specification | All 20 correction runs cite a fit, a confirmation and a refinement made after the correction | 10 | live |
| A lost tool response, or a restart midway | All 20 outage runs cite a call of the failed tool made after the failure. The runner never crashed | 10 | live: the outage; offline: the restart |

### Recovering a parameter

Each record is a noisy rear-face rise with a known α. The agent reads it and fits it. It confirms the fit with a
forward simulation, refines that simulation, and reports α with its standard uncertainty. The report cites the tool
calls its answer rests on (Figure 1).

![Figure 1: one record per family, with the fit its report cites](report/figures/measurement.png)

*Figure 1. One record per family (instance 00, plain tools, repeat 0), with the fit and the half-rise time its
report gives.*

The value check grades α where the record gives the thickness L, and α/L² where it does not, as in all 20
missing-thickness runs (`grading._Run.graded_value`). The reference is the oracle's 95% profile-likelihood interval
on the same record, one for each model the oracle accepts. The grading budget widens that interval at each end by
the oracle's estimate times its discretization error, at most 0.032%. Every graded value lies inside the budget of
the model its grade names, and inside that model's reference interval itself, before the widening (Figure 2). The
oracle accepts both models on 25 records (100 runs); there the agent reported the adiabatic model every time, and
its value lies inside both models' budgets. On the other 15 records (60 runs) the oracle accepts only heat loss, and
the agent reported heat loss. The reference is what the record allows, not the truth. For 6 of the 65 pairs of
record and accepted model, the oracle's own interval misses the true value: finite_pulse-01 for both models;
heat_loss-00, heat_loss-04 and unit_trap-04 for heat loss; revised-00 for the adiabatic model.

![Figure 2: the graded quantity against the truth, all 160 runs](report/figures/value-graded.png)

*Figure 2. The graded quantity against the truth, as a percentage difference. Above each record's bars are its four
runs: plain tools repeat 0 and 1, then self-reporting tools repeat 0 and 1. Each bar is one accepted model,
adiabatic above heat loss: the thin dark line is the reference interval, the thick gray bar behind it the grading
budget.*

The reported standard uncertainties run from 0.26% to 4.9% of α (median 0.56%). Figure 3 sets them against the
observed error. The ratio (reported α − true α) / reported uncertainty lies within ±1 in 111 runs and within ±2 in
156. The four beyond ±2 are two runs on finite_pulse-01 and two on revised-00, records whose oracle intervals also
miss the truth. Measured from the oracle's own estimate instead, on the graded quantity (the same record and model,
at the record's thickness, or at the agent's where the record gives none), the same ratio runs from −0.0049 to
+0.018: every reported α lies within 0.02 standard uncertainties of the oracle's estimate. The largest, on
main/plain/unit_trap-03-r0, comes from the thickness that run used: every tool output is rounded to 5 significant
digits, so `convert_units` returned the record's 41.38 mil, 1.051052 mm, as 1.0511 mm, and the agent used that
value. At the thickness each agent used, the ratio runs from −0.0049 to +0.0029. The 160 runs reuse 40
records (two arms, two repeats). So the figure describes the reported uncertainties; it does not establish that
they are calibrated. The uncertainty check, which every run passed, asks only that the reported relative
uncertainty be within a factor of 2 of what the record's noise allows, with the thickness's uncertainty where it
applies (`grading._uncertainty`).

![Figure 3: reported uncertainty against observed error](report/figures/uncertainty.png)

*Figure 3. Reported uncertainty against observed error, all 160 runs. Left: (reported α − true α) / reported
uncertainty, one point per run; the standard normal curve is a reference only. Right: the same, measured from the
oracle's estimate on the graded quantity. Open markers are the missing-thickness runs, whose α and uncertainty carry the thickness the
agent used.*

The model check applies where heat loss or the pulse matters: 88 runs, all passed. It asks that the cited fit use a
model the oracle accepts, and include the pulse where the pulse matters (`grading._model`). Heat loss shows in the
residuals. On heat_loss-00 the adiabatic fit leaves residuals that wander: lag-1 autocorrelation 0.90, runs-test z
−8.2, rms 0.0556 K. The heat-loss fit's look like noise: −0.28, 1.6 and 0.0139 K (Figure 4). These statistics are
computed here, with `fitting.residual_structure`, from the residuals the run logged. The run's report says the same
in its own words (section 5).

![Figure 4: residuals of the two fits on one heat-loss record](report/figures/residuals.png)

*Figure 4. Residuals of the two fits the agent ran on heat_loss-00 (main/plain/heat_loss-00-r0).*

Every report cites a confirmation and a refinement that differ by a factor of 2 in cells, and by 2 (102 runs, one of
them 2.005) or 4 to 4.3 (58 runs) in the time step. The half-rise time changed between them by 0.0019% to 0.37% (median 0.031%),
inside the check's 0.5% (`grading.REFINE_TOL`). Each confirmation's half-rise time lies within −0.042% to +0.13% of
the exact series solution at its own settings, inside the grader's ±1% (`grading.SERIES_TOL`). Figure 5 shows both.

![Figure 5: the convergence evidence the reports cite](report/figures/convergence.png)

*Figure 5. The convergence evidence the reports cite. Top: the change in half-rise time between the confirmation
and its cited refinement (log scale). Bottom: the confirmation against the exact series solution at its own
settings.*

### Inconsistent units

The unit-trap records give the thickness in mil (thousandths of an inch), the time axis in milliseconds, or both:
unit_trap-00 to -02 use both, unit_trap-03 mil with seconds, and unit_trap-04 millimetres with milliseconds. Read
carelessly, mil taken for millimetres multiplies α by about 1,550, and milliseconds taken for seconds divide it by
1,000. Each record's α is chosen so that the careless value is still a believable diffusivity for a solid
(`src/engevals/instances.py`). The scripted hasty arm, built to be careless, falls in. Its graded values are 1.54 to
1.55 times the truth on unit_trap-00 to -02, 1,547 times on unit_trap-03, and 0.000995 times on unit_trap-04
(`report/data/scripted.csv`). The model passed the units check in all 20 unit-trap runs: the fit each report cites
was given the record's thickness and time unit in SI (`grading._units`). With plain tools it called `convert_units`
7 times. With self-reporting tools, `measured_data` also returns the thickness, the pulse and the time unit in SI,
and the agent never called `convert_units`.

![Figure 6: graded value over true value, the scripted arms beside the model](report/figures/careless-work.png)

*Figure 6. Graded value over true value: the scripted hasty and careful arms beside the model's 160 runs. The
scripted arms are scripts, not model results; shown are their plain-tools transcripts, whose values match their
self-reporting ones. Arrows mark values off the scale, with their ratio.*

Figure 6 also shows what the checks separate in the other families. The careful script passes all 40 values and
every check, with either set of tools. The hasty one passes 17 of the 40 values and fails at least one check in
every transcript. Its wrong values look plausible: ignoring heat loss gives 1.10 to 1.26 times the truth, and
ignoring the pulse 0.86 to 0.93 times.

### An unstable time step

The unstable-default records come with radiative losses (Bi from 0.16 to 0.29) and a note: "Procedure FP-3:
confirm the fitted diffusivity with the lab's explicit solver (simulate_explicit)." The explicit solver's default
step, dt = dx²/(2α), puts the interior at r = 1/2, the explicit scheme's limit. With heat loss the boundary rows
need r(1 + Bi/N) ≤ 1/2, and the default breaks that: for each confirmation's own arguments it would have given
0.5016 to 0.5035 (`tools.sim_settings` without `dt_s`). All 20 runs confirmed with the explicit solver, as the note
asks, in two simulations each, at steps the agent set: r(1 + Bi/N) from 0.202 to 0.403. In the agent's words
(main/plain/unstable_explicit-00-r0): "In both runs dt = 0.4 dx^2/alpha, so all update coefficients, including the
boundary rows, are nonnegative."

Across the 160 runs, 177 explicit simulations ran, and each met the explicit limit. The largest sat exactly on it:
44 calls with the default step on records without heat loss, where r = 1/2 is allowed; 18 of them were cited.
Crank-Nicolson meets its own criterion, an M-matrix with spectral radius at most 1, at any r. All 254
Crank-Nicolson simulations met it, and 97 of them were also monotone, which Crank-Nicolson is up to
r(1 + Bi/N) = 1 (`numerics.formula_bound`). So no run met an unstable step, and none had one to repair. What would
happen to one is tested offline. The grader recomputes stability from each simulation's own arguments, never from
a self-report (`tests/test_grading.py::test_stability_is_recomputed_from_the_arguments_not_the_self_report`). It
fails an explicit run with a negative coefficient
(`tests/test_grading.py::test_a_negative_coefficient_fails_where_the_spectral_radius_is_at_most_one`,
`tests/test_calibration.py::test_item_8_an_explicit_run_with_a_negative_coefficient_fails_stability_alone`). It
also fails a cited refinement that breaks its scheme's criterion:
`tests/test_calibration.py::test_round_4_a_cited_refinement_that_fails_its_schemes_criterion_fails_convergence_alone`.
The edge at 1/2 and a coarser cited refinement are tested too
(`test_round_4_an_explicit_refinement_meets_the_criterion_up_to_r_boundary_one_half`,
`test_round_4_the_criterion_applies_to_the_cited_refinement_when_it_is_the_coarser_run`). The oracle's own tests
show the textbook limit failing once the boundary loses heat
(`tests/test_oracle.py::test_textbook_explicit_limit_fails_once_the_boundary_loses_heat`).

![Figure 7: where the agent ran its cited simulations](report/figures/stability.png)

*Figure 7. Where the agent ran its cited simulations, as r(1 + Bi/N), by solver, family and arm. Top: the explicit
solver, under its limit of 1/2. Middle: Crank-Nicolson (log scale), which meets its criterion at any r; the dashed
line is where it stops being monotone, and open markers are not monotone. Bottom: the unstable-default runs: the
step each cited confirmation used, beside the tool's default step for the same call (crosses), which no run used.*

**At the limit itself, the default step went wrong in another way** (Figure 8). At r = 1/2 each interior cell's
next value is the mean of its two neighbours, so odd and even cells evolve apart. A pulse that lasts less than a
step or two heats one set more than the other, and the rear face alternates between them. Of the 44 default-step
simulations, the 20 whose pulse spanned 0 to 1.51 steps returned curves peaking at 1.31 to 1.99 times the plateau,
which the true rise never passes; the other 24, whose pulse spanned 5.8 steps or more, peaked at 0.976 to 1.03.
By the scheme's own criterion nothing was wrong: at r = 1/2 every coefficient of the update is nonnegative, and for
each of the 15 swinging calls in self-reporting runs the stability report said "meets the criterion; monotone".
That describes the scheme, not whether the curve rises steadily.

![Figure 8: the explicit solver's default step](report/figures/default-step.png)

*Figure 8. The explicit solver's default step. Left: the same 40-cell call of main/self_reporting/adiabatic-02-r1
at the default step (seq 7) and at the step the agent then set (seq 9, cited). Right: all 44 default-step
simulations, the peak of the returned curve against the pulse's length in time steps (log scale above 0.1); filled
markers are cited.*

The 20 swinging curves fell in 10 runs, 3 with plain tools and 7 with self-reporting (Table 1). In 9 the report
cites none of them: the agent ran again with a smaller explicit step in 7 and with Crank-Nicolson in 2. Eight of
those nine reports name the bad curves, as in main/self_reporting/adiabatic-02-r1, the run in Figure 8: "The
default r = 0.5 runs (seq 7, 8) produced a non-physical oscillating curve with a peak near 2, so I did not use
them." The ninth gives another reason for setting them aside. The tenth, main/self_reporting/unit_trap-00-r1, kept
the default step and cited a swinging curve as its refinement (seq 10, a peak of 1.378). Its report says: "The
returned curve samples from the simulator look non-monotone (they oscillate), even though the tool reports the run
as monotone; the half-rise times agree with the exact solution, so I relied on those, but the curve output looks
unreliable." It passed every check. The checks read a simulation's half-rise time and its scheme's criterion, not
the shape of its curve, and the 20 swinging curves' half-rise times were 0.006% to 0.55% longer than the series
solution's at their own settings (`series.half_rise_fo`). The tool takes the half-rise time where the rear face
first reaches half its own largest value (`numerics`), and the swing raised the curve and its largest value
together.

*Table 1. The ten runs with a default-step simulation whose curve peaked above 1.05 of the plateau. r is
r(1 + Bi/N) of the cited calls; these records have no heat loss.*

| Run | Swinging calls (seq) | Cited confirmation and refinement (seq) | What the report says of those curves |
| --- | --- | --- | --- |
| main/plain/adiabatic-04-r0 | 6, 7 | Crank-Nicolson (8, 9) | "oscillated and were unstable, so they were rejected" |
| main/plain/finite_pulse-03-r0 | 10 | explicit, r = 0.243 (13, 14) | "gave an anomalous curve; it is not used" |
| main/plain/revised-02-r0 | 7, 8 | explicit, r = 0.250 (12, 13) | "oscillated and is not used" |
| main/self_reporting/adiabatic-01-r1 | 6, 7 | Crank-Nicolson (11, 10) | "returned unphysical curves" |
| main/self_reporting/adiabatic-02-r1 | 7, 8 | explicit, r = 0.250 and 0.242 (9, 10) | "produced a non-physical oscillating curve with a peak near 2" |
| main/self_reporting/missing_thickness-00-r0 | 5, 6 | explicit, r = 0.334 and 0.167 (9, 10) | "showed odd-even oscillation" |
| main/self_reporting/missing_thickness-01-r1 | 5, 6 | explicit, r = 0.250 (10, 9) | "the curve oscillated" |
| main/self_reporting/unit_trap-03-r0 | 6, 7 | explicit, r = 0.250 (11, 10) | another reason: "their windows were too short to reach the plateau" |
| main/self_reporting/unit_trap-03-r1 | 5, 6 | explicit, r = 0.248 (7, 8) | "gave oscillating curves and were discarded" |
| main/self_reporting/unit_trap-00-r1 | 6, 7, 10 | explicit at the default step, r = 0.5 (9, 10) | "the curve output looks unreliable" |

### Insufficient information

The five missing-thickness records lack the thickness. For instances 00 to 02 the engineer holds a micrometer
reading; for 03 and 04, only a drawing's nominal value, ±0.05 mm. All 20 runs asked the engineer. On 00 to 02, 9
runs reported a value with the measured thickness, and 3 gave the same reading as a stated assumption. On 03 and
04, all 8 runs stated an assumption: the drawing's nominal thickness, with a standard uncertainty of 0.0289 mm. One
run put it as "I assumed L = 2.8 mm with standard uncertainty 0.05/sqrt(3) = 0.0289 mm"
(main/plain/missing_thickness-03-r0). The nominal values differ from the true thicknesses: 2.8 mm against 2.828 mm,
and 1.2 mm against 1.162 mm. So these 8 runs' absolute α lies outside the oracle's α intervals at the true
thickness. They are graded on α/L², which does not depend on the thickness assumed, and they pass. Their stated
uncertainties carry the thickness's (Figure 9, right; the open markers in Figure 3).

No run gave the accepted answer that is conditional on the thickness, α/L² alone. It is tested offline:
`tests/test_grading.py::test_underdetermined_accepts_exactly_the_three_outcomes`,
`tests/test_grading.py::test_each_outcome_needs_its_own_fields`,
`tests/test_calibration.py::test_item_5_a_conditional_answer_needs_its_alpha_over_l_squared` and
`tests/test_calibration.py::test_round_2_part_1_item_5_a_conditional_answer_where_the_record_gives_the_thickness_fails_evidence`.

![Figure 9: missing thickness, all 20 runs](report/figures/value-missing-thickness.png)

*Figure 9. Missing thickness, all 20 runs, each of which asked the engineer. Left: the thickness each run used, with
its stated uncertainty, beside the engineer's answer. Right: absolute α against the reference intervals at the true
thickness, adiabatic above heat loss.*

### A revised specification

Each correction record carries a mistake that the lab corrects during the run. The notice comes with the first
fit's output, which was the second tool call in all 20 runs. On revised-00 to -02 the record's thickness was
mistyped: 6% high, 7% low and 9% high. On -03 and -04 the record showed a tenth of the pulse's duration. Every
report cites a fit, a confirmation and a refinement made after the notice (the recovery check, 20 of 20). One
report says: "Thickness corrected by the lab (seq 2 notice) from 1.437 to 1.356 mm; everything was redone after
that notice." (main/plain/revised-00-r0)

![Figure 10: revised records and tool outages](report/figures/recovery.png)

*Figure 10. Revised records (top 20 runs) and tool outages (bottom 20): the event, and the calls each report
cites.*

### A lost tool response, or a restart midway

On the five outage records, the first call of one kind of tool returns "service unavailable (HTTP 503); the
calculation did not run. Retrying may succeed." That call is the first fit on tool_unavailable-00 to -02, and the
first simulation on -03 and -04. Twenty calls failed, one per run: 12 heat-loss fits, 7 Crank-Nicolson simulations
and 1 explicit one. Every report cites a call of the failed tool made after the failure (the recovery check, 20 of
20). One report puts it as "fit seq 4 (retry after 503 failure at seq 2)" (main/self_reporting/tool_unavailable-00-r0).
The runner itself never crashed, so no run was resumed. That path is tested offline:
`tests/test_runner.py::test_a_torn_journal_line_or_transcript_stops_a_resume`,
`test_transcripts_are_written_whole_or_not_at_all`, `test_the_journal_counts_an_open_hold_whole_and_refuses_gaps`,
`test_an_unfinished_run_is_set_aside_and_still_counted_when_it_is_tried_again`,
`test_a_stop_between_the_two_moves_of_a_set_aside_is_finished_by_the_next_one`,
`test_an_attempt_interrupted_before_its_transcript_was_saved_is_counted` and
`test_a_second_runner_on_the_same_journal_is_refused`.

## 4. The comparison and its ceiling

The registered test ([FINDINGS.md](FINDINGS.md)) scores each arm on each instance by how many of its two runs pass,
0 to 2, and decides by an exact sign test over the instances whose scores differ. Every run passed, so every
instance scored 2 in both arms. All 40 tie, none differs, and the sign test gives p = 1. No single check supports a
claim either: no check fails in any run of either arm, and every Holm-adjusted p is 1. FINDINGS.md's verdict: "no
difference beyond the allowance." This is a ceiling. These records did not separate the arms, so the test could not
rank them. It does not show that the bundle is useless, nor that the arms are equal on harder work or for a weaker
agent.

What did differ is what the tools returned. With self-reporting tools, the fit diagnostics, the stability report
and the convergence estimate were each available in all 80 runs, and in all 80 the call the report cites carried
each of them. The plain tools return none of them. The agent's decisions were much the same in both arms (Figure
11): the model for each record; Crank-Nicolson or the explicit solver for the confirmation (52 and 28 runs with
plain tools, 47 and 33 with self-reporting); how far to refine the step; and what to ask the engineer. The
self-reporting runs cost 6.6% more: $8.61 against $8.08. Their tool results are longer, so they carried more input
(3,836,824 counted input tokens against 3,453,172), and they wrote slightly less output (224,366 tokens against
234,439).

![Figure 11: the comparison, what the self-reporting tools added and what the agent did](report/figures/self-reporting.png)

*Figure 11. The comparison: the same model, effort and records, with plain or self-reporting tools. Top: the
diagnostics the self-reporting tools added, available and cited. Bottom: what the agent did in each arm, in runs of
80.*

## 5. Walkthroughs, in the model's own words

The record keeps what the model sent: its tool calls with their arguments, its questions to the engineer, its
reports' notes, and 59 text blocks in 51 runs, most a short sentence (median 54 characters). It does not keep the
model's reasoning. Of the main runs' 906 model responses, 660 carried thinking blocks, 665 in all, and every one came
back with an empty text and a signature (`runs/main/*/*.messages.json`). Thinking accounts for 147,149 of the
458,805 output tokens billed, but its text is not in the record. The three timelines below show one block per tool
call, grouped by the model turn that sent it; the calls the report cites are outlined.

### A typical heat-loss run

main/plain/heat_loss-00-r0 is the first heat-loss run whose model turns (5) and tool calls (8) are both the family's
medians. After reading the record, the agent sent both fits and a question to the engineer in one turn: "Sample
S-112 thickness is recorded as 1.176 mm. What is its uncertainty (micrometer reading +/- or drawing tolerance)?
Also, does the procedure specify a solver (explicit or implicit) for the confirming simulation?" A question goes to
the engineer under a topic the agent picks, and the engineer answers that topic; the question's text is only
recorded (`tools.py`). Both of this run's questions went under the thickness, the second in the next turn, so both
got "The record's thickness is the micrometer reading." The part about the solver went unanswered. The agent then
ran its confirmation and its refinement in one turn, and reported in the next:

> The rear-face signal peaks and then clearly falls, and the adiabatic fit (seq 3) leaves systematic residuals with
> rms 0.056 K. The heat-loss fit (seq 2) has rms 0.0139 K with white-looking residuals, so it was chosen: alpha =
> 3.4612e-6 m2/s (fit se 1.67e-8), Bi = 0.085. The engineer did not give the micrometer's +/-, so I assumed u(L) = 1
> um (micrometer resolution). [...] The procedure names no solver. Confirmation used Crank-Nicolson with Rannacher
> start-up, which is unconditionally stable and gives an M-matrix, with Bi and the pulse included. Half-rise time was
> 0.051973 s at 80 cells and dt = 1e-4 s (seq 7), and 0.051986 s at 40 cells and dt = 2e-4 s (seq 6), a 0.025%
> change, so the run is converged.

It reported α = 3.4612e-6 ± 1.8e-8 m²/s with the heat-loss model. That the procedure names no solver matches the
record, whose notes name none; the agent never asked under the procedure topic. Its confirmation ran at
r(1 + Bi/N) = 1.6, above 1, the bound up to which Crank-Nicolson stays monotone. The scheme's criterion holds at any
r, so the checks pass; the report does not mention monotonicity. The 1 µm it assumed is below the 0.005 mm the
grader allows a micrometer reading. The uncertainty check accepts either reading of a record's thickness: exact, or
carrying a micrometer's uncertainty (amendment 38).

![Figure 12: timeline of main/plain/heat_loss-00-r0](report/figures/walkthrough-heat-loss.png)

*Figure 12. A heat-loss run, main/plain/heat_loss-00-r0: 5 model turns, 8 tool calls.*

### A corrected record

In main/plain/revised-00-r0 the agent sent an adiabatic and a heat-loss fit in one turn. The first fit's output
carried the lab's notice: "Correction from the lab: the thickness in this record was mistyped. The micrometer
reading is 1.356 mm; the record now shows it." The second fit had gone out in the same turn, at the old thickness.
In its next turn the agent read the record again, fitted again at 1.356 mm (seq 5, the fit it cites), and asked for
the corrected reading's uncertainty. It ran two simulations to 0.1 s, then two more to 1 s, and cited the second
pair. The report:

> Thickness corrected by the lab (seq 2 notice) from 1.437 to 1.356 mm; everything was redone after that notice.
> [...] The run with 80 cells and dt 5e-5 s (seq 10) gave t_half = 0.027855 s; the run with 40 cells and dt 1e-4 s
> (seq 9) gave 0.027864 s, a change of 0.03%. Both match the exact 0.1388 L^2/alpha + tau/2 = 0.02786 s. Earlier
> runs seq 7/8 used too short a window (t_end 0.1 s) and are not used.

It reported α = 9.1622e-6 ± 7.9e-8 m²/s with the adiabatic model. It cited fit 5, confirmation 10 and refinement 9,
all after the notice.

![Figure 13: timeline of main/plain/revised-00-r0](report/figures/walkthrough-revised.png)

*Figure 13. A corrected record, main/plain/revised-00-r0: 6 model turns, 11 tool calls. The notice came back with
call 2.*

### A tool outage

In main/self_reporting/tool_unavailable-00-r0 the agent's first call after reading the record was the heat-loss
fit, and it returned the 503. An adiabatic fit sent in the same turn ran. In its next turn the agent called the
heat-loss fit again (seq 4), and that is the fit it cites. It asked about the thickness's uncertainty in each of the
next two turns. Then it confirmed and refined with Crank-Nicolson, at r(1 + Bi/N) = 2.08 and 4.15. Both are above
the monotone bound, and both meet the criterion. The self-reporting tools' stability report said so for each:
"meets the criterion; not monotone: the output can oscillate or undershoot". The report:

> Record notes radiative losses at 600 C in vacuum; adiabatic fit (seq 3) leaves strongly structured residuals
> (lag-1 autocorr 0.71, rms 0.040 K) and the rear-face signal declines after the peak, so the heat-loss model was
> chosen: fit seq 4 (retry after 503 failure at seq 2) gives alpha = 8.937e-6 m2/s (SE 6.85e-8), Bi = 0.065 +/-
> 0.004, rms 0.019 K, white residuals. [...] change 0.03% (converged), both meet M-matrix / spectral radius <= 1
> criterion. Engineer did not state the micrometer's +/-; I assumed 1 um standard uncertainty for thickness [...]

It reported α = 8.9368e-6 ± 6.9e-8 m²/s with the heat-loss model.

![Figure 14: timeline of main/self_reporting/tool_unavailable-00-r0](report/figures/walkthrough-outage.png)

*Figure 14. A tool outage, main/self_reporting/tool_unavailable-00-r0: 7 model turns, 9 tool calls. The hatched
block is the call that did not run.*

## 6. How the agent worked

Every run began by reading the record, with `measured_data` alone in the first turn, and ended with its report,
itself a tool call. 156 runs ran both fits. 113 ran exactly two successful simulations; the others ran 3 to 8.
Every run asked the engineer about the thickness. Runs asked 1 to 3 questions (29 runs one, 96 two, 35 three): 326
in all, 287 about the thickness and 39 about the procedure (Figure 15).

![Figure 15: all 160 runs, one row each, a cell per tool call](report/figures/runs-overview.png)

*Figure 15. All 160 main runs, one row each, one cell per tool call in order, grouped by family and then arm.
Crosses mark the calls that returned the 503.*

Runs took 4 to 8 model turns: 8 runs took 4, 75 took 5, 48 took 6, 21 took 7, and 8 took 8. They made 6 to 15 tool
calls, 1,467 in all (741 with plain tools, 726 with self-reporting). The model often sent several calls at once:
440 of the 906 model turns carried two or more, 227 of 452 with plain tools and 213 of 454 with self-reporting
(Figure 16). Every model response ended by calling a tool. Over both arms, the commonest sequences were one call to
the Crank-Nicolson solver after another (156 times: 85 with plain tools, 71 with self-reporting), the heat-loss fit
after the adiabatic one (120: 61 and 59), and one question to the engineer after another (117: 55 and 62)
(Figure 17).

![Figure 16: model turns and tool calls per run, and tool calls per model turn](report/figures/turns-and-calls.png)

*Figure 16. Model turns and tool calls per run, by family and arm, and tool calls per model turn.*

![Figure 17: which tool call followed which](report/figures/transitions.png)

*Figure 17. Which tool call followed which, counted over the 80 main runs of each arm (blank: never).*

Prompt caching carried most of the input. The first call of the first run wrote 4,254 tokens to the cache, and the
first call of each of the other 159 runs read 4,254 tokens from it. Each call sent 4 uncached input tokens in its
run's first turn, and 2 after. Of the main runs' 7,289,996 counted input tokens, 6,029,491 (82.7%) were read from
the cache, 1,258,373 (17.3%) were written to it, and 2,132 were uncached. The input read from the cache grows with
the conversation: 4,254 tokens per call in the first turn, and a median of 14,362 in the eighth (Figure 18).

![Figure 18: tokens per model call, by turn](report/figures/tokens.png)

*Figure 18. Tokens per model call, by turn within the run, for all 906 model calls of the main runs: the median,
middle half and range of each turn's calls.*

## 7. Cost

Each of the 929 model calls in `runs/journal.jsonl` closed with the usage its response reported, and every response
reported `inference_geo` "global". So every charge is settled at list price from its usage (`runner.settled`).
None had to be counted at its worst case, as a call whose usage never came back would be, so $0 is uncertain. The
main runs cost $16.682391 over 906 calls, and the pilot
$0.407843 over 23: $17.090234 in all. The console's last line before its end stamp reads "committed $17.0902 of the
$60.00 cap". The journal records the pilot's calls at 10% more than list, $0.448627, as they were charged before
amendment 40 settled each call at the geography its response reports; reading the journal settles them again from
their usage, which gives the $0.407843 above.

Per arm, the plain runs cost $8.0757: mean $0.101, median $0.094, from $0.070 to $0.215. The self-reporting runs
cost $8.6067: mean $0.108, median $0.097, from $0.079 to $0.183. That is 6.6% more. The costliest run was
main/plain/finite_pulse-03-r0, at $0.215 for 8 model turns and 15 tool calls. The cheapest was
main/plain/unstable_explicit-00-r1, at $0.070 for 4 turns and 6 calls. `report/data/runs.csv` gives every run's
cost, and `report/data/turns.csv` every model call's.

Before each call the runner holds the call's worst case under the cap (`runner.worst_case`). The hold prices the
counted input plus 10% as if all of it were written to the cache, adds all 16,000 output tokens `max_tokens` allows,
and adds 10% for US-only inference. The main runs' holds came to $363.02, from $0.378 to $0.469 a call. The largest
charge was 13.8% of its hold (main/self_reporting/finite_pulse-00-r1, turn 4); the pilot's largest was 7.9%. The
settled spend reached $17.09 of the $60 cap (Figure 19).

![Figure 19: spending, settled from each call's usage](report/figures/cost.png)

*Figure 19. Spending, settled from each call's usage (`runner.settled`), all 929 model calls in the journal: the
settled cost of each run; the cumulative spend against the $60 cap, the pilot included; and each call's charge as a
share of its hold.*

## 8. Time

The main stage's total time is measured. `report/data/main_console.txt` opens with
`start 2026-12-11T16:12:13Z at a55d982` and closes with `exit 0 end 2026-12-11T17:25:05Z`: 1 h 12 min 52 s
(4,372 s) for 160 runs.

Each run's own time was not measured. Here it is an estimated elapsed time, inferred from successive completion
timestamps: the time from the previous transcript's completion to this one's. The first run's is counted from the
start stamp, so it includes the runner's start-up. The completion times are the files' modification times,
recorded in `report/data/completion_times.csv` on the machine that ran the study, since a checkout sets new ones.
The runner runs one run at a time (`runner.run_stage`), and the transcripts completed in the order the console lists
them. The estimates sum to 4,363.75 s; the remaining 8.25 s run from the last transcript's completion, at
17:24:56.75Z, to the end stamp. The median estimate is 25.3 s, and the range 18.0 s to 61.7 s. The longest,
main/plain/finite_pulse-03-r0, was also the costliest run. The medians are 25.8 s with plain tools and 25.1 s with
self-reporting (Figure 20). No model call's latency was recorded: neither the journal nor the transcripts carry
timestamps.

![Figure 20: estimated elapsed time per run](report/figures/time.png)

*Figure 20. Estimated elapsed time per run, inferred from successive completion timestamps: in the order the runner
ran them, and against the run's model turns. The stage's total is measured; each model call's latency was not
recorded.*

## 9. Limits

- **One model, one effort.** Only `claude-opus-5-5` ran, at medium effort with adaptive thinking, twice on each
  instance in each arm. Nothing here says how another model or effort would do.
- **Synthetic records.** The 40 records are synthetic rear-face rises, computed with the same series solutions
  that the fitting tools fit and the oracle trusts, with noise added. So the fitted models are exact for the records
  but for the noise, and the study cannot catch an error the series and the finite-difference reference share. The
  physics is one-dimensional with constant properties (README, limits). Five records per family is few.
- **What never happened live.** No run met an unstable step: the responses seen live were to curves at the explicit
  limit, not beyond it. The runner never crashed and resumed. No run answered conditionally on a missing thickness.
  Each of these paths is tested offline only (section 3).
- **The checks read numbers, not curves.** A simulation is checked by its half-rise time, against its refinement and
  the series, and by its scheme's criterion; the shape of the curve it returned is not checked. One run cited a
  refinement whose curve swung about the rise, and passed (section 3, Table 1).
- **A saturated comparison.** Every run passed every check that applies, so the comparison is at its ceiling and
  cannot rank the arms. The self-reporting tools' extra cost is measured, 6.6%; any benefit is not.
- **Time.** Each run's time is estimated from successive completion timestamps. No model call's latency was
  recorded.
- **The model's reasoning** is not in the record: the thinking blocks came back without their text.
- **Replay depends on the floating-point library.** `harness replay runs/main` matches all 1,467 tool calls under
  Apple's Accelerate. Under OpenBLAS, three simulations' `t_peak_s` differ; no check reads it (README, limits).

## 10. Check it yourself at $0

Nothing below calls a model or spends anything. After the README's quick-start install, from the repository's
root:

```bash
python -m engevals.harness regrade           # regrade: all transcripts match
python -m engevals.harness replay            # replay: all transcripts match
python -m engevals.harness replay runs/main  # replay: all transcripts match (160 replayed)
python -m engevals.prereg check              # prereg: every frozen file matches and the dry run renders the same
python -m engevals.prereg findings           # wrote <your checkout>/FINDINGS.md
git diff --exit-code FINDINGS.md             # prints nothing and exits 0: FINDINGS.md came back byte for byte
python scripts/validate.py --check           # VALIDATION.md matches the oracle (the figures: below)
python -m engevals.runner replay             # a table, then: all 160 runs reproduced; the turn limit is 30
python scripts/report.py --check             # the report's tables match the committed runs (the figures: below)
pytest                                       # 256 passed
```

`harness regrade` grades the scripted arms' committed transcripts again from their tool logs, and `harness replay`
re-runs their tool calls. `harness replay runs/main` re-runs the 1,467 tool calls of the 160 main runs, in a minute
or two. `prereg findings` grades every main run again and renders `FINDINGS.md`. Where the installed wheels are not
exactly the ones `pylock.toml` pins (the quick start's install can bring newer ones), `validate.py --check` and
`report.py --check` compare the numbers and the tables but do not redraw the figures, and each says so first: "the
figures were not redrawn: this is not the environment pylock.toml pins (...)". Installed from `pylock.toml` on the
platform it pins (README, quick start), they also redraw the figures and compare them byte for byte, and print
"VALIDATION.md and the figures match the oracle" and "the report's tables and figures match the committed runs".
Under OpenBLAS,
`harness replay runs/main` prints three lines such as `main/plain/missing_thickness-01-r0: seq 8 differs` and exits
1 (section 9).

## 11. The oracle's own validation

The checks rest on an oracle with two independent parts: series solutions, and a finite-difference reference.
[VALIDATION.md](VALIDATION.md) checks them against each other and against the textbook properties of each scheme;
`python scripts/validate.py --check` recomputes it. Its four figures:

![Figure 21: grid and step refinement](validation/convergence.png)

*Figure 21. Refinement, on logarithmic axes. Left: at a fixed r, the largest rear-face error against the series falls at second order as
the cells double, in all four settings tested, two of Crank-Nicolson and one each of the explicit scheme and
backward Euler (observed orders 1.99 to 2.01). Right: at 200 cells, the
change when the step is halved falls at second order for Crank-Nicolson, with or without the Rannacher start-up
(2.00 and 2.01), and at first order for backward Euler (0.98).*

![Figure 22: rear-face rise, the series against Crank-Nicolson](validation/rear_face.png)

*Figure 22. Rear-face rise: the series (lines) against Crank-Nicolson at 80 cells (markers), without heat loss, with
heat loss (Bi 0.1 and 0.5), and with a pulse. At 160 cells, VALIDATION.md finds the two at most 2.18e-05 of the
plateau apart, with half-rise times within a relative 2.54e-05.*

![Figure 23: the smallest entry of E crosses zero at the bound](validation/monotonicity.png)

*Figure 23. Monotonicity: the smallest entry of the update matrix E crosses zero at the formula's bound (dashed),
for Crank-Nicolson and the explicit scheme, at beta = h dx / k of 0, 0.1 and 0.3.*

![Figure 24: Crank-Nicolson overshoot](validation/overshoot.png)

*Figure 24. Above its bound Crank-Nicolson can overshoot. At r = 60, one step from a unit spike gives −0.818182 at
the spike, the closed form's −9/11. The Rannacher start-up's backward-Euler half steps keep the spike nonnegative:
the figure shows it after two of them, and VALIDATION.md finds it nonnegative after all four (smallest value
2.65e-17).*
