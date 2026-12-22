# Add an engineering investigation

The recovery harness is built around a separation of responsibilities. A **participant** decides what to do with a calculation. A **domain** supplies the simulator and an independent way to check it. A **session** enforces the action budget and tracks which version of the inputs each calculation used.

The simplest way to try those boundaries is to change the physics while keeping the session and replay code unchanged.

## Run a circuit investigation

[Try the two voltage limits in a browser](../examples/circuit.html) or run the code below. There is no model call. The physical reference and the circuit transformation belong to this example. The action history, budget and replay belong to the common session engine.

After [installing the core package](../README.md#quick-start), run this from the repository root.

```bash
python -m examples.circuit
```

A 5 V source charges a 1 mF capacitor through a 1 kΩ resistor. One second later, is the capacitor voltage at most 3.5 V? An importer sometimes puts a duplicate capacitor in parallel. This doubles the time constant. Even a very fine numerical solution of that circuit describes the wrong design.

| Input | Optional advice | Reported voltage | Correct decision | Supported | Retries |
|---|---|---:|---|---|---:|
| Original design | Off | 3.1678 V | Yes | Yes | 0 |
| Original design | On | 3.1678 V | Yes | Yes | 0 |
| Duplicate | Off | 1.9703 V | Yes | No | 0 |
| Duplicate | On | 3.1678 V | Yes | Yes | 1 |

Both circuits stay below 3.5 V. The agent can be correct about that fact while citing an answer that is more than a volt off. The model-independent diagnostic compares the charge delivered through the resistor with the design capacitance times the observed voltage. A duplicate makes the ratio about two.

This example uses a **programmed policy**. Its response to advice is fixed by design. It demonstrates the interface and the difference between accuracy and support. It adds no participants, cases or grades to the studies.

## Follow a session

```mermaid
flowchart TD
  Inputs["Case and supplied inputs"] --> Solver["Domain.solve · two resolutions"]
  Solver -->|measurements| Advice["Domain.advise"]
  Solver -->|measurements| View["Session.observation"]
  Advice -->|optional suggestions| View
  View --> Actor["Participant"]
  Actor -->|retry| Solver
  Actor -->|submit or defer| Log["Session.record · calls and actions"]
  Log --> Replay["Replay with the original case"]
  Inputs --> Replay
  Replay -->|regenerated traces| Check["Domain.assess · independent physics"]
  Check --> Grade["Decision, support, recovery and extra work"]
```

Try the same fault with a **2.5 V** limit. Now a wrong circuit can also reverse the decision.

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

The expected rows are `plain False False False` and `advice True True True`. Change `"duplicate"` to `"sound"` to test restraint. Inspect `record["calls"]` to see the values available at each decision, then inspect `grade["audits"]` for the independent checks. Editing a saved measurement and replaying it raises an error.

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

### Design a fault the agent can actually investigate

1. Start with one trusted system and one operating question. Match units and define the boundary convention, including equality.
2. Create a sound control and a plausible, successful calculation with a hidden defect. Include a tempting intervention that improves a numerical diagnostic without fixing the defect.
3. Give the participant enough observable evidence to distinguish them. Check what a participant can infer just from metadata or solver settings.
4. Test both a limit where the fault reverses the decision and a limit where the decision stays the same. Add missing records, corrections or outages only when they have a meaningful interpretation.
5. Enumerate the allowed repairs and verdicts. Verify that a defensible answer exists for each scored case. If the engineering problem demands abstention, specify that action and its score before collecting responses. [The well sweep](../lab/README.md#how-much-precision-does-a-decision-need) shows why feasibility matters.

The current `Pair` interface expects two positive, finite scalar measurements. The recovery session compares a scalar with an upper limit, allows up to two retries, can version corrected inputs and accepts deferral for a specified missing field. Signed quantities, multiple competing objectives or abstention for a narrow margin require an explicit change of contract. Do that work in a separate protocol.

## Choose the right layer

| Goal | Start here |
|---|---|
| Test a policy or exchange JSON with a participant | [Participant guide](../recovery/ADAPTER.md) and [session, scoring and replay](../src/engrecovery/session.py) |
| Verify a laser-flash measurement and its evidence | [Original evaluation](../src/engevals) and [checked flash adapter](../src/checked_flash) |
| Require a diagnosis before advice and vary recommendation order | [Diagnosis design](../study1b/DESIGN.md) and [engine](../src/engjudgment) |
| Compare a submitted program with tool operations | [Workflow boundaries](../environments/README.md), [2C design](../factorial/design.py), [grader](../factorial/study.py) and [timing](../factorial/timing.py) |
| Allow an investigator to request more precision or defer near a limit | [Decision contract](../decision/PROTOCOL.md), [bound and solver](../decision/bounds.py) and [independent check](../advice/resolution.py) |
| Compare advice under two response ceilings | [Output allocation](../allowance/PROTOCOL.md) and [paired comparison](../advice/ceiling.py) |
| Audit recorded output independently | [Numerical reconstruction](../lab/compare.py), [full study checks](../extension/README.md#reproduce-without-an-account) and [evidence limits](provenance.md) |

The later studies use their own schedules, budgets, interfaces and grades. Adding a domain to the recovery harness never enrolls it in those experiments. To make a new comparison, freeze new inputs, assignment rules, fault prevalence, controls, scoring, cost and time boundaries, and planned contrasts in advance.

A local callback runs in the evaluator's process. Use trusted code there. Session replay checks a transcript against regenerated outputs, but cannot establish authorship or isolate untrusted code. The browser lab only reads derived data. It never executes submitted solver programs.
