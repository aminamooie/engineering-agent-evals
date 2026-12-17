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
