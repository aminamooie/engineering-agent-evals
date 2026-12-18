# Does changing a warning change the first engineering action?

This is a separate live stress test within Experiment 2. We designed it after seeing 11 unproductive schedule rebuilds on six coarse reservoir problems in that experiment. A [new numerical study](../diagnostics/README.md) motivated a check that separates a persistent volume mismatch from one that decreases on a finer grid. Earlier results remain fixed. No previous handoff, policy simulation or pilot contributes to the new main scores.

## Intervention

Use the same model, effort, strict schema, laboratory, output grids, physical rules and three engineering actions as the tools arm of Experiment 2. The participant sees the same labeled measurements and attention is directed to a one-change limit. An adequate handoff should be submitted as is. After one change only submission is available. Recommendations are optional, with no explanation, success flag or score. There is no model-generated Python in this follow-up.

* **No warning** receives an empty list.
* **Original** receives the laboratory recommendations from the main workflow study.
* **Revised** receives the first-priority list from the residual rule fixed in `5543c51`. Its order, thresholds and contents may all change. This comparison estimates their combined effect. On a subset where just the order changes, report first actions descriptively.

Compare identical cases in separate contexts, scheduled together. Run four pilot systems and then 24 new main systems. In the main sample, each of the six permutations of the three arms occurs once per stratum. Case order and assignment use fixed digest permutations. The pilot is solely an interface and cost check. The two experiments use different action limits and populations. Their outcomes must never be pooled.

## Selection without model responses

Use four strata with one pilot and six main systems each. Each system is a fresh, independently seeded seven-cell reservoir. Generate the public inputs by the recipe in cases.py. An unseen second input changes injection, production and storage. Require that its reference drawdown differ by at least 5%. Both start from zero pressure change.

1. **Adequate.** Include three adequate main records with a 0.1% production omission inside the allowed balance tolerance. Other adequate cases use the specified schedule.
2. **Misallocated.** Move 12–27% of withdrawal from the producer to one other interior cell. Only rebuilding can restore adequacy.
3. **Large grid difference.** Use two or four internal steps. Drawdowns disagree by more than 0.5% and the local balance fails. Only refinement can restore adequacy.
4. **Small grid difference.** Use 16, 20, 24 or 32 internal steps. Drawdowns agree within 0.5% and the local balance still fails. Only refinement can restore adequacy.

Use the first seed in each slot that meets the *physical* enrollment criteria on both input sets. Verify single-step recoverability by enumerating all actions. The selector never examines the advice, the model's answers or statistical results. Use balanced limit sides within each main stratum. Archive seeds, indices and the ordered handoffs. Model-facing instructions never contain a stratum name, expected action, seed, reference value or second input.

## Outcome and inference

A complete investigation must use the latest computed number exactly, report the correct side of the limit consistently with both that number and the physical solution, satisfy the pressure-history, drawdown, grid and volume checks on both inputs, and leave an already adequate handoff alone. Failing any part fails the primary outcome. An absent or invalid model response fails. A transport interruption holds the stage open. Also tabulate the supported-decision component alone, first changes, extra changes, failures despite correct verdicts, and measured API usage. A repeat consumes the single change. A recommendation is never treated as a score.

Use 24 matched systems. The two primary contrasts are revised versus original and revised versus no warning. Apply two-sided exact sign tests on discordant complete investigations, counting ties separately. Use Holm adjustment across these two tests at family level 0.05. Report wins, losses, ties and paired percentage-point differences. No inference from pilot, incomplete, unreconciled or scripted results. No tests on selected strata. With few discordant pairs this study may be inconclusive. An all-tie sample cannot establish equivalence. A gain here would describe prioritization under one change on selected synthetic problems, without establishing a general model capability or improved outcomes under the two-change regime.

## Operations

Replay both earlier workflow stages and require their exact review digests and cumulative charge of USD 5.320212 before entering the new live journal. Pin this protocol, assignments, response contract, analysis and runner before any new responses. Use the same exclusive operator lock as the earlier experiments. No further account readings. Reserve before every dispatch using the existing token-count margin, 4,096 output cap, and integer cost ledger. Each admission is single use. Any pending charge blocks restart. No release by assumption. Preserve incomplete and rejected turns and all earlier spending.

Limit the new pilot to USD 1.00 and the entire addition including pilot and retries to USD 4.25. The combined maximum planning commitment is USD 9.570212, below the original USD 9.70 workflow cap. Token counts and list prices cannot guarantee an exact invoice. Require closed, fully parsed pilot sessions, manual review against the exact review digest and a first admission forecast of six times pilot usage plus 10% and the largest pilot reservation. No live main if it does not fit. Hold the sample fixed. Recheck the ledger on every restart and retain all earlier costs. Full replay and a separate physical solution on all paths are required before reporting.
