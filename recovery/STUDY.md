# How to run the paired comparison

Read [the question and design](DESIGN.md) first. This is a separate experiment
from both the original flash measurement and its model and Python comparisons.
The original study used plain and self-reporting tools. Here a model inspects
a lab result and decides whether to accept it, request a different calculation
or defer. The only treatment is advice on an otherwise identical observation.

## Rules for the participant

The participant is `claude-opus-5-5`, medium effort, adaptive thinking, up to
2,048 output tokens per decision. [The request](participant.py) contains one
complete observation, including the previous choices and all tool readings in
this session. No conversation history crosses sessions. Both sides get the same
two retry opportunities and one final submission. A model may use fewer.

A response must be one JSON action. A refusal, invalid response or output
truncation counts as failure. A transport interruption records a liability and
stops the stage. A new admission can continue from the last saved answer, with
the interrupted request reserved in full. A partial stage has no inferential result.
An unresolved request also blocks inference and pilot progression. Preserve the
journal if reconciliation is needed. Never delete a reservation to free budget.

The [numerical conditions](METHODS.md) are fixed for both sides. Primary success
is the joint outcome in [DESIGN.md](DESIGN.md). A declared reason is retained as
a choice, never proof of intent. Automatic solver repairs and synthetic policies
are excluded from this experiment.

## Free rehearsal

Install the optional study dependencies with `python -m pip install -e '.[paid]'`.
Run from the checkout.

```bash
python -m recovery.trial check
python -m recovery.trial rehearse --all-cases
```

The second command uses an in-memory HTTP transport, a scripted participant and
a temporary journal. It exercises both case schedules, including simulated approval and
fresh stage admission, then reconstructs the observations and outcomes after
closing and reopening the journal. Its token counts are dummy values.
It cannot estimate the benefit of warnings to a model. The registry is a local
content check. Git history records its sequence. Neither proves the identity of
a participant who supplies a file.

## A separate, optional paid operation

No live call is part of installation, CI, the viewer, the example or the rehearsal.
Use one designated checkout. The human operator must confirm the billing account
and exclusive access to its included credit. The local file records an attestation.
It cannot check a provider balance, verify the author, or prevent simultaneous
billing from another checkout. Use no purchased funds, automatic reload or other
billing, including invoices. An account reading is not permission.

The pilot has four pairs (eight sessions), a maximum of $2 in ledger commitments,
and no authority to start the main comparison. The main cap is $25 **including**
the pilot. These are maximum proposed local limits, not funding approval. The
operator may authorize smaller caps. Main admission prices each remaining session
at the most expensive pilot session. This projection is provisional.

Each request is counted before dispatch. The local hold uses the original
[price model](../src/engevals/runner.py), a 10% input margin, the five-minute
write price for input even though caching is not requested, the maximum output
and a 1.10 geographic multiplier. The [provider price table](https://platform.claude.com/docs/en/about-claude/pricing)
listed $4 per million input tokens and $20 per million output tokens for Opus 5.5
on December 17, 2026. Verify pricing and availability before any future stage.
Counts and prices are estimates. An overrun stops the run and must be reconciled.
The local cap cannot guarantee the provider bill.

Only after an explicit stage decision, record these fields in a private JSON file
outside version control. Use a new reading within the last hour for each start.

| Field | Meaning |
|---|---|
| approve_stage | The approved stage, pilot or main |
| cap_usd | Approved cumulative dollar cap, including any prior charges |
| read_utc | Time of this Console reading with UTC offset |
| credit_usd | Remaining included credit |
| purchased_usd | Zero |
| auto_reload | JSON false |
| other_billing | JSON false |
| pilot_review_sha256 | Empty for pilot. For main, the reviewed pilot packet's review_sha256 |

The only command that can spend is `python -m recovery.trial live STAGE --approval FILE`
within this new module. No automatic retries. The lock, admissions, checkpoint and
spending journal live in `runs/advice-v1/`. Keep these files private and together.
`python -m recovery.trial report STAGE` reconstructs the packet without a provider.
Read each pilot decision against its own calls and the reported spend before
considering main. The digest binds that review to the saved pilot. Completion of
the pilot grants no further authority.

## Interpretation

The exact comparison is computed on 64 pairs only. At pilot or partial completion
use descriptive counts. Inspect all cases where the two sides disagree. Break out
field and local balance, the length of the observation window, the shapes of the
curves, freshness, the value source, correct deferrals, erroneous advice, solver
work and cost. Distinguish better evidence for the same decision from a corrected
decision. Do not generalize from these synthetic parameter ranges to field reliability.
