# Model comparisons on the original laser-flash records

Can a smaller model perform the same analysis at lower API cost? Each model
gets the same 40 synthetic records as Opus, with two tool versions and two
repeats per record. We keep the original prompts, message API, grade, turn
limit, numerical models and action schemas. The experiment compares the
registered model and effort combinations. It does not isolate model size
or account for changes in the provider over time.

| Participant | Effort | Pilot | Main | Standing cumulative limit |
|---|---|---:|---:|---:|
| Opus 5.5 | Medium | Historical | 160 historical | No new charges |
| Haiku 5.5 | Medium | 4 historical | 160 | USD 5 including the pilot |
| Sonnet 5.5 | High | 4 | 160 | USD 2 pilot, USD 9.80 including the pilot |

These budget controls apply to the separate, previously specified model
batches. They cannot renew at a restart. The common test family and the
required sample remain unchanged. Each pilot stays out of the comparison.

## Scoring and inference

Use the [original registered checks](../prereg/criteria.json). Pool each
record's four graded runs. Compare each model with Opus by the exact
two-sided sign test across the 40 paired records. Report ties, wins,
losses and Holm adjustment for the two planned comparisons. A graded
failure remains a failure. A partial study supplies counts only. Until
both studies have a final disposition we withhold inference for the family.
A permanently discontinued study would retain the registered placeholder
p of 1. Running out of authority does not automatically discontinue it.

Always show how many runs reported, how many had an assessable citation
and how many allowed a physical audit of a matched pair. The following
diagnostics are supplementary. They were developed after the Opus main
and Haiku pilot, before the new comparison runs.

* Does the reported time exactly equal the confirmation time at delivered
  precision? Label a match to both, to the refinement only or to neither.
  A match identifies a value. It cannot establish intent.
* For two successfully cited simulations of the same physical inputs and
  end time, recalculate both histories. Flag a maximum error exceeding 1%
  of the adiabatic plateau, or a window shortening the analytical half-rise
  by over 1%. Missing, mismatched and out-of-range pairs are counted separately.
* Count reports with both exact attribution and physical support, and the
  subset also passing the registered grade. Check whether an earlier short
  insulated run was replaced in a later turn. This cannot establish why
  the agent made the change.

An auxiliary report gives costs from response usage and unresolved
reservations separately. A run includes all its attempts. Counts of
tool operations differ from billed model messages because one message can
request multiple tools. Additional cost per success is descriptive.

## Reproduce without spending

From a checkout with the pinned paid and developer dependencies installed,
the following commands use the local records or a simulated provider.

```bash
python -m modelcost check
python -m pytest modelcost
python -m modelcost replay haiku
python -m modelcost replay sonnet
python -m modelcost audit opus main
```

Full historical replay requires the matching numerical backend described
in the [repository notes](../README.md). The public source omits the new
private model records. The dedicated local checkout can also run
`python -m modelcost audit haiku pilot`, the corresponding main and Sonnet
audits, and `python -m modelcost report`. The latter validates admissions
and reproduces tool outputs before computing any comparison.

## Local operator procedure

Amendment 67 honors the owner's standing authorization for experiments under
USD 10. The original Haiku pilot record, reading and human review are
bound by their historical digest. No new balance is assumed or written.
Each later start names its own registered policy, stage, model, cap, review
and unique admission ID. Its record binds the prior journal length, digest
and commitment. A missing, interrupted or unpriced charge must be
reconciled before another paid start. Preserve all attempts. The
original runner holds funds before sending a message and settles at the
model's rates. Reservations use estimated token counts, so the local cap
cannot guarantee an exact invoice.

Use `python -m modelcost ready MODEL STAGE --approval FILE` to validate a
private admission without contacting the provider. Only the corresponding
`live` command can contact it. Live execution takes the shared operator lock,
checks the model identity, and calls the original stage runner. The original
Haiku pilot cannot be repeated. Sonnet waits for a completed Haiku comparison.
Review each Sonnet pilot transcript and its tool log in `PILOT_READ.md`
under the model's private directory, one row per file, before a main start.
The reviewed pilot and every earlier payment must still match.

For either main, the most expensive fully settled pilot run times the
remaining sample must fit the unused budget. If it does not fit, keep the
whole main on hold. There is no subsampling or automatic budget expansion.
No stage starts automatically from a report or rehearsal.

## Sonnet funding amendment of 19 December 2026 UTC

The pilot and standing limits above describe the original authorization.
After the USD 11.98623240 projection blocked enrollment, the owner approved
a single exception. Amendment 72 allows up to USD 13 **including** the four
Sonnet pilot trials and every attempted main request. The admission names
the reviewed pilot, the original study ID, the new index digest and policy
`owner-sonnet-main-13-v1`. Only the Sonnet main can use this exception.
The projection, journal and restart checks still apply. The historical
pilot report remains unchanged. No scientific rule or participant changed.
For the full data use `python -m results.flash report` to include the
supplementary reference calculation from amendment 70.
