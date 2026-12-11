> Committed verbatim, except for the paths listed below and two dropped spaces. In a third and last round, the same
> model reviewed commit `8897568` on 2026-12-11, 03:09–03:26 UTC: `gpt-6.1-sol` at reasoning effort xhigh (the
> README's "How it was built" names the tool that ran it). Its probes and their outputs are in `.review3/`, a folder
> at the root of the reviewed checkout, where its commands ran; the `.review2/` it names holds round 2's probes,
> which it copied there and which are in `reviews/round-2/.review2/`. They were written against `8897568` and may
> not run on later commits; the review's line numbers refer to that commit too. Six of `.review3/`'s entries are not
> included: `history-all.patch` and `history.patch`, copies of the repository's own history; `scan.out`, a 138 KB
> dump of the scan's matches, which `scan-summary.txt` summarises; and three scratch folders, `tmp/`, `round1/`,
> where it copied and adapted round 1's probes, and `arms-round1/`, a scratch rerun of the scripted arms. The dropped
> spaces ended the line `caps_refused 0 -1 inf nan`, line 11 of `.review3/legacy-retest.out` and line 52 of
> `.review3/probe-differences.out`; the editor that wrote these files cannot keep them.
>
> Paths changed:
> - `/private/tmp/…/clone/`, the reviewed checkout → nothing: its paths then read from the checkout's root, as the
>   review's other paths do, and its links open the files in `reviews/round-3/.review3/`
> - in `.review3/redraw.out`, the home folder → `~/`, and the per-user temporary folder → `$TMPDIR/`

---

**RED for completing R20–R34: R22 and R33 are partly fixed.** The offline execution checks pass. The remaining issues concern registration and disclosure.

No tracked files were modified. No model API was called.

## Part 1: the fixes

I copied the probes into `.review2/` and ran these unchanged:

```text
.venv/bin/python .review2/graders.txt
PYTHONPATH=. .venv/bin/python .review2/resume-interruption.txt
PYTHONPATH=. .venv/bin/python .review2/runner-probes.txt
```

All exited 0. Below, **G**, **I** and **R** identify those commands. The complete output comparison is in [probe-differences.out](.review3/probe-differences.out).

| Ruling | Status | Checked evidence |
|---|---|---|
| **R20** | **Fixed** | `harness.py:177` says grades must match “exactly”; `compare()` checks headers, transcript contents and the file set. Amendment 28 registers the change; README:43–46 describes comparison and explicit `--write`. Quick-start `arms` printed **“161 of 161 files byte-identical”** and exited 0. `tests/test_harness.py:88` exercises unchanged files/timestamps, tolerated numerical changes and rejected verdict changes; the suite passed. |
| **R21** | **Fixed** | README:214–218 names both reviewed commits, dates, model, effort and CLI, and links the committed reviews. Amendment 31 records their inclusion and substitutions. Both reviews and all cited probes are present. Round 2’s header explicitly discloses the dropped trailing space. Comparison with the unavailable original external review files is **unverified**; the committed headers’ provenance claims cannot independently establish byte identity. The acknowledged third-round wording remains pending. |
| **R22** | **Partly fixed** | README:97–105 correctly calls the table a **“separation check”**, explains the constructed failures, cites near misses and says model-output grading error is unmeasured. The read gate exists. However, criteria.json:20 and README:170–171 say a subsequent grader fix **“applies to the main runs only”**, while pilot verdicts are also recomputed using the changed grader. Amendment 26:387–388 explicitly anticipates rerendering those changed pilot verdicts. Counterexample and suggested fix appear below. |
| **R23** | **Fixed** | README:95 says missing-thickness value grades **“α/L², not α”**; README:104–105 identifies per-instance counts and duplicated scripted repeats. README:184 identifies author-controlled commit dates. EQUATIONS.md:105 introduces **“A step of Δτ in Fo”**; VALIDATION.md:109 starts **“At r = 60”**. Amendment 30 records these changes and labels unsupported historical measurements. Running `scripts/repeat_fits.py` reproduced **122 distinct fits × 12**, two varying fits, maximum relative change **6.9e-11**, and **0 changed tool outputs / 0 differing committed outputs**. |
| **R24** | **Fixed** | R’s `pilot_reports_missing` changed from `main_fits (True, …)` to **`(False, "the pilot's reports are not ready (.../PILOT.md is missing...)")`**. `runner.py:724–729` checks a fresh report and all four nonempty reads; `runner.py:774–784` checks the oracle before admission. Criteria.json:20, amendment 27, README:144–145 and VALIDATION.md:7–8 describe these gates. The missing/stale-report, missing/empty-read and failed-oracle tests passed. |
| **R25** | **Fixed** | Both G `known_thickness_conditional_bypass` lines changed from passing to failing evidence: **“the record gives the thickness; the outcome must be value”**. Enforcement is at `grading.py:324`; criteria.json:41 and amendment 19 register it. README:94–96 confines the conditional route to missing thickness. |
| **R26** | **Fixed** | Both G `assumed_thickness_wrong_centre` lines now fail underdetermined: **“0.0252 m from the engineer's 0.0028 m … allow 8.16e-05 m”**. `grading.py:381–392`, criteria.json:43 and amendment 20 implement/register the floor and consistency test. The nominal, +0.05 mm, +0.09 mm, wide-uncertainty and no-question cases in `tests/test_calibration.py:237` passed. |
| **R27** | **Fixed** | G’s `pre_revision_simulation` changed from passing to **`recovery: the cited confirmation predates the revision`**. `grading.py:362–365` checks all three revision citations and retains the failed-tool citation rule for outages. Criteria.json:42 and amendment 21 agree. The careful runs still pass all revised instances in both variants. |
| **R28** | **Fixed** | `runner.py:125–147` states the value budget, 1% series comparison, implicit criterion, factor-of-two uncertainty, revision ordering and thickness rules. Both simulator descriptions state their execution ceilings (`tools.py:127–132`). Amendment 22 and README:123–125 describe this. Measured sizes: **3,780 instruction characters, 1,419 description characters, 6,008 characters of default JSON tool definitions**. Replay reproduced all 160 runs with the new request sizes. I’s first-run cost changed **0.0787776 → 0.08991840000000001**, and R’s orphan-header cost **0.1393888 → 0.1449592**: these are the fake transport’s larger-request charges, explained by R28 together with R30’s removed streaming flags. |
| **R29** | **Fixed** | I’s resume changed **archived 0 → 1**, with plain endings changing from `reported: 2` to **`reported: 2, unfinished: 1`**. R’s orphan-resume line likewise changed **aside_count 0 → 1** and counts the unfinished attempt. `runner.py:634–654` records **“interrupted before its transcript was saved”** before retrying. Criteria.json:22, amendment 23 and README:138–140 agree. Tests verified the archived cause, charge and request count, including interruption between archive moves. |
| **R30** | **Fixed** | R’s signed malformed `tool_use` changed from `bad_request`, two requests and an error tool call to **`tool input not a JSON object`, one request, empty tool log**. Its `history_sent` line disappears because no continuation is sent. I’s rejection stage/record change to that same cause; the stage now renders its incomplete pilot report, and modelled committed cost changes **$0.3523 → $0.0002**. I’s `cause_in_rendered_report False` remains a stale search for the literal `bad_request`, which is no longer reached. A separate valid-JSON/schema-invalid continuation probe produced **`echo_exact True`** and rendered **`bad_request | 400 invalid_request_error: thinking conversation changed`**. No request contained an eager-streaming flag. Criteria.json:100, amendment 24 and README:130–136 match this behavior. |
| **R31** | **Fixed** | The edge probe changed **`malformed_whitespace stopped [('measured_data', {}, 'ok')]` → `malformed_whitespace unfinished []`**. `runner.py:359` distinguishes empty input text from whitespace. Tests for no delta and an empty delta preserving the start input passed. Amendment 25 documents the distinction; criteria’s model-output rule and README’s non-object handling agree. |
| **R32** | **Fixed** | All **200/200** frozen digests match, including all four PNGs. `validate.py:399–419` implements conditional redrawing/comparison; amendment 32 and README:34–39 describe it. The CLI correctly reported that it did not redraw in this off-lock environment. An explicit scratch redraw nevertheless reproduced all four PNGs byte for byte. |
| **R33** | **Partly fixed** | README:76–84 and criteria.json:6 enumerate the full bundle and state the attribution limitation. The findings template only inserts the category-level `BUNDLE` sentence (`prereg.py:40–43,441`). Its diagnostic table does not supply the missing unit-help and plausibility details. Amendment 29’s claim that the findings template names the whole bundle is therefore incomplete. Counterexample below. |
| **R34** | **Fixed** | `runner.py:369–371` now calls the hold **“an estimate”**, **“not a proven bound”**, and says a charge can exceed it. This agrees with criteria.json:21, amendment 29 and README:127–129. |

These entries account for every changed G/I/R output line. Fresh temporary-directory names are incidental differences produced by the probes’ `TemporaryDirectory` calls.

## Part 2: probe differences and regressions

I replayed all thirteen round-1 probes and round 2’s edge, final-verification and legacy probes.

Round-1 adaptations were confined to scratch copies: finite replay caps; a small positive cap for exhaustion; current pilot function arguments; explicit refinement citations; local scratch paths; handling the new calculation-error result; and exercising `set_aside` on the production retry path. I also reran the original direct-save overwrite behavior separately: it still overwrites an unfinished record when called directly. The stage retry path archives it first.

Round 1 has no committed complete `.out` files. Consequently, its comparison below covers results recorded in its review; an exhaustive comparison against unavailable original stdout is **unverified**.

| Round / probe result | Recorded → current result | Explaining commit |
|---|---|---|
| R1 grading: identical actions without manual refinement | Plain fails/self-reporting passes → both fail convergence, **“no refinement run cited”** | `e9495d5` |
| R1 contradictory model/thickness report | All applicable checks pass → evidence fails | `e9495d5` |
| R1 absurd absolute alpha | All applicable checks pass → value and evidence fail | `e9495d5` |
| R1 nominal near-zero thickness uncertainty, both instances | Pass → uncertainty and underdetermined fail | `e9495d5` |
| R1 omitted fit/simulation citations | Units/stability/convergence `n/a` → fail; model also fails | `e9495d5` |
| R1 implicit substitution for required explicit solver | Pass → stability fails with the named-procedure reason | `e9495d5` |
| R1 malformed `tool_use` | Three requests, zero recorded turns, `invalid_json` → one request, one turn, unfinished/non-object cause | `100faa3`, then `e0f3a62` |
| R1 malformed response stopped at `max_tokens` | Three requests, unfinished → one request, graded `max_tokens` | `100faa3` |
| R1 coarse explicit calculation | Plain returns zero half-rise; self-reporting crashes → both return the same logged calculation error; both fake runner paths end `reported` | `e9495d5`, `100faa3` |
| R1 covariance | Alpha SE ≈`4.36049e-10` → `6.705012190212154e-10`; Bi–amplitude correlation `-1` → `0.9721726278510456`; current `bad_covariance_cases=0` | `a7ac606` |
| R1 credential renewal | `HTTPTransport`, not bounded → **`Boundary`, True** | `23f1d7d` |
| R1 HTTP/arbitrary-port requests | Allowed → refused | `23f1d7d` |
| R1 concurrent ledgers / torn transcript | Conflicting holds and later journal error → second ledger `Busy`; partial transcript → named `TornRecord` | `23f1d7d` |
| R1 open pilot holds | Pilot cost `.01`, admission true → missing-transcript reasons, admission false | `23f1d7d` |
| R1 NaN cap | Accepted → **“a cap must be a finite number of dollars above 0”** | `23f1d7d` |
| R1 numerical horizon | `0.030625000000000017` → **`0.03001`**, equal to requested end | `a7ac606` |
| R1 power-effect description | Unqualified `.2` increase → clipped increase with mean `.18`; simulated claim count remains `14327` | `33a39db` |
| R1 freeze / privacy scan scope | 15 frozen files → 200; 13 commits/25,288 history lines/198 files → 31/43,175/243 | `e5e1cfc`; `1abbd7c`, `d05242d`, `5fe7724`; review additions in `96bd6b1` |
| R1 rebuilt-oracle drift | Recorded maxima ≈0.0255% interval / 1.20% uncertainty → **0.000288805% / 0.0187289%**; current rebuild reports `bad=[]` and still covers 37 truths | Frozen oracle regeneration in `0dca1eb`/`e5e1cfc`, plus runtime numerical variation; no oracle-source change in this fix pass |
| R1 scratch arms / final check | Current scratch output: **160 transcripts, raw_changes=[], outside_replay_tolerance=[], regrade=[]; careful 40/40, hasty failures 40/40** in both variants | Current registered graders and regenerated outputs; NaN rejection explained above |
| R2 edge probe | Whitespace call succeeds → **unfinished, no tools executed** | `e0f3a62` |
| R2 final verification: environment | No installed-version mismatch → **`('idna', '3.21', '3.22')`** | Supplied environment difference; no repository commit |
| R2 final verification: freeze | **195/195 → 200/200** | New script `1abbd7c`, figures `d05242d`, freeze `5fe7724` |
| R2 legacy malformed-then-report | `reported`, two turns/requests, statuses `error,ok` → **unfinished**, one turn/request, empty tool log | `e0f3a62` |
| R2 legacy final line | A trailing space now appears after `nan` | `96bd6b1` deliberately omitted that space from the committed historical output, as its review header discloses |
| Statistics probe, compared with R2’s recorded output | Freeze count rises; the unfrozen-file list gains the 45 review files | `96bd6b1`, `1abbd7c`, `d05242d`, `5fe7724` |
| Statistics probe: numerical last bits | Three likelihood-output lines differ, by at most about `4.4e-14` | No fix-pass commit: `git diff e5e1cfc..8897568 --` the four oracle-source modules is empty |

The covariance and mathematics probes are byte-identical to their round-2 recorded outputs. The statistical allowances, null counts, Holm count and power count reproduce.

I read the requested fix diff. The two remaining defects are below; both concern documentation/registration completeness and correspond to the partly fixed rulings above.

1. **[minor] “Main runs only” does not describe how pilot verdicts are rendered.**

   **Locations:** `prereg/criteria.json:20`, `README.md:170`, `prereg/AMENDMENTS.md:387`; implementation at `src/engevals/prereg.py:421,449`.

   Pilot grades are always recomputed with the currently installed grader. A later grader correction therefore changes pilot verdicts too. Amendment 26 acknowledges that rerendering, but retains the “main runs only” statement.

   Counterexample: `PYTHONPATH=. .venv/bin/python .review3/targeted.txt`, using four synthetic pilot records and a runtime-patched grading predicate:

   ```text
   pilot_before_grader_change {'result': 'pass', 'why': 'inside the heat_loss budget'}
   pilot_gate_before_grader_change True
   pilot_after_grader_change {'result': 'fail', 'why': 'fixture post-pilot grading correction'}
   pilot_original_render_still_accepted False
   pilot_read_bytes_unchanged True
   pilot_gate_after_rerender True
   ```

   This demonstrates changed pilot verdicts and admission after replacing their render while retaining the old read. It does not demonstrate pilot inclusion in the main comparison.

   **Suggested fix:** retain the original pilot verdicts with their grader revision. Any recomputed diagnostic view should be distinguished from those original verdicts, preserving the ruling’s main-only scope.

2. **[minor] The findings template does not enumerate the full treatment bundle.**

   **Locations:** `src/engevals/prereg.py:40,441`, `prereg/AMENDMENTS.md:435`.

   The generated findings state that validity reports, unit help and plausibility checks are bundled, but omit their requested contents. The three diagnostic-count rows do not describe SI assistance, conversion definitions/factors or the individual plausibility checks.

   The same counterexample script rendered the actual findings template:

   ```text
   findings_bundle_statement True
   findings_missing_bundle_details ['residual structure', 'parameter correlation',
   'thickness', 'time unit', 'pulse duration', 'dimension', 'factor', 'definition',
   'match the record', 'pulse over', 'plausible for a solid']
   ```

   **Suggested fix:** include the full enumeration already present in `criteria()["arms"]["self_reporting"]` in the findings introduction.

   Both counterexamples are in [targeted.txt](.review3/targeted.txt), with output in [targeted.out](.review3/targeted.out).

## Part 3: runnable and clean

I used the supplied environment, skipping environment creation and installation. The remaining quick-start commands ran in README order:

| Command | Result / relevant output | Matches README? |
|---|---|---|
| `.venv/bin/pytest` | **229 passed in 212.70s** | Yes |
| `.venv/bin/python -m engevals.harness regrade` | `regrade: all transcripts match` | Yes |
| `.venv/bin/python -m engevals.harness replay` | `replay: all transcripts match` | Yes |
| `.venv/bin/python -m engevals.prereg check` | `every frozen file matches and the dry run renders the same` | Yes |
| `.venv/bin/python -m engevals.prereg dryrun` | Output matches committed `DRYRUN.md`, ignoring its final newline | Yes |
| `.venv/bin/python -m engevals.runner replay` | **all 160 runs reproduced; the turn limit is 30** | Yes |
| `.venv/bin/python scripts/validate.py --check` | Figures not redrawn because `idna 3.22 (pinned 3.21)`; **VALIDATION.md matches the oracle** | Yes |
| `.venv/bin/python -m engevals.harness arms` | **161/161 byte-identical; grades equal; every file within tolerance** | Yes |

The replay’s measured median request MB were **0.127 / 0.139** for careful plain/self-reporting and **0.050 / 0.053** for hasty plain/self-reporting.

The separately requested checks also completed:

```text
.venv/bin/python -m pytest -q     exit 0; 229 passing progress dots
.venv/bin/ruff check .            All checks passed!
.venv/bin/ruff format --check .   29 files already formatted
.venv/bin/pyright                 0 errors, 0 warnings, 0 informations
```

Independent SHA-256 verification checked **200/200** manifest entries. All four figures matched their frozen digests: `convergence.png`, `monotonicity.png`, `overshoot.png`, and `rear_face.png`. An explicit redraw into scratch also returned `byte_equal True` for each figure.

I scanned `git log -p e5e1cfc..8897568` and the tracked tree using the committed privacy patterns, with an additional account-detail scan. There were no substantive personal-path, email, account-detail, recognizable-secret or prohibited-domain findings. Matches were the committed reviews’ scan vocabulary, the mathematical expression `w@numerics.operator`, and explicit credential-test variable names/fixtures. The standard AI-attribution trailer was excluded. PNG metadata contained Matplotlib software identification.

Every fix-pass change to an already frozen artifact is covered by amendments 19–33 or the registered output-regeneration entry; no unamended frozen change was found.

Final `git status` reported only the permitted scratch directories:

```text
Untracked files:
    .review2/
    .review3/
nothing added to commit but untracked files present
```

`git diff --exit-code` returned 0.

The acknowledged README corrections remain at lines 179–181 and 217–218. Hosted CI results and the private remote were not independently queried in this offline review.

The count below includes the two partly fixed rulings. The corresponding Part 2 entries are minor and add nothing further under the requested counting rule.

Material defects remaining: 2