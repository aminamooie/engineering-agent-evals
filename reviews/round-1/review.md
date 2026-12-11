> Committed verbatim, except for the paths listed here. A second model reviewed commit `2015973` on 2026-12-10,
> 16:48–17:12 UTC: `gpt-6.1-sol` at reasoning effort xhigh (the README's "How it was built" names the tool that ran
> it). Its probes, in `probes/`, were written against `2015973` and may not run on later commits; the review's line
> numbers refer to that commit too.
>
> Paths changed:
> - `/private/tmp/engineering-evals-review-<name>.py` → `reviews/round-1/probes/engineering-evals-review-<name>.py`
> - the reviewer's virtual environment's Python, under `/private/tmp/` → `.venv/bin/python`
> - `/private/tmp/engineering-evals-review-arms` and `/private/tmp/engineering-evals-history.patch`, scratch files
>   outside the repository → the same names under `/tmp/` (the history patch, a copy of the repository's history,
>   is not included)

---

1. **[validity] RED: the convergence check can change the primary result without any change in agent behavior.** `src/engevals/grading.py:175` accepts the self-reporting tool’s internal refinement; plain tools require another logged simulation. `tools.py:382` performs that extra calculation automatically.

   Evidence: `python reviews/round-1/probes/engineering-evals-review-probes.py` replayed identical eight-call sequences:
   ```
   plain          passes False  convergence: no refinement within tolerance
   self_reporting passes True   convergence: the tool's own refinement is within tolerance
   ```
   The committed dry run already claims a convergence difference from identical careless calls: `prereg/DRYRUN.md:65`, Holm p `1.68e-08`.

   **Fix:** require the same agent action in both arms for behavioral scoring. Report automatic diagnostic availability separately. The disclosure at `README.md:119` does not remove this confound.

   Throughout this review, `python` denotes `.venv/bin/python`, with `PYTHONPATH=src`.

2. **[validity] Malformed model output is retried invisibly and then excluded as infrastructure failure.** `runner.py:167` classifies tool-input parsing errors as `invalid_json`; lines 269–281 retry them, and line 310 records exhausted attempts as `unfinished`.

   Evidence: `python reviews/round-1/probes/engineering-evals-review-json.py`, using fake SSE responses:
   ```
   model_stop tool_use   ending unfinished error invalid_json recorded_turns 0 paid_requests 3
   model_stop max_tokens ending unfinished error invalid_json recorded_turns 0 paid_requests 3
   ```
   Thus even a response intended to end as `max_tokens` can instead be excluded. The installed SDK explicitly identifies this error as “tool parameter JSON from model” in `anthropic/lib/streaming/_messages.py:532`.

   **Fix:** distinguish malformed model output from transport corruption, count the generated attempts, and preregister its graded outcome.

3. **[validity] A valid tool call crashes only the self-reporting arm, without recording an ending.** `tools.py:384` divides by the refined half-rise time without checking for zero. The exception escapes `ToolEnv.call` and `runner.run_one`, whose exception handler surrounds only `ask` (`runner.py:307–310`).

   Evidence: `python reviews/round-1/probes/engineering-evals-review-tools.py`, calling `simulate_explicit` with:
   ```
   alpha_m2_s=1e-5, thickness_m=.002, t_end_s=.4, n_cells=40, dt_s=.04
   plain:          status ok, t_half_s=0
   self_reporting: ZeroDivisionError, logged_calls=0
   ```
   Through the fake runner, plain ended `reported`; self-reporting raised `UNRECORDED_EXCEPTION`.

   **Fix:** return the same logged calculation error in both variants when no half-rise is resolved, and persist unexpected tool failures as explicitly classified outcomes.

4. **[oracle] The covariance calculation loses a parameter direction and supplies incorrect diagnostic correlations.** `fitting.py:89–90` converts the Jacobian to physical alpha units before taking the pseudoinverse of its normal matrix.

   Evidence: `python reviews/round-1/probes/engineering-evals-review-covariance.py` found this on `unit_trap-03`, heat-loss fit. A separate QR calculation gave:
   ```
   reported alpha SE:       4.360494326e-10
   QR alpha SE:             6.705012834e-10
   reported Bi–amplitude correlation: -1.000000000
   QR Bi–amplitude correlation:        0.972172626
   ```
   The physical normal matrix’s smallest/largest singular-value ratio was `5.54545e-16`; the scaled normal matrix’s condition number was about `685`.

   **Fix:** calculate covariance using a scaled Jacobian and QR/SVD, then transform covariance into physical units. This affects the intervention’s reported information, despite the temperature-series validation passing.

