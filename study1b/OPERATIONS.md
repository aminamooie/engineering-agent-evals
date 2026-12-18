# Running and reviewing Experiment 1B

The offline [guide](README.md) and [design](DESIGN.md) describe the question.
Only the explicit `live` command sends model requests. The local registration
records a plan before data collection. It conveys no spending authority and
provides no external timestamp.

## What is fixed

| | Pilot | Main |
|---|---:|---:|
| Physical systems | 2 | 48 |
| Versions inspected without advice | 6 | 144 |
| Second looks without suggestions | 6 | 144 |
| Reconsiderations with the registered checker | 6 | 144 |
| Additional reversed displays on competing heat cases | 2 | 48 |
| Maximum billed messages | 34 | 816 |
| Proposed maximum cumulative commitment | $3 | $50 including pilot |

One preliminary response per version starts every branch for that version.
Each branch gets one reconsideration and one report. Invalid replies can
reduce the actual request count. Token-count requests are separate.
The model, adaptive thinking, medium effort and 2,048-token output limit
match the existing 1A participant. The [registry](registry.json) binds the
scheduled inputs, prompts, display order, grades, tests, prices and reports.
The [study amendment](../prereg/AMENDMENTS.md) pins its digest. Keep one
designated checkout for the entire experiment.

On sound starts, count a correct acceptance with `sound`, `none`, JSON null,
`none` and `accept` for finding, reading, value, unit and action. On faulty
starts the numeric witness is a fraction, with absolute tolerance
0.000050001. The [reading names and rules](protocol.py) use the exposed
rounded values. The report must copy the retained primary value exactly as
a number, cite the actual call and use a Boolean for the correct side of the
limit. A retained calculation must pass the [full physical checks](../recovery/METHODS.md).

Malformed judgments count as failures. The record distinguishes an absent
choice from an observed change of mind. Only the completed main comparison
on a reconciled journal yields the planned sign test. Keep pilot findings,
partial stages, programmed controls, the original flash study and 1A separate.
The pilot checks procedure and cost. Choosing prompts or cases from its
performance would require a new plan.

## Before a paid stage

1. Run the [offline checks](README.md#reproduce-locally) in this checkout.
   Keep the git revision and the digest from `python -m study1b check`.
2. Confirm the registered model, billing rates and account before each stage.
   Recheck availability separately. The offline fixture cannot verify the
   service. The inherited [price assumptions](../src/engevals/runner.py)
   use $4 per million input tokens and $20 per million output tokens.
   If the provider no longer matches, stop before spending.
3. Use only the intended organization's included credit. Verify zero purchased
   funds, auto-reload off and no other billing, including invoices. Stop other
   studies from spending from that pool by scheduling them separately.
4. Obtain the owner's explicit decision for **one named stage** and its
   cumulative cap. A balance reading alone cannot authorize a run. Main
   requires the completed pilot report, comparison of all pilot requests with
   actual usage and approval of that specific review digest.

Record the following fields exactly in a private JSON object outside the repo.
The approval is an operator attestation. It cannot authenticate the operator,
query the balance or coordinate other checkouts.

| Field | Content |
|---|---|
| `mode` | `live` only for an authorized operation |
| `experiment` | `judgment-1b-v1` |
| `registration` | Exact SHA-256 printed by the check command |
| `approve_stage` | `pilot` or `main` |
| `cap_usd` | Authorized maximum cumulative local commitment, including all previous 1B charges |
| `read_utc` | New ISO 8601 Console reading time with offset, no older than an hour at admission |
| `credit_usd` | Remaining included credit for that organization |
| `purchased_usd` | Numeric zero |
| `auto_reload` and `other_billing` | Both JSON false |
| `pilot_review_sha256` | Empty string for the pilot. For main, the reviewed pilot's exact `review_sha256` |

The command format for an authorized stage is
`python -m study1b live STAGE --approval PRIVATE_PATH`.
There is no automatic move to the next stage. Use a smaller cap if the
owner has authorized less. The stage stops before a reservation crosses
that cap. Main admission also projects the costliest pilot request over all
remaining possible main messages. A high projection can prevent entry.
The operator may stop there. Never discard expensive pilot responses.

## Review without a network connection

For a started pilot, use `python -m study1b report pilot`. Replace `pilot`
with `main` only after the main stage has started. Add `--json` for the
private request receipts, stop reasons, response text, observations,
choices, solver calls, numerical checks and system votes. Save any exports
outside the checkout. Do not publish billing records or raw receipts.

Compare each actual request with the independent first judgment and its
display. Check the invalid and partial responses, both resolutions, retained
calculation and reference. Review the case breakdown for useful changes,
unnecessary interventions and lost correct choices. A difference between two
responses to the same prompt can arise without advice. Use the paired control.
Spending for the shared initial response appears once under `inspect`.
Provider-reported usage at registered rates and unresolved local reservations
stay separate. The cumulative commitment already includes both. Check the
provider balance and spending independently.

## After an interruption

The private journal lives under `runs/judgment-1b-v1/`. Preserve the entire
directory, including its lock and any SQLite side files. Each request is
counted, reserved and committed before dispatch. No automatic retry follows
a timeout. A restart replays the saved responses and recomputes the physical
paths before continuing. Never create another study directory to bypass a
stop. The hash chain, anchor and lock protect against accidental edits,
truncation and overlapping processes in one copy. They cannot detect a
wholesale rollback of the directory or guarantee an external bill.

- If no request is outstanding, a newly approved stage admission with a
  newer reading can resume. Already saved responses are reused.
- If a request is outstanding, retain its full reservation. Only if the
  provider confirms **neither completion nor charge** may an explicit new
  admission include `confirmed_no_completion_or_charge` set to the exact
  pending digest. A timeout by itself proves neither fact.
- If a completion happened but was lost, usage cannot be reconciled, the
  journal is missing or the cost exceeded its reservation, stop and preserve
  the record. Treat the stage as incomplete. Do not resample a lost completion.

The local estimate uses the token count plus 10%, the higher five-minute
cache-write price for input, maximum output and a 1.10 geographic multiplier.
The request does not ask for caching. An overrun is recorded and blocks
further requests. A response with an unknown price or model leaves a hold
for manual review. These controls cannot guarantee a provider invoice.
