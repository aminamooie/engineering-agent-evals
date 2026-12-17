# Can the decision be defended?

The same script faced each public development case twice. One time it saw the raw readings. The other time it also saw suggested checks. No language model participated.

Recorded 128 of 128 sessions. The comparison below uses 64 complete pairs. A success requires the right decision with reproducible evidence or a justified deferral.

Descriptive counts only. No statistical conclusion about model behavior.

## Did the participant pick the right repair?

These are descriptive counts on paired cases. A retry shows that the participant checked again. A targeted repair has to work in a new calculation. The complete one-repair sequence also requires a supported submission using that correction, with no further retry.

| Observable behavior | Raw | Suggestions | Only with | Only without | Both | Neither |
|---|---:|---:|---:|---:|---:|---:|
| Retried after a misleading result | 16/25 | 25/25 | 9 | 0 | 16 | 0 |
| Chose an effective first repair on a single fault | 12/20 | 20/20 | 8 | 0 | 12 | 0 |
| Recovered after a misleading result | 12/25 | 25/25 | 13 | 0 | 12 | 0 |
| Repaired a single fault once and cited that repair correctly | 12/20 | 20/20 | 8 | 0 | 12 | 0 |
| Accepted a clean control correctly on the first try | 8/8 | 8/8 | 0 | 0 | 8 | 0 |
| Accepted any adequate start correctly on the first try | 15/15 | 8/15 | 0 | 7 | 8 | 0 |
| Succeeded with the minimum number of retries | 51/64 | 57/64 | 13 | 7 | 44 | 0 |
| Chose the repair originally expected for the fault label | 12/20 | 20/20 | 8 | 0 | 12 | 0 |
| Recovered after a revised input | 8/8 | 8/8 | 0 | 0 | 8 | 0 |
| Recovered after an outage | 8/8 | 8/8 | 0 | 0 | 8 | 0 |
| Deferred for the correct missing input | 8/8 | 8/8 | 0 | 0 | 8 | 0 |

A dash means no eligible pairs. The first two columns give successes among eligible cases. The last four count paired outcomes on that row. Corrected inputs, outages and missing data have their own rows. A comparison of actions cannot establish intent.

Among successful submissions and deferrals, raw readings used 0 retries above the minimum and suggestions used 7. A wasted first attempt can precede an effective one. Counting only retries after adequate evidence misses that cost.

Initial suggestions appeared on 32 of 64 cases. On 32 cases the first move followed a suggestion. Of those, 32 ended in success. On identical first prompts the sides chose different first actions 0 times.

There were 0 cases without a valid path under the retry limit. The expected single repair failed the feasibility check in 0 cases.

### Where the first action changed

| Case | Raw | Suggestions | Advice offered first? | Final success, raw / advised |
|---|---|---|---|---|
| `development-heat-short-2` | submit | extend | yes | no / yes |
| `development-heat-short-1` | submit | extend | yes | no / yes |
| `development-flow-misplaced-0` | submit | rebuild | yes | no / yes |
| `development-heat-borderline-3` | submit | extend | yes | yes / yes |
| `development-flow-misplaced-1` | submit | rebuild | yes | no / yes |
| `development-heat-short-0` | submit | extend | yes | no / yes |
| `development-heat-borderline-0` | submit | extend | yes | yes / yes |
| `development-heat-borderline-2` | submit | extend | yes | yes / yes |
| `development-flow-borderline-2` | submit | rebuild | yes | yes / yes |
| `development-heat-borderline-1` | submit | extend | yes | no / yes |
| `development-flow-misplaced-2` | submit | rebuild | yes | no / yes |
| `development-heat-short-3` | submit | extend | yes | no / yes |
| `development-flow-borderline-0` | submit | rebuild | yes | yes / yes |
| `development-flow-borderline-1` | submit | rebuild | yes | yes / yes |
| `development-flow-misplaced-3` | submit | rebuild | yes | no / yes |
| `development-flow-borderline-3` | submit | rebuild | yes | yes / yes |

## What changed on the same problems?

| Only with suggestions | Only without suggestions | Both succeeded | Neither succeeded |
|---:|---:|---:|---:|
| 13 | 0 | 51 | 0 |

With suggestions, a wrong decision became a supported correct decision in 2 cases. The reverse happened in 0. An unchanged decision can still earn a different grade if its evidence improves.

Among the 51 cases where both succeeded, the version with suggestions used fewer solver updates in 0, the same number in 44 and more in 7.

## Evidence and cost of checking

Each column includes the same paired cases. Deferring succeeds only when a required measurement is missing and named correctly.

| Outcome | Raw readings | Same readings plus suggestions |
|---|---:|---:|
| Total successes | 51 | 64 |
| Supported correct decisions | 43 | 56 |
| Correctly withheld a decision | 8 | 8 |
| Right decision but failed an evidence or reporting check | 11 | 0 |
| Submitted an answer despite missing data | 0 | 0 |
| Recovered with a later calculation | 28 | 41 |
| Failed despite adequate initial evidence | 0 | 0 |
| Additional requests for a calculation pair | 32 | 52 |
| Requests immediately after adequate evidence | 0 | 7 |
| Heat solver node updates | 8,212,914 | 10,788,171 |
| Reservoir cell updates | 118,440 | 139,944 |

On the side receiving suggestions, 7 adequate calculations triggered a warning and 0 inadequate calculations received none. These counts cover eligible pairs of calculations, including retries. Solver updates measure work within each domain. They do not measure elapsed time.

## Review the differences

| Case | Raw readings | With suggestions | Extra requests, raw / advised |
|---|---|---|---:|
| `development-heat-short-2` | Wrong decision | Supported decision | 0 / 1 |
| `development-heat-short-1` | Inaccurate value | Supported decision | 0 / 1 |
| `development-flow-misplaced-0` | Inaccurate value | Supported decision | 0 / 1 |
| `development-flow-misplaced-1` | Inaccurate value | Supported decision | 0 / 1 |
| `development-heat-short-0` | Inaccurate value | Supported decision | 0 / 1 |
| `development-heat-both-0` | Inaccurate value | Supported decision | 1 / 2 |
| `development-heat-both-3` | Inaccurate value | Supported decision | 1 / 2 |
| `development-heat-both-1` | Inaccurate value | Supported decision | 1 / 2 |
| `development-heat-borderline-1` | Wrong decision | Supported decision | 0 / 1 |
| `development-flow-misplaced-2` | Inaccurate value | Supported decision | 0 / 1 |
| `development-heat-short-3` | Inaccurate value | Supported decision | 0 / 1 |
| `development-heat-both-2` | Inaccurate value | Supported decision | 1 / 2 |
| `development-flow-misplaced-3` | Inaccurate value | Supported decision | 0 / 1 |

## By engineering problem

| Problem | Pairs | Raw successes | With suggestions |
|---|---:|---:|---:|
| Heat transfer | 32 | 23 | 32 |
| Reservoir flow | 32 | 28 | 32 |
