# Can the agent recover, and when does advice help?

The engineer must decide whether a thermal sample responds in time or a production well
stays within its pressure limit. A plausible number can come from the wrong physical
model. We score the retained calculation, the provenance of the number and the decision.
The model sees the objective, the lab's measurements, the admissible repairs and the
engineering instructions. All recommendations are optional. An opportunity to fix
something is never proof that anything needs fixing.

## Why the experiments have a new interface

The original two pilots used a strict text parser. Eight of 37 responses contained
Markdown fences, including one with explanatory prose. The registered scores were
0/4 and 4/4 in the recovery pilot, then 3/6 and 3/6 across the two primary diagnosis
conditions. An inspection of the proposed first actions identified the same 1A action
on both sides of each pair. The old comparison cannot separate format compliance from
engineering skill. The originals stay in their journals under the previous revision.
[File digests and original usage](originals.json) record that boundary.

The **new participant interface** uses a provider-constrained JSON schema on every
turn, the same for matched alternatives. It restricts the output to named fields,
valid types and menu labels. The schema never selects the correct menu option, hides
a distractor, rounds an observation or fills in missing evidence. The participant must
still supply the numbers, choose the intervention and make the decision.
Both branches receive the same instructions and effort. The model gets one response
per observation. We preserve the text, stop reason, token counts and request hash.
We reject prose, fences, duplicate keys, trailing actions, non-finite numbers, multiple
text blocks, the wrong fields and incomplete responses. There is no repair prompt.
Truncations and refusals have their own counts. The content still goes through
the earlier physical grader. A syntactically valid answer can fail.

### 1A · Recovery during an investigation

The [original comparison](../recovery/DESIGN.md) and [behavioral measures](../recovery/SCORECARD.md)
apply. Four fresh paired pilot cases cover an outage, misplaced production, a corrected
dimension and a calculation stopped too early. Only two pairs expose different initial
recommendations. Keep these out of the analysis. The unchanged main schedule contains
64 matched cases, 128 sessions and at most two changes per session. A correct, supported
answer or warranted deferral earns success. Compute the paired two-sided exact sign
test at 0.05 only on the completed main sample. Report first-action changes separately,
including choices that differ on identical first screens. The latter give one view of
variation between fresh model calls.

### 1B · Diagnostic judgment before and after advice

Retain the [registered design](../study1b/DESIGN.md), including its diagnosis criteria,
witness tolerances, action budget and statistical unit. The new pilot uses one new
slab and one new reservoir with three versions each. The slab is within the limit.
The reservoir exceeds it. Its two faults each reverse the apparent decision.
The main schedule remains at 48 physical systems, 144 cases and 336 branches.
A single initial diagnosis is shared across a second look without advice, a second
look with advice and, where applicable, the reversed recommendation order. All arms
require a cited observation before committing to one remedy or leaving the run alone.
A correct conclusion alone cannot pass. We verify the retained result against
independently reproduced physical paths.

Each physical system casts at most one vote, comparing its number of complete
investigations with recommendations against its count after a second look alone.
Use the two-sided exact sign test at 0.05 on discordant systems. Keep the order
analysis descriptive. Never count the branches as independent participants.
The two protocols have different endpoints. We make no joint claim based on choosing
the smaller p-value. Report all outcomes, including ties, failures and unusable reports.

### Scope of the claim

These are tests of **applying supplied engineering criteria** under bounded actions.
For example, the diagnosis prompt explicitly gives the drop and end-rise thresholds.
An accurate diagnosis demonstrates observable use of a measurement. It cannot reveal
private reasoning or establish discovery of the threshold from first principles.
The unaided arms here already use engineering tools. The separate three-environment
comparison addresses the contribution of those tools.

## Reproduction

Run at the repository root with the pinned dependencies, including the paid extra
for tests that exercise the SDK against an in-memory transport. Set PYTHONPATH to
`src:.` in an uninstalled checkout. These commands spend no credit.

