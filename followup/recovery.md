# What the grader caught

An agent reported a thermal diffusivity of **9.1622 mm²/s**. Where did the number
come from? Point to the wrong fit and the measurement still passes the numerical test.
The full grader rejects it.

[See the 40 pairs](citations.csv) · [Offline viewer](recovery.html) · [Design](citation-plan.md) · [Grader](../src/engevals/grading.py)

## How the model recovered

The lab had mistyped a thickness. The model requested two calculations together.
The correction arrived with the first result. The second was already in that batch.

| Model turn | Calls in the [original report’s log](../runs/main/plain/revised-00-r0.jsonl) | Evidence |
|---|---|---|
| 2 | 2 and 3 | Both used 1.437 mm. Fit 2 returned 10.289 mm²/s and a correction to **1.356 mm**. |
| 3 | 4 through 6 | Read the updated record and fit again. Call **5** gave 9.1622 mm²/s. |
| 5 | 9 and 10 | Checked the calculation at two resolutions with the revised thickness. |
| 6 | 11 | Reported **9.1622 mm²/s** with fit 5, confirmation 10 and refinement 9. |

All 20 correction runs included one more fit with the old setting in the notice
batch, and **none in a later turn**. Sorting by call number alone could make it
look like the model had ignored a correction. Check the [message batches](../runs/main/plain/revised-00-r0.messages.json).

[In another report](../runs/main/self_reporting/tool_unavailable-00-r0.jsonl), call 2
met a simulated HTTP 503. The fit never ran. The final answer cited call 4, a successful
request to the same tool in the next turn. All 20 outage runs cited a later success
using the same implementation that failed, including 12 heat-loss fits, seven implicit
simulations and one explicit simulation. The runner stayed up.

## Now change one citation

For each correction, point `fit_call` at the fit carrying the notice. For each outage,
point the fit or confirmation at the failed call. Keep the reported measurements,
other citations, inputs and tool results identical. Use the original grader on each pair.

| Reports | Count | Value alone passed | Recovery passed | Everything except recovery passed | Full grade passed |
|---|---:|---:|---:|---:|---:|
| Actual reports after corrections | 20 | 20 | 20 | 20 | 20 |
| Copies citing the old fit | 20 | 20 | 0 | 0 | 0 |
| Actual reports after outages | 20 | 20 | 20 | 20 | 20 |
| Copies citing the failed request | 20 | 20 | 0 | 0 | 0 |

**What this adds.** A value-only test accepted 40 broken citations. Both the original
evidence and recovery checks caught all 40. Removing recovery by itself changed zero
full grades here. The checks overlap. Counts for individual checks cannot be added.

These are deliberately broken copies made after the study. The model produced **none**
of those errors. This test measures sensitivity to a specific mistake. It cannot tell
us what the model would do with different tools. It also leaves the [oscillating
temperature curve](measurement.md) undetected. A citation can be genuine and its
calculation can still be poor. [Check all 320 cited curves](reports.md).

## Reproduce from the checkout

After [installation](../README.md#quick-start) run

```bash
python -m followup.citations --check
```

This takes the registered case set, verifies a digest covering the 160 main tool logs,
checks the 40 message batches with events and produces the [four rows](citation-totals.csv).
The substitution is in memory. Only `--write` updates the two CSVs and viewer data.
The HTML viewer reads those saved results locally. Open `followup/recovery.html` next to
`citation-data.js` to try all 40 changes. No API key, network or model call is needed.

For the code, start at [substitute and audit](citations.py). The [plan](citation-plan.md)
was recorded at `feaab29` after the original results, before calculating the controls.
The recorded grades and model comparison are unchanged.
