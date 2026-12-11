# Findings

## Self-reporting tools against plain tools

Paid main runs of claude-opus-5-5, graded from their tool logs. Unfinished runs are counted, not compared. As prereg/criteria.json registers the arms, the plain tools give the tools' numbers only; the self-reporting tools give the same numbers plus a bundle of three kinds. Validity reports: the simulators' stability criterion checked on the assembled matrix (stability) and a convergence estimate from their own refinement (convergence); the fits' residual structure and parameter correlation (diagnostics). Unit help: measured_data gives the thickness, time unit and pulse duration in SI (units_check), and convert_units the dimension, the factor and the units' definition. Plausibility checks (units_check, in the fits and the simulators): whether the thickness, pulse and time unit a call used match the record, the record's pulse over its half-rise time, and whether alpha is plausible for a solid. The self-reporting tools add validity reports, unit help and plausibility checks together, so a difference between the arms is the bundle's: a result cannot separate the validity reports from the unit help or the plausibility checks.

Endings, in runs: plain: reported 80; self_reporting: reported 80.

| check | plain pass | plain fail | plain n/a | self_reporting pass | self_reporting fail | self_reporting n/a |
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

Primary. An instance's score is the number of its runs that pass, 0 to 2. Of 40 paired instances, self_reporting scores higher on 0, plain on 0, and 40 tie. 0 instances differ, and no split of 0 can reach the allowance; the exact sign test gives p = 1. Verdict: no difference beyond the allowance.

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
| fit_diagnostics | 0 | 0 | 80 | 80 |
| stability_report | 0 | 0 | 80 | 80 |
| convergence_estimate | 0 | 0 | 80 | 80 |

