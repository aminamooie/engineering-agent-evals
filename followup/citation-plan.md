# Can the right answer survive a broken citation?

**Retrospective test design · 13 December 2026.** The original success counts and example
traces are known. Record this rule before computing the control results. Preserve the
registration, the model responses, the official grades and the original grader.

## Positive and negative controls

Use both configurations and both repeats of every main case with a lab correction or
simulated outage. Use the committed cases and complete logs. Reject incomplete input.
Keep the original report as a positive control. Make one negative control in memory.

* On a correction, change only `fit_call` to point to the fit carrying the notice.
  The lab issues that correction with the result. The fit still used the prior record.
* On a simulated outage, point `fit_call` or `confirmation_call` to the unavailable
  call, whichever applies. The original task defines the failure by tool family.
  Separately count exact implementation matches when comparing the original citation
  to the failed request. Changing solver within the family need not violate the rubric.

Leave every number **in the measurement** and every message, tool output and other
citation alone. Regrade both versions with `engevals.grading.grade`. The comparison
is a test of the grader's sensitivity. The manipulated citations were never written
by the model. They do not estimate how often a model makes this mistake.

Report pass counts by event for the value check, the recovery check, all other checks
together and the full grader. Give the failed checks for each copy and a route to the
real trace. Also count how often removing recovery alone changes the full decision.
Treat an inapplicable check as neutral. Do not interpret overlapping failures as
independent effects.

## When could the model see the change?

Show call number **and turn** using the recorded message batches. Identify any stale
fits in later sequence slots in the *same* response as a lab notice. Those calls were
requested before the new information came back. Separately count stale fits in later
turns. For this diagnostic, a stale fit reuses the event fit's prior value of the
corrected parameter, in SI units. Exclude the event call itself.

No revised tools, solver interventions, new model runs or model rankings enter this check.
