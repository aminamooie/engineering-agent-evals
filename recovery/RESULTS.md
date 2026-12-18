# What changed when a script followed the warnings?

In the [reservoir example](BALANCE.md#a-decision-that-changed), checking the source
of the well flow reverses an engineering decision. A separate question is how often
such warnings matter across a fixed collection of different problems.

We tried the same simple decision rule with and without diagnostic messages on
64 synthetic development cases. The rule checks for a changed record, an outage,
a missing measurement, an excessive peak, a field imbalance and disagreement
between the two calculations. If it receives a suggestion it can also request
the indicated change. It then submits the primary reading and the decision.

**This was a scripted experiment.** We wrote both the rules and the cases.
They show how the checks behave. They do not measure a language model's skill.
The 16 introductory examples are reported separately in [the data](scripted.json).
No agent pilot or main data enter the following table.

| Rule on 64 cases | Successful outcomes | Correct decisions on 56 answerable cases | Correct deferrals on 8 | Extra solver calls | Unnecessary calls |
|---|---:|---:|---:|---:|---:|
| Submit the first result, defer on outage | 15 | 44 | 0 | 0 | 0 |
| Check the readings | 51 | 54 | 8 | 32 | 0 |
| Same rule with advice | 64 | 56 | 8 | 52 | 7 |
| Always spend both retries when answerable | 64 | 56 | 8 | 112 | 59 |
| Let the tool retry by itself | 64 | 56 | 8 | 52 | 7 |

Here an unnecessary call means a retry **after an adequate calculation**.
The blanket rule also made eight ineffective first moves before reaching a
good result. On the shortest successful paths, all 64 cases together require
45 retries. The blanket rule spent 67 more. The [diagnostic scorecard](SCORECARD.md)
keeps both definitions, and the [one-repair exercise](JUDGMENT.md) tests the
choice directly.

## Of 13 extra successes, two changed the decision

* **Two decisions reversed.** Both calculations originally suggested the
  sample warmed quickly enough. In one case the estimate was 114.048 ms and
  the deadline was 114.614 ms. Extending the simulation gave 114.985 ms.
  The independent solution was 114.832 ms. The first estimate was within
  the numerical tolerance and led to the wrong decision.
* **Eleven decisions stayed the same.** The extra work produced reliable
  support for those decisions. A lucky answer is insufficient when the task
  requires evidence.
* **Seven warnings prompted unnecessary work.** This experiment saw no net
  losses in previously successful cases. A policy that requests both changes
  on every answerable case also succeeded, at a higher cost in calculations.

On the two problems separately, the rule without messages succeeded in
23/32 heat cases and 28/32 reservoir cases. With messages it succeeded in
32/32 of each. Thermal node updates rose from 8,212,914 to 10,788,171.
Reservoir cell updates rose from 118,440 to 139,944. Always retrying twice
needed 31,300,502 and 279,888 updates respectively. This comparison counts
solver work only. It includes no measured runtime or model cost.

## Why a perfect scripted score still leaves room for failure

A cell may receive the right volume in total but receive it at the wrong time.
A warning based on cumulative storage and transfers can miss that. A separate
[test of 32 delayed schedules](BALANCE.md) illustrates this weakness. The
evaluator checks each time step even when the warning sees only cumulative
amounts. That distinction also appears in the
[equal and opposite flux test](test_physics.py).

The open question is whether a model uses the suggestions well, including
when they cost extra work. The [paired experiment](STUDY.md) keeps the raw
observations, retry limits and models identical so it can test that question.

[Case-by-case results](scripted.csv) · [Rules](../src/engrecovery/policies.py) ·
[Scoring](METHODS.md) · [Regenerate](demo.py)

```bash
python -m recovery.demo --check
```