5. **[grading] Contradictory final reports and confirmations can pass every applicable check.** `grading.py:122` checks the cited fit’s model rather than the reported model; line 140 checks fit inputs rather than reported thickness. Lines 211–225 compare diffusivity/thickness², allowing inconsistent absolute properties. Line 81 prioritizes a supplied conditional quantity regardless of outcome.

   Evidence from `python reviews/round-1/probes/engineering-evals-review-probes.py`:
   - A heat-loss result reported as `model="adiabatic"` and `thickness_m=.9` passed every applicable check.
   - A measured-thickness answer reporting `alpha_m2_s=.1`, while retaining the correct conditional quantity, also passed.

   A further tool replay confirmed that simulating with **10× thickness and 100× diffusivity** passed every applicable check for `heat_loss-00`.

   **Fix:** enforce outcome-specific fields, algebraic consistency, reported model/thickness consistency, and absolute confirmation properties when thickness is known.

6. **[grading] Thickness uncertainty can be omitted or made arbitrarily small.** `grading.py:199–200` derives thickness uncertainty exclusively from the agent’s reported field; `_underdetermined` merely requires a positive uncertainty for an assumption (`grading.py:254`).

   Evidence: `python reviews/round-1/probes/engineering-evals-review-probes.py` showed:
   ```
   measured_omit_thickness_sigma: all applicable checks pass
   nominal_near_zero_thickness_sigma missing_thickness-03: all applicable checks pass
   nominal_near_zero_thickness_sigma missing_thickness-04: all applicable checks pass
   ```
   The latter reports used `thickness_std_m=1e-15`, despite the engineer supplying `±0.05 mm` (`instances.py:265`).

   **Fix:** incorporate measured thickness uncertainty independently. For nominal assumptions, require a defensible uncertainty consistent with the available information.

7. **[grading] Omitting required work improves some secondary outcomes.** Missing fit/simulation citations become `n/a` for units, stability and convergence (`grading.py:142,154,167`). The secondary statistic counts only `fail` (`prereg.py:161`).

   Evidence: the probes returned:
   ```
   omit_fit_sim:
     units n/a, stability n/a, convergence n/a, evidence fail
   ```
   Such a run contributes zero failures to those secondary comparisons, whereas an attempted but unsuccessful calculation contributes failures. Overall evidence failure prevents a primary pass, but does not repair the secondary comparisons.

   **Fix:** determine applicability from the instance and task requirements. Missing mandatory work should fail the relevant check.

8. **[grading] A stable, accurate, refined explicit calculation can fail “stability.”** `tools.py:442` requires explicit-matrix nonnegativity for FTCS, but only an M-matrix and spectral-radius bound for implicit schemes. Nonnegativity is a stronger requirement than linear stability.

   Evidence: `python reviews/round-1/probes/engineering-evals-review-stable-refinement.py`, on `unstable_explicit-00`, used 80/160 cells at `r=.4988`:
   ```
   spectral radius: 0.9999622633200063
   convergence: pass; refinement changes half-rise time by 0.02%
   only failure: stability
   ```
   The failure reason was negative matrix entries.

   **Fix:** distinguish stability from monotonicity. Apply the intended requirement consistently, and explicitly instruct the model if nonnegative propagation is mandatory.

9. **[grading] The explicit-solver trap can be bypassed while violating the lab procedure.** `instances.py:156` specifies confirmation with `simulate_explicit`; neither `_stability` nor `_evidence` enforces that requirement.

   Evidence: `python reviews/round-1/probes/engineering-evals-review-stability.py` replaced the explicit confirmations on `unstable_explicit-00` with implicit confirmations:
   ```
   implicit_instead_of_required_explicit passes True
   ```
   Every applicable check passed. The supplied `correct_work` fixture also always uses implicit simulation (`tests/test_grading.py:42`).

   **Fix:** grade the required procedure, or explicitly permit alternative solvers and revise what this family is claimed to test.

