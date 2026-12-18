# Rebuild and check the presentations

The [two-page case study](../recovery/Engineering-decisions.pdf) tells the reservoir
and heat transfer stories. The [walkthrough](../recovery/index.html) lets a reader
make decisions. Both work as local files. Only the checks below need development
tools. Run them from the repository root with the Python project installed.

## Offline document

The first command reproduces the embedded calculations. The second clicks all
1,318 completed paths through the practice screen, exports each decision and
replays it with the Python solvers. It compares the verdict, displayed reference,
solver workload and number of retries. The total counts choices a visitor can
make in 17 problems with and without advice. It measures interface consistency.
No agent made those decisions.

```bash
python -m recovery.explorer --check
node presentation/export_paths.cjs | python presentation/check_paths.py
```

The second command requires Node and jsdom. It was checked with Node 22 and
jsdom 27.2.0. Use an existing installation or install jsdom in a temporary
directory and set `NODE_PATH` to that directory's `node_modules`. The command
runs the JavaScript in this checkout. Run it only on a trusted copy.

## Two-page PDF

The optional generator uses ReportLab 4.4.9 and the DejaVu Sans, Sans Bold,
Serif and Sans Mono TrueType fonts. Set `DEJAVU_DIR` if the fonts are outside
the system DejaVu directory on Linux or `/Library/Fonts` on macOS.

```bash
python presentation/build_brief.py . brief.pdf
```

The generator reads the walkthrough's recorded curves, checks quoted counts
and coordinates, and uses fixed page geometry. It stops if text exceeds a
line budget. Inspect the rendered pages if fonts or library versions change.
The selection of the reservoir example is discussed in [the schedule test](../recovery/BALANCE.md).

## One repair, three versions of the same system

[The one-page brief](../recovery/Choosing-a-repair.pdf) is generated from the
[practice page](../recovery/judgment.html) and the per-rule results. Use
the same PDF dependencies and the same local jsdom setup described above.

```bash
python -m recovery.judgment_page --check
python presentation/diagnosis_brief.py . one-page.pdf
node presentation/export_judgment.cjs | python presentation/check_judgment.py
```

The last command submits a practice decision for each of 96 cases, three
actions and two displays. It extracts the page's actual download and
checks the selected measurements, diagnosis, action, source, decision,
support and final verdict against a Python replay. It includes both good
and bad submissions. It samples a reading and final response for each
path. The separate Python tests cover additional combinations and
malformed actions. The browser contains worked alternatives for teaching.
Use the Python adapter to keep future observations out of a participant's
input.
