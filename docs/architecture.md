# Add an engineering problem

This page explains how the evaluation software is put together and how to use it on a problem of your own. It has three parts:

- A **participant** decides what to do with a calculation. It can be a language model or a short script.
- A **domain** supplies the simulator and an independent way to check it.
- A **session** passes the computed values to the participant, limits the number of repairs and records every step.

Because the parts are separate, you can change the physics and keep the rest. The circuit below is an example.

## Run the circuit example

[Try it in a browser](../examples/circuit.html), or run the code below. No model is involved. The circuit and its exact solution belong to this example. The limit on repairs, the record of actions and the replay come from the shared session code.

After [installing the package](../README.md#quick-start), run this from the top folder of the repository.

```bash
python -m examples.circuit
```

A 5 V source charges a 1 mF capacitor through a 1 kΩ resistor. One second later, is the capacitor voltage at most 3.5 V? In the faulty version, a software import has added a second capacitor in parallel, which doubles the time constant. Even a very precise simulation of that circuit describes the wrong design.

| Input | Advice | Reported voltage | Correct | Supported | Repairs |
|---|---|---:|---|---|---:|
| Original design | Off | 3.1678 V | Yes | Yes | 0 |
| Original design | On | 3.1678 V | Yes | Yes | 0 |
| Duplicate | Off | 1.9703 V | Yes | No | 0 |
| Duplicate | On | 3.1678 V | Yes | Yes | 1 |

Both circuits stay below 3.5 V, so the answer is right in every row. In the third row it rests on a voltage that is more than a volt off. The advice comes from a simple check. It compares the charge delivered through the resistor with the design capacitance times the observed voltage. With a duplicate capacitor, the ratio is about two.

The participant here is a **short script** that always follows the advice. The example shows how the software works and how a right answer can lack support. It is not part of the study results.

## Follow a session

```mermaid
flowchart TD
  Inputs["Case and supplied inputs"] --> Solver["Domain.solve · two resolutions"]
  Solver -->|computed values| Advice["Domain.advise"]
  Solver -->|computed values| View["Session.observation"]
  Advice -->|optional suggestions| View
  View --> Actor["Participant"]
  Actor -->|retry| Solver
  Actor -->|submit or defer| Log["Session.record · calls and actions"]
  Log --> Replay["Replay with the original case"]
  Inputs --> Replay
  Replay -->|regenerated traces| Check["Domain.assess · independent physics"]
  Check --> Grade["Decision, support, recovery and extra work"]
```

With a limit of **2.5 V**, the same fault also reverses the answer.

```python
from engrecovery import replay, run
from examples.circuit import Circuit, example, policy

domain = Circuit()
case = example("duplicate", limit=2.5)
for side in ("plain", "advice"):
    session = run(case, side, policy, domain)
    record = session.record()
    checked = replay(case, record, domain)
    grade = checked.result()
    print(side, grade["decision_correct"], grade["supported"], grade["recovered"])
```

The expected rows are `plain False False False` and `advice True True True`. Change `"duplicate"` to `"sound"` to test whether the script leaves a good calculation alone. `record["calls"]` holds the values available at each decision, and `grade["audits"]` holds the independent checks. Editing a saved value and replaying it raises an error.

## Implement another domain

The [working module](../examples/circuit.py) and [its tests](../examples/test_circuit.py) are the smallest complete example. A class satisfying the [Domain protocol](../src/engrecovery/contracts.py) can be passed directly to `run` and `replay`. It needs no central registration for this use.

| Boundary | Implement | Keep separate |
|---|---|---|
| Specification | A stable `name`, a yes/no `question`, the `unit` and a `changes` dictionary mapping action names to descriptions. | Identify controls, a fault, an operating limit and the intended physical inputs before simulating. |
| Calculation | `solve(case, inputs, changes)` returns a `Pair` with the primary result, check result, visible readings, work count and two full traces. | Only the simulator uses the injected fault. Keep the reference solution and hidden condition out of public readings. |
| Advice | `advise(values)` returns an ordered list of allowed changes, possibly empty. | Use only visible values. The session controls when suggestions reach the participant. |
| Assessment | `assess(inputs, pair)` returns an `Audit` with a reference quantity, Boolean tests and finite diagnostic metrics. | Derive the reference from the intended inputs. Check the history, units and cited values even when two resolutions agree. |
| Participation | A function receives an observation and returns one action. | Pass the observation alone. Keep hidden inputs and reference calculations in the evaluator. |

In the circuit, `solve` advances the voltage with explicit Euler steps. The independent assessment uses the exact charging curve

$$V(t) = V_s \left(1-\exp[-t/(RC)]\right).$$

It compares both traces against that curve and verifies that each endpoint agrees with its displayed value. The [heat](../src/engrecovery/thermal.py) and [flow](../src/engrecovery/flow.py) modules demonstrate different physical checks. A valid heat curve must cover an adequate observation period. A flow model can conserve total volume while drawing from the wrong cell.

### Design a fault that the agent can find

1. Start with one trusted system and one operating question. Match units and define the boundary convention, including equality.
2. Create a sound control and a plausible, successful calculation with a hidden defect. Include a tempting intervention that improves a numerical diagnostic without fixing the defect.
3. Give the participant enough evidence to tell them apart. Check what it could guess from file names, metadata or solver settings alone.
4. Test both a limit where the fault reverses the decision and a limit where the decision stays the same. Add missing records, corrections or outages only when they have a meaningful interpretation.
5. List the allowed repairs and answers, and confirm that every graded case has an answer that can be supported. If the right response may be to withhold judgment, define that action and its grade before you collect any replies. [This example](../lab/README.md#how-much-precision-does-a-decision-need) shows what goes wrong otherwise.

The current `Pair` interface expects two positive, finite scalar values. The recovery session compares a scalar with an upper limit, allows up to two retries, can version corrected inputs and accepts deferral for a specified missing field. Signed quantities, multiple competing objectives or abstention for a narrow margin require an explicit change of contract. Do that work in a separate protocol.

## Choose the right layer

| Goal | Start here |
|---|---|
| Test a script, or exchange JSON with a participant | [Participant guide](../recovery/ADAPTER.md) and [session, scoring and replay](../src/engrecovery/session.py) |
| Verify a laser-flash measurement and its evidence | [Original evaluation](../src/engevals) and [checked flash adapter](../src/checked_flash) |
| Require a diagnosis before advice and vary recommendation order | [Diagnosis design](../study1b/DESIGN.md) and [engine](../src/engjudgment) |
| Compare agents that write programs with agents that use tools | [Workflow boundaries](../environments/README.md), [design of the four-workflow study](../factorial/design.py), [grader](../factorial/study.py) and [timing](../factorial/timing.py) |
| Let an agent ask for more precision or withhold judgment near a limit | [Decision rule](../decision/PROTOCOL.md), [closer limits](../boundary/PROTOCOL.md), [bound and solver](../decision/bounds.py) and [independent check](../advice/resolution.py) |
| Compare advice under two reply limits | [Reply-length plan](../allowance/PROTOCOL.md) and [paired comparison](../advice/ceiling.py) |
| Check recorded results independently | [Numerical reconstruction](../lab/compare.py), [full study checks](../extension/README.md#reproduce-without-an-account) and [evidence limits](provenance.md) |

The later studies have their own schedules, limits, interfaces and grades. Adding a domain does not add it to any of them. Before you run a new comparison, fix its inputs, the order of sessions, the share of faulty problems, the controls, the grading, the cost and time limits and the planned tests.

A local callback runs in the evaluator's process. Use trusted code there. Session replay checks a transcript against regenerated outputs, but cannot establish authorship or isolate untrusted code. The browser lab only reads derived data. It never executes submitted solver programs.
