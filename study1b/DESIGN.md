# Can a second opinion make a correct diagnosis worse?

Experiment 1B · Design before live observations · 18 December 2026 UTC

An engineering agent sees a completed calculation and a finer check. Can it
recognize a misleading result, point to evidence, make one effective repair
and leave sound evidence alone? Once the agent has chosen, does a suggestion
help more than another chance to examine the same measurements?

## Why a separate experiment

[1A](../recovery/DESIGN.md) provides advice at the start, permits two retries
and grades the supported decision or justified deferral. Its registered
secondary analysis also scores the first repair and restraint. Preserve its
inputs, model interface, scoring, journal and comparison. This study asks for
a preliminary assessment. Doing so can change behavior. Results stay separate.

A review of the [earlier exercise](../recovery/ONE_REPAIR.md) showed that a
program could use solver settings to select all 48 thermal repairs or
acceptances and reading names without seeing a temperature. It completed
96/96 when paired with a genuine flow check. Another program changed from
92 to 80 complete investigations solely by reversing suggestions. A script
can be designed to follow the first suggestion. Whether a model does so is
open. These development observations informed this design.

## What the model sees

1. **Assess independently.** Start a fresh request with the physical question,
   limit, physical inputs and the two returned measurements. Hide case and
   group identifiers, solver settings, horizon, step counts, advice, other
   sessions and all grades. Require a structured finding, pointer, number,
   unit and intended action. An acceptable calculation needs no suspect
   reading. Save the exact observation and response before branching.
2. **Take a second look.** Reuse the same initial observation and the same
   committed answer in each isolated request. The control has an empty list.
   The advice branch has the actual suggestions from the existing tool. If
   two are available, an additional branch reverses just that list. There is
   one reconsideration with the same instructions and output allowance per
   branch. The participant may retain or revise any field. No sibling's
   reply or result appears. An empty advice list produces identical second
   prompts in the two primary arms. Retain both independent responses.
3. **Act once.** The final assessment is recorded before any intervention.
   Accept the original calculation or rerun exactly one change. The first
   decision is a plan. Only the second decision can dispatch work.
4. **Decide.** Supply the same post-action information for identical actions,
   without suggestions, preliminary labels or private grades. Require the
   retained call number, exact primary value and decision relative to the
   limit. Replay on the original physical inputs and check both resolutions
   against the independent references.

We ask for observations and decisions. We make no claim about private
reasoning. The preliminary answer is supplied as a structured record in a
new request, so neither conversational memory nor a hidden reasoning trace
is shared. Both control and advice receive the same chance to reconsider.

## Cases and controls

The pilot has one new insulated slab and one new seven-cell reservoir. The
main comparison has **48 fresh physical systems**, 24 per discipline, with
three versions per system. Earlier public exercises and 1A have different
seeds and cannot enter either sample. Physical properties, loads, target
and truth are fixed within each triple. There is one adequate calculation,
one needing a longer thermal record or a rebuilt schedule, and one needing
smaller time steps. Each requires a different first action.

Use existing solvers and suggestions. Choose numerical settings for competing
thermal recommendations on both types of thermal fault, and for a mixture of
warnings and no warnings on sound calculations. On half of each domain's
adequate main starts a conservative threshold should warn. The other half
should be quiet. The two faulty flow starts should have a single suggestion.
The pilot should exercise both competing orders, a warning on adequate
evidence, a quiet control and useful suggestions. Do not force any live
choice. A genuine order contrast is restricted to competing thermal cases.

The symptoms here also trigger the existing detector. A falling temperature
or a disagreement over 0.5% requests refinement, a short endpoint below 0.99
requests extension at the looser 0.995 trigger, and a cell discrepancy above
0.25% triggers rebuilding at 0.05%. There is no natural missed warning for
these four designated symptoms. A silent control with withheld advice is
distinct from a detector missing a fault. Do not invent a missed warning.

Before live use, verify the action map by testing every permissible choice.
Reject the *design* if a problem has no unique minimum-work solution, if the
declared symptom cannot support it, if any triple is distinguishable after
removing responses, or if all failures in a discipline leave the verdict
unchanged. Record the failed check and revise before locking, without using
any model data. After registration keep every case and report any discovered
infeasibility as a design defect. Cases near a limit with no feasible remedy
belong in a different study with an explicit indeterminate option.

Test settings-only, stock citation, numerical inspection and first-item rules.
Changing or withholding the observation, permuting advice, citing a discarded
calculation or adding a repair after the fact must be detectable. Public
synthetic challenges establish neither field prevalence nor a hidden holdout.

## Allocation and scoring

Shuffle the three versions across the schedule. Branch order is fixed in
advance and counterbalanced within each condition. For competing lists,
assign the order of the primary advice display evenly within each fault type.
Show both orders on every competing example. The additional display only
informs descriptive order checks. Do not count a system an extra time for
offering two suggestions. The scheduler and exact cases are locked before
live observations.

A **complete investigation** requires a supported final assessment before
action, the necessary action or immediate acceptance, the actual retained
calculation and a correct decision backed by both resolutions. A correct
number without a diagnosis cannot substitute for a complete investigation.
A wrong initial judgment can be rescued. Score the preliminary action and
evidence separately. Repeat the four transition counts for action alone
and for action with a supported diagnosis in each branch.

| Initial choice | Final choice | Interpretation |
|---|---|---|
| Correct | Correct | Preserved |
| Wrong | Correct | Recovered |
| Correct | Wrong | Lost |
| Wrong | Wrong | Unresolved |

Count corrected decisions, changed support with the same verdict, citations,
unnecessary interventions on adequate cases, acceptance despite a warning,
requests and solver work. Describe rescue and loss relative to the control
as well as within each branch. Compare both list orders on the same starts,
including whether the chosen action tracks the item in first position.
A single switch cannot identify the cause.

An invalid initial assessment or refusal fails all planned branches on that
case. No further request is made for it. An invalid second choice fails that
branch without a repair. Failure of the final report leaves any actual work
and prior decisions recorded. Invalid outputs stay in the primary denominator.
Report absent choices separately from observed changes. An interrupted
transport is an incomplete study, never a model failure.

## One primary comparison

The unit is the physical system. For each arm count complete investigations
among its three versions. The primary contrast is the number of systems
with a larger count under advice versus a larger count under the control.
Retain ties. Use a two-sided exact sign test at 0.05 on non-ties only under
the null of independent fair signs conditional on ties. Report the net
fraction of systems won, conditional win fraction with a 95% exact binomial
interval when defined, and the difference in total completions divided by
144. The last quantity can go in a different direction from the system vote.
Report both. Only the sign test is confirmatory. Triple passes, domains,
changes of mind, order effects and cost are descriptive.

For planning, a ten-percentage-point change in completed investigations
would be worth detecting. In one illustrative scenario each system gains
one completion with probability 0.40, loses one with probability 0.10
and otherwise ties. With 48 independent systems the exact probability of a
significant result favoring advice is about 82%. A higher discordance rate
or concentrated gains can change that probability. This is a sensitivity
calculation, not a prediction or a guarantee. Twenty-four systems per
discipline allow balanced order blocks. Dependence across related synthetic
systems could make the nominal uncertainty too small.

Only a fully reconciled live main stage can yield inference. Pilot, partial
stages, examples and scripted rehearsals show counts only. No interim tests,
case substitution, alteration of prompts based on performance or pooling
with 1A. A procedural correction requires a new registration and a separate
study directory. The operator must confirm the funding and approve each
paid stage separately. This document conveys no paid authority.