```sh
python -m investigations check 1a
python -m investigations verify 1b
python -m pytest investigations
python -m investigations rehearse 1a --all-cases
python -m investigations rehearse 1b --all-cases
python -m investigations history ORIGINAL_CHECKOUT ORIGINAL_EVIDENCE
```

The last command checks the original private records where available. The rehearsal
uses temporary databases and mock receipts. It closes and reopens every stage.
It suppresses inference even on a full schedule. The two pilots and all main
observations use separate keys. Recompute an enrolled study from the original
designated working copy with `python -m investigations report 1a pilot`, substituting
the desired study and stage. Reports require no network connection. The optional
`--json` includes the private messages. Keep those out of the public source archive.

## Operations and cost

This version uses the operator's existing standing authorization for individual
experiments under USD 10. There is no claim about the current account balance.
The budget covers one complete study including its pilot, every branch and
each interrupted attempt. The pilot limits are USD 2 for 1A and USD 3 for 1B.
The initial maximum for each revised study was USD 9.70. Amendment 65 leaves 1A
at USD 9.70 and raises the reviewed 1B main enrollment by one cent to USD 9.71.
The earlier pilot amounts were USD 0.230276 and USD 0.249352, respectively.
Even if both 1B stages consume their entire combined allowance, adding the first
pilot brings the budget to USD 9.959352. The ledger caps estimated commitments. Never split a comparison or restart
in an empty directory to fit a cap. The balance display is separate from usage.
Prices use the registered Opus 5.5 global rates of USD 4 and 20 per million input
and output tokens. Allow a 10% location premium unless global is reported.
See the provider's [prices](https://platform.claude.com/docs/en/about-claude/pricing)
and [structured responses](https://platform.claude.com/docs/en/build-with-claude/structured-outputs).
No prompt-cache writes, server tools or accelerated tiers are requested.

Before enrollment, verify registration and run the offline rehearsal. The optional
`preflight STUDY STAGE` command allows only model lookup, authentication and counting.
The sole paid command is `python -m investigations live STUDY STAGE --approval PATH`.
It requires a private, one-use file with the following fields.

| Field | Meaning |
|---|---|
| mode, policy | live and standing-sub-ten-v1 |
| study, stage | One named study and one stage |
| registration | SHA-256 printed by check |
| admission_id | Unique start identifier |
| cap_usd | Approved cumulative amount, subject to both code ceilings |
| review | Empty for a pilot. For main, the digest of the reviewed, fully settled pilot |
| void | Normally empty. Only acknowledge a specific unresolved request after establishing that it was neither fulfilled nor charged |

Review **each** pilot response alongside its original observation, executed action,
retained measurement and independent score. An interface failure prevents main admission.
The 1B main admission alone uses policy standing-sub-ten-v1-1b-65, restricted to
the exact revised pilot review in [the financing addendum](../prereg/structured-65.json).
The original registry digest stays the study identifier for every journal. The
addendum binds the changed files and rejects other changes to that registration.
The forecast scales observed pilot usage by the planned ratio of main units to pilot
units. The admission allowance adds 10% and the largest observed reservation. A
separate stress figure applies the costliest 1A session or the costliest 1B message
to the whole schedule. These scenarios estimate cost. None is a billing guarantee.

A single lock serializes the new studies. The journal binds each hold to the counted
request before dispatch. Each reservation allows 10% input counting error, the
higher five-minute write tariff, the geographic premium and every allowed output
token. A response closes that hold exactly once. A pending hold still counts.
A missing or changed journal halts execution. Start from the same directory
and read its report after interruption. Resume with a new admission identifier
and the same reviewed pilot. Replaying earlier responses incurs no model calls.
If the evidence cannot resolve an outstanding hold, stop. A partial or overrun
study receives no inferential result.

Historical direct commands in earlier folders describe their registered versions.
For these amended studies the commands above control. The original pilot records
remain descriptive and are never pooled with the new measurements.
