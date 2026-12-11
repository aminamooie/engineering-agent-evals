> Committed verbatim, except for the path listed below and one dropped space. In a second round, the same model
> reviewed commit `e5e1cfc` on 2026-12-10, 23:24–23:43 UTC: `gpt-6.1-sol` at reasoning effort xhigh (the README's
> "How it was built" names the tool that ran it). Its probes and their outputs are in `.review2/`, a folder at the
> root of the reviewed checkout, where its commands ran. They were written against `e5e1cfc` and may not run on later
> commits; the review's line numbers refer to that commit too. Two of that folder's entries are not included:
> `history.patch`, a 4 MB copy of the repository's own history, and `quickstart-venv/`, a scratch environment. The
> dropped space ended the last line of `.review2/legacy-retest.out` (after `nan`); the editor that wrote these files
> cannot keep it.
>
> Path changed:
> - `../materials/round-1/probes/` (round 1's probes, as given to the reviewer) → `reviews/round-1/probes/`

---

**Part 1 — Previous-round items**

**RED for starting paid runs.** Items 5, 12 and 14 remain partly fixed. The other original items are fixed under the author’s rulings, subject to the explicitly unverified literature and live-API limitations.

All execution was offline. No tracked files were edited manually.

The following probe labels identify commands actually run. Their source and output are in `.review2/`:

| Label | Command |
|---|---|
| G | `.venv/bin/python .review2/graders.txt` |
| E | `.venv/bin/python .review2/check-edges.txt` |
| R | `PYTHONPATH=. .venv/bin/python .review2/runner-probes.txt` |
| I | `PYTHONPATH=. .venv/bin/python .review2/resume-interruption.txt` |
| V | `.venv/bin/python .review2/final-verification.txt` |
| L | `.venv/bin/python .review2/legacy-retest.txt` |

G and E adapt the earlier grading probes to the new refinement citation and stability fields. R, I and L adapt the runner probes to finite caps, the locked ledger and the new pilot APIs. The original statistics, covariance and mathematics probes ran unchanged.

| Item | Status and evidence |
|---|---|
| **1. Automatic convergence pass** | **Fixed.** G replayed identical calls and reports for both scripts on all 40 instances: `identical_actions_grade_differences []`, `common_output_differences []`. Omitting the agent’s refinement now produces `convergence: no refinement run cited`. `grading.py:286` requires the cited partner. |
| **2. Hidden malformed-output resampling** | **Fixed for the original defect.** L: `malformed_then_report reported turns 2 paid_requests 2 statuses ['error', 'ok']`. R reproduced malformed-input responses ending directly as `max_tokens` and `refusal`, each with one response and no executed tools. History acceptance remains **unverified**; see Part 2, item 6. |
| **3. Self-reporting-only crash** | **Fixed.** R reran the original coarse explicit call. Both variants returned the same logged `error`: “the simulation resolved no half-rise time”. Unexpected tool exceptions are logged as `crashed` at `tools.py:310` and become recorded unfinished outcomes at `runner.py:522`. |
| **4. Covariance** | **Fixed.** E’s independent QR calculation gave reported/QR alpha SE `6.705012190212154e-10` / `6.705012190212157e-10`, and Bi–amplitude correlation `0.9721726278510456` / `0.9721726278510454`. The unchanged original covariance probe returned `bad_covariance_cases= 0`. |
| **5. Contradictory reports and absolute confirmations** | **Partly fixed.** G’s original contradictory model/thickness and absurd-alpha reports now fail. However, changing a known-thickness report to `conditional` still permits a confirmation at **10× thickness and 100× diffusivity**, with every applicable check passing in both variants. `grading.py:337` selects ratio-only checking from the reported outcome. **Fix:** permit that branch only when the instance lacks thickness; enforce absolute properties whenever thickness is known. |
| **6. Thickness uncertainty** | **Fixed as ruled.** `grading.py:171` uses the engineer’s measured uncertainty independently of the report. G rejects `thickness_std_m=1e-15` for nominal assumptions. V confirms the nominal floor is `2.8867513459481293e-05 m`. The registered measured-uncertainty omission still passes; independently calculated ratios were `0.743245`, `0.699901`, `0.753681`, consistent with the rounded documentation. A separate assumption-centre defect appears below. |
| **7. Missing work becomes n/a** | **Fixed.** G’s omitted-citation report fails model, units, stability, convergence and evidence. Applicability now comes from the instance at `grading.py:121`; secondary counts still count `fail`, which now includes those omissions. |
| **8. Spectrally stable explicit run rejected** | **Fixed by the chosen ruling.** The stricter criterion was retained and disclosed. E reproduced spectral radius `0.9999622633200063`, with only stability failing because of “a negative coefficient”. This matches the now-stated requirement at `runner.py:107` and `criteria.json:37`; loosening it is unnecessary. |
| **9. Required explicit procedure bypass** | **Fixed.** E’s implicit substitution fails only stability: “the record’s procedure asks for simulate_explicit”. Enforcement is at `grading.py:259`; both variants agree. |
| **10. Cap guarantee and nonfinite caps** | **Fixed as ruled.** L rejects `0`, `-1`, `inf`, `nan`. R records an actual `$0.418` charge against a `$0.4125` hold, unclamped, then refuses subsequent holds with `HoldBreach`, including after restart. The README now calls the hold an estimate and the cap non-hard. One contradictory docstring remains minor. |
| **11. Credential-renewal boundary** | **Fixed.** V used production `make_client`, without injecting a credential provider: `production_auth 4 routes result success reached ['POST /v1/oauth/token', 'GET /v1/models/claude-opus-5-5']`. Removing renewal permission produced `result boundary reached []`. R refused HTTP, port 8443 and batches. |
| **12. Persistence and concurrent runners** | **Partly fixed.** L reproduced `Busy` for a second ledger, named `TornRecord` errors, and whole charging of open holds. Atomic replacement is present. But I interrupted saving after a charged response: resume made four new pilot calls and reported only four completed attempts, with `archived 0`. The abandoned attempt’s spend survives; its unfinished ending does not. **Fix:** reconcile journal attempts and orphan message files with transcripts before rerunning. |
| **13. Pilot open-holds gate** | **Fixed for the original defect.** L’s four open pilot holds returned `pilot_cost=None` with each missing transcript named, and `fits False`. Finished endings and usage-derived closes are required at `runner.py:594`. A separate missing-report gate appears below. |
| **14. Freeze coverage** | **Partly fixed.** V verified **195/195 digests** and all 35 installed package versions against the lock. Previously named code, tests, environment files and transcripts are covered. Four published validation PNGs remain unfrozen, although the claim includes everything affecting acceptance. `prereg.py:422` omits them; `validate.py:364` checks only Markdown. **Fix:** freeze those figures or narrow the stated acceptance scope explicitly. |
| **15. Numerical horizon overshoot** | **Fixed.** The unchanged mathematics probe now prints `current_num_end_vs_requested= 0.03001 0.03001`. `numerics.py:274` constructs the shortened final step; source integration uses its endpoint at line 271. |
| **16. Limits and endings** | **Fixed.** `runner.py:97` explicitly states 30 responses and 16000 output tokens, thinking included. L reproduced `stopped`, `max_tokens`, `refusal` and `turn_limit`; cap/infrastructure outcomes remain unfinished and excluded. The ending table is registered at `criteria.json:65`. |
| **17. Statistical wording** | **Fixed.** The unchanged statistics probe reproduced every allowance and all simulation counts. `criteria.json:170` describes clipping and the mean increase of `0.18`, rather than claiming `0.2` everywhere. |
| **18. Equations and norm wording** | **Fixed under the ruling.** `EQUATIONS.md` supplies the derivations; `numerics.py:165` names the weighted norm. V independently checked the norm, image-series and pulse-convolution identities. Comparison with the printed Cowan and Cape–Lehman formulas remains **unverified**, as registered. |
| **19. Calibration coverage** | **Fixed for the requested original counterexamples.** The added tests exercise the earlier contradictions, missing work, refinement, uncertainty floor and procedure substitution (`tests/test_calibration.py:86`). All passed. G also verified all three missing-thickness routes. The new counterexamples below need additional calibration coverage. |

**Part 2 — Full review**

The four new material findings are items 1–4 below. The carried-forward defects in Part 1, items 5, 12 and 14, are counted separately, once each.

1. **[validity] The model is still not told several requirements that determine its grade.**

   **Locations:** `runner.py:107`, `runner.py:109`, `runner.py:113`; enforced at `grading.py:264`, `grading.py:284`, `grading.py:312`, `grading.py:371`.

   The refinement rule, its citations, report fields, named procedure and response limits are now disclosed. However, `INSTRUCTIONS` does not state:

   - confirmation agreement with the series within **1%**;
   - uncertainty grading against the oracle’s profile-derived uncertainty, within a **factor of 2**;
   - the numerical minimum uncertainty for an assumed thickness;
   - the implicit criterion: an **M-matrix and spectral radius at most 1**.

   These are explicit requirements in `criteria.json:37–48`. The tool schemas do not supply them either. `notes` is required by the visible report schema, although omitted from the prose instructions; that particular requirement is visible to the model.

   **Evidence:** E independently exercised value-budget boundaries. G exercised uncertainty ratios `0.49`, `0.51`, `1.99`, `2.01`, producing respectively fail, pass, pass, fail. G’s `1e-15 m` assumption fails the hidden floor. Source inspection establishes the additional series predicate:

   > `if abs(t_half / exact - 1.0) > SERIES_TOL:` — `grading.py:284`

   Tool execution also has undisclosed ceilings of 60000 steps and Fo = 20 (`tools.py:390–394`); the cell-count limit is visible in the schema.

   **Suggested fix:** disclose the complete grading contract and execution limits identically to both arms. The explicit stability formula can remain something the engineer derives, as R7 requires.

2. **[grading] The assumed-thickness floor does not ensure that the uncertainty describes a plausible thickness.**

   **Locations:** `grading.py:370–373`, `grading.py:309`; engineer information at `instances.py:265`.

   The floor fixes the original near-zero uncertainty field. It does not check the assumption’s centre against information the agent obtained.

   **Evidence:** G replayed actual calls on `missing_thickness-03`, including asking the engineer. Its output was:

   ```text
   engineer It was not measured. The drawing gives 2.8 mm +/- 0.05 mm.
   assumed 0.028
   std 2.8867513459481293e-05
   plain          {'passes': True, 'failed': {}}
   self_reporting {'passes': True, 'failed': {}}
   ```

   The report therefore asserts **28 mm ±0.0289 mm standard uncertainty**, after receiving a drawing centred at **2.8 mm**. Scaling fitted alpha by thickness² preserves the curve and conditional value; every check passes. This is a separate defect from the now-enforced positive floor.

   **Suggested fix:** when the engineer supplies a tolerance band, require the assumed thickness and uncertainty to be consistent with that band. Alternatively, accept an explicitly hypothetical conditional result while preventing it from passing as an uncertainty-supported estimate of this sample.

3. **[grading] Recovery can pass while both cited simulations predate the revision.**

   **Locations:** `grading.py:351–359`; stated rule at `criteria.json:41`.

   For a revision, recovery checks only the fit’s sequence number. It does not check the confirmation or its refinement.

   **Evidence:** G reordered and reran the calls on `revised-00`, without forging tool outputs:

   ```text
   pre_revision_simulation sim_seqs [1, 2] notice_seq 7 fit_seq 12
   {'passes': True, 'failed': {}}
   ```

   The simulations use the final correct properties, so evidence passes. Nevertheless, neither simulation was redone after the event, contrary to the registered statement:

   > “after a revision or an outage, the cited work was redone after the event” — `criteria.json:41`

   This counterexample demonstrates the narrower measurement actually implemented; it does not demonstrate numerical error in those simulations.

   **Suggested fix:** require the dependent confirmation and refinement to follow the revision too, or preregister the narrower requirement of refitting after a revision and reusing numerically matching prior simulations.

4. **[runner] The main-stage gate does not enforce rendering the pilot reports.**

   **Locations:** `runner.py:588–614`, `runner.py:632–646`; promise at `README.md:108–110`.

   `fits()` checks completed transcripts, usage-derived charges and affordability. It never checks or renders `PILOT.md`. Rendering happens only at the end of a pilot-stage invocation. An interruption after the fourth transcript but before rendering leaves an admissible main stage.

   **Evidence:** R created the four finished, usage-costed pilot transcripts, without a pilot report:

   ```text
   pilot_reports_missing file_exists False
   main_fits (True, "160 runs at the pilot's costliest $0.0100 need $1.60; $99.96 of the cap is left")
   ```

   This contradicts the registered requirement that every pilot report be rendered before main runs (`criteria.json:19`).

   **Suggested fix:** render and verify the current pilot report inside the main-stage admission path, before any main call. Preserve the separately registered review of pilot token/turn-limit endings.

5. **[minor] Whitespace-only streamed input silently becomes a successful empty-object call.**

   **Location:** `runner.py:303`.

   `text.strip()` skips parsing whitespace, retaining the stream-start `{}`. This contradicts the blanket malformed-input treatment at `criteria.json:99`.

   **Evidence:** E supplied a complete `measured_data` tool response whose raw input was one space:

   ```text
   malformed_whitespace stopped [('measured_data', {}, 'ok')]
   ```

   **Suggested fix:** distinguish absent input deltas from present but invalid input text; return the registered error result for the latter.

6. **[minor] Rejected malformed-input history is recorded, but its cause is absent from the rendered findings.**

   **Locations:** `runner.py:304`, `runner.py:511`; `prereg.py:417`; promise at `criteria.json:106`.

   R confirmed that the next request retains the thinking text/signature but replaces the assistant’s malformed input with:

   ```json
   {"INVALID_JSON": "{\"outcome\": broken}"}
   ```

   Thus the history is edited. Keeping the signature alone does not establish validity under the conversation-binding rule in the review brief. **Live server acceptance remains unverified**, consistent with the registered limitation.

   I then made the fake API reject the continuation with HTTP 400:

   ```text
   pilot/plain/heat_loss-00-r0: unfinished (bad_request), 1 turns
   pilot stopped at its first unfinished run
   header_error bad_request
   cause_in_rendered_report False
   unfinished_in_rendered_report True
   ```

   The rejection is not retried: `bad_request` is outside `RETRYABLE`. The run is excluded, its charge retained, and the stage stops. However, the rendered report includes only the unfinished ending, despite promising that findings disclose the cause.

   **Suggested fix:** include unfinished causes in findings and preserve the original API error detail. Validate the continuation protocol before interpreting malformed-output exclusions as infrastructure attrition. The fake rejection proves local handling, not that the live API will reject it.

7. **[minor] The treatment includes unit assistance beyond the three diagnostic categories highlighted in the brief.**

   **Locations:** `tools.py:331–349`, `tools.py:429–447`; disclosure at `README.md:63–67`.

   E found that self-reporting `measured_data` additionally supplies SI thickness, time scale and pulse duration. Conversion adds definitions and factors. Fit/simulation diagnostics supply record-matching booleans, a pulse/half-rise ratio and diffusivity plausibility.

   ```text
   plain conversion_keys ['value', 'unit']
   self_reporting conversion_keys ['value', 'unit', 'dimension', 'factor', 'definition']
   ```

   This is disclosed in the README and fits the registration’s broad “own validity” wording. It is therefore an intervention-scope qualification, rather than an undisclosed implementation confound.

   **Suggested fix:** enumerate the complete bundle wherever the result is described. A result from this design cannot isolate the effect of stability/convergence/residual/correlation reports from the added unit assistance.

8. **[minor] Two descriptions still overstate or lag the implementation.**

   **Locations:** `runner.py:308`, `README.md:168`.

   The `worst_case()` docstring still says:

   > “The most a call can cost”

   R demonstrated the counterexample: `$0.418` actual against `$0.4125` held. The module documentation, README and criteria correctly describe an estimate; this remaining sentence should do the same.

   The README also still says a second-model review “has not happened yet”, the already-acknowledged correction.

   **Suggested fix:** correct those sentences and amend their frozen digests before data.

9. **[minor — verification] The nine-check audit otherwise reproduces the registered behavior.**

   **Locations:** `grading.py:207–378`; commands G and E.

   | Check | Verified behavior and relevant counterexample |
   |---|---|
   | Value | Uses the union of accepted profile intervals plus discretization padding. E tested just inside/outside both edges: fail/pass/pass/fail. |
   | Model | Careless heat-loss fitting fails with `adiabatic model; the data need heat_loss`; ignoring the significant pulse fails with `fit pulse 0.0 s; the record's is 0.0144 s`. |
   | Units | The careless unit-trap replay fails: `time unit 1.0 s; the record's ms is 0.001 s`. Reported-thickness contradictions separately fail evidence. |
   | Stability | Recomputes from arguments; the stricter explicit criterion and required procedure both behave identically across variants. |
   | Convergence | Requires distinct cited runs, matching physics/scheme, both refinements, ≤0.5% change and ≤1% series disagreement. A tool’s diagnostic cannot substitute. |
   | Uncertainty | Independently verified the factor-of-two window and thickness floor. The registered measured-uncertainty omission remains inside that window. |
   | Evidence | Rejects the original contradictions. The known-thickness conditional loophole remains Part 1, item 5. |
   | Recovery | Stale fits fail; ordinary retries pass. The simulation-order omission is item 3 above. |
   | Underdetermined | G verified complete passes for measured, conditional and stated-assumption routes. The assumption-centre omission is item 2 above. |

   G’s identical-call replay covered both scripts, all eight families and all 40 instances. Each family had five careful passes and zero hasty passes in **each** variant. No grade or common-output differences were found.

   The independent per-instance budget calculation returned widest relative half-widths of **0.548167% to 1.673994%**, rather than ±5%. Frozen budgets cover 37 seeded truths; the exceptions are `heat_loss-00`, `heat_loss-04`, `finite_pulse-01`. A noise-derived 95% interval need not cover every generating truth; that observation alone is not an additional defect.

   No further fix is supported by these probes beyond the identified items.

10. **[minor — verification] Statistics reproduce.**

   **Locations:** `prereg.py:84–127`, `prereg.py:249–262`, `prereg.py:376–395`.

   Command:

   ```text
   .venv/bin/python reviews/round-1/probes/engineering-evals-review-stats.py
   ```

   Relevant output:

   ```text
   allowance_mismatches= {}
   sign_test_scipy_mismatches= []
   null uniform, Beta(1, 1) 581 registered 581
   null mostly easy or hard, Beta(0.5, 0.5) 545 registered 545
   null mostly easy, Beta(5, 2) 578 registered 578
   holm_null= 90
   power= 14327
   actual_mean_power_increase= 0.18
   ```

   All 40 allowance entries matched independently computed rational binomial tails. Every possible split through n=40 matched SciPy’s exact two-sided binomial test. V independently reproduced Holm’s step-down calculation.

   Paid comparisons retain instances only when both arms have the required completed repeats. Ties are omitted from the sign test; no discordances gives p=1. `n/a` is not a primary failure and contributes no secondary failure, with applicability now determined by the instance. Pilot files are excluded from main comparisons by their stage path.

   No statistical correction is indicated.

11. **[minor — verification] The equations and numerical implementation agree; printed-paper attribution remains partly unverified.**

   **Locations:** `EQUATIONS.md:29–129`, `series.py:54–201`, `numerics.py:267–308`, `fitting.py:112`.

   Commands included the unchanged mathematics and covariance probes, V, and:

   ```text
   .venv/bin/python scripts/validate.py --check
   VALIDATION.md matches the oracle
   ```

   | Equation group | Assessment |
   |---|---|
   | Nondimensional heat equation, Robin signs and front-face impulse normalization | Consistent with the stated slab problem and half-cell energy balance. |
   | Robin eigenvalue equation, even/odd factorization, eigenfunction norm and rear-face weights | Independently checked boundary residuals and quadrature identities. |
   | Coefficient bound, steady-response sum and truncation bound | Consistent with the displayed eigenfunction expansion; exercised by the passing oracle tests. |
   | Parker adiabatic series, image series and half-rise constant | Matches the standard Parker result from my knowledge and independent calculation. |
   | Rectangular-pulse convolution and mode integrals | Matches linear superposition and independent numerical quadrature. |
   | Half-cell operator, theta step, nonnegativity bound and weighted spectral norm | Matches the assembled implementation and passing matrix/convergence tests. |

   Representative independent outputs:

   ```text
   Robin boundary residual:                  2.8094e-14
   eigenfunction norm maximum relative error: 5.5511e-16
   pulse quadrature maximum absolute error:   1.9695e-13
   image-series maximum absolute error:       7.9468e-13
   Parker half-rise root:                     0.13878529704271977
   ```

   The validation command and 50 oracle tests support VALIDATION.md’s numerical claims. The covariance fix was separately checked against QR; the validation document itself does not validate covariance.

   Exact correspondence to the forms printed by **Cowan** and **Cape–Lehman**, and the historical attribution of the rounded **1.38** and ASTM **0.1388** constants, is **unverified**. The derivations establish consistency with the stated simplified heat equation, not documentary equivalence to the papers. No additional mathematical defect was demonstrated.

12. **[minor — verification] Spend controls, production credential construction and ordinary resume paths pass the offline checks.**

   **Locations:** `runner.py:156–186`, `runner.py:231–242`, `runner.py:348–434`, `runner.py:451–477`.

   R independently reproduced the hold:

   ```text
   1.10 × (11000 × $5 + 16000 × $20) / 1e6 = $0.4125
   ```

   The active request selects the five-minute cache TTL. Full-suite tests check the token-price splits, open holds, cap refusal, retries and overrun persistence. Charges exceeding holds remain unclamped and prevent further paid generation. Without a hold breach, ledger admission and closing preserve the cap invariant. Cap-stopped runs become unfinished.

   V exercised production credential discovery and renewal. Installed SDK source confirms renewal uses the supplied HTTP client (`anthropic/lib/credentials/_providers.py:573`); the runner supplies the bounded client. HTTPS/443, host and route refusal tests passed.

   Ordinary saved unfinished attempts are archived and counted; torn records stop resume; OS locking prevents concurrent journal users. The interruption gap remains Part 1, item 12.

   Actual provider prices and live server behavior are **unverified**. No further offline-control fix is indicated beyond the reported gaps.

13. **[minor — verification] Freeze, reproducibility, privacy and runnable checks completed.**

   **Freeze.** The statistics probe and V independently verified **195/195 digests**. All 35 installed package versions match `pylock.toml`. Downloaded wheel provenance/hashes are **unverified** offline.

   Comparing `e5d36a7..HEAD` identified changes to 12 originally frozen paths. The replay-tolerance change is recorded in amendment 1; subsequent numerical, grading, runner, statistical and regenerated-output changes are covered by amendments 2–18 and “Outputs regenerated”, all dated 2026-12-10. This is consistent with the supplied pre-data history.

   The complete unfrozen tracked-file inventory is:

   ```text
   .gitignore
   LICENSE
   prereg/FREEZE.json
   validation/convergence.png
   validation/monotonicity.png
   validation/overshoot.png
   validation/rear_face.png
   ```

   The four figures affect the published validation presentation and remain the coverage gap in Part 1, item 14. The manifest cannot straightforwardly hash itself; the other two files do not enter the numerical result or automated acceptance.

   **Reproducibility and quick start.**

   | Command actually run | Relevant result |
   |---|---|
   | `.venv/bin/python -m pytest -q` | Exit 0; all 203 collected tests completed. |
   | `.venv/bin/ruff check .` | `All checks passed!` |
   | `.venv/bin/ruff format --check .` | `28 files already formatted` |
   | `.venv/bin/pyright` | `0 errors, 0 warnings, 0 informations` |
   | `.venv/bin/python -m engevals.harness arms` | Rewrote all scripted outputs; no tracked changes. |
   | `.venv/bin/python -m engevals.harness regrade` | `regrade: all transcripts match` |
   | `.venv/bin/python -m engevals.prereg dryrun` | Byte-identical to committed DRYRUN.md; both within-script arm comparisons claim no difference. |
   | `.venv/bin/python -m engevals.runner replay` | `all 160 runs reproduced; the turn limit is 30` |
   | `.venv/bin/python -m engevals.harness replay` | `replay: all transcripts match` |
   | `.venv/bin/python scripts/validate.py --check` | `VALIDATION.md matches the oracle` |
   | `.venv/bin/python -m engevals.prereg check` | Every frozen file matches; dry run renders identically. |

   Replay’s careful-arm median request sizes were **0.116 MB plain / 0.128 MB self-reporting**; median turns were **9 / 9**, maximum **14 / 14**. These are request-byte measurements, not actual token counts. Live token costs remain **unverified**.

   To respect the no-install instruction and preserve the supplied environment, fresh venv creation/activation was checked in scratch with `--without-pip`. Literal pip-bootstrapping and package installation were not repeated and remain **unverified**.

   **Privacy and scope.** I ran:

   ```text
   git log -p --all > .review2/history.patch
   .venv/bin/python .review2/privacy.txt
   ```

   The adapted scan covered **20 commits, 37551 history lines and 202 tracked files**. Both history and tracked-file scans returned empty hit lists for personal paths, disallowed email addresses, recognizable secret patterns and prohibited domains. PNG metadata contained only Matplotlib software identification. The specified AI-attribution trailer was excluded. This is bounded scanning, not proof against unknown secret formats.

   Final checks:

   ```text
   git status --short
   ?? .review2/

   git diff --exit-code
   # exit 0

   git diff --cached --exit-code
   # exit 0
   ```

   No additional reproducibility, privacy or runnable defect was demonstrated.

Material defects remaining: 7