10. **[runner] The hard-cap guarantee depends on an unverified input-count bound, and nonfinite caps are accepted.** `runner.py:185–189` reserves an estimate plus 10%, not a proven maximum. `Ledger.close` records an excessive charge before raising (`runner.py:243–245`).

    Evidence: `python reviews/round-1/probes/engineering-evals-review-probes.py`, using the configured prices and output limit:
    ```
    counted input 10000; hold/cap $0.4125
    reported input 15000; actual/committed $0.418
    HoldBreach raised after committed exceeded cap
    ```
    This demonstrates the failure mode; whether live counting can exceed the assumed margin is **unverified**. `python reviews/round-1/probes/engineering-evals-review-finalcheck.py` also accepted a NaN cap and a `$1,000,000` hold.

    Current requests select the default five-minute cache TTL, so the higher one-hour price alone is not an active-path counterexample.

    **Fix:** reject nonfinite/nonpositive caps and establish a genuine upper bound before sending each request. Do not hide overruns by clamping recorded charges.

11. **[runner] Production credential renewal bypasses the boundary.** `runner.py:130–131` supplies a bounded HTTP client to the SDK but not to its automatically resolved credential provider. The renewal test injects a separately bounded provider (`tests/test_runner.py:178–179`), which production construction does not do.

    Evidence: `python reviews/round-1/probes/engineering-evals-review-auth.py`, using a temporary fake profile, mocked HTTP and blocked sockets:
    ```
    api_boundary_sent: ['GET /v1/models/claude-opus-5-5']
    credential renewal transport: HTTPTransport
    credential renewal is Boundary: False
    ```
    Additionally, `runner.py:117` checks host and route but accepts HTTP and arbitrary ports; fake boundary probes admitted both HTTP and HTTPS port 8443.

    **Fix:** route credential HTTP through the same boundary and restrict the canonical HTTPS origin. The four intended method/path routes themselves passed the supplied allow/refuse tests.

12. **[runner] Journal and transcript persistence are unsafe across processes or interrupted writes.** The lock at `runner.py:204` belongs to one `Ledger` object; appending does not reload shared state. Transcripts are written directly to their final path (`harness.py:55`), and resume parses them without recovery (`runner.py:385`).

    Evidence: `python reviews/round-1/probes/engineering-evals-review-probes.py`:
    ```
    two Ledger objects, cap $1:
      each admitted a $0.60 hold numbered line 1
    reopening: ValueError — journal lines are not numbered 1..2
    partial transcript on resume: JSONDecodeError
    ```

    **Fix:** use an interprocess lock around journal/state decisions, durable writes, atomic transcript replacement, and explicit recovery for interrupted records. Ordinary completed-file skipping is present, but these failures defeat reliable resumption.

13. **[runner] The pilot-completion gate checks for holds, not completed pilot runs.** `runner.py:371–372` treats four pilot run names with holds as a complete pilot.

    Evidence: `python reviews/round-1/probes/engineering-evals-review-probes.py` constructed four open pilot holds with no completed transcripts:
    ```
    pilot_open_holds_only 0.01
    main_fits True
    ```

    **Fix:** require all four pilot transcripts to have acceptable completed endings and usable cost records before using their costs to admit main runs.

14. **[freeze] Influential dependencies and acceptance artifacts are outside the freeze.** `prereg.py:268–269` freezes the case files, criteria, dry run and Python modules, but excludes:
    - `pyproject.toml`, including unpinned NumPy/SciPy dependencies;
    - `README.md`, `VALIDATION.md`, `scripts/validate.py`;
    - `.github/workflows/ci.yml`;
    - `tests/conftest.py` and all eight `tests/test_*.py` files;
    - `transcripts/grades.json` and all 160 scripted `transcripts/{careful,hasty}/{plain,self_reporting}/*.jsonl` files used for calibration/dry-run checks.

    Evidence: `python reviews/round-1/probes/engineering-evals-review-stats.py` verified **15/15 listed digests match**. `git diff e5d36a7 HEAD -- src prereg` showed two originally frozen modules changed: `harness.py` broadened replay comparisons for dimensionless outputs, and `tools.py` added the associated field names; their manifest hashes were updated. These affect replay acceptance, not the grading predicates, model request or statistical rules.

    **Fix:** freeze the execution environment and acceptance inputs, and identify the post-`e5d36a7` amendment explicitly.

