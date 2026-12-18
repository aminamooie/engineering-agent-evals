# Connect your own agent

The software separates the participant from the lab. Only the lab owns the
simulator, the corrected record and the reference solution. Your adapter takes
one observation at a time and returns one decision. Every example runs locally.

## Python

```python
import json
from pathlib import Path
from engrecovery import cases, replay, run
from engrecovery.policies import routine


def decide(observation):
    # Replace this one line with the policy or model you want to evaluate.
    return routine(observation)


case = next(c for c in cases() if c.key == "demo-flow-misplaced-0")
for side in ("plain", "advice"):
    session = run(case, side, decide)
    path = Path(f"example-{side}.json")
    path.write_text(json.dumps(session.record(), indent=2))
    checked = replay(case, json.loads(path.read_text()))
    grade = checked.result()
    print(side, grade["decision_correct"], grade["supported"], grade["recovered"])
```

The first policy returns the right side of the limit on bad evidence. The
advised policy checks the well locations, recalculates and can support the
same decision. Run `python -m engrecovery check example-plain.json` for the full
explanation. It exits 1. The file for the second policy exits 0.

Use a fresh participant for each side of a comparison. Pass only the supplied
observation to it. The lab copies that observation to stop accidental mutation.
A Python callback still runs inside your process. Use a separate trusted adapter
if the participant should have no access to the host or the answer key.
Public synthetic cases are useful for testing and development. Avoid claiming
a secret holdout or general accuracy from them.

## Any language over standard input and output

```bash
python -m engrecovery interact flow-decision --side advice
```

Read the first line of JSON. It contains an `observation` with the task, units,
current record version, original inputs, any corrections, a list of permitted
changes, remaining attempts and all previous calls. Return one JSON object per
line. For this particular example, the following two lines make a complete
investigation.

```jsonl
{"action":"retry","change":"rebuild","reason":"balance"}
{"action":"submit","call":2,"value":19.046777,"within_limit":false}
```

After the retry, read the new observation before replying. After the submission
the runner returns a final object containing `record` and `grade`. Save just
the `record` value for the file checker. The driver reads JSON only. It
never executes a participant's response. Malformed input exits 2. A syntactically
valid object with an invalid action ends the session unsuccessfully.

| Action | Meaning |
|---|---|
| `retry` | Choose one listed change. State a reason from the task prompt. The new calculation uses the latest record. |
| `submit` | Cite a successful call by number, copy its primary value exactly and say whether the limit is met. |
| `defer` | Name the missing field in `missing`. This succeeds only when a value is explicitly nominal. |

Both numerical domains use at most two retries. A setting such as `extend`
applies once. Repeating it consumes another call without changing the setting.
An empty suggestion list does not imply approval. A distinct analytical check
runs only once the decision is final.

## Add a domain

Implement the [Domain interface](../src/engrecovery/contracts.py). The lab
needs a question, a unit, its permitted changes and three functions.

1. `solve(case, inputs, changes)` returns a primary and a check calculation,
   a public summary, the amount of work and two full histories. When introducing a
   fault, disturb the input or the calculation so the consequences are physical.
2. `advise(values)` sees the same readings as the participant and can only
   recommend permitted changes. It has no reference answer. A faulty warning
   is an experimental outcome worth measuring.
3. `assess(inputs, pair)` computes the reference from the intended inputs, tests
   both histories and explains the failures. For a new domain, validate this
   reference independently before trusting any model comparison.

Pass an instance to both `run(case, side, decide, domain)` and
`replay(case, record, domain)`. The [small calibration example](test_evidence.py)
demonstrates this with no change to the lab's execution code. The default
contract is intentionally narrow. It expects a positive scalar, an upper
limit, two calculations, 1% value tolerance and a matching decision. Tasks
with vector outcomes or a different success criterion require a new contract.
The [thermal](../src/engrecovery/thermal.py) and [reservoir](../src/engrecovery/flow.py)
implementations supply two independent examples of that contract.

## Compare your own agent on the same problems

Run `python -m recovery.scorecard example` to reproduce the
[scripted scorecard](SCORECARD.md) on 64 development cases. It separates a
decision reversal from better evidence, counts justified deferrals and
reports extra solver work even when the success rates tie. There is no
statistical claim from this exercise.

