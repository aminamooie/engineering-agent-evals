# Source and evidence

The standalone edition starts with experimental source `22716baa3600c84e32f9a3d7b4163710fa857e2c`, through [amendment 74](../prereg/AMENDMENTS.md). [Amendment 75](../prereg/AMENDMENTS.md#75-2026-12-21-utc-after-all-reported-data-collection) documents the teaching material and the three presentation entries in the historical freeze. All of the numerical studies had already closed.

## What can be checked from this copy?

| Record | Available here | Scope of replay |
|---|---|---|
| Original flash measurement | [Pilot and main runs](../runs), [scripted transcripts](../transcripts), [report](../REPORT.md) and [registration](../prereg/criteria.json) | Check the original grades, replay logged tool calls, reconstruct the sampled temperature trace. |
| Changes to the simulation tools | [Solver comparisons](../followup/README.md), [heat and flow controls](../recovery/README.md) | Recompute physical errors and scripted interventions. These checks cannot predict how a live participant would react. |
| 1A, 1B, 2, 2B and early 3 | [Session exports, measurements and usage](../results/README.md#reproduce-the-counts) | Recount the released rows, check pairing and contrasts, inspect examples and reproduce the numerical controls. |
| Four workflows and completed model comparison | [14 exports](../extension/data.sha256) including grids, identities of systems, initial instructions, grades, usage and times | Independently recompute available 2C calculations, quantities and contrasts. Inspect the 480 trial records and recount the three configurations. |
| Study design and literature | [Chronological log](../prereg/AMENDMENTS.md), [2C protocol](../factorial/PROTOCOL.md), [search decisions](../literature/records.csv) | Inspect the recorded decisions and reproduce counts. This was a single-reviewer scoping exercise. The evidence map reflects its recorded search date. |
| Teaching and retrospective analysis | [Interactive lab](../lab/README.md) and [circuit example](../examples/circuit.py) | Reconstruct plotted data and test what happened to fixed results under different diagnostic questions. |

Original study logs include model-visible tool inputs, responses, usage accounting and opaque provider response signatures. No API key is needed for offline checks. Later raw execution journals, financial approvals, generated participant programs and author working files are outside this distribution. Public tables support independent numerical checks and recounting within their fields. Re-executing the later participant programs or authenticating their acquisition history would require the separate records.

## Where to find the earlier versions

The release history follows the original line through `cd14994eca72d8785fb797045c0d1820ed6b1ad4`. It then groups the next seven research commits and the standalone changes into one export. A former presentation PDF was intended for a private audience. Excluding it only from the latest tree would still distribute the older version in Git history.

The following identifiers refer to the research source, so they need not resolve in a standalone clone. They describe the order recorded there. The [revision record](../prereg/after-74/revisions.json) preserves the ordered additions, earlier file IDs and original commit metadata. A later export cannot independently date a registration.

| Source | What it records |
|---|---|
| `cecad5f` | Early live comparisons and offline recount, amendment 71 |
| `764b9ee` | Sonnet main registration, amendment 72 |
| `92c7107` | Scoping procedure |
| `e5df3cb` | Four-workflow registration, amendment 73 |
| `e0ca0ea` | Screening and search record |
| `52f406f` | Offline evidence map |
| `22716ba` | Completed model and four-workflow studies, amendment 74 |

The [source check](../lab/revisions.py) rebuilds the Git file and directory identifiers for the experimental source, including the archived versions of the README, workflow, log and manifests. For the four superseded documents it uses their original file IDs. It then walks back through all seven changes, verifies each commit ID against its contents and parent, and checks the preceding directory tree. This works even in the downloaded ZIP. It verifies the recorded order, including the 2C protocol before its results. It cannot recover the missing documents or establish the actual dates of data collection.

## Check the boundary

Run `python3 -S -m lab.provenance` from the root. It uses the [source inventory](../prereg/after-74/source.sha256) and works without Git. Of the 1,180 paths at the experimental tip, **1,171 match byte for byte**. That includes all 331 files under `runs/`, every participant protocol and all original scoring code. The other nine paths have specific editorial roles.

| Paths | Reason for the change |
|---|---|
| Root README and CI workflow | Introduce the lab and check the new code, clean installation and offline interactions. |
| `prereg/AMENDMENTS.md` and `prereg/FREEZE.json` | Append one release entry and refresh exactly three of 202 digests. The previous log is verified as a byte prefix. |
| `results/README.md` and `results/index.html` | Label the checkpoint and link to the completed comparisons. The embedded evidence payload matches the original. |
| `results/Engineering-judgment.pdf` and `results/SHA256SUMS` | Substitute a new educational guide and update three entries in the results manifest. The other 16 entries are identical. |
| `extension/README.md` | Connect the final study to the new retrospective analysis. |

The [after-main archive](../prereg/after-main) preserves the first freeze. The [after-74 archive](../prereg/after-74) holds the previous root README, workflow, freeze, manifest and complete inventory. New teaching code and diagrams are outside the original freeze. File digests help identify drift relative to the record supplied here. They do not prove authorship or constitute an external timestamp.

## Attribution

Amin Amooie defined the research questions, directed the experimental design, selected the scientific comparisons and interpreted the findings. Claude and Codex assisted with implementation, analysis, testing, visualization and writing. The studies identify the models that produced the evaluated responses. Deterministic code makes the grading decisions. See the [license](../LICENSE) for the project's software and associated documentation. The literature review links to external research, which remains with its respective authors and publishers.