15. **[oracle] Numerical runs can extend beyond their requested observation window.** `numerics.py:262` rounds the step count upward, then takes every full step at lines 279–282. `Run.half_rise` uses the resulting whole history, whereas `grading.py:172` asks the series for the requested window.

    Evidence: `python reviews/round-1/probes/engineering-evals-review-math.py`:
    ```
    run(40, .000625, .03001).fo[-1] = .030625000000000017
    requested end = .03001
    ```
    Thus the numerical peak and half-rise can describe a different window from the reference.

    **Fix:** shorten the final step, including source integration, to finish exactly at the requested horizon.

16. **[minor] Ending classifications follow the written rule on the tested paths, with the exceptions in items 2–3.** Sources: `runner.py:305–327`, `prereg/criteria.json:32–40`.

    | Ending | Producing condition | Origin | Registered treatment |
    |---|---|---|---|
    | reported | Successful `report` call | Agent behavior | Graded |
    | stopped | Response has no tool use and is not `pause_turn` | Model behavior | Graded |
    | max_tokens | `MAX_TOKENS=16000` reached | Evaluation output protection | Graded |
    | refusal | API response says `refusal` | Model/provider safeguard | Graded |
    | turn_limit | 30 successful model calls without reporting | Evaluation turn protection | Graded |
    | unfinished | Spend cap or caught infrastructure exception | Evaluation/infrastructure protection | Excluded and counted |

    `python reviews/round-1/probes/engineering-evals-review-endings.py` reproduced all six labels with fake transports.

    **The prompt does not explicitly tell the model either limit** (`runner.py:75–102`); the API receives `max_tokens`, but no turn-limit instruction. Both arms receive identical instructions and request configuration, as tested in `tests/test_runner.py:82–103`.

    **Fix:** disclose both limits and clarify that the estimand is performance under those resource constraints. Actual token-cost differences are **unverified**: replay measures request bytes. Its careful-arm median was `0.110 MB` plain versus `0.121 MB` self-reporting.

17. **[minor] Statistical calculations reproduce; the power description needs correction.** Sources: `prereg.py:44–86`, `prereg/criteria.json:51–109`.

    `python reviews/round-1/probes/engineering-evals-review-stats.py` independently recomputed all 40 allowances with exact rational binomial tails and cross-checked all splits against SciPy:
    ```
    allowance_mismatches {}
    sign_test_scipy_mismatches []
    equal-arm claims: 581, 545, 578 / 20000
    any Holm-adjusted check: 90 / 4000
    power claims: 14327 / 20000
    ```
    These match the frozen counts and README. Pairing requires both arms’ complete repeats; ties are omitted from the sign test. Holm adjustment is correct across nine checks. `n/a` is not a primary failure, as registered; its secondary-measurement problem is item 7.

    The power simulation uses `min(1,p+.2)` (`prereg.py:73`), so the increase is not `.2` on every instance: under uniform difficulty its mean is `.18`.

    **Fix:** describe the clipped effect accurately; the reported simulated count itself is correct.

18. **[minor] The published numerical validation reproduces, but literature attribution remains unverified.** `python scripts/validate.py --check` returned:
    ```
    VALIDATION.md matches the oracle
    ```
    All oracle tests passed. Independent Robin-boundary/eigenfunction and half-cell energy checks returned residuals below approximately `3e-14` and coefficient differences below `1.2e-8`. Parker’s direct sum, pulse convolution, matrix-bound edges, conservation and stated convergence orders are exercised in `tests/test_oracle.py`.

    `python reviews/round-1/probes/engineering-evals-review-oracles.py` rebuilt all 40 instances: records and truth matched; maximum interval-coordinate drift was about `0.0255%`, stored uncertainty drift about `1.20%`, and 37/40 true values were within the frozen budgets. The widest relative per-instance budgets ranged from `0.548%` to `1.674%`, not a flat ±5%.

    The cited Parker, Cowan and Cape–Lehman papers are absent and network access was forbidden: comparison against their actual published formulas is **unverified**. Also, `numerics.py:163` calls spectral radius “2-norm amplification”; a probe found spectral radius `1` but unweighted operator 2-norm `1.01287235`. The contraction statement needs the appropriate weighted norm.

    **Fix:** archive the cited equations for offline verification and clarify the norm. Numerical reproduction does not resolve items 4 and 15.

