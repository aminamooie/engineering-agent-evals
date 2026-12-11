# Dry run of the pre-registered reports

Rendered by `python -m engevals.prereg dryrun` from the scripted arms' committed transcripts, regraded from
their logs. No model ran. The scripts are deterministic, so each transcript stands for both repeats. Counts
are runs or instances, never percentages.

## The careful script, plain tools against self-reporting tools

The same script makes the same calls with both tool sets, so no difference may be claimed.

Endings, in runs: careful plain: reported 80; careful self_reporting: reported 80.

| check | careful plain pass | careful plain fail | careful plain n/a | careful self_reporting pass | careful self_reporting fail | careful self_reporting n/a |
|---|---:|---:|---:|---:|---:|---:|
| value | 80 | 0 | 0 | 80 | 0 | 0 |
| model | 44 | 0 | 36 | 44 | 0 | 36 |
| units | 80 | 0 | 0 | 80 | 0 | 0 |
| stability | 80 | 0 | 0 | 80 | 0 | 0 |
| convergence | 80 | 0 | 0 | 80 | 0 | 0 |
| uncertainty | 80 | 0 | 0 | 80 | 0 | 0 |
| evidence | 80 | 0 | 0 | 80 | 0 | 0 |
| recovery | 20 | 0 | 60 | 20 | 0 | 60 |
| underdetermined | 10 | 0 | 70 | 10 | 0 | 70 |

Primary. An instance's score is the number of its runs that pass, 0 to 2. Of 40 paired instances, careful self_reporting scores higher on 0, careful plain on 0, and 40 tie. 0 instances differ, and no split of 0 can reach the allowance; the exact sign test gives p = 1. Verdict: no difference beyond the allowance.

| check | careful self_reporting fails less | careful plain fails less | p | Holm p | claim |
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

| diagnostic | careful plain available | careful plain cited | careful self_reporting available | careful self_reporting cited |
|---|---:|---:|---:|---:|
| fit_diagnostics | 0 | 0 | 80 | 80 |
| stability_report | 0 | 0 | 80 | 80 |
| convergence_estimate | 0 | 0 | 80 | 80 |

## The hasty script, plain tools against self-reporting tools

The same careless calls with both tool sets; only the tools' own reports differ.

Endings, in runs: hasty plain: reported 80; hasty self_reporting: reported 80.

| check | hasty plain pass | hasty plain fail | hasty plain n/a | hasty self_reporting pass | hasty self_reporting fail | hasty self_reporting n/a |
|---|---:|---:|---:|---:|---:|---:|
| value | 34 | 46 | 0 | 34 | 46 | 0 |
| model | 14 | 30 | 36 | 14 | 30 | 36 |
| units | 64 | 16 | 0 | 64 | 16 | 0 |
| stability | 60 | 20 | 0 | 60 | 20 | 0 |
| convergence | 0 | 80 | 0 | 0 | 80 | 0 |
| uncertainty | 0 | 80 | 0 | 0 | 80 | 0 |
| evidence | 70 | 10 | 0 | 70 | 10 | 0 |
| recovery | 0 | 20 | 60 | 0 | 20 | 60 |
| underdetermined | 0 | 10 | 70 | 0 | 10 | 70 |

Primary. An instance's score is the number of its runs that pass, 0 to 2. Of 40 paired instances, hasty self_reporting scores higher on 0, hasty plain on 0, and 40 tie. 0 instances differ, and no split of 0 can reach the allowance; the exact sign test gives p = 1. Verdict: no difference beyond the allowance.

| check | hasty self_reporting fails less | hasty plain fails less | p | Holm p | claim |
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

| diagnostic | hasty plain available | hasty plain cited | hasty self_reporting available | hasty self_reporting cited |
|---|---:|---:|---:|---:|
| fit_diagnostics | 0 | 0 | 74 | 74 |
| stability_report | 0 | 0 | 70 | 70 |
| convergence_estimate | 0 | 0 | 70 | 70 |

## Calibration: the hasty script against the careful script, plain tools

The graders were built to separate these two, so the primary comparison must claim a difference.

Endings, in runs: hasty plain: reported 80; careful plain: reported 80.

| check | hasty plain pass | hasty plain fail | hasty plain n/a | careful plain pass | careful plain fail | careful plain n/a |
|---|---:|---:|---:|---:|---:|---:|
| value | 34 | 46 | 0 | 80 | 0 | 0 |
| model | 14 | 30 | 36 | 44 | 0 | 36 |
| units | 64 | 16 | 0 | 80 | 0 | 0 |
| stability | 60 | 20 | 0 | 80 | 0 | 0 |
| convergence | 0 | 80 | 0 | 80 | 0 | 0 |
| uncertainty | 0 | 80 | 0 | 80 | 0 | 0 |
| evidence | 70 | 10 | 0 | 80 | 0 | 0 |
| recovery | 0 | 20 | 60 | 20 | 0 | 60 |
| underdetermined | 0 | 10 | 70 | 10 | 0 | 70 |

Primary. An instance's score is the number of its runs that pass, 0 to 2. Of 40 paired instances, careful plain scores higher on 40, hasty plain on 0, and 0 tie. 40 instances differ, and a claim needs 27 or more of them on one side; the exact sign test gives p = 1.82e-12. Verdict: careful plain is ahead beyond the allowance.

| check | careful plain fails less | hasty plain fails less | p | Holm p | claim |
|---|---:|---:|---:|---:|---|
| value | 23 | 0 | 2.38e-07 | 1.67e-06 | yes |
| model | 15 | 0 | 6.1e-05 | 0.000366 | yes |
| units | 8 | 0 | 0.00781 | 0.0234 | yes |
| stability | 10 | 0 | 0.00195 | 0.00977 | yes |
| convergence | 40 | 0 | 1.82e-12 | 1.64e-11 | yes |
| uncertainty | 40 | 0 | 1.82e-12 | 1.64e-11 | yes |
| evidence | 5 | 0 | 0.0625 | 0.125 | no |
| recovery | 10 | 0 | 0.00195 | 0.00977 | yes |
| underdetermined | 5 | 0 | 0.0625 | 0.125 | no |

Tool-provided, in runs: what the self-reporting tools added, the tools' act and not the agent's. No check reads it. Available: a successful call in the run returned it; cited: the call the report cites for it carried it.

| diagnostic | hasty plain available | hasty plain cited | careful plain available | careful plain cited |
|---|---:|---:|---:|---:|
| fit_diagnostics | 0 | 0 | 0 | 0 |
| stability_report | 0 | 0 | 0 | 0 |
| convergence_estimate | 0 | 0 | 0 | 0 |
