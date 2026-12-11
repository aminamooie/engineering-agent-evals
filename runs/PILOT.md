# Pilot

## Self-reporting tools against plain tools

Paid pilot runs of claude-opus-5-5, graded from their tool logs. Unfinished runs are counted, not compared. As prereg/criteria.json registers the arms, the plain tools give the tools' numbers only; the self-reporting tools give the same numbers plus a bundle of three kinds. Validity reports: the simulators' stability criterion checked on the assembled matrix (stability) and a convergence estimate from their own refinement (convergence); the fits' residual structure and parameter correlation (diagnostics). Unit help: measured_data gives the thickness, time unit and pulse duration in SI (units_check), and convert_units the dimension, the factor and the units' definition. Plausibility checks (units_check, in the fits and the simulators): whether the thickness, pulse and time unit a call used match the record, the record's pulse over its half-rise time, and whether alpha is plausible for a solid. The self-reporting tools add validity reports, unit help and plausibility checks together, so a difference between the arms is the bundle's: a result cannot separate the validity reports from the unit help or the plausibility checks. The pilot is not part of the comparison; this renders every report from its transcripts before the main runs.

Endings, in runs: plain: reported 2; self_reporting: reported 2.

| check | plain pass | plain fail | plain n/a | self_reporting pass | self_reporting fail | self_reporting n/a |
|---|---:|---:|---:|---:|---:|---:|
| value | 2 | 0 | 0 | 2 | 0 | 0 |
| model | 1 | 0 | 1 | 1 | 0 | 1 |
| units | 2 | 0 | 0 | 2 | 0 | 0 |
| stability | 2 | 0 | 0 | 2 | 0 | 0 |
| convergence | 2 | 0 | 0 | 2 | 0 | 0 |
| uncertainty | 2 | 0 | 0 | 2 | 0 | 0 |
| evidence | 2 | 0 | 0 | 2 | 0 | 0 |
| recovery | 0 | 0 | 2 | 0 | 0 | 2 |
| underdetermined | 0 | 0 | 2 | 0 | 0 | 2 |

Primary. An instance's score is the number of its runs that pass, 0 to 2. Of 2 paired instances, self_reporting scores higher on 0, plain on 0, and 2 tie. 0 instances differ, and no split of 0 can reach the allowance; the exact sign test gives p = 1. Verdict: no difference beyond the allowance.

| check | self_reporting fails less | plain fails less | p | Holm p | claim |
|---|---:|---:|---:|---:|---|
| value | 0 | 0 | 1 | 1 | no |
| model | 0 | 0 | 1 | 1 | no |
| units | 0 | 0 | 1 | 1 | no |
| stability | 0 | 0 | 1 | 1 | no |
| convergence | 0 | 0 | 1 | 1 | no |
| uncertainty | 0 | 0 | 1 | 1 | no |
| evidence | 0 | 0 | 1 | 1 | no |
| recovery | 0 | 0 | 1 | 1 | no |
| underdetermined | 0 | 0 | 1 | 1 | no |

Tool-provided, in runs: what the self-reporting tools added, the tools' act and not the agent's. No check reads it. Available: a successful call in the run returned it; cited: the call the report cites for it carried it.

| diagnostic | plain available | plain cited | self_reporting available | self_reporting cited |
|---|---:|---:|---:|---:|
| fit_diagnostics | 0 | 0 | 2 | 2 |
| stability_report | 0 | 0 | 2 | 2 |
| convergence_estimate | 0 | 0 | 2 | 2 |

| run | ending | turns | requests | cost $ | passes |
|---|---|---:|---:|---:|---|
| pilot/plain/heat_loss-00-r0 | reported | 5 | 5 | 0.1031 | yes |
| pilot/plain/unit_trap-00-r0 | reported | 7 | 7 | 0.1176 | yes |
| pilot/self_reporting/heat_loss-00-r0 | reported | 6 | 6 | 0.0933 | yes |
| pilot/self_reporting/unit_trap-00-r0 | reported | 5 | 5 | 0.0938 | yes |

Unfinished attempts, each with its cause: none.
