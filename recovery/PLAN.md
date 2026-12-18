# When should an engineering agent trust a simulation?

An engineer needs to decide whether a part meets a timing requirement. A simulator can
finish normally and still supply misleading evidence. Can an agent recognize the problem,
obtain better evidence and make the right decision? Does showing it a diagnostic help?

## What the evidence already establishes

The first study used 40 synthetic laser-flash records. A model fitted how fast heat spreads
and checked its answer with two simulations. It passed the original criteria in 160 of 160
runs. Both tool versions handled the corrections and outages. Neither beat the other.
The [registered results](../FINDINGS.md) stand.

On sample S-117 the fitted property was the same in two reports. One simulation ended
before the sample had finished warming. Its estimate of the time to reach half of the
eventual temperature rise came out 1.7% early. Comparing a simulation with a reference
over the same short interval cannot catch that mistake. Checking the shape of the curve
alone also misses it.

A separate preliminary run on S-136 showed the reverse. The agent discarded oscillating
curves, then discarded smooth curves that stopped early, and only then submitted its
answer. That is an observed sequence of actions. We cannot credit a later safeguard with
a correction the agent made on its own.

## Decisions and how to test them

| Question | Deliverable | What would count as evidence |
|---|---|---|
| Where did the first grading rules fall short? | Recalculate both cited curves, the time interval and the exact field source. Check earlier attempts by model turn. | Reproduce the saved submissions, altered copies and a change to duration alone. Keep changed copies out of model counts. |
| Can someone use the method on a different engineering problem? | One Python interface for a thermal test and a reservoir flow model. | A second solver, independent physical reference and different validity rule use the same event history, reporting and scoring code. |
| Can a safeguard help or harm? | Give the same starting calculations to both versions. Only one receives diagnostic advice. | Count corrected and spoiled answers, unnecessary retries, false reassurance, refusals and work. Separate warnings from automatic repairs. |
| Does the agent actually recover? | Save calls and returned values, including failed calls and changes of input. Replay the choices. | A later valid calculation on the current inputs supports the report. A promise to redo it earns no credit. |
| Can another engineer reproduce it? | Offline examples, machine-readable results, tests, a short visual walkthrough and a frozen paired protocol. | A clean checkout reproduces the demonstration without a model, credentials or a service. |

## Separating diagnosis from eventual success

A blanket retry strategy succeeded on every development example. That
motivated two additions. [Descriptive measures](DIAGNOSIS.md) check the
first action and restraint in the original paired analysis. A separate
[one-repair exercise](ONE_REPAIR.md) requires a specific observation before
acting and tests three versions of the same physical system. [Scripted
results](JUDGMENT.md) are available for both. The original model study keeps
its primary outcome and two retries.

## Order of work

1. Preserve the original log set, grades, preregistration and the separate model comparisons.
   Publish a retrospective diagnostic alongside them. Show sensitivity to the 1% choice.
2. Implement a shared task interface, independent grading and a small set of public examples.
   Test the guard on good calculations, plausible wrong ones, a correction, an outage and
   insufficient information. Keep heat-loss cases outside a guard that assumes a rising plateau.
3. Try several transparent decision rules offline. One uses the first result, one responds
   to advice, another spends extra work even when the first result is adequate. Include a
   bounded mechanical retry as a separate comparison. These exercise the machinery and
   price its costs in solver work. They measure no model ability.
4. Lock the agent instructions, case generator, order, intervention and analysis before any
   live observations. Use fresh cases, a pilot kept out of the comparison and identical
   limits on both sides. Publish a result only after all scheduled comparisons finish.
   Record a stopped study as counts. A tie cannot establish equivalence.
5. Next compare engineering tools with a general agent given Python, then compare
   cheaper models with Opus. The first changes the whole working environment. The
   second measures sensitivity to model choice. Neither isolates the effect of diagnostic advice.
   Their existing budgets, review and isolation requirements still apply. Amendment 59
   allows a [one-time change to the earlier run order](../followup/ORDER.md)
   after the completed Haiku pilot and before the next stage reading.

## Standard for a claim

The demonstration can establish that the same evaluation code works on two synthetic
problems and detects specific planted defects. A paired model experiment can establish
how that intervention affected that model on these tasks. A claim about field reliability
would require independent instruments, measured data and domain review. The task does
not estimate that reliability, assess production safety or replace engineering sign-off.

A positive result is useful if the gains survive inspection of the actual work and do not
hide avoidable losses or excessive retries. A negative result is useful if the record
shows which warnings were missed, distracting or unnecessary. Keep both outcomes.
