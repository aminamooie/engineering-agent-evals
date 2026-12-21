# Verify a checkout

The [lab](../lab/README.md) runs from extracted files. The computational checks below use a terminal at the repository root. They require no service account, API key, live model session or running container. Package installation, the first Pyright setup and optional browser setup may need the network. The examples use a POSIX shell.

## Pick the question you want to check

| Question | Command | Required installation |
|---|---|---|
| Are the historical files intact? | `python3 -S -m lab.provenance` | Python 3.11–3.13 |
| Can I reproduce the physical targets, plotted data and paired counts? | `python3 -S -m lab` | Same, standard library only |
| Do the earlier tables add up? | `python3 -S results/recount.py` | Same |
| Can I check the 2C pilot, primary and repeat records and the three model configurations? | `python -m extension` | Core (NumPy) |
| Can I check the recorded literature search? | `python3 -S -m literature.check` | Standard library |
| Can I execute the actual specialist menu and grade each verdict? | `python -m lab --full` | Core |
| Can I run a different engineering case? | `python -m examples.circuit` | Core |
| Can I reproduce the original grades and numerical tables? | See the original study checks below. | Developer |

## Install the core

Use a fresh checkout with Python 3.11, 3.12 or 3.13. The package includes `engevals`, `checked_flash`, `engrecovery` and `engjudgment`. The lab, examples, original evidence and later studies live in the source checkout. Keep the whole folder together.

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e .
python -m pip check
python -m lab --full
python -m examples.circuit
python -m checked_flash < followup/input.json
```

Expect 40 original systems, 160 primary sessions, 90 of 92 repairs in the right-verdict group, 80 independent physical targets and 364 specialist choices graded both ways. To regenerate the visualization inputs separately, use `python -m lab --export new-directory` with an unused path. Reproducibility checks compare integers and decisions exactly. For recomputed floats they allow small differences in numerical rounding.

## Test the implementation

Activate the same virtual environment. The historical `paid` extra provides the SDK for tests of the interface against offline fixtures. Installing it does not authorize or initiate a paid run.

```bash
python -m pip install -e ".[dev,paid]"
python -m pip check
ruff check .
ruff format --check .
pyright
pyright lab examples
python -m pytest tests followup recovery study1b investigations environments \
  modelcost diagnostics triage results factorial literature extension lab examples
```

Bare `pytest` follows the original `testpaths` setting and collects only `tests/`. Use the explicit directory list for the full suite. On memory-constrained machines run those directories individually in sequence. The original macOS isolation tests use `sandbox-exec`, expect a checkout under `/Users/` and must be able to start a child sandbox. Platform-specific tests skip where their operating system is unavailable. A skipped test is outside the coverage of that run.

## Check the original study

The scripted arms have 160 transcripts. The original model's 160 main runs are a separate set. The first two commands below check the scripts. The third checks all frozen files and the preregistered dry run.

```bash
python -m engevals.harness regrade
python -m engevals.harness replay
python -m engevals.prereg check
python scripts/validate.py --check
python scripts/report.py --check
```

In a clean Git checkout, `python -m engevals.prereg findings` rewrites the generated `FINDINGS.md` using the collected runs. Follow it with `git diff --exit-code -- FINDINGS.md`. For a direct numerical replay of all 1,467 model-requested calls, use `python -m engevals.harness replay runs/main`. It fixes the decisions and re-executes the tools.

The original [environment lock](../pylock.toml) describes a specific Python 3.14 Intel macOS setup. The CI matrix uses the dependency ranges in [pyproject.toml](../pyproject.toml). The [earlier record](../prereg/after-74/README.md.txt) reports differences in three ungraded peak times on OpenBLAS. A transcript replay discrepancy must be reported separately from the grade and table checks. The numerical report checks do not claim cross-platform byte identity of every rendered figure.

## Check the other studies

```bash
python -m followup --check
python -m followup.resolution_study --check
python -m recovery.history --check
python -m study1b verify
python -m investigations verify 1a
python -m investigations verify 2
python -m modelcost check
python -m triage check
python -m diagnostics.independent
python -m results.choices --check
python results/recount.py
python -m factorial verify
python -m extension
python -m extension.site --check
python -m literature.check
python -m literature.site --check
```

Registration checks, exercises with programmed participants and numerical checks of released observations answer different questions. The [source and evidence guide](provenance.md) identifies the records available for each study. The [CI workflow](../.github/workflows/ci.yml) contains the exact platform matrix, additional type checks, offline rehearsals and clean wheel check. Its Ubuntu jobs run the common checks on each Python version and the extended studies on 3.12.

## Check the browser interactions

With Node.js, npm and Google Chrome installed, use the exact Playwright dependency recorded in [the lockfile](../lab/package-lock.json).

```bash
cd lab
npm ci --ignore-scripts --no-audit --no-fund
npm test
```

If Chrome is unavailable, install Playwright's browser with `./node_modules/.bin/playwright install chromium` and run `LAB_BROWSER=chromium npm test`. On a fresh Linux host the browser may also require system dependencies. The workflow includes a Linux fallback.

The check opens the five pages from disk in an offline browser context. It exercises 320, 390, 768, 1,024 and 1,320 pixel widths, tests both verdicts on all 51 well settings, compares threshold counts, checks the plots and visits the 192 linked sessions. The test fails on external requests and JavaScript errors.

## Rebuild the illustrated introduction

The two-page PDF is already included. To draw another copy, install ReportLab 4.4.9 and the DejaVu Sans, Sans Bold, Serif and Sans Mono TrueType fonts. Set `DEJAVU_DIR` if the fonts are outside the usual Linux or macOS locations. From the repository root run `python -m presentation.build_evidence guide.pdf`. It writes only to a new path. Font and library differences can affect the PDF bytes.
