# Can a second opinion spoil a good engineering decision?

A reservoir simulation predicts a pressure drop of **15.54 bar** against an
**18.52 bar** limit. A second calculation agrees within 0.07%. The total
volume of water balances. Would you sign off?

[**Take the six-case tour**](decision.html) · [One-page brief](A-second-opinion.pdf) · [Design](DESIGN.md) · [Checks](CONTROLS.md)

Download `decision.html` and open it in a browser. It works offline. You can
choose an action, see the advice, change your mind once and compare the
consequences. It includes all 144 main cases. The choices stay in your tab.

<details>
<summary>What happened in the reservoir?</summary>

Cell 4 has no producing well, yet 24% of the withdrawal comes from there.
Cell 7 is missing exactly that share. The two errors cancel in the total.
A shorter time step reproduces the mistake. Rebuilding the well schedule
moves the pressure drop to **19.96 bar**, over the limit. An independent
solution gives **19.99 bar**. See the first case of the tour and row
`1ca22e0150af2e520881` in the [calculation table](calculations.jsonl).

</details>

## Why record a decision twice?

Suppose an agent spots the wrong well and plans to fix the schedule.
A checker suggests a remedy. The agent can keep its diagnosis, revise it or
make a needless change. Looking only at the final answer hides the difference
between an agent that needed help and one that was already right.

**Experiment 1B** records the initial choice before showing suggestions.
The same choice starts two independent reconsiderations. One gets another
look at the measurements. The other also gets the checker’s recommendations.
If the checker offers two changes, a third branch reverses their order.
Each branch has one chance to change the simulation. The lab runs the chosen
action, records the result and checks the evidence against the physics.

| What we want to know | What the record has to show |
|---|---|
| Did the agent recognize a problem? | It flags an actual fault or accepts a sound calculation. |
| Could it identify the problem? | Before acting it names a symptom, points to the right reading, supplies its signed value in the requested units and chooses the appropriate action. |
| Did it actually recover? | The new calculation runs, passes the physical checks at both resolutions and supplies the value the agent reports. |
| Was the intervention necessary? | When the first calculation was sufficient, the agent leaves it alone, even if the checker warns. |
| Did the advice help? | Compare complete investigations against the second look. Also count plans corrected, preserved or lost under each display. |

The [first experiment, 1A](../recovery/DESIGN.md), asks whether making advice
available from the outset improves a two-retry workflow. It includes outages,
corrections and missing information. In 1B every case has enough information
and one sufficient course of action. Recording an initial choice and imposing
a one-change limit can both affect behavior. The studies have separate
samples, outcomes and spending records.

## What has actually been demonstrated?

**Only scripts have taken the 1B test.** In one control, a program first
identified all 144 actions correctly, then always obeyed the first
recommendation if one appeared. Its results with advice show why the
evaluation keeps three separate scores.

![Of 144 scripted investigations, 135 had the right verdict, 120 had valid numerical support and 96 met every requirement.](decisions.svg)

<details>
<summary>Read the counts as a table</summary>

| Test | Passed | What the stricter check found |
|---|---:|---|
| Correct side of the engineering limit | 135 / 144 | Nine incorrect decisions |
| Correct decision supported by the retained calculation | 120 / 144 | Fifteen more had the right answer for the wrong numerical reasons |
| Complete investigation | 96 / 144 | Twenty-four more repeated work that was already sufficient |

</details>

The same program completed 144/144 when it reconsidered without suggestions.
A different script that waited for a warning before inspecting the measurements
went from 48 to 144 complete investigations. That contrast is intentional.
The [controls](CONTROLS.md) verify the evaluator can detect helpful and harmful
behavior. Whether the model exhibits either is an open question.

## How the earlier shortcut was removed

In the [earlier practice lab](../recovery/ONE_REPAIR.md) a program could read
solver settings to choose every heat repair and name the supporting reading
without inspecting any temperatures. Together with a genuine reservoir check,
that strategy passed all 96 cases. Naming the right field was too weak a test.

The 1B screen withholds numerical settings, step counts, identifiers and
recommendations. Each of 48 physical systems has a sound result and two
different faults. Strip the returned measurements and all three prompts
are identical. Each needs a different action. A deterministic rule using only
the remaining inputs can select at most **48 of 144** first actions.
A missing, stale or altered number cannot establish a diagnosis.

The study supplies the symptom definitions and thresholds. It measures how
well a participant applies them to the returned evidence. A passing result
does not establish private reasoning, discovery of new physics or general
reliability in the field. These are public synthetic cases.

## Reproduce locally

From a checkout with Python 3.11 or later on macOS or Linux, use an isolated
environment. The optional dependency group named `paid` installs the provider
SDK used by the rehearsal. The following study commands work without an API
key and make no provider requests.

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e ".[dev,paid]"
python -m study1b check
python -m study1b example --rule override
python -m study1b example --rule prompted
python -I study1b/independent.py
python -m study1b verify
python -m study1b rehearse --all-cases
python -m pytest study1b
```

The [stand-alone verification](independent.py) uses a reflected heat source,
a cosine expansion and a separate pressure solver. It compares both numerical
resolutions for every permitted action, including the tempting wrong ones.
The rehearsal sends the SDK to an in-memory fixture and discards the
temporary journal after an exact replay. Neither yields a model result.

## Use your own decision rule

A participant receives only a copy of the current observation. Write a function
that accepts one dictionary and returns one dictionary. Run it offline from
the repository root. Results from your rule stay separate from the registered
model comparison.

```python
from study1b.analysis import summarize
from study1b.cases import schedule
from study1b.engine import replay, run_script
from study1b.policies import measure

records = []
for task in schedule("pilot"):
    record = run_script(task, measure)  # replace measure with your function
    records.append(replay(task, record))

summary = summarize("pilot", records)
print(summary["arms"]["advice"]["complete"], "of", summary["cases"])
```

See the [participant contract](protocol.py), [example rules](policies.py),
[shared lab interface](../src/engrecovery/contracts.py) and
[domain adapter guide](../recovery/ADAPTER.md#add-a-domain).
For model operation, see the [separate procedure](OPERATIONS.md).
