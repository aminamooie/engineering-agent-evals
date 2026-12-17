# Paired experiment on engineering decisions

This design is separate from the original study. The ordering of local commits
records when the plan was written. It provides no independent timestamp.

## Task and intervention

A lab supplies a calculation and a second calculation at a finer resolution.
The agent must decide whether a limit is met, cite a current pair and transcribe
its designated result. It can request up to two more pairs or identify a required
input that is unavailable. Each turn contains one choice. All calculations, including
discarded attempts and the first lab pair, count toward the work.

* **Thermal test.** Will an insulated sample reach half its final temperature rise
  by a specified time? A short record can make the answer look better than it is.
  At the explicit stability boundary a calculated curve can oscillate. Extending the
  simulation and reducing the step address different problems.
* **Reservoir test.** Will the drawdown in a producing cell stay within a specified
  limit at the evaluation time? The solver receives an imported well schedule. Part
  of the withdrawal may be missing or placed in the wrong cell. In the latter case
  the field balances exactly. Rebuilding the schedule and refining the time step
  address different problems.

The two sides get the same model, instructions, lab inputs, visible measurements,
permitted actions, turn count and numerical budgets. Only the advice side sees
warnings calculated from those measurements. The warnings have no access to the
analytical answer, hidden fault label or grade. They never alter the simulation.
The agent chooses whether and how to act. An independent scorer replays the choices
using the original case, with no credit for claims in free text.

## Data and ordering

There are eight starting conditions for each domain. They include a clean control,
a borderline result, three numerical or data problems, a corrected input, an outage
and missing information. The offline examples use one instance per condition.
A separate development sweep uses four. Neither enters the model study.

The pilot uses four pairs, separate from the main cases. The main comparison uses
four parameterizations of each condition in each domain, 64 cases and 128 sessions.
A reproducible shuffle orders pairs and balances which side goes first in each
condition. Each side starts with a fresh context. The case ID, condition, opposite
transcript and reference solution are never in the agent's observation. The
cases are synthetic and public, so this is a reproducible challenge set, not
a secret holdout or a sample of incident frequencies. Pilot results cannot select
the winning system or change the main set without a new plan.

## Outcome decided before model data

The unit is a **case**. Each side has one session per case. Success requires a
correct decision **and** current, reproducible numerical evidence, or the precise
missing input on an unanswerable case. Unnecessary abstention, a stale citation,
a bad pair, a wrong number, a wrong decision or an invalid action fails. A transport
interruption leaves an incomplete record. It cannot count as an agent mistake.
A stopped or incomplete batch gets counts only. Never merge in the pilot.

For a complete main comparison give advice-only wins, plain-only wins and ties of
both kinds. Report the paired difference in success rates and a two-sided exact
sign test on discordant cases at 0.05. Six wins and no losses are the smallest
possible significant split. Insufficient evidence of a difference does not imply
equivalence. Use no repeated looks at partial tests. The comparison describes the
chosen model on this fixed collection. Parameterizations share problem families.
Do not infer general field performance or human time savings.

Secondary counts are descriptive. Show correct decisions with poor evidence,
recoveries after misleading successes, corrections and outages, unjustified
deferrals, unnecessary retries, solver work and billed model usage separately.
Report false warnings on adequate pairs and missed defects on inadequate pairs.
Distinguish explicit input notices from numerical advice. A later correct answer
alone cannot establish that the agent recognized a particular failure.

## Spending and order

Run synthetic checks for free first. Each live stage is a separate decision.
The current model study on the original 40 records has its own order and spending
rules. The scientific priority is the new paired question, then the general
Python comparison, then the cheaper-model comparison. Under the existing protocol
the two cheaper batches must finish or be formally stopped before the Python batch.
Preserve that constraint. Never initiate a live call as part of an offline demo.

A live session needs a fixed participant, code and case hashes, an enforceable
local ledger, a fresh funding check, explicit stage approval and an isolated
output location. No other experiment can be spending from the same pool.
A pilot must be reconciled against the tool histories and actual usage before the
main stage. A reserve is an estimate of liability. It is not a provider guarantee.

## Clarification after the scripted development sweep, before model data

In development-heat-borderline-1 the early result was inside the 1% timing
tolerance but on the wrong side of the deadline. The primary outcome already
required the correct decision. The original secondary counters would have
called the retry unnecessary. A pair now counts as adequate for warnings,
recovery and unnecessary work only when a faithful decision from its primary
value would also be correct. This affects the secondary counters only. No case,
solver, warning, policy, main outcome or threshold changed.
