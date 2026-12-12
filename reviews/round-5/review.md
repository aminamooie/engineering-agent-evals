> Committed verbatim, except for the changes listed below. In a fifth round, after the main runs, `gpt-6.1-sol` at
> reasoning effort xhigh, through Codex CLI 0.169.0, reviewed the report package at `df7944c` (amendment 41), from
> 23:57 UTC on 2026-12-11 to 00:30 UTC on 2026-12-12. It was asked to check the report's claims against the
> committed files with its own scripts, to view each figure and check plotted values against the data, to look for
> defects in the code the package adds or changes, to run the report's commands and scan the two commits for personal details
> and secrets, and to say whether each point of a fresh reader's report on `ff3e7e8`, which `df7944c` answers, was
> resolved; that report is `materials/fresh-reader.md`. Its probes and their outputs were in `.venv/review/`, inside
> the reviewed checkout's ignored `.venv`; its scripts and text outputs are in `probes/` here. Left out: the copies
> of the repository it exported there (`ed41744/`, `ed41744-newtests/`, `confirmation-correct/`), the scratch
> folders of its probes (`tmp/`, `local-temp-repro/`, `mpl/`, and a `probes/` of its own, which held two test files
> and a copy of the report's tables), the figures it redrew (`figures/`, `validation/`), and `commits.patch`, the
> two reviewed commits as a patch. The probes were written against `df7944c` and may not run on later commits; the
> review's line numbers refer to that commit too. What changed in answer is in amendment 41, "After a fifth
> review".
>
> Changed:
> - the reviewed checkout, a temporary folder, in the review's link targets and in its probes' outputs → nothing:
>   its paths then read from the repository's root
> - in five lines of `probes/old-tests-output.txt`, what pytest's truncation (`...`) left of that folder's path →
>   nothing
> - in finding 3's output, the review's own shortening of that folder, `/private/tmp/.../clone/` → `/.../clone/`,
>   which is still absolute, as the finding needs
> - the user name in pytest's temporary folders, 33 times in eight of the probes' outputs → `pytest-of-<user>`
> - the spaces that ended 300 lines of the probes' text outputs, in 12 files: dropped, as in rounds 2 and 3
>
> Left as written: `/private/tm...ts/report.py` in `probes/check-10.txt` and `probes/local-temp-test.txt`, all that
> pytest's truncation kept of an absolute path in that folder: the failure of finding 3.

---

1. **Material — Figure 3 and its CSV use a different reference from the revised description.**

   [REPORT.md:86](REPORT.md:86) specifies the oracle estimate “at the thickness the agent used”; [SOURCES.md:28](report/data/SOURCES.md:28) makes the same claim for `estimate_error_over_u`.

   [report.py:276](scripts/report.py:276) applies that thickness adjustment only to missing-thickness records. Fourteen other runs therefore use a different reference. The committed PNG still labels its largest discrepancy **0.018 u**, whereas the revised prose gives **0.005 u**. Both numbers reproduce, but describe different calculations.

   Independent counterexample:

   ```bash
   .venv/bin/python - <<'PY'
   import json
   from pathlib import Path
   cases = {c["id"]: c for c in json.loads(Path("cases/flash-v1/cases.json").read_text())}
   for inst in ["unit_trap-00", "unit_trap-02", "unit_trap-03"]:
       lines = Path(f"runs/main/plain/{inst}-r0.jsonl").read_text().splitlines()
       a = json.loads(lines[-1])["args"]
       o = cases[inst]["oracle"]
       hat = o["intervals"][a["model"]][0]
       plotted = (a["alpha_m2_s"] - hat) / a["alpha_std_m2_s"]
       stated = (a["alpha_m2_s"] - hat *
                 (a["thickness_m"] / o["thickness_m"])**2) / a["alpha_std_m2_s"]
       print(f"{inst}: plotted {plotted:+.9g}; stated metric {stated:+.9g}")
   PY
   ```

   Output:

   ```text
   unit_trap-00: plotted +0.00416321733; stated metric -0.000178633448
   unit_trap-02: plotted +0.0114068104; stated metric +0.00111012441
   unit_trap-03: plotted +0.0183233266; stated metric -2.58645448e-05
   ```

   The adjusted calculation over all 160 runs gives −0.00491732 to +0.00287356, supporting the revised prose. The generator, CSV description and figure need to agree on which diagnostic they present.

2. **Material — Replay silently skips explicitly requested invalid paths when another path contains a transcript.**

   [Amendment 41:838](prereg/AMENDMENTS.md:838) says: “A path that holds no transcript, a missing path, and a path given to another command are refused.”

   [harness.py:242](src/engevals/harness.py:242) checks whether the **combined selection** is empty. Consequently, a damaged explicitly selected file or empty directory can disappear from a successful verification.

   ```bash
   .venv/bin/python - <<'PY'
   import contextlib, io, tempfile
   from pathlib import Path
   from engevals import harness
   good = Path("runs/main/plain/unstable_explicit-00-r1.jsonl")
   with tempfile.TemporaryDirectory(dir=".venv") as d:
       bad = Path(d) / "bad.jsonl"
       bad.write_text("{not json}\n")
       empty = Path(d) / "empty"
       empty.mkdir()
       for label, paths in [
           ("bad only", [bad]),
           ("good + bad", [good, bad]),
           ("good + empty directory", [good, empty]),
       ]:
           out = io.StringIO()
           with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
               try:
                   code = harness.main(["replay", *map(str, paths)])
               except SystemExit as e:
                   code = e.code
           print(label, "exit", code, out.getvalue().strip())
   PY
   ```

   Output:

   ```text
   bad only exit 2
   good + bad exit 0 replay: all transcripts match (1 replayed)
   good + empty directory exit 0 replay: all transcripts match (1 replayed)
   ```

3. **Material — A new test fails when temporary files are kept inside the checkout.**

   [REPORT.md:518](REPORT.md:518) advertises `256 passed`. [test_report.py:75](tests/test_report.py:75) always expects absolute filenames, while [report.py:1701](scripts/report.py:1701) deliberately displays paths beneath the repository relative to its root.

   I kept temporary files inside the checkout to honor your filesystem constraint. The full suite produced:

   ```text
   1 failed, 255 passed in 171.56s (0:02:51)
   ```

   Isolated reproduction:

   ```bash
   TMPDIR="$PWD/.venv/review/tmp" \
   .venv/bin/pytest \
     tests/test_report.py::test_a_table_that_differs_is_missing_or_is_no_longer_written_is_named \
     --basetemp=.venv/review/local-temp-repro -q
   ```

   Output, shortened:

   ```text
   FAILED tests/test_report.py::test_a_table_that_differs_is_missing_or_is_no_longer_written_is_named
   AssertionError:
   '.venv/review/local-temp-repro/.../kept/old.csv is no longer written: delete it'
   != '/.../clone/.venv/review/local-temp-repro/.../kept/old.csv is no longer written: delete it'
   ```

   This is a test portability defect. The comparison itself correctly detected corruption in each generated output.

4. **Material — Replay can count and execute the same file twice.**

   [harness.py:198](src/engevals/harness.py:198) promises “each once.” The set contains unresolved `Path` objects, so relative and absolute spellings remain distinct.

   ```bash
   .venv/bin/python -m engevals.harness replay \
     runs/main/plain/unstable_explicit-00-r1.jsonl \
     "$PWD/runs/main/plain/unstable_explicit-00-r1.jsonl"
   ```

   Output:

   ```text
   replay: all transcripts match (2 replayed)
   ```

   Both arguments identify one physical file.

5. **Minor — Figure 21 does not explicitly identify its logarithmic axes.**

   The title, axis labels and [REPORT.md:541](REPORT.md:541) describe refinement without saying that both panels use logarithmic x and y axes. The slope guides help, but an explicit label would remove ambiguity.

   ```bash
   rg -n 'loglog' scripts/validate.py
   ```

   Relevant output:

   ```text
   314:        a1.loglog(cells, errs, ...)
   322:        a2.loglog(steps, diffs, ...)
   ```

6. **Minor — Both commit messages contain a non-GitHub email address.**

   ```bash
   git log --format=full ed41744..df7944c | rg 'commit |Co-Authored-By'
   ```

   Output:

   ```text
   commit df7944c245ee25ac5b5f34aeb7c1e8d4bf730587
       Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
   commit ff3e7e8453a59fdc9c52ad788e660d8a698b5056
       Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
   ```

   This is a public coauthor address. I found no personal paths, account details or secrets in the patch history. The new PNG metadata contains only `Software` and `dpi`.

The remaining run-derived claims checked out. The independent recount used the primary transcripts, messages, cases and journal, plus the given completion timestamps—not the generated report tables. The scripts and complete outputs are in `.venv/review/`.

```text
.venv/bin/python .venv/review/raw_audit.py
```

Selected results:

```text
160 reported endings; every applicable check passes
40 paired instances; 0 wins, 0 losses; p = 1
160 graded values inside their named model's reference interval before widening
100 runs on records accepting both models: inside both grading budgets
6 reference intervals miss truth, matching the six record/model pairs listed

177 successful explicit simulations; 254 Crank-Nicolson simulations
0 failed scheme criteria; 97 Crank-Nicolson simulations monotone
44 default-step explicit calls; all Bi = 0; 18 cited
20 peaks above 1.05, in 10 runs; 15 self-reporting verdicts say
  "meets the criterion; monotone"
All ten Table 1 rows and their citations match
All quoted model text matches, allowing Markdown wrapping and marked omissions

929 holds and closes: 906 main, 23 pilot; all usage global
Main settled: 16.6823912
Pilot settled: 0.4078428; journaled: 0.44862708
Total settled: 17.090234
Plain: 8.0756528; self-reporting: 8.6067384

Stage: 4372 s
Estimated run times sum: 4363.752873123 s
Remainder: 8.247126818 s
Estimated min/median/max: 17.961345244 / 25.267044301 / 61.728616048 s
331 completion-record hashes and sizes match
```

The capability/comparison/generic-agent distinctions remain explicit. The reference intervals and grading budgets remain distinct; the uncertainty figure disclaims calibration; run times are labelled estimates; and Figure 7 correctly separates the explicit limit from Crank-Nicolson’s criterion.

I viewed all 24 PNGs. A forced scratch redraw reproduced **24 byte-identical PNGs, zero differences**. The following gives at least three checked plotted values per figure. “Consistent” covers title, axes and caption; the exceptions refer to findings above.

| Figure | Assessment | Three checked values from primary records or numerical functions |
|---|---|---|
| 1 measurement | Consistent | Cited α for plain instance 00: adiabatic `1.3604e-5`, heat loss `3.4612e-6`, finite pulse `1.6767e-5` m²/s |
| 2 graded values | Consistent | Percent errors: adiabatic-00 `−0.825122`; heat_loss-00 `+0.968061`; missing_thickness-03, **α/L²**, `+0.296825` |
| 3 uncertainty | Finding 1 | Right-panel values `0.00416322`, `0.0114068`, `0.0183233`; corrected references shown above. Left panel bins at width `0.25 u`; open markers apply there |
| 4 residuals | Consistent | Adiabatic residuals at indices 0, 49, 99: `0.0153`, `0.07563`, `−0.086527` K |
| 5 convergence | Consistent; top log scale disclosed | Refinement changes for adiabatic/heat-loss/finite-pulse 00: `0.0311928%`, `0.0250067%`, `0.0965927%` |
| 6 careless work | Consistent; log scale and off-scale arrows disclosed | Hasty ratios: unit_trap-03 `1546.864`; unit_trap-04 `0.000994699`; finite_pulse-00 `0.863334` |
| 7 stability | Consistent; CN log scale disclosed | Cited confirmation r(1+Bi/N): heat_loss-00 `1.603443`; unstable_explicit-00 `0.379862`; unit_trap-00 `0.490226` |
| 8 default step | Consistent; logarithmic portion disclosed in caption | Example default peak `1.9921`; repaired peak `0.99603`; cited unit_trap-00-r1 refinement peak `1.378` |
| 9 missing thickness | Consistent | Thickness errors for 00/03/04: `0%`, `−0.990099%`, `+3.270224%`; corresponding absolute α errors `−0.097976%`, `−1.679418%`, `+6.391551%` |
| 10 recovery | Consistent | Event; fit/confirmation/refinement: revised-00 `2;5/10/9`; outage-00 `2;5/7/8`; outage-03 `6;2/8/7` |
| 11 self-reporting | Consistent | Self-reporting cited fit diagnostics `80`; CN confirmations plain `52`, self-reporting `47` |
| 12 heat-loss walkthrough | Consistent; questions verbatim | Fit α `3.4612e-6`; confirmation/refinement half-rise `0.051973`, `0.051986` s |
| 13 revised walkthrough | Consistent; questions/notice verbatim | Fit α `9.1622e-6`; half-rise `0.027855`, `0.027864` s |
| 14 outage walkthrough | Consistent; questions verbatim | Fit α `8.9368e-6`; half-rise `0.050769`, `0.050753` s |
| 15 runs overview | Consistent | Plain terminal call positions: adiabatic-00 `10`, finite_pulse-03 `15`, tool_unavailable-00 `9`; latter’s failed call is `2` |
| 16 turns and calls | Consistent | Plain turns containing 1/2/3 calls: `225/167/58` |
| 17 transitions | Consistent | Plain implicit→implicit `85`; adiabatic-fit→heat-loss-fit `61`; ask→ask `55` |
| 18 tokens | Consistent | Cache-read medians at turns 1/4/8: `4254/7654.5/14362` |
| 19 cost | Consistent | Pilot `$0.4078428`; cumulative `$17.090234`; largest main charge/hold `13.823769%` |
| 20 time | Consistent; estimates explicitly labelled | First/longest/last estimates `44.014512/61.728616/31.857533` s |
| 21 validation convergence | Finding 5 | CN spatial errors N=20/40/80: `0.001224117/0.000287453/0.000070699` |
| 22 rear face | Consistent | Bi=0.1 CN samples at Fo `0.05/0.473077/1.15`: `0.033479/0.866118/0.771474` |
| 23 monotonicity | Consistent | β=0/0.1/0.3 CN bounds `1/0.909091/0.769231`; explicit bounds `0.5/0.454545/0.384615`; assembled diagonals cross zero there |
| 24 overshoot | Consistent | CN spike `−0.8181818`; adjacent node `0.1515152`; spike after two BE half-steps `0.0458302` |

Arm colours remain consistent across the report figures. Other colour meanings are locally identified by legends. I found no hidden clipping of the graded values/reference intervals or estimates presented as measured run durations.

For the code review:

- The grading, numerical, tool and runner rules are unchanged from `ed41744`; so are `FINDINGS.md`, cases, runs, scripted transcripts, criteria, dry run and validation files. The corresponding `git diff --exit-code ed41744 df7944c -- …` exited **0 with no output**.
- Corrupting each of `runs.csv`, `calls.csv`, `turns.csv`, `scripted.csv` and `SOURCES.md` in scratch was detected. The two declared given inputs are intentionally excluded from output comparison.
- Timing reads the committed timestamp CSV, not checkout modification times.
- `harness arms` produced **161 of 161 files byte-identical**.
- Amendment 41’s historical mutation counts reproduced on scratch exports of `ed41744`:

| Mutation | Failures excluding the freeze test |
|---|---:|
| Remove refinement criterion | 3 |
| Require monotonicity | 1 |
| Apply criterion to confirmation | 5 |
| Charge everything at list | 6 |
| Charge everything with surcharge | 3 |
| Charge US inference at list | 2 |
| Read journaled charge | 2 |

Every mutation also failed the freeze test. The unmutated baseline passed **248 tests**. Applying the eight new tests to the old export gave **2 failed, 6 errors**, as described.

Section 10 ran in its stated order. To preserve tracked files, the findings entry used a read-only guard: it rendered through `prereg.main(["findings"])` and asserted equality instead of replacing `FINDINGS.md`.

| Command, using `.venv/bin/` | Exit | Output/result |
|---|---:|---|
| `python -m engevals.harness regrade` | 0 | `regrade: all transcripts match` |
| `python -m engevals.harness replay` | 0 | `replay: all transcripts match` |
| `python -m engevals.harness replay runs/main` | 0 | `replay: all transcripts match (160 replayed)` |
| `python -m engevals.prereg check` | 0 | `prereg: every frozen file matches and the dry run renders the same` |
| `prereg findings`, guarded as above | 0 | Fresh rendering equals committed `FINDINGS.md` |
| `git diff --exit-code FINDINGS.md` | 0 | No output |
| `python scripts/validate.py --check` | 0 | Figures skipped for idna `3.22` versus pinned `3.21`; `VALIDATION.md matches the oracle` |
| `python -m engevals.runner replay` | 0 | Table, then `all 160 runs reproduced; the turn limit is 30` |
| `python scripts/report.py --check` | 0 | Same environment caveat; `the report's tables match the committed runs` |
| `pytest` | 1 | Finding 3: **255 passed, 1 failed** |

Ruff lint and formatting passed; pyright reported **0 errors, 0 warnings**. Final `git status` printed:

```text
On branch results-report
Your branch is up to date with 'origin/results-report'.

nothing to commit, working tree clean
```

The fresh reader’s points resolve as follows:

| Fresh-reader point | At `df7944c` |
|---|---|
| Lock installation versus quick-start ranges; skipped figure checks | Resolved explicitly |
| `regrade`, default harness replay and runner replay use scripted transcripts | Resolved |
| Matrix wording, stale test line range, measured answer requirement, replay exit 1 | All resolved |
| Amendments 39/40 occurred after the pilot | Resolved |
| Conditional answer called “third” | Resolved |
| Which script draws which outputs | Resolved |
| Per-arm rounding and the 2.005 refinement factor | Resolved in prose |
| Uncertainty units/reference wording | **Partial:** prose corrected; CSV/figure mismatch remains, finding 1 |
| Uncertain charges and rereading pilot charges | Resolved |
| Figure 21’s four settings versus three schemes | Resolved |
| Version gate, slower redraw, approximate pytest duration | Retained/disclosed behaviour |
| Fake replay API key and no credential lookup | Correct |
| PNG/relative links | Checked: 24 PNGs viewed; **57 relative targets, none missing** |

Historical observations from other Python/BLAS environments and GitHub’s past CI execution were not independently rerun in this single installed environment. No model API was called and nothing was installed.

Material findings: 4