To try another participant, replace the function returned by `make_agent`.
Start a fresh session each time the factory is called. It receives the same
actions and observations as the example. The two sides of a case differ
only in whether the lab supplies suggestions. The order of sides is
balanced within each group of four cases. This example runs locally.

```python
from pathlib import Path
from engrecovery.policies import routine
from engrecovery.session import canonical
from recovery.scorecard import collect


def make_agent():
    return routine


with Path("decisions.jsonl").open("x", encoding="utf-8") as archive:
    for record in collect(make_agent):
        print(canonical(record), file=archive, flush=True)
```

From an installed checkout, run
`python -m recovery.scorecard check decisions.jsonl`.
The checker replays every choice and compares each returned observation.
The file must contain a prefix of the prescribed schedule, one complete JSON
record per line. A missing middle session, duplicated case, modified tool reply
or truncated line fails the check. A valid prefix gets counts on complete
pairs only. The checker never infers model identity or a study result from an
external file. Use the [separate trial](STUDY.md) for the registered comparison.

For a **private** stage review, `python -m recovery.scorecard review pilot`
or `python -m recovery.scorecard review main` reads the local study journal.
This path uses the registered analysis and cannot send a request. Read the
actual tool calls in the corresponding JSON packet too. Do not publish any
private funding or authorization files.

## Test a diagnosis before a repair

Use the [one-repair exercise](JUDGMENT.md) to separate a good decision from
a good investigation. The original two-retry study keeps its own interface.
Both work offline. This example changes the policy by substituting your
own function for `examine` in the factory. Give each problem a fresh context.

```python
from pathlib import Path

from engjudgment.actors import examine
from engjudgment.batch import run_all
from engrecovery.session import canonical


def make_participant():
    return examine


for side in ("plain", "advice"):
    with Path(f"{side}.jsonl").open("x", encoding="utf-8") as stream:
        for trial in run_all(make_participant, side):
            print(canonical(trial), file=stream, flush=True)
```

The participant receives a detached observation. On the first turn,
`stage == "inspect"`. Use the keys from the `findings`, `readings` and
`actions` menus. A participant that suspects a schedule error might send

```json
{"finding":"location","reading":"primary.cell.4","action":"rebuild"}
```

The lab binds the selected location to the original balance residual and
records the choice before running the change. For a sound initial result
use `{"finding":"sound","reading":"none","action":"accept"}`. The grader
keeps a supported reason and a suitable action separate. The primary and
finer grids are both eligible sources for a symptom.

On the next turn, `stage == "report"`. Only the retained calculation is
shown. Use its actual call number, primary value and the decision implied by
the value relative to the limit. For the first reservoir example, the
corrected primary pressure drop exceeds 10.111 bar. A valid submission is

```json
{"action":"submit","call":2,"value":11.341092,"within_limit":false}
```

The lab never dispatches a second change. It checks the full calculation
against its own physical reference, even if the decision looks plausible.
An unsupported symptom loses diagnosis credit. A bad final citation loses
support. Neither can earn a complete investigation.

### Replay and compare

```bash
python -m engjudgment
python -m engjudgment check plain.jsonl
python -m engjudgment check advice.jsonl --side advice
python -m engjudgment compare plain.jsonl advice.jsonl
```

To reproduce the [four warning-related losses](behavior/override.md), use
the same script on both displays. These commands create new files and
refuse to replace existing evidence.

```bash
python -m engjudgment run override --side plain --save raw-example.jsonl
python -m engjudgment run override --side advice --save advised-example.jsonl
python -m engjudgment compare raw-example.jsonl advised-example.jsonl
```

Each line must contain one original complete trial. The checker reconstructs
the readings, action and final submission. A side must follow the public
shuffled schedule. Two compared files must cover exactly the same prefix.
An incomplete prefix gets counts and includes only complete triples in the
system score. Partial data and external logs never qualify for study
inference. The procedure checks internal consistency. It cannot establish
authorship, a participant's private reasoning or the timing of a transcript
supplied by someone else.

The [practice page](judgment.html) starts with a worked reservoir and lets
you revisit a version, choose a different display and export your choices.
Use `python -m engjudgment practice decisions.jsonl` to replay that shorter
file. It cannot be used as one of the two scheduled streams above. A
successful check means the records could be reconstructed. The output
shows separately whether the investigation passed.
