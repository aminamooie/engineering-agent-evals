# Verify a checkout

This page lists the commands that check the results, the code and the interactive pages. Run them in a terminal from the top folder of the repository. They need no account, API key, live model or running container. Installing packages may need the network. The examples use a POSIX shell.

## Pick the question you want to check

| Question | Command | What it needs |
|---|---|---|
| Are the historical files intact? | `python3 -S -m lab.provenance` | Python 3.11 to 3.13 |
| Can I reproduce the references, plotted data and paired counts of the four-workflow study? | `python3 -S -m lab` | Python only |
| Do the earlier tables add up? | `python3 -S results/recount.py` | Python only |
| Do the Haiku tables add up? | `python3 -S -m advice.tally` | Python only |
| Can I check the recorded literature search? | `python3 -S -m literature.check` | Python only |
| Can I rebuild the grades of the four-workflow study and the comparison of three models? | `python -m extension` | The package |
| Can I run every tool repair again and grade both possible answers? | `python -m lab --full` | The package |
| Can I run a different engineering example? | `python -m examples.circuit` | The package |
| Can I reproduce the original grades and numerical tables? | [Original study checks](#check-the-original-study) | The developer install |

## Install the package

Use a fresh checkout with Python 3.11, 3.12 or 3.13. The package contains `engevals`, `checked_flash`, `engrecovery` and `engjudgment`. The lab, examples and later studies are in the source folder, so keep the whole folder together.

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e .
python -m pip check
python -m lab --full
python -m examples.circuit
python -m checked_flash < followup/input.json
```

`python -m lab --full` should report 40 problems, 160 main sessions, 90 of 92 repairs in the group with a right starting answer, 80 independent references and 364 tool results graded both ways. The checks compare counts and decisions exactly. For recomputed decimal numbers they allow small rounding differences.

## Reproduce the Haiku studies and the report's exhibits

The first five commands need only Python. The others use the installed package. None of them calls a provider or runs an agent's program.

```bash
python -S -m advice.tally
python -S -m advice.agreement --check
python -S -m advice.window --check
python -S -m advice.certificate --check
python -S -m report.independent.recount . report/independent --check
python -m report.independent.trace_advice --check
python -m advice
python -m advice.well_bounds --check
python -m advice.controls
python -m advice.site --check
python -m advice.tables --check
```

| Command | What it checks |
|---|---|
| `advice.tally` | The planned comparisons of studies 2D to 2G |
| `advice.agreement` | The 65 problems on which four right answers rested on different calculations |
| `advice.window` | One heat problem with 104 other recording times |
| `advice.certificate` | Precise solutions for 51 pumping rates on problem R2.2 and 104 limits in study 2F |
| `report.independent.recount` | The exhibit on the one-repair study |
| `report.independent.trace_advice` | All 72 lists of advice in that study |
| `advice` | Every recorded grade, rebuilt from the simulated histories |
| `advice.well_bounds` | [306 error bounds](../advice/well-bounds.csv) and [three rules for adding time steps](../advice/well-work.csv) |
| `advice.controls` | The scripted rules in study 2F |
| `advice.site` and `advice.tables` | The interactive pages and the [detailed tables](../advice/Tables.md) |

[What can be verified](provenance.md#follow-up-records) lists the records behind these checks.

### Check agreement and uncertainty

```bash
python3 -S -m report.independent.limits --check
```

This command needs only Python. It reads the four sessions on each of the 120 problems in study 2G and compares their grades with `advice/agreement.csv`. For study 2F, it checks each estimate and error bound, compares both display formats and rebuilds the 96 additional questions. It then compares the results with the [data file](../report/independent/limits.json) and the [interactive page](../report/independent/limits.html). Leave out `--check` to rebuild them after a deliberate change.

### Count the close-limits study again

```bash
python3 -S -m boundary.records --check
```

This command needs only Python. It reads every request and reply of study 2H, works out what the rule asks for from the numbers that Haiku saw, and compares the counts with [boundary/results.json](../boundary/results.json). With the package installed, `python -m boundary verify` also solves the twelve problems again with an independent method and compares the 96 questions with the list published before the study.

### Rebuild the paper and its companion report

Extract [Source.zip](../report/independent/Source.zip) into a new folder and run `bash build.sh`. The README inside lists the TeX packages. The script runs pdfLaTeX with shell escape turned off and writes `Article/Paper.pdf`, `Report/main.pdf` and `Guide/Guide.pdf`. The released copies are [Paper.pdf](../report/independent/Paper.pdf), [Report.pdf](../report/independent/Report.pdf) and [Guide.pdf](../report/independent/Guide.pdf). Another TeX installation may break pages differently.

## Test the implementation

Use the same virtual environment. The `paid` extra installs the provider's SDK for tests that use saved responses. It does not start a paid run.

```bash
python -m pip install -e ".[dev,paid]"
python -m pip check
ruff check .
ruff format --check .
pyright
pyright lab examples replication allowance decision confirmation boundary advice report
python -m pytest tests followup recovery study1b investigations environments \
  modelcost diagnostics triage results factorial literature extension lab examples \
  replication allowance decision confirmation boundary advice report
```

A plain `pytest` collects only `tests/`, so use the full list of folders. On a machine with little memory, run the folders one at a time. The macOS isolation tests use `sandbox-exec` and expect a checkout under `/Users/`. Tests for another operating system are skipped, and a skipped test checks nothing in that run. On Linux that includes one [exact comparison](#exact-comparisons-on-another-computer).

## Check the original study

The original study has 160 scripted transcripts and 160 main runs with Opus. The first two commands check the scripted ones, and the third checks the recorded digests and the dry run.

```bash
python -m engevals.harness regrade
python -m engevals.harness replay
python -m engevals.prereg check
python scripts/validate.py --check
python scripts/report.py --check
```

To replay all 1,467 tool calls of the main runs, use `python -m engevals.harness replay runs/main`. It keeps the model's decisions and runs the tools again. In a clean Git checkout, `python -m engevals.prereg findings` rewrites `FINDINGS.md` from the recorded runs. Follow it with `git diff --exit-code -- FINDINGS.md`.

The [environment lock](../pylock.toml) describes the original setup, Python 3.14 on an Intel Mac. The CI workflow uses the version ranges in [pyproject.toml](../pyproject.toml). An [earlier record](../prereg/after-74/README.md.txt) describes differences in three ungraded peak times with another linear algebra library. The numerical checks do not promise that every figure is identical, byte for byte, on every platform.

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

The [CI workflow](../.github/workflows/ci.yml) holds the exact list of type checks, rehearsals and installation checks. On Linux it runs the common checks with every supported Python version and the later studies with Python 3.12. An Intel Mac runs all of them with Python 3.12, together with the exact comparisons below.

### Exact comparisons on another computer

I recorded the studies on an Intel Mac. A different processor or operating system can round the last digit of a calculated number differently. No grade depends on that digit. But a command that compares digests, whole tables or every logged number then stops and reports a difference, although the records are intact.

| Command | Linux | Mac with Apple silicon |
|---|---|---|
| `python -m engevals.harness replay runs/main` | Stops | Passes |
| `python -m recovery.history --check` | Stops | Stops |
| `python -m results.choices --check` | Stops | Stops |
| `python -m recovery.transfer --check` | Stops | Passes |
| `check`, `verify` and `practice` in `factorial`, `replication`, `allowance`, `decision`, `confirmation` and `boundary` | Stop | Pass |

On Linux, for example, two of the 3,116 decimal numbers in the problem list of study 2D differ, each by less than one part in 10¹⁵. All other Python checks on this page passed on both systems on 24 December 2026, with Python 3.12.

## Check the browser interactions

This needs Node.js, npm and Google Chrome. The [lockfile](../lab/package-lock.json) fixes the version of Playwright.

```bash
cd lab
npm ci --ignore-scripts --no-audit --no-fund
npm test
node check-evidence.cjs
```

Without Chrome, install Playwright's own browser with `./node_modules/.bin/playwright install chromium` and run `export LAB_BROWSER=chromium` before the last two commands. A fresh Linux machine may need further system packages.

The first script opens the five lab pages from disk, without a network, at five screen widths from 320 to 1,320 pixels. It tries both answers at all 51 pumping rates, checks 306 error intervals and visits the 192 linked sessions. The second covers the circuit page, the one-repair exhibit and the Haiku pages. It compares what they show with the exported records, session by session. Both fail on any external request or JavaScript error.

## Rebuild the two-page introduction

The repository already includes this PDF. To draw another copy, install ReportLab 4.4.9 and the DejaVu Sans, Sans Bold, Serif and Sans Mono fonts, and set `DEJAVU_DIR` if they are not in a usual location. Then run `python -m presentation.build_evidence guide.pdf` from the top folder. It writes only to a new path.
