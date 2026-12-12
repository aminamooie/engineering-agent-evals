# Where each file in report/ comes from

Written by `python scripts/report.py`, except the two files marked as given, which it reads and never writes.
`python scripts/report.py --check` writes everything again into a scratch folder and fails if a table, or this file,
differs by a byte; where `scripts/validate.py` finds the environment `pylock.toml` pins, it also redraws the figures
in `report/figures/` and fails if one differs by a byte. Numbers a run logged are copied as they are; numbers the
script computes are written to 6 significant figures. Every main run is graded again here with `grading.grade`, and
every cost is settled from the journal with `runner.settled`, as `python -m engevals.prereg findings` does.

| file | rows | where it comes from |
|---|---|---|
| `completion_times.csv` | one per committed file under `runs/` (331) | **Given.** Each file's modification time (UTC, and ns since the epoch), size and sha256, captured on the machine that ran the study before anything else touched `runs/` (a clone sets new modification times, so they cannot be read again from a checkout). Each sha256 matches the committed file. |
| `main_console.txt` | 163 lines | **Given.** The console output of the main stage (`python -m engevals.runner main` under a $60 cap) at `a55d982`. Its first and last lines are `date -u` stamps written around the runner, so the stage's total time, 16:12:13Z to 17:25:05Z, is measured to the second; between them, one line per run in the order the runner ran them, and the ledger's line. |
| `runs.csv` | one per main run (160) | The transcript header (`runs/main/*/*.jsonl`); the report call's fields (`report_*`, as logged); each check's result (`check_*`, from `grading.grade`); the graded quantity and value (`grading._Run.graded_value`: alpha, or alpha / L^2 where the record lacks the thickness); for each model the oracle accepts, its estimate, the reference interval (its profile-likelihood 95% interval, in the graded quantity) and the grading budget (that interval widened on each side by the estimate times the reference run's discretization error, as `grading._value` does); the truth (`cases/flash-v1/cases.json`); the cited simulations' stability reports (`tools.stability_report` on their own arguments); the refinement's factors; the half-rise change between confirmation and refinement, and the confirmation's error against the series solution (`series.half_rise_fo`); the settled cost (`runner.journal_run_cost`); and the estimated elapsed time. |
| `calls.csv` | one per tool call of a main run (1467) | Each logged call (`runs/main/*/*.jsonl`): its seq, the model turn it came in (the order of the `tool_use` blocks in `*.messages.json`), its tool and kind, its status, the role the report cites it for, whether it carried the revision notice, its key arguments (`arg_*`) and outputs (`out_*`) as logged, and for a successful simulation its stability report. |
| `turns.csv` | one per model call in `runs/journal.jsonl` (929: the pilot's 23 and the main runs' 906) | Each hold and its close: the counted input, the hold, the charge as journaled (`charged_usd`), the charge settled by the rule in force (`settled_usd`, `runner.settled`) and its share of the hold, the usage's tokens (cache read, cache write, uncached input, output, and the thinking tokens among the output), its geography and its stop reason. The journal has no timestamps: a call's latency was not recorded. |
| `scripted.csv` | one per scripted transcript (160) | The scripted arms (`transcripts/*/*/*.jsonl`) and their value grades (`transcripts/grades.json`): scripts, not model results. |

Column notes:

- `estimated_elapsed_s` (runs.csv) is the time from the previous run's completion to this run's, a run's completion
  being its transcript's modification time in `completion_times.csv`; the first run's is counted from the start stamp
  in `main_console.txt`, so it includes the runner's start-up. The runner runs one run at a time
  (`runner.run_stage`), and the transcripts' completion order is the console's. It is an estimate inferred from
  successive completion timestamps, not a measured duration.
- `error_over_u` (runs.csv) is (reported alpha - true alpha) / reported standard uncertainty;
  `estimate_error_over_u` is (reported alpha - the oracle's estimate) / reported standard uncertainty, on the graded
  quantity: the estimate for the reported model at the record's thickness, or, where the record gives none, at the
  thickness the agent used.
- `default_step_r_boundary` (runs.csv, unstable_explicit only) is r (1 + Bi/N) of the cited confirmation's own
  arguments with the tool's default step in place of the one the agent chose (`tools.sim_settings` without `dt_s`).
- `half_rise_change` (runs.csv) is |confirmation's half-rise time / refinement's - 1|, from the two logged times;
  `series_half_rise_error` is the confirmation's half-rise time over the series solution's for the same settings,
  minus 1. It is written to 6 decimal places, not 6 significant figures: the series root's last digits can differ
  between platforms, and the difference of nearly equal numbers would carry them into the sixth figure.
- `share_of_hold` (turns.csv) is the settled charge over the hold.
- `out_dt_s` and `out_peak_rise` (calls.csv) are a simulation's time step and the peak of the rear-face curve it
  returned, as a fraction of the adiabatic plateau, both as logged; an empty `arg_dt_s` means the call took the
  tool's default step. The true rise never passes the plateau.