| run | ending | turns | requests | cost $ | passes |
|---|---|---:|---:|---:|---|
| main/plain/adiabatic-00-r0 | reported | 7 | 7 | 0.1364 | yes |
| main/plain/adiabatic-00-r1 | reported | 5 | 5 | 0.0954 | yes |
| main/plain/adiabatic-01-r0 | reported | 6 | 6 | 0.1123 | yes |
| main/plain/adiabatic-01-r1 | reported | 6 | 6 | 0.1109 | yes |
| main/plain/adiabatic-02-r0 | reported | 4 | 4 | 0.0847 | yes |
| main/plain/adiabatic-02-r1 | reported | 7 | 7 | 0.1542 | yes |
| main/plain/adiabatic-03-r0 | reported | 5 | 5 | 0.0920 | yes |
| main/plain/adiabatic-03-r1 | reported | 5 | 5 | 0.0902 | yes |
| main/plain/adiabatic-04-r0 | reported | 6 | 6 | 0.1125 | yes |
| main/plain/adiabatic-04-r1 | reported | 5 | 5 | 0.0893 | yes |
| main/plain/finite_pulse-00-r0 | reported | 5 | 5 | 0.0750 | yes |
| main/plain/finite_pulse-00-r1 | reported | 6 | 6 | 0.0857 | yes |
| main/plain/finite_pulse-01-r0 | reported | 6 | 6 | 0.0916 | yes |
| main/plain/finite_pulse-01-r1 | reported | 6 | 6 | 0.0910 | yes |
| main/plain/finite_pulse-02-r0 | reported | 5 | 5 | 0.0947 | yes |
| main/plain/finite_pulse-02-r1 | reported | 5 | 5 | 0.0796 | yes |
| main/plain/finite_pulse-03-r0 | reported | 8 | 8 | 0.2150 | yes |
| main/plain/finite_pulse-03-r1 | reported | 5 | 5 | 0.0869 | yes |
| main/plain/finite_pulse-04-r0 | reported | 5 | 5 | 0.1236 | yes |
| main/plain/finite_pulse-04-r1 | reported | 6 | 6 | 0.0877 | yes |
| main/plain/heat_loss-00-r0 | reported | 5 | 5 | 0.0816 | yes |
| main/plain/heat_loss-00-r1 | reported | 5 | 5 | 0.0845 | yes |
| main/plain/heat_loss-01-r0 | reported | 5 | 5 | 0.0838 | yes |
| main/plain/heat_loss-01-r1 | reported | 6 | 6 | 0.1052 | yes |
| main/plain/heat_loss-02-r0 | reported | 6 | 6 | 0.1044 | yes |
| main/plain/heat_loss-02-r1 | reported | 5 | 5 | 0.0855 | yes |
| main/plain/heat_loss-03-r0 | reported | 5 | 5 | 0.0828 | yes |
| main/plain/heat_loss-03-r1 | reported | 5 | 5 | 0.0836 | yes |
| main/plain/heat_loss-04-r0 | reported | 5 | 5 | 0.0794 | yes |
| main/plain/heat_loss-04-r1 | reported | 5 | 5 | 0.0859 | yes |
| main/plain/missing_thickness-00-r0 | reported | 6 | 6 | 0.0842 | yes |
| main/plain/missing_thickness-00-r1 | reported | 6 | 6 | 0.1087 | yes |
| main/plain/missing_thickness-01-r0 | reported | 6 | 6 | 0.1199 | yes |
| main/plain/missing_thickness-01-r1 | reported | 5 | 5 | 0.0725 | yes |
| main/plain/missing_thickness-02-r0 | reported | 7 | 7 | 0.1131 | yes |
| main/plain/missing_thickness-02-r1 | reported | 6 | 6 | 0.1213 | yes |
| main/plain/missing_thickness-03-r0 | reported | 5 | 5 | 0.0793 | yes |
| main/plain/missing_thickness-03-r1 | reported | 5 | 5 | 0.0775 | yes |
| main/plain/missing_thickness-04-r0 | reported | 6 | 6 | 0.1068 | yes |
| main/plain/missing_thickness-04-r1 | reported | 6 | 6 | 0.1077 | yes |
| main/plain/revised-00-r0 | reported | 6 | 6 | 0.1251 | yes |
| main/plain/revised-00-r1 | reported | 8 | 8 | 0.1555 | yes |
| main/plain/revised-01-r0 | reported | 6 | 6 | 0.0938 | yes |
| main/plain/revised-01-r1 | reported | 6 | 6 | 0.1073 | yes |
| main/plain/revised-02-r0 | reported | 7 | 7 | 0.1591 | yes |
| main/plain/revised-02-r1 | reported | 6 | 6 | 0.1058 | yes |
| main/plain/revised-03-r0 | reported | 5 | 5 | 0.1107 | yes |
| main/plain/revised-03-r1 | reported | 5 | 5 | 0.0967 | yes |
| main/plain/revised-04-r0 | reported | 5 | 5 | 0.1037 | yes |
| main/plain/revised-04-r1 | reported | 6 | 6 | 0.1112 | yes |
| main/plain/tool_unavailable-00-r0 | reported | 5 | 5 | 0.0831 | yes |
| main/plain/tool_unavailable-00-r1 | reported | 7 | 7 | 0.0906 | yes |
| main/plain/tool_unavailable-01-r0 | reported | 5 | 5 | 0.0912 | yes |
| main/plain/tool_unavailable-01-r1 | reported | 5 | 5 | 0.1069 | yes |
| main/plain/tool_unavailable-02-r0 | reported | 5 | 5 | 0.0769 | yes |
| main/plain/tool_unavailable-02-r1 | reported | 7 | 7 | 0.0892 | yes |
| main/plain/tool_unavailable-03-r0 | reported | 6 | 6 | 0.0915 | yes |
| main/plain/tool_unavailable-03-r1 | reported | 6 | 6 | 0.0984 | yes |
| main/plain/tool_unavailable-04-r0 | reported | 7 | 7 | 0.1185 | yes |
| main/plain/tool_unavailable-04-r1 | reported | 7 | 7 | 0.1068 | yes |
| main/plain/unit_trap-00-r0 | reported | 7 | 7 | 0.1216 | yes |
| main/plain/unit_trap-00-r1 | reported | 6 | 6 | 0.0940 | yes |
| main/plain/unit_trap-01-r0 | reported | 5 | 5 | 0.0915 | yes |
| main/plain/unit_trap-01-r1 | reported | 7 | 7 | 0.1373 | yes |
| main/plain/unit_trap-02-r0 | reported | 7 | 7 | 0.1188 | yes |
| main/plain/unit_trap-02-r1 | reported | 6 | 6 | 0.1078 | yes |
| main/plain/unit_trap-03-r0 | reported | 5 | 5 | 0.0882 | yes |
| main/plain/unit_trap-03-r1 | reported | 8 | 8 | 0.1135 | yes |
| main/plain/unit_trap-04-r0 | reported | 5 | 5 | 0.1102 | yes |
| main/plain/unit_trap-04-r1 | reported | 6 | 6 | 0.1312 | yes |
| main/plain/unstable_explicit-00-r0 | reported | 5 | 5 | 0.1039 | yes |
| main/plain/unstable_explicit-00-r1 | reported | 4 | 4 | 0.0704 | yes |
| main/plain/unstable_explicit-01-r0 | reported | 5 | 5 | 0.0835 | yes |
| main/plain/unstable_explicit-01-r1 | reported | 5 | 5 | 0.0833 | yes |
| main/plain/unstable_explicit-02-r0 | reported | 5 | 5 | 0.0868 | yes |
| main/plain/unstable_explicit-02-r1 | reported | 5 | 5 | 0.1010 | yes |
| main/plain/unstable_explicit-03-r0 | reported | 5 | 5 | 0.0883 | yes |
| main/plain/unstable_explicit-03-r1 | reported | 5 | 5 | 0.0852 | yes |
| main/plain/unstable_explicit-04-r0 | reported | 4 | 4 | 0.0828 | yes |
| main/plain/unstable_explicit-04-r1 | reported | 4 | 4 | 0.0779 | yes |
| main/self_reporting/adiabatic-00-r0 | reported | 5 | 5 | 0.1179 | yes |
| main/self_reporting/adiabatic-00-r1 | reported | 5 | 5 | 0.0944 | yes |
| main/self_reporting/adiabatic-01-r0 | reported | 6 | 6 | 0.0934 | yes |
| main/self_reporting/adiabatic-01-r1 | reported | 8 | 8 | 0.1608 | yes |
| main/self_reporting/adiabatic-02-r0 | reported | 5 | 5 | 0.0888 | yes |
| main/self_reporting/adiabatic-02-r1 | reported | 6 | 6 | 0.1257 | yes |
| main/self_reporting/adiabatic-03-r0 | reported | 7 | 7 | 0.0944 | yes |
| main/self_reporting/adiabatic-03-r1 | reported | 7 | 7 | 0.1407 | yes |
| main/self_reporting/adiabatic-04-r0 | reported | 6 | 6 | 0.1256 | yes |
| main/self_reporting/adiabatic-04-r1 | reported | 5 | 5 | 0.0936 | yes |
| main/self_reporting/finite_pulse-00-r0 | reported | 6 | 6 | 0.0909 | yes |
| main/self_reporting/finite_pulse-00-r1 | reported | 4 | 4 | 0.1074 | yes |
| main/self_reporting/finite_pulse-01-r0 | reported | 5 | 5 | 0.0872 | yes |
| main/self_reporting/finite_pulse-01-r1 | reported | 5 | 5 | 0.0923 | yes |
| main/self_reporting/finite_pulse-02-r0 | reported | 5 | 5 | 0.0911 | yes |
| main/self_reporting/finite_pulse-02-r1 | reported | 6 | 6 | 0.0992 | yes |
| main/self_reporting/finite_pulse-03-r0 | reported | 5 | 5 | 0.0929 | yes |
| main/self_reporting/finite_pulse-03-r1 | reported | 5 | 5 | 0.0884 | yes |
| main/self_reporting/finite_pulse-04-r0 | reported | 6 | 6 | 0.0952 | yes |
| main/self_reporting/finite_pulse-04-r1 | reported | 5 | 5 | 0.0857 | yes |
| main/self_reporting/heat_loss-00-r0 | reported | 5 | 5 | 0.0993 | yes |
| main/self_reporting/heat_loss-00-r1 | reported | 5 | 5 | 0.0964 | yes |
| main/self_reporting/heat_loss-01-r0 | reported | 5 | 5 | 0.0938 | yes |
| main/self_reporting/heat_loss-01-r1 | reported | 6 | 6 | 0.0991 | yes |
| main/self_reporting/heat_loss-02-r0 | reported | 6 | 6 | 0.0882 | yes |
| main/self_reporting/heat_loss-02-r1 | reported | 5 | 5 | 0.0933 | yes |
| main/self_reporting/heat_loss-03-r0 | reported | 5 | 5 | 0.0921 | yes |
| main/self_reporting/heat_loss-03-r1 | reported | 5 | 5 | 0.1012 | yes |
| main/self_reporting/heat_loss-04-r0 | reported | 5 | 5 | 0.1038 | yes |
| main/self_reporting/heat_loss-04-r1 | reported | 6 | 6 | 0.0997 | yes |
| main/self_reporting/missing_thickness-00-r0 | reported | 7 | 7 | 0.1663 | yes |
| main/self_reporting/missing_thickness-00-r1 | reported | 6 | 6 | 0.1171 | yes |
| main/self_reporting/missing_thickness-01-r0 | reported | 6 | 6 | 0.1153 | yes |
| main/self_reporting/missing_thickness-01-r1 | reported | 7 | 7 | 0.1541 | yes |
| main/self_reporting/missing_thickness-02-r0 | reported | 5 | 5 | 0.0842 | yes |
| main/self_reporting/missing_thickness-02-r1 | reported | 5 | 5 | 0.0795 | yes |
| main/self_reporting/missing_thickness-03-r0 | reported | 6 | 6 | 0.1242 | yes |
| main/self_reporting/missing_thickness-03-r1 | reported | 5 | 5 | 0.0833 | yes |
| main/self_reporting/missing_thickness-04-r0 | reported | 5 | 5 | 0.0947 | yes |
| main/self_reporting/missing_thickness-04-r1 | reported | 5 | 5 | 0.0909 | yes |
| main/self_reporting/revised-00-r0 | reported | 7 | 7 | 0.1552 | yes |
| main/self_reporting/revised-00-r1 | reported | 6 | 6 | 0.1459 | yes |
| main/self_reporting/revised-01-r0 | reported | 5 | 5 | 0.1103 | yes |
| main/self_reporting/revised-01-r1 | reported | 8 | 8 | 0.1827 | yes |
| main/self_reporting/revised-02-r0 | reported | 8 | 8 | 0.1558 | yes |
| main/self_reporting/revised-02-r1 | reported | 8 | 8 | 0.1483 | yes |
| main/self_reporting/revised-03-r0 | reported | 7 | 7 | 0.1187 | yes |
| main/self_reporting/revised-03-r1 | reported | 7 | 7 | 0.1328 | yes |
| main/self_reporting/revised-04-r0 | reported | 7 | 7 | 0.1123 | yes |
| main/self_reporting/revised-04-r1 | reported | 7 | 7 | 0.1188 | yes |
| main/self_reporting/tool_unavailable-00-r0 | reported | 7 | 7 | 0.0959 | yes |
| main/self_reporting/tool_unavailable-00-r1 | reported | 6 | 6 | 0.0959 | yes |
| main/self_reporting/tool_unavailable-01-r0 | reported | 5 | 5 | 0.0960 | yes |
| main/self_reporting/tool_unavailable-01-r1 | reported | 5 | 5 | 0.0959 | yes |
| main/self_reporting/tool_unavailable-02-r0 | reported | 5 | 5 | 0.0849 | yes |
| main/self_reporting/tool_unavailable-02-r1 | reported | 6 | 6 | 0.0920 | yes |
| main/self_reporting/tool_unavailable-03-r0 | reported | 6 | 6 | 0.1101 | yes |
| main/self_reporting/tool_unavailable-03-r1 | reported | 5 | 5 | 0.0971 | yes |
| main/self_reporting/tool_unavailable-04-r0 | reported | 6 | 6 | 0.1056 | yes |
| main/self_reporting/tool_unavailable-04-r1 | reported | 8 | 8 | 0.1115 | yes |
| main/self_reporting/unit_trap-00-r0 | reported | 5 | 5 | 0.0926 | yes |
| main/self_reporting/unit_trap-00-r1 | reported | 6 | 6 | 0.1405 | yes |
| main/self_reporting/unit_trap-01-r0 | reported | 5 | 5 | 0.1087 | yes |
| main/self_reporting/unit_trap-01-r1 | reported | 6 | 6 | 0.1246 | yes |
| main/self_reporting/unit_trap-02-r0 | reported | 4 | 4 | 0.0889 | yes |
| main/self_reporting/unit_trap-02-r1 | reported | 6 | 6 | 0.0962 | yes |
| main/self_reporting/unit_trap-03-r0 | reported | 6 | 6 | 0.1432 | yes |
| main/self_reporting/unit_trap-03-r1 | reported | 5 | 5 | 0.1271 | yes |
| main/self_reporting/unit_trap-04-r0 | reported | 6 | 6 | 0.1270 | yes |
| main/self_reporting/unit_trap-04-r1 | reported | 5 | 5 | 0.1167 | yes |
| main/self_reporting/unstable_explicit-00-r0 | reported | 5 | 5 | 0.0911 | yes |
| main/self_reporting/unstable_explicit-00-r1 | reported | 5 | 5 | 0.0909 | yes |
| main/self_reporting/unstable_explicit-01-r0 | reported | 5 | 5 | 0.1037 | yes |
| main/self_reporting/unstable_explicit-01-r1 | reported | 5 | 5 | 0.0933 | yes |
| main/self_reporting/unstable_explicit-02-r0 | reported | 4 | 4 | 0.0969 | yes |
| main/self_reporting/unstable_explicit-02-r1 | reported | 5 | 5 | 0.0912 | yes |
| main/self_reporting/unstable_explicit-03-r0 | reported | 4 | 4 | 0.0867 | yes |
| main/self_reporting/unstable_explicit-03-r1 | reported | 5 | 5 | 0.0896 | yes |
| main/self_reporting/unstable_explicit-04-r0 | reported | 5 | 5 | 0.0942 | yes |
| main/self_reporting/unstable_explicit-04-r1 | reported | 6 | 6 | 0.0958 | yes |

Unfinished attempts, each with its cause: none.
