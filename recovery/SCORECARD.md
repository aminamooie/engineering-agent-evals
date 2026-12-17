# Can the decision be defended?

The same script faced each public development case twice. One time it saw the raw readings. The other time it also saw suggested checks. No language model participated.

Recorded 128 of 128 sessions. The comparison below uses 64 complete pairs. A success requires the right decision with reproducible evidence or a justified deferral.

Descriptive counts only. No statistical conclusion about model behavior.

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
