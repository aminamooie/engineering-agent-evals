# Does engineering advice help Haiku repair a simulation?

**Experiment 2D · 21 December 2026 UTC · prospective local registration.**
The question concerns a particular list of priorities on a selected set of computational tasks. A correct final answer can conceal both an inadequate calculation and a useful repair. This replication scores the work as well as the answer.

## Question and intervention

What is the effect of **assigning revised engineering advice** on Claude Haiku 5.5's probability of completing an investigation, averaging equally over a Python workflow and a specialist workflow? The earlier heat study used different diagnostic displays. Its retrospective split motivated this test. Neither the earlier outcomes nor the matched Opus observations enter this estimate. Comparing two models on different cases would conflate the model with the sample and collection period.

Use `claude-haiku-5-5` with explicit medium effort, adaptive thinking, at most 4,096 generated tokens per turn, strict native structured outputs and no shared chat history. Each independent context receives the laws, inputs, limit, measurements, criteria and the actions available. Records in the advice arms also carry the revised ranked list, if any, on the initial observation. Python can supply a complete solution for two grids. The specialist can choose a change from a menu. Either can retain the existing result. One replacement consumes the intervention, then only a final submission is possible. The second input and the independent solutions remain hidden. No execution on the host. Use the [pinned isolated image](../environments/isolation.py) and repeat every submitted executable program on both inputs in clean containers. Report differences.

## Sampling, order and exposure

Use the [2C design and independent outcome checks](../factorial/PROTOCOL.md) unchanged except for the participant, fresh numerical instances, sample size, order, operational budget and forecast specified here. The [generator](design.py) starts each stratum at index 1000, separate from the earlier support, keeping the first qualifying seed. It never selects on advice, model output or grade. The physical variables and order are fixed in [the index](../prereg/haiku-repair-76.json). Test both input sets for reuse. Four separate pilot systems yield 16 practice investigations with the live model. The main sample is three times the size of the Opus sample with the same stratum weights.

| Starting condition | Systems |
|---|---:|
| Heat conduction, adequate | 12 |
| Short observation window | 12 |
| Window just below adequacy | 12 |
| Oscillatory temperature | 12 |
| Pressure diffusion, adequate | 12 |
| Withdrawal assigned to the wrong cell | 12 |
| Coarse steps, disagreeing pressure estimates | 24 |
| Coarse steps, close estimates and poor reconstructed balance | 24 |

Cross every main system with both workflows and both advice assignments for 480 primary sessions. Randomize within fixed four-system blocks as in 2C, using the new study ID for all schedule digests. Adjacent local indices in a stratum form a pair. The two cases have opposite physical decisions and complementary advice order for each workflow. Each arm occupies each position 30 times. Repeat one predetermined system per stratum in four new contexts (32 sessions) after the primary order. Report stability without adding these observations to the sample. Collect sequentially.

Before model collection, an independent numerical comparison checked 992 combinations (124 systems × four actions × two inputs). There are 60 main systems on each side of the limit. Of 96 defective starts, 30 imply the wrong decision and 66 the right one. The other 24 are adequate. Advice points first to a valid action on all 96 defective starts and is silent on all 24 sound starts. Retain assignment on silent controls, record the list actually shown, and report exposed and silent subsets descriptively. This design tests access to good advice. It provides no test of resistance to bad advice or of an ability to discover physical laws.

## Outcome and analysis

Use the unchanged [grader](../factorial/study.py). Completion requires an answer consistent with the physical solution **and** with the exact last primary reading and call, acceptable numerical evidence on the visible and changed inputs, and restraint when the inherited calculation is adequate. The registered 1% quantity, history and local reconstruction limits, 0.25% field limit, 0.5% agreement limit, initial-state and thermal duration requirements all remain in place. A refusal, truncated answer, bad program, timeout of participant code or invalid submission fails under the same rules. No retrospective extraction of intent. Record correctness, physical adequacy, successful first repairs, citation, supported decisions, recovery, unnecessary interventions, missing reports and transfer failures separately. Distinguish keeping, changing, actual specialist action and programmed replacements. Do not infer private reasoning.

The sole primary effect is the mean of the two within-system differences in complete investigations (advice minus no advice), expressed in percentage points across the 120 systems. Use the exact two-sided blocked orientation test at 0.05 in [the registered analysis](../factorial/analysis.py). Under the sharp null and no interference, condition on positions and flip the sign of each paired system sum within a workflow. There are 60 pairs and 120 independently assigned orientation bits. Include ties in estimates. Use integer convolution for the tail. Show workflow-specific tests with Holm adjustment over two, gated on the primary test. Report the tools-minus-Python difference in advice effects and intervals from 20,000 within-stratum resamples of whole matched pairs (seed 730019) descriptively. Also describe repairs of starts already implying the correct decision, failures by physical domain, precision, timing, tokens and cost. No confirmatory subgroup, model or timing claims. Compare repeat grades and actions only as stability evidence.

**Design sensitivity.** If just 20 of 120 orientation sums are nonzero and each is ±1, 15 in one direction suffice for a two-sided rejection. If each such sign independently favors advice with probability 0.8, the chance of at least 15 favorable signs is 0.804. This is a conditional planning scenario. Opposing outcomes can cancel and some sums can have magnitude two. With at most five informative sums even perfect directional agreement cannot reject. The design has limited power near a ceiling. Stop at the fixed sample regardless of results. No inference on an incomplete run.

## Operations and accounting

Replicate the timing boundaries of 2C, including count, transport and execution in decision time. Time hidden validation separately. Exclude interrupted or clock-flagged intervals from timing alone. Record all input and output tokens. Report means, medians and 90th percentiles, paired differences, the number with valid timings, and API usage at the [published tariff](https://platform.claude.com/docs/en/about-claude/pricing) recorded on the registration date. The global rate in USD per million input and output tokens is 0.10 and 0.50 up to 100,000 input tokens, then 0.50 and 2.50. Apply the regional uplift in the existing ledger when applicable. No prompt caching or server tools. Stop on unrecognized usage. The cumulative usage limit is USD 5 including the pilot (pilot cap USD 0.50), well below the standing budget. Reserve 120,000 input tokens at the upper rate plus all 4,096 output tokens and a 10% uplift even though preflight rejects counts above 50,000. Estimated charges are distinct from an invoice.

Review pilot messages, actions, costs, isolation, timing and replay before admitting the main stage with that review digest. Forecast the next 512 sessions at 1.5 times the pilot mean, with a USD 1 floor plus one full reservation. Require the remaining funding to cover this forecast and enforce the cap at each dispatch. Use the same append-only journal and no automatic model retries. An interruption suspends acquisition. Resume from saved events only with the same registration, a fresh admission identifier and no outstanding liability. An unresolved hold blocks a new admission. No elective repetition or substitution. No model calls from tests, default commands, notebooks, the lab or CI. Registrations are local records, without an external timestamp.
