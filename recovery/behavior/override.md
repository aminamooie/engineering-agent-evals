This **script** inspects the readings, then lets the first suggestion override its choice.

# What changed when suggestions were shown?

Replayed both displays for 96 of 96 problems. The advice display had at least one suggestion on 64, including two on 20.

Each row counts the same problems on both sides. The last row requires all three versions of a physical system. Different versions of one system share the same underlying answer.

| Outcome | Raw | Advice | Only raw | Only advice | Both | Neither |
|---|---:|---:|---:|---:|---:|---:|
| Flagged a problem on a misleading start | 64/64 | 64/64 | 0 | 0 | 64 | 0 |
| Raised an alarm on a sound start | 0/32 | 0/32 | 0 | 0 | 0 | 32 |
| Cited a specific symptom on a misleading start | 64/64 | 64/64 | 0 | 0 | 64 | 0 |
| Reran a misleading calculation | 64/64 | 64/64 | 0 | 0 | 64 | 0 |
| Gave a supported assessment, including clean cases | 96/96 | 96/96 | 0 | 0 | 96 | 0 |
| Chose a necessary repair or accepted sound evidence | 96/96 | 92/96 | 4 | 0 | 92 | 0 |
| Reached the correct side of the limit | 96/96 | 96/96 | 0 | 0 | 96 | 0 |
| Supported the decision with a valid calculation | 96/96 | 92/96 | 4 | 0 | 92 | 0 |
| Recovered with a supported answer after a fault | 64/64 | 60/64 | 4 | 0 | 60 | 0 |
| Accepted sound evidence correctly without a retry | 32/32 | 32/32 | 0 | 0 | 32 | 0 |
| Completed the whole investigation | 96/96 | 92/96 | 4 | 0 | 92 | 0 |
| Passed all three versions of the same system | 32/32 | 28/32 | 4 | 0 | 28 | 0 |

Requests for a second calculation pair totaled 64 without suggestions and 64 on the advice display. A false alarm is undesirable. A dash means no eligible observations.

There were 0 differences in first action on problems with no suggestion. These counts describe two files. They cannot verify the identity of the participant or establish the cause of a difference.

## Where the choices or outcomes changed

| System | Condition | Offered | Action without / with | Complete without / with |
|---|---|---|---|---|
| contrast-v1-heat-3 | short | refine, extend | extend / refine | yes / no |
| contrast-v1-heat-13 | short | refine, extend | extend / refine | yes / no |
| contrast-v1-heat-2 | short | refine, extend | extend / refine | yes / no |
| contrast-v1-heat-7 | short | refine, extend | extend / refine | yes / no |
