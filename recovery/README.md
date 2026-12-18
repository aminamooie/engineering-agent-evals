# A lab for testing engineering agents

A solver can return a precise answer to the wrong question. This lab tests
whether an agent can tell, request a better calculation and make a decision
another engineer can verify. There are two synthetic tasks, a heat transfer
measurement and a reservoir pressure limit. Both use the same interface for
requesting calculations, handling revisions and checking the evidence.

**[Try the one-repair exercise](judgment.html)** · [One-page brief](Choosing-a-repair.pdf) · [Results and limits](JUDGMENT.md)

Make three decisions about the same physical system. Each version needs a
different first action. A supported diagnosis requires a reading from the
original calculation. The browser and Python checker score the actual
replacement separately.

[Read the two-page case study](Engineering-decisions.pdf) · [Rebuild the PDF and check the browser](../presentation/README.md)

**Try the [offline walkthrough](index.html).** From GitHub, download the HTML
file using the download button and open it locally. No server, sign-in or model
is required. The **Try the lab** tab gives you 16 practice problems plus the
worked reservoir example. Save your decisions and run the checker below.

## Start in one minute

After [installation](../README.md#quick-start), run these from the checkout.

```bash
python -m engjudgment
python -m engrecovery
python -m engrecovery list
python -m engrecovery demo heat-both
python -m engrecovery export flow-decision > decision.json
python -m engrecovery check decision.json
```

The reservoir example takes fluid from the wrong place. Both resolutions agree
on a plausible answer. Only after rebuilding the well schedule does the
calculation support the correct decision. In the heat example, refining the
time step removes an oscillation. The observation still ends too soon. The
participant must address both problems.

For `check`, exit 0 means the outcome is supported. Exit 1 means the recorded
episode is reproducible but the answer needs review. Exit 2 means the
record is unreadable or disagrees with replay. Checking a JSON file verifies
a sequence of actions on the given inputs. It does not establish who took them.

## What you can use independently

| If you want to… | Start here |
|---|---|
| Require a specific diagnosis before revealing the repair | [Agent interface and paired replay](ADAPTER.md#test-a-diagnosis-before-a-repair) |
| Test a Python agent, or connect one in another language | [Agent interface](ADAPTER.md) |
| Compare decisions and solver work on 64 public cases | [Run the comparison](ADAPTER.md#compare-your-own-agent-on-the-same-problems) · [Example scorecard](SCORECARD.md) |
| Check a volume history exported from another solver | [Conservation checker](BALANCE.md#check-your-own-volume-history) |
| Inspect a thermal calculation or withhold an unsupported time | [Full-rise tool](TRANSFER.md) |
| Replace the simulator and reference while keeping the procedure | [Add a domain](ADAPTER.md#add-a-domain) |
| Review a specific failure or challenge an assumption | [Scoring rules](METHODS.md) and [failure tests](test_evidence.py) |

## What is known

| Evidence | What happened | Where to check |
|---|---|---|
| Original model experiment | All 160 recorded Opus investigations passed the original criteria. The two tool settings tied. | [Original findings](../FINDINGS.md) |
| Retrospective review | A short simulation and two separate temperature-curve errors survived those criteria. | [Two reports on the same sample](HISTORY.md) |
| Solver intervention | On the 37 eligible saved pairs, adding a duration check recovered one pair the shape screen missed. Extra work mattered. | [Costs and limits](TRANSFER.md) |
| Second domain | Field totals missed all 32 misplaced withdrawals. Four reversed the pressure decision. | [Schedule experiment](BALANCE.md) |
| Scripted decisions | Showing suggestions improved support for eleven decisions and changed two wrong ones. Seven retries were unnecessary. | [Development results](RESULTS.md) |
| Matched exercise | Across 96 versions of 32 physical systems, the same yes-or-no score can hide different decisions about when and how to intervene. | [One-repair results](JUDGMENT.md) |
| Prospective model comparison | The protocol and offline rehearsal are available. There is no model result for this intervention. | [Design](DESIGN.md) and [runner](STUDY.md) |

## Reproduce the evidence

The first group is offline. The original study contains saved model calls.
The new examples use synthetic operators that cannot contact a provider.
The two browser pages and four README figures are generated from the data.

```bash
python -m recovery.history --check
python -m recovery.transfer --check
python -m recovery.schedules --check
python -m recovery.demo --check
python -m recovery.overview --check
python -m recovery.explorer --check
python -m recovery.diagnosis check
python -m recovery.baselines --check
python -m recovery.contrast --check
python -m recovery.judgment_page --check
python -I recovery/reference_check.py
```

The following commands use the study SDK and development dependencies. The
rehearsal substitutes a local transport, uses a dummy credential and temporary
journal, then reopens it to reproduce all 136 practice sessions. It cannot
produce a statistical result.

```bash
python -m pip install -e '.[dev,paid]'
python -m pytest recovery
python -m recovery.trial check
python -m recovery.trial rehearse --all-cases
```

Amendment 59 adds a choice of run order after the four earlier Haiku pilot
runs. See the current operating instructions for that exception to the original
advice design. No live stage is started by any command on this page.

[Research plan](PLAN.md) · [The three comparisons](../followup/ORDER.md) · [Protocol changes](../prereg/AMENDMENTS.md) ·
[Recorded study](../REPORT.md) · [Independent checks](../VALIDATION.md)
