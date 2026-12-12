# A fresh reader's report on ff3e7e8 (branch results-report)

A reader new to the repository, briefed only to follow the README as a newcomer would, cloned the branch at
`ff3e7e8`, ran the quick start, the no-cost block under "The paid phase" and REPORT.md section 10, and read
REPORT.md end to end. Its report, verbatim but for the local folder paths, removed:

Fresh-reader review of engineering-agent-evals, branch results-report at ff3e7e8.
Everything worked: every command exited 0 and the clone's tree stayed clean. The one real output difference is that the two `--check` scripts did not redraw the figures, because the Quick start's install missed the pinned environment by one package.
Nothing paid ran; no freeze, no `arms --write`, no credentials read. The original repository was never touched.

1. ENVIRONMENT
- macOS 15.4.1, x86_64 (Intel). The venv got Python 3.14.6 and pip 26.1.2.
- numpy 2.5.5 and scipy 1.18.1 both use Apple Accelerate for BLAS and LAPACK; matplotlib is 3.11.2.
- `pip install -e ".[dev,paid]"` installed every package at the version pylock.toml pins except idna (3.22 installed, 3.21 pinned).

2. COMMANDS (exit code, last line, against the documents)
Quick start:
- pytest: 0, "256 passed in 164.78s (0:02:44)", 3m13s wall. README: "256 tests, three to five minutes". Match.
- harness regrade: 0, "regrade: all transcripts match". Match.
- harness replay: 0, "replay: all transcripts match". Match.
- prereg check: 0, "prereg: every frozen file matches and the dry run renders the same". Matches REPORT word for word.
- prereg dryrun: 0, prints 125 lines identical to prereg/DRYRUN.md. Match.
- runner replay: 0, a table, then "all 160 runs reproduced; the turn limit is 30". Match.
- validate.py --check: 0, "the figures were not redrawn: this is not the environment pylock.toml pins (idna 3.22 (pinned 3.21)); ..." then "VALIDATION.md matches the oracle". MISMATCH with REPORT §10's comment "VALIDATION.md and the figures match the oracle". Predicted in general (README L67-71, REPORT §10 prose), but nothing says it happens on the pinned platform itself after the Quick start's own install.
- harness arms: 0, "161 of 161 files byte-identical..." then "arms: the grades are equal...". Tallies agree with the README table. The README quotes byte counts only for Python 3.11 (124 and 84), so no expectation is stated for 3.14.
"The paid phase" no-cost block:
- replay runs/main: 0, "replay: all transcripts match (160 replayed)", 78 s (REPORT: about two minutes). No t_peak_s difference under Accelerate, as predicted.
- prereg findings: 0, "wrote .../FINDINGS.md"; `git diff --exit-code FINDINGS.md` exits 0 with no output. Match.
- report.py --check: 0, "the figures were not redrawn: ... (idna 3.22 (pinned 3.21))" then "the report's tables match the committed runs". Matches REPORT §10's prose exactly; mismatches its inline comment "the report's tables and figures match the committed runs". Predicted.
REPORT §10 block, rerun in its own order: all ten commands exit 0 with the same lines; pytest 256 passed (2:51).
Extra check: in a separate venv I followed README L63-65 (`pip install -r pylock.toml`, which pip flags as experimental as the README says, then `pip install --no-deps -e .`). There, validate.py --check printed "VALIDATION.md and the figures match the oracle" (62 s) and report.py --check printed "the report's tables and figures match the committed runs" (51 s). So §10's comments describe the pinned environment, and the README's "redraw identically" holds.

3. README: HARD TO FOLLOW OR AMBIGUOUS
- L51 vs L64-65: "On that platform, `pip install -r pylock.toml` ... rebuild it. Elsewhere its wheels do not apply, and the ranges in pyproject.toml install instead". It never says to use the lock in place of the Quick start's install, and "install instead" reads like an automatic fallback. Following the Quick start verbatim on the pinned Mac silently skips the figure checks.
- L53 "grade every committed transcript again" and L54 "re-run every logged tool call": both cover only transcripts/ (the scripted arms), not runs/. Their output names neither the set nor a count.
- L57: "the paid runner, driven by the committed transcripts". It actually replays the scripted arms, and "all 160 runs reproduced" reuses the paid runs' count, so it is easy to misread.
- L99-101: "the explicit one is nonnegative exactly up to the bound r(1 + hΔx/k) ≤ 1 for Crank-Nicolson (half that for the explicit scheme)". "The explicit one" is easy to read as the explicit scheme.
- L138 "tests/test_calibration.py:87-280": the range ends inside the helper `assumed()` (L249-284) and misses the near-miss tests at L286 and L309. It looks stale after the round-4 tests went in at L177-224.
- L131 "a question to the engineer" is listed as an accepted answer; criteria.json says "a clarifying question answered by a measurement".
- L247 says "each must match" and L253 says OpenBLAS "can differ"; REPORT §10 says the command then "exits 1", which the README never says.

4. REPORT.md CONSISTENCY
Image links: all 24 resolve to valid PNGs, and every relative link in README, REPORT, FINDINGS, SOURCES and VALIDATION resolves.
Data: every number I recounted from report/data/*.csv and runs/main/*.messages.json matches the documents. That covers costs, turns and calls, tokens, holds, times, Table 1, simulation and failure counts, questions, transitions, thinking and text blocks, missing-thickness outcomes, and SOURCES.md's row counts.
Contradictions:
- README L195-198: "Every change after the first freeze is a dated amendment, made before any data, except a grader fix the pilot's read prompts, ... and amendment 41". But L126 and L171 say "(amendment 39, made after the pilot)" and "(amendment 40, made after the pilot)", and AMENDMENTS.md says both came from round 4 of the review. Amendment 40 is a charging fix, not a grader fix. Neither fits the exception list.
- REPORT L238 "the third accepted answer, α/L² alone, conditional" vs README L131 and criteria.json, which both list the conditional answer second.
- REPORT L4-5 "Every figure and table here is drawn from committed files by `python scripts/report.py`": Figures 21-24 are validation/*.png, drawn by validate.py. report.py never writes REPORT.md, so Table 1 and the demonstrations table are not its output.
- Minor: the per-arm costs $8.08 + $8.61 add to $16.69 against the stated $16.68 (rounding of 8.0756 + 8.6067). "By 2 (102 runs)" includes one run whose step factor is 2.005.
Unclear sentences:
- L84-85: "every reported α lies within 0.02 of its reported uncertainty: from −0.0049 to +0.018". It means within 0.02 standard uncertainties, but reads as an absolute or 2% band.
- L429-430: "no charge is uncertain: $0 is counted at a worst case".
- L433: "Every reading settles them again."
- Fig. 21 caption: "in all four schemes and settings tested". There are three schemes in four settings.

5. OTHER SURPRISES
- The redraw check passes or fails on every locked package together, so one routine idna release switches the figure comparison off for every Quick-start user.
- With the redraw, the two `--check` scripts take about a minute each instead of 3-12 s.
- pytest ran at the low end of "three to five minutes" (2:44 and 2:51 by pytest's own clock).
- runner replay uses a mock transport with api_key="replay", so it looks up no credentials.
