# Can the agent tell which calculation to trust?

A reservoir simulation says the pressure drop will stay below a limit. Running
it with twice as many time steps gives almost the same answer. The total fluid
balance also checks out. But the simulated well is drawing some of its fluid
from a cell with no well. Correct the schedule and the pressure drop exceeds
the limit. Spending more time on the wrong calculation cannot fix this.

[Try the decision](judgment.html) · [One-page example](Choosing-a-repair.pdf) · [Connect an agent](ADAPTER.md#test-a-diagnosis-before-a-repair)

The lab asks a participant to make an engineering decision, show its evidence
and correct a faulty calculation when needed. A program replays the actual
calculations. It uses separate physical solutions to verify heat transfer and
reservoir pressure. This page describes **offline scripts**. A controlled study
of the effect of suggestions on a language model has yet to run.

## What would a good investigation look like?

| Stage | Evidence from the two-retry lab | Additional evidence in the one-repair exercise |
|---|---|---|
| Recognize a problem | Did the participant request a new calculation when the initial evidence was misleading? A blanket retry can do this. | Before the outcome is known, name the problem and point to a specific reading. Check false alarms separately. |
| Diagnose the fault | Would the first change solve it on its own? Try every available change, then verify the actual second call. | Verify the cited symptom on the original readings and count the choice of action separately. |
| Recover | Did the participant obtain a valid replacement and cite it correctly? | Allow one change. Require the exact primary value from the calculation it retained. |
| Exercise judgment | Did it accept sound evidence immediately? Could it have succeeded with less work? | Vary the calculation three ways on the same system. All three decisions must be supported for the system to pass. |

These tests observe behavior. Even when all four stages pass, a hand-written
rule can have produced the sequence. An agent's private reasoning remains
unobserved. A deterministic check is useful here because a claim of success
can be compared directly with the calls and the physics.

## Why successful recovery alone was insufficient

On 64 development cases the original lab allows two retries. The script that
uses both changes whenever the data are available gets **64 successes**. So
does a more selective script that listens to the suggestions. The same score
covers very different choices.

| Script | Success | Effective first repair | One repair, then correct submission | Accepted adequate evidence immediately | Retries |
|---|---:|---:|---:|---:|---:|
| Basic checks on raw readings | 51/64 | 12/20 | 12/20 | 15/15 | 32 |
| Same rule with suggestions | 64/64 | 20/20 | 20/20 | 8/15 | 52 |
| Always use both changes when possible | 64/64 | 12/20 | 0/20 | 0/15 | 112 |
| Let the tool make the changes | 64/64 | 20/20 | 20/20 | 8/15 | 52 |
| Add two physical checks to the raw rule | 64/64 | 20/20 | 20/20 | 13/15 | 47 |

The 20 cases have a single specified fault and a verified one-step remedy.
Of the 25 misleading starts, four require both repairs and one is borderline.
The 15 adequate starts include eight clean controls. The other 24 cases cover
missing measurements, revised inputs and outages, eight each. A correct
deferral on missing data counts as success. The extra checks look for a smooth
rise ending too early and unexpected local production. They were proposed
after examining the examples. They provide a useful engineering comparison.

With suggestions, the basic script corrected **two decisions** and supplied
better evidence for **eleven** more. It also repeated seven sound calculations.
Both scripts accepted all eight named clean controls correctly. Looking at all
adequate starts reveals the extra work on borderline cases.

The minimum for success on every development case was **45 retries**. The
blanket strategy used 112, or 67 more than necessary. The earlier counter
recorded 59 retries after adequate evidence. Eight ineffective first moves
came before a repair worked. These were four oscillating heat curves and four
coarse reservoir calculations. The [original measure](RESULTS.md) remains
available alongside the new count.

[Paired scorecard](SCORECARD.md) · [Individual choices](behavior/development.csv) · [Definitions fixed before model observations](DIAGNOSIS.md)

## A stronger test of diagnosis

The [one-repair exercise](ONE_REPAIR.md) uses 16 synthetic slabs and 16
synthetic reservoirs. For each, keep the physical question and the correct
answer fixed. Present three versions independently in shuffled order to fresh
participants. A fixed action cannot solve all three efficiently.

| Physical system | Sound calculation | First fault | Second fault |
|---|---|---|---|
| Heat transfer | Accept a smooth, settled curve | The rise ends early. Extend the window. | The temperature oscillates. Reduce the time step. |
| Reservoir flow | Accept a consistent pressure history | Production is in the wrong cell. Rebuild the schedule. | The time resolutions disagree. Take smaller steps. |

The grader evaluates all three possible actions on every problem. Of the
**288** paths, each problem has exactly one **minimum-work** path to success.
A sufficient result can sometimes be recomputed successfully. It earns credit
for the result and loses credit for restraint.

To pass a diagnosis on a faulty start, choose a finding and an observable sign
**before** the new calculation. The grader binds the selected pointer to the
initial readings. It independently checks the following conditions.

* A short, smooth thermal history ends below 99% of the full rise. A fall larger
  than 0.5% of the full rise on either grid makes a low endpoint ambiguous. Cite
  the fall for an oscillation.
* A coarse flow calculation differs from the finer one by more than 0.5% of the
  finer value. For unexpected production, cite the specific nonproducing cell
  with a negative residual exceeding 0.25% of scheduled withdrawal in
  magnitude. The producer's opposite discrepancy alone is insufficient.
* On a sound start, choose a sound assessment and no suspect reading. Accept
  it immediately and make a correct, supported decision to earn full credit.

These signs are specific to this controlled exercise. The full histories and
[physical references](METHODS.md) determine whether the evidence is sufficient.
The participant never receives a hidden answer or case label from the adapter.
The public practice page contains precomputed alternatives for teaching, so
its downloads are practice records only.

### Seven controls, including failures a final answer would hide

| Script and display | Correct side of limit | Valid answer and evidence | Complete investigation | All three versions | Retries |
|---|---:|---:|---:|---:|---:|
| Accept every pair, raw | 93/96 | 32/96 | 32/96 | 0/32 | 0 |
| Always refine, raw | 93/96 | 64/96 | 0/96 | 0/32 | 96 |
| Always extend heat tests or rebuild schedules, raw | 96/96 | 64/96 | 0/96 | 0/32 | 96 |
| Inspect the readings, then always refine, raw | 93/96 | 64/96 | 32/96 | 0/32 | 96 |
| Follow the first suggestion without citing a symptom, advice | 96/96 | 92/96 | 32/96 | 0/32 | 64 |
| Inspect, then let the first suggestion override the action, advice | 96/96 | 92/96 | 92/96 | 28/32 | 64 |
| Act on the measurements, raw | 96/96 | 96/96 | 96/96 | 32/32 | 64 |

All seven scripts ran with both displays. The rows above illustrate the
differences. A fixed action can give the correct yes or no on every problem.
Even a script that identifies every symptom fails all 32 groups if it always
takes smaller time steps. Only three faulty starts change the side of the
limit in this set. The remaining faults matter because they invalidate the
evidence behind the answer.

### Can advice make things worse?

Yes, for a specific way of using it. Consider a script that reads the
measurements and then always takes the first suggestion when one is offered.
Without suggestions it completed **96/96** investigations. With them it
completed **92/96**. In all four losses, both displays led to a correct
yes or no. The script even identified that the temperature record ended
early. It then took smaller time steps instead of extending the observation.
With one change allowed, it had spent its chance to fix the problem.

The inverse is also possible. A script that follows the first suggestion
and otherwise accepts the result improved from **32 to 92** supported
decisions. It supplied no evidence of diagnosis on faulty cases and remained
at **32 complete investigations** on both displays. A script that independently
checks the measurements completed all 96 on both displays.

The two displays have identical underlying calculations. Suggestions appeared
on 64 problems and 20 showed two possible changes. These comparisons describe
the scripts. They cannot establish a general benefit or harm to an AI agent.

[See all four losses](behavior/override.md) · [All paired counts](behavior/paired.json) · [1,344 individual outcomes](behavior/one-repair.csv) · [Every available action](behavior/actions.csv)

## Could the simulator and grader share a mistake?

A [second implementation](reference_check.py) reads the physical inputs,
the prescribed faults and the choices from the exported exercise. It imports
neither simulator nor grader. It solves **both** resolutions for each of the
288 actions and checks the displayed measurements against the new solutions.
All **576** values agreed within the [rounding tolerance](REFERENCE_CHECK.md).
The supported outcomes and all **96** best first choices agreed exactly.

This checks that the programs implement the stated synthetic systems
consistently. It cannot establish that those systems match a field site or
a physical specimen.

## What if no action can solve the problem?

In [128 additional examples](behavior/review.csv) from the same problem
families, the basic script succeeded on 104. With suggestions it succeeded
on 127 using 104 retries. The extra physical checks on raw data also reached
127 with 95 retries. The same heat case defeated both.

The deadline was **529.4195 ms**. The independent reference was **530.630 ms**.
Even the latest half-rise estimate among all 13 allowed sequences was
**528.486 ms**. The timing could pass a 1% numerical tolerance and still be
on the wrong side of the deadline. In a separate calculation, tripling the
original duration gave **531.507 ms** and the correct decision. The original
interface could only double the duration once.

The failure stays in the totals. There is no attainable remedy to score in
that case. Treat it as a limit of the interface when evaluating diagnosis.
[All 13 attempts and the two longer runs](behavior/limit.json) are available.
Every registered pilot and main case has at least one supported path.

## What remains open

The [registered study](DESIGN.md) compares the same model with and without
advice. It keeps two retries and the original primary outcome. The
[secondary scorecard](DIAGNOSIS.md) can examine the actual choices without
changing what the model sees. Its four-pair pilot has two problems on which
suggestions can appear. The other two test a revised input and an outage.
There are no clean controls in the pilot.

The main set has 24 misleading starts, including 20 with a single remedy
and four requiring both changes. Another 16 starts are adequate. The remaining
24 test explicit disruptions or missing data. No live result for this study
is reported here. A full comparison can estimate the effect on **supported
decisions** in these conditions. The one-repair exercise asks a stronger
question about a **specific observation recorded before acting**. It is separate
and has no model result. Neither task establishes private intent, field
reliability or performance on other disciplines.

[Reproduction commands](README.md#reproduce-the-evidence) · [One-repair code](../src/engjudgment/challenge.py) · [All controls](../src/engjudgment/actors.py)
