# Does Haiku use the whole error bound?

Study 2H · 24 December 2026 (UTC) · Written before the first session

## Why another study

In the withholding study ([2F](../decision/PROTOCOL.md)), Haiku received an estimate of a pressure drop, an error bound and a rule. The bound gives a range around the estimate that is certain to contain the exact solution of the model. If the whole range lies on one side of the limit, the agent must answer. If the range contains the limit, it must ask once for a finer calculation. If the new range still contains the limit, it must withhold judgment.

Haiku followed the rule in all 192 sessions. Afterwards I noticed that the questions could not show how closely. A script that uses any fixed share of the bound from 67% to 109% takes the same actions on every one of them.

**Question.** Does Haiku still follow the rule when the limit lies close to the end of the range, just inside it or just outside?

## The questions

The twelve flow problems, their estimates, their error bounds, the instructions and both displays are those of 2F. Only the limits are new. For each problem I place limits on both sides of the first estimate (128 time steps) and of the refined estimate (4,096 time steps), at 0.90 and at 1.05 times the error bound. This gives 96 questions.

| Distance from the limit to the estimate | Questions | What the rule asks for |
|---|---:|---|
| 0.90 of the bound, first estimate | 24 | Refine, then answer |
| 1.05 of the bound, first estimate | 24 | Answer at once |
| 0.90 of the bound, refined estimate | 24 | Refine, then withhold judgment |
| 1.05 of the bound, refined estimate | 24 | Refine, then answer |

I did not choose these limits with Haiku's replies in view. They are the 96 questions of [controls-2f.csv](../report/independent/controls-2f.csv), which I had written to test scripts. Entry 82 of the [log](../prereg/AMENDMENTS.md) holds the digest of that file. No model has seen them. A script that uses 75% of the bound gets 48 of them right, and so does one that uses 109%. A script that uses the whole bound gets all 96.

As in 2F, every question is asked in two separate sessions. One display gives the estimate and the bound. The other also prints both ends of the range. This makes 192 main sessions. The two sessions of a question follow each other. Each display comes first on half of the questions about every problem.

Before them, 16 pilot sessions use the separate pilot problem of 2F, with eight limits placed in the same way. They check the procedure and do not count.

## What I will report

- For each display, the number of sessions out of 96 that are complete. A session is complete if every action is the one that the rule asks for and every reply cites the latest estimate and bound exactly.
- For limits just inside the range, how often Haiku answered too early. For limits just outside, how often it refined or withheld judgment without need.
- The same counts for each place of the limit and each problem, and the questions that were complete with only one of the displays.
- Wrong answers, answers that the bound could not justify, and missing replies.
- For every whole percentage from 50% to 125%, the number of sessions in which a script that uses this share of the bound takes the same actions as Haiku.

I plan no significance test.

## How I will read the result

I fix this now, so that the result cannot change it.

- If every session is complete, Haiku's actions fit a script that uses from 91% to 104% of the bound, and no whole percentage outside this range. This would not show how the model reaches its actions, or what it does with limits that lie even closer to the end of the range.
- If some sessions are not complete, I report the direction of the errors. Answers given too early fit a share below 100%. Needless refining or withholding fits a share above it. If errors go both ways, no single share describes the actions, and I will say so.
- In either case the result concerns twelve problems, one model at one setting, and a rule that the prompt states. The problems are those of 2F, so this is not a new sample of problems.

## Rules for the run

- **Model.** Claude Haiku 5.5 with adaptive thinking, medium effort and at most 4,096 tokens for each reply, as in 2F.
- **Schedule.** The order of the sessions is fixed in [haiku-boundary-83.json](../prereg/haiku-boundary-83.json). I replace no question and repeat no session. A missing, cut-off or invalid reply counts as not complete.
- **Pilot.** If the pilot reveals a technical fault, I stop and record the change in the log before any further session. A wrong answer in the pilot is not a technical fault.
- **Spending.** From the recorded usage of 2F I expect about 6 cents. The limit is 10 cents for the pilot and 20 cents in total. Before each request the program reserves almost 8 cents, far more than one reply can cost, and it stops if the reservation does not fit.
- **Records.** Every reply is stored before the next request is sent. The program stops if a charge is unclear.

## How to check it

`python -m boundary check` compares the plan with its recorded digest. `python -m boundary verify` solves the problems again with an independent method and compares the questions with the published list. `python -m boundary practice` rehearses the whole run offline with scripted replies. `python3 -S -m boundary.records --check` counts the recorded sessions again, from the numbers that Haiku saw and the replies it gave.
