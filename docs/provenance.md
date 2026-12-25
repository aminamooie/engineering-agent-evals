# Source and evidence

This page explains which records this repository contains, what you can check with them, and what you cannot. The [verification guide](verification.md) lists the commands.

## In short

- The protocols, scoring code and results of every study are here, together with a [chronological log](../prereg/AMENDMENTS.md) of all changes.
- For the original flash measurement, the full transcripts are included. For the later studies, the released files hold the inputs, actions, computed values, simulated histories, grades, times and token counts. The provider's full transcripts, the programs that agents wrote and the billing records are kept privately.
- The plans were recorded locally before each study began. They have no independent timestamp, and no one outside the project has reviewed this work yet.

## What can be checked from this copy?

| Study | Available here | What you can check |
|---|---|---|
| Original flash measurement | [Pilot and main runs](../runs), [scripted transcripts](../transcripts), [report](../REPORT.md) and [registered criteria](../prereg/criteria.json) | Check the original grades, replay the logged tool calls and rebuild the sampled temperature curve |
| Changes to the simulation tools | [Solver comparisons](../followup/README.md) and [heat and flow controls](../recovery/README.md) | Recompute physical errors and scripted repairs |
| Studies 1A, 1B, 2, 2B and the first model comparison | [Session tables, computed values and usage](../results/README.md#reproduce-the-counts) | Recount the results, check the pairing and the tests, and reproduce the numerical controls |
| Four workflows (2C) and the completed model comparison (3) | [14 data files](../extension/data.sha256) with simulated histories, opening messages, grades, usage and times | Recompute the calculations, grades and tests, and inspect all 480 trials of the three models |
| Haiku studies 2D, 2E, 2F and 2G | [Data files with fingerprints](../advice/README.md) | Recount pilots, main sessions and repeats, and check references, repairs and grades |
| Close limits (2H) | [All requests and replies](../boundary/data), without the provider's message identifiers | Count every session again from what Haiku saw and what it replied |
| Study design and literature | [Log](../prereg/AMENDMENTS.md), [2C protocol](../factorial/PROTOCOL.md) and [search decisions](../literature/records.csv) | Read the recorded decisions and reproduce the counts. One reviewer screened the literature. |
| Teaching pages and later analyses | [Interactive lab](../lab/README.md) and [circuit example](../examples/circuit.py) | Rebuild the plotted data and apply different checks to the fixed results |

The original logs contain the tool inputs that the model saw, its responses, token counts and the provider's response signatures. None of the offline checks needs an API key.

A recount can show that the released numbers are consistent with each other and with the physics. It cannot prove when the data were collected or that a provider produced a particular reply. Running the agents' later programs again would require the private records.

## Attribution

Amin Amooie defined the research questions, directed the experimental design, selected the scientific comparisons and interpreted the findings. Claude and Codex assisted with implementation, analysis, testing, visualization and writing. Each study names the model that produced the evaluated responses. Fixed code makes every grading decision, with no model involved. The [MIT license](../LICENSE) covers the software, the data and their documentation. The paper, the full report, the one-page guide and their source are © 2026 Amin Amooie, all rights reserved. The literature review links to external research, which belongs to its authors and publishers.

## How the historical files are protected

Older protocols, messages and titles keep the words that were used when they were written. The [glossary](glossary.md) translates them.

Run `python3 -S -m lab.provenance` from the top folder. The command works without Git and compares the files with an [inventory](../prereg/after-74/source.sha256) taken after amendment 74, before the Haiku studies 2D to 2H began. Of the 1,180 files in that inventory, **1,171 match byte for byte**. They include all 331 files under `runs/`, every protocol and all original scoring code. The other nine have been edited for readers.

| Files | Why they changed |
|---|---|
| Root README and CI workflow | Introduce the project and check the newer code |
| `prereg/AMENDMENTS.md` and `prereg/FREEZE.json` | Add later entries to the log and update three of the 202 recorded digests. The earlier text of the log is checked to be unchanged. |
| `results/README.md` and `results/index.html` | Explain the results in plainer words and link to later comparisons. The data inside the page are identical. |
| `results/Engineering-judgment.pdf` and `results/SHA256SUMS` | Replace an educational guide and update three entries of the checksum list. The other 16 are identical. |
| `extension/README.md` | Explain the results in plainer words and link to later analyses |

The [after-74 archive](../prereg/after-74) keeps the earlier README, workflow, digests and inventory, and the [after-main archive](../prereg/after-main) keeps the first set of recorded digests. A digest shows whether a file has changed relative to this copy. It does not prove who wrote the file or when.

## Where the earlier versions are

The published history follows the original line through commit `cd14994eca72d8785fb797045c0d1820ed6b1ad4`. The next seven research commits, and the changes made for release, are grouped into one export, because an earlier commit contained a presentation that is not part of this release. The experimental source corresponds to commit `22716baa3600c84e32f9a3d7b4163710fa857e2c`, through [amendment 74](../prereg/AMENDMENTS.md). [Amendment 75](../prereg/AMENDMENTS.md#75-2026-12-21-utc-after-all-reported-data-collection) describes the release itself, and later amendments record the four Haiku studies and the analyses that followed.

These are the seven research commits. They do not resolve in a public clone, but the [revision record](../prereg/after-74/revisions.json) preserves their order, file identifiers and metadata.

| Commit | What it records |
|---|---|
| `cecad5f` | Early live comparisons and offline recount, amendment 71 |
| `764b9ee` | Plan for Sonnet's main trials, amendment 72 |
| `92c7107` | Procedure for the literature review |
| `e5df3cb` | Plan for the four-workflow study, amendment 73 |
| `e0ca0ea` | Screening and search record |
| `52f406f` | Offline map of the literature |
| `22716ba` | Completed model comparison and four-workflow study, amendment 74 |

The [source check](../lab/revisions.py) rebuilds the Git identifiers of the experimental source from the files and the revision record, and walks back through all seven commits. It confirms the recorded order, in which the plan for the four-workflow study comes before its results. It works in a downloaded ZIP file as well. It cannot establish the dates on which data were collected.

## Follow-up records

The Haiku studies 2D to 2G have separate schedules, usage records, grades and digests. Their plans, [2D](../replication/PROTOCOL.md), [2E](../allowance/PROTOCOL.md), [2F](../decision/PROTOCOL.md) and [2G](../confirmation/PROTOCOL.md), were committed locally before each pilot, at `ca8b817`, `d30fb43`, `165884d` and `b258418`. The pilot of 2D motivated 2E, and the results of 2E motivated the planned comparison in 2G. No later analysis replaces an earlier grade.

Study 2H follows up on 2F. [Its plan](../boundary/PROTOCOL.md) and the digest in entry 83 of the [log](../prereg/AMENDMENTS.md) were written before its pilot. Unlike the others, this plan was not committed to Git before the run. The journal of the run recorded the digest before the first request.

The [accounting](../advice/README.md#evidence-and-limits) covers 1,504 main sessions, 80 pilot sessions and 64 repeats. Programs submitted by the agents were run again as a check. One had timed out during the experiment and finished in both later runs, and I kept its original grade. Two others timed out only during the check and matched when tried again. Three interrupted sessions count in the results and have no valid time.

These analyses were made after the studies and change no grade:

- [the 65 problems on which four right answers hide different calculations](../advice/agreement.csv)
- [other recording times for one heat problem](../advice/heating-window.csv)
- [error bounds for the earlier flow problem](../advice/well-bounds.csv) and [the work needed to reach an answer](../advice/well-work.csv)
- [support for all four answers on 120 problems](../report/independent/systems-2g.csv) and [96 additional questions near the decision boundary](../report/independent/controls-2f.csv), described in amendment 82. Haiku answered these questions later, in study 2H.
