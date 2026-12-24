# Close limits (study 2H)

In the [withholding study](../advice/README.md#withholding-judgment-2f), Claude Haiku 5.5 followed a rule about an error bound in all 192 sessions. The error bound leaves a range of possible pressure drops. The rule says to allow the pumping rate if the whole range is at or below the limit, and to reject it if the whole range is above. Otherwise Haiku should ask once for a finer calculation, and withhold judgment if that doesn't settle it.

I later noticed that the questions were too easy to show which rule Haiku was using. A script that uses anything from 67% to 109% of the error bound takes the same actions on all of them.

This study asks 96 new questions about the same 12 problems, with limits much closer to the edge of the range, at 0.90 and 1.05 error bounds from the estimate. The model, its settings and its instructions are the same.

## Result

| What Haiku saw | Sessions that followed the rule | Limit just inside the range | Limit just outside the range |
|---|---:|---:|---:|
| Estimate and error bound | 96 of 96 | 48 of 48 | 48 of 48 |
| The same, with the range printed as well | 96 of 96 | 48 of 48 | 48 of 48 |

Haiku never answered too early and never held back without need. All 144 of its answers were right. Of all scripts that use a whole percentage of the bound, only those from 91% to 104% take the same actions on all 96 questions. The exact range, which I worked out afterward, runs from just above 90.04% to just below 104.98%.

So on these problems Haiku's decisions fit a rule very close to the one it was given. This does not show how the model reaches its decision, or what it would do with a limit even closer to the edge. The study covers twelve synthetic problems and one model at one setting, and the prompt states the rule.

## Files

| File | Contents |
|---|---|
| [PROTOCOL.md](PROTOCOL.md) | The plan, written before the pilot, including how each possible outcome would be read |
| [data/](data) | Every request, reply and grade of the pilot (16 sessions) and the main study (192 sessions) |
| [results.json](results.json) | All counts, including the number of sessions that a script with each percentage would match |
| [design.py](design.py), [settings.py](settings.py), [records.py](records.py) | The questions, the settings and the recount |

To count everything again from the requests and replies, run this from the top folder of the repository. It needs only Python 3.11 to 3.13.

```bash
python3 -S -m boundary.records --check
```

The plan was fixed by a digest in entry 83 of the [log](../prereg/AMENDMENTS.md) before the pilot. Unlike the plans of the earlier Haiku studies, it was not committed to Git before the run. The whole study cost about six cents.