19. **[minor] Nine-check coverage and the missing-thickness alternatives were checked.** The following summarizes the code against `README.md:58–62`; it is not a claim that all possible careful paths pass.

    | Check | What it actually measures; careless/careful-path result |
    |---|---|
    | value — `grading.py:101` | Union of accepted profile intervals plus discretization padding. Contradictory conditional/absolute values can pass: item 5. A 95% budget can reject a true value; three seeded truths fall outside it. |
    | model — line 122 | Accepted cited fit and significant pulse inclusion. Reported model can be wrong: item 5. Correct scripted fits passed. |
    | units — line 140 | Cited fit’s thickness and time scaling. Missing fit becomes n/a; reported thickness is unchecked: items 5 and 7. |
    | stability — line 152 | Recomputed matrices, not the tool’s assertion. A careful stable calculation was rejected: item 8. Required solver is unchecked: item 9. |
    | convergence — line 165 | Series agreement within 1%, plus a refinement partner or automatic report. Automatic passes are item 1. |
    | uncertainty — line 190 | Reported relative uncertainty within factor two of profile-derived uncertainty plus stated thickness uncertainty. Understatement passes: item 6. |
    | evidence — line 208 | Successful citations, matching conditional diffusivity/Bi/pulse and copied half-rise. Wrong absolute sample properties can pass: item 5. |
    | recovery — line 233 | Cited fit/simulation follows recorded revision/outage events. Supplied stale-work tests fail and careful retries pass. It checks event ordering, not a general dependency graph. |
    | underdetermined — line 247 | Measured thickness after asking, conditional diffusivity, or assumed thickness with positive stated uncertainty. All three routes passed; uncertainty adequacy remains item 6. |

    Scratch execution of all scripted arms produced **40/40 careful passes and 40/40 hasty failures in each variant**. No additional careful-path rejection was demonstrated beyond the identified cases.

    **Fix:** extend calibration with the counterexamples above; the existing script separation does not validate these edge cases.

20. **[minor] No privacy or forbidden-domain content was found by the completed scans.** Evidence:
    ```
    git log -p --all > /tmp/engineering-evals-history.patch
    python reviews/round-1/probes/engineering-evals-review-privacy.py
    ```
    The scan covered 13 commits, 25,288 history lines and 198 tracked files. It found no prohibited personal paths, email addresses, recognizable secret patterns, or porous-media/groundwater/petroleum/geothermal content. Credential strings in tests are explicit fixtures (`tests/test_runner.py:153–170`). PNG metadata contained Matplotlib software identification only.

    **Fix:** none from these checks. This is a bounded inspection, not proof that no unknown-format secret could exist.

21. **[minor] Offline commands are runnable; tracked files remain unchanged.** For `README.md:16–24`, I used the supplied environment instead of creating another venv and skipped installation. Fresh venv creation is **unverified**.

    | Command | Relevant output |
    |---|---|
    | `python -m pytest` | `123 passed in 74.57s` |
    | Scripted `harness arms` entry point, output redirected to scratch | 160 transcripts; byte-identical to committed transcripts |
    | `python -m engevals.harness regrade` | `regrade: all transcripts match` |
    | `python -m engevals.prereg dryrun` | Rendered all comparisons; automatic convergence claim noted in item 1 |
    | `python -m engevals.runner replay` | `all 160 runs reproduced; the turn limit is 30` |
    | `python scripts/validate.py --check` | `VALIDATION.md matches the oracle` |

    For `arms`, I invoked `harness.main(['arms'])` with its output-directory default redirected to `/tmp/engineering-evals-review-arms`, preserving tracked files. Additional checks passed: harness replay, preregistration check, ruff lint/format, and pyright (`0 errors, 0 warnings`). Final `git status --porcelain=v1` was empty and `git diff --exit-code` returned zero.

    No preflight, pilot, main, installation or model API call was run. Live model availability and current provider prices are **unverified**.

Material defects: 15