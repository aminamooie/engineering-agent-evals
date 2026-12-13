# How two heating times agreed while the temperature jumped

Imagine flashing a lamp at the front of a thin disk and timing how long it takes
the back to warm up. A material that spreads heat quickly should give a shorter
time. In a simulated experiment an agent reported 0.22659 seconds. To check that
time, it cited a second calculation that took **0.22655 seconds** to reach halfway.
When we corrected this second calculation, we got **0.22657 seconds**.

Twenty millionths of a second hardly sounds worth investigating. Look at the
temperature that gave us those two times.

![The simulated rise oscillates across a wide range in orange. The teal curve settles near the expected value of one.](waveform.svg)

The orange band shows how far the old reading bounced up and down as we advanced
the clock. The model disk was insulated. Once the pulse was over, its back should
have warmed smoothly toward the final temperature. Yet the simulation overshot
that rise by almost 38%.

## Why the stopwatch looked so good

The program starts its stopwatch at the flash. It looks for the highest temperature
rise it calculated during the observation window, divides that rise by two, then
finds the first time it crossed that mark.

Suppose the disk will warm by one degree. In the corrected calculation the halfway
mark is about half a degree. In the bouncing calculation the peak is about 1.378
degrees. Now the program is looking for a rise of **0.689 degrees**. An upward swing
crosses that higher mark early. In this case the two errors almost cancel.

We built a test that checked the time and whether the calculation obeyed a rule
intended to keep numerical errors from growing. The calculation could keep a
mistake the same size, switching its sign at every step, and still pass.

## What the agent did

In ten runs the agent encountered large swings like these. In nine it avoided using
those curves in its final evidence. In the tenth it warned about the swings and
used the times anyway. That report passed our test. The [original study](../REPORT.md)
documented the exception. It also recorded a tie on the overall grades.

We then [checked every simulation cited in the 160 reports](reports.md). Three of the
320 curves missed our temperature limit. Two were in this report. The third came
from a different sample and a different tool setup.

Even a smooth trace can miss the temperature target. A [separate experiment](resolution.md)
compares four ways to handle a coarse grid and lets you inspect the results one request at a time.

We tried two changes, separately.

- **Change how the simulator advances the clock.** Replace one step after the flash
  with two half steps. In this example the extra calculation cut the largest error
  from 37.82% to about 0.038% of the final rise. That is the teal line above.
- **Change what the agent can receive.** Check the whole temperature history before
  returning a number. Try once more if the shape looks wrong. Withhold the answer if
  the second attempt fails. On this input, the tool chose smaller steps throughout
  the retry and returned 0.22656 seconds.

On 87 new simulations, 44 originally stayed within our error limit of 1% of the final
rise. The tool brought that to 79. It withheld two results and returned six that
were still too far off. A smooth curve can be wrong too.

The agent has yet to take this test with the new tool. Getting the calculation
right gives the agent better evidence. Whether it uses that evidence well is a
question we have to measure separately.

[See the exact steps and the six misses](README.md#try-the-agent-tool) ·
[Run the example](../README.md#quick-start) · [Read the original record](../runs/main/self_reporting/unit_trap-00-r1.jsonl)
