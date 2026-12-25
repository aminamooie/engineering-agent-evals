# Paper, technical report and exhibits

**Amin Amooie. *When Should an AI Agent Repair a Simulation? Evaluating AI Agents in Heat Transfer and Fluid Flow.* December 2026.**

This folder holds the written account of the project, two interactive exhibits and the data behind them.

| File | What it is |
|---|---|
| [Guide.pdf](Guide.pdf) | A one-page introduction |
| [Paper.pdf](Paper.pdf) | The research paper (14 pages) |
| [Report.pdf](Report.pdf) | The full technical report (76 pages), with derivations, protocols and supplementary figures |
| [Source.zip](Source.zip) | The LaTeX source of all three documents |
| [What-the-checks-caught.html](What-the-checks-caught.html) | An interactive exhibit. Regrade the 72 flow sessions of the one-repair study under different rules. |
| [limits.html](limits.html) | An interactive exhibit. See what supports the answers when all four workflows agree, and test different rules for withholding judgment. |

The paper, the report, the guide and their source are © 2026 Amin Amooie, all rights reserved. Everything else in this folder is under the [MIT license](../../LICENSE).

GitHub shows the source code of HTML files. To use the exhibits, download the repository and open them in a browser. They work offline.

## Where to read about each question

| Question | Paper | Full report |
|---|---|---|
| Can a right answer rest on the wrong calculation? | [Sections 1 and 5.1](Paper.pdf#page=1) | [Section 6.3](Report.pdf#page=17) |
| How are sessions run and graded? | [Section 3](Paper.pdf#page=2) | [Section 3](Report.pdf#page=5) |
| Did the agent repair faulty work and leave sound work alone? | [Section 5](Paper.pdf#page=8) | [Section 7](Report.pdf#page=19) |
| Did advice or longer replies help the smaller model? | [Section 6](Paper.pdf#page=9) | [Section 9](Report.pdf#page=26), [Appendices M and N](Report.pdf#page=61) and [Appendix P](Report.pdf#page=70) |
| When should an agent withhold judgment? | [Section 8](Paper.pdf#page=10) | [Appendix O](Report.pdf#page=66) and [Appendix R](Report.pdf#page=75) |
| What can be reproduced? | [Data and code](Paper.pdf#page=13) | [Appendix A](Report.pdf#page=30) and [Appendix Q](Report.pdf#page=74) |

For a summary without the PDFs, read [the findings page](../../docs/findings.md). The [glossary](../../docs/glossary.md) explains the terms.

## Data in this folder

| File | Contents |
|---|---|
| [advice-trace.csv](advice-trace.csv) | The advice given on each of the 24 problems in the one-repair study, and how the revised rule arrived at it |
| [recount.json](recount.json) | The counts shown in the first exhibit |
| [systems-2g.csv](systems-2g.csv) | The grades of all four workflows on each of the 120 problems in the long-reply study |
| [multipliers-2f.csv](multipliers-2f.csv) | For each fixed multiple of the error bound, how many questions of studies 2F and 2H get the prescribed actions |
| [controls-2f.csv](controls-2f.csv) | The 96 questions with limits close to the edge of the error range, which study 2H put to Haiku |
| [distances.csv](distances.csv) | For every estimate that Haiku saw in 2F and 2H, how far it was from the limit and whether Haiku answered |
| [limits.json](limits.json) | A summary of the second exhibit |

## Check the exhibits

Run these commands from the top folder of the repository with Python 3.11 to 3.13. The third needs [the package installed](../../README.md#quick-start). The others use only the standard library.

```bash
python3 report/independent/recount.py . report/independent --check
python3 -S -m report.independent.limits --check
python -m report.independent.trace_advice --check
```

The first recounts the sessions behind the first exhibit. The second rebuilds the counts, action sequences and closer questions behind the second exhibit. The third recreates all 72 lists of advice. The [provenance guide](../../docs/provenance.md) explains which records are included.

## Rebuild the documents

Extract `Source.zip` into a new folder and run `bash build.sh` with pdfLaTeX installed. The [verification guide](../../docs/verification.md#rebuild-the-paper-and-its-companion-report) has the details.
