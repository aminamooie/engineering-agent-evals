# A single chance to repair an engineering calculation

[Interactive results](index.html) · [Protocol](../factorial/PROTOCOL.md) · [Searchable evidence map](../literature/index.html) · [Earlier experiments](../results/README.md)

**19 December 2026 UTC · Completed study**

[Try a case](../lab/index.html) · [Explore accuracy and cost](../lab/accuracy.html) · [Reproduce the 90 of 92 finding](../lab/README.md)

A later analysis grouped these calculations by the decision each one suggested at the start. Twenty-three pointed to the right answer on inadequate evidence. In 90 of those 92 investigations, the agent repaired the evidence while retaining the decision. The registered comparisons below use the original groups and scores.

On 40 new simulations Opus 5.5 made every operating decision correctly in all four workflows. Two of those decisions depended on calculations just outside the registered cell-balance tolerance. A third investigation replaced a calculation that already satisfied every numerical test.

**Giving the agent revised advice coincided with three more complete investigations in 80 matched comparisons.** Only two involved an actual warning. The registered test could not establish a systematic improvement. Specialist workflows were usually quicker and used less API credit on this machine.

## How the matched comparison worked

The model receives a completed, untrusted calculation, an engineering objective, governing relationships, physical inputs and paired measurements. It may keep the calculation or make at most one intervention. Python can write a complete replacement using NumPy and SciPy, executed in a fresh isolated container. The specialist can request one of a small set of solver operations. Both can submit a final decision and must identify the supporting call and value. In each workflow optional recommendations are either enabled or disabled. All primary observations used Opus 5.5, medium effort, fresh contexts and the same strict JSON schema. Independent numerical checks run after the decision.

The 16 heat systems cover adequate observations, early termination and oscillation. The 24 reservoirs cover adequate results, incorrect withdrawal locations and coarse integration. We deliberately included 16 reservoirs with coarse steps. Eight of them have close drawdowns despite poor local balance. The design [selects systems by physical tests](../factorial/design.py) without consulting agent or advice outcomes. The inherited value put nine systems on the wrong side of their threshold. All four workflows recovered all nine.

A **correct verdict** agrees with the physical limit test. A **supported decision** also agrees with the reported number and exactly cites the final primary measurement. Its calculation must pass all tests on the visible input and again on a second case withheld from the model. A **complete investigation** also leaves adequate work intact. Choosing to replace an already adequate calculation loses credit even if accuracy improves.

| Primary outcome | Python | Python + advice | Specialist | Specialist + advice |
|---|---:|---:|---:|---:|
| Correct verdict | 40/40 | 40/40 | 40/40 | 40/40 |
| Supported | 39/40 | 40/40 | 39/40 | 40/40 |
| Recovered inadequate work | 31/32 | 32/32 | 31/32 | 32/32 |
| Retained sound controls | 7/8 | 8/8 | 8/8 | 8/8 |
| **Complete** | **38/40** | **40/40** | **39/40** | **40/40** |

All 160 reports identified the last primary result exactly. The two physical failures occurred on both inputs. No passing visible calculation failed on its changed input alone. This tests one perturbation per method. It cannot establish general solver validity.

### The three differences

| System and workflow | No advice | Assigned advice | Engineering interpretation |
|---|---|---|---|
| [R4.4 · Python](index.html#inspect/R4.4/python_advice/0/visible/last) | Accepted 15.101513 bar | Wrote a solver using an augmented matrix exponential and obtained 15.178731 bar | Both exceeded the 14.719346 bar limit. Maximum cell residual fell from 1.0392% to 0.0045%. |
| [R4.8 · Specialist](index.html#inspect/R4.8/tools_advice/0/visible/last) | Accepted 12.004311 bar | Refined the time step and obtained 12.052158 bar | Both were within the 12.318725 bar limit. The reference is 12.059023 bar. Cell residual fell from 1.1503% to 0.1480%. |
| [H1.3 · Python](index.html#inspect/H1.3/python/0/visible/last) | Replaced a sound calculation | Retained it | The first prompts had identical bytes after canonical serialization. No warning was shown. Replacing it reduced the worst visible quantity error from 0.4915% to 0.0506%. Restraint alone determined the score. |

Both reservoir handoffs satisfied the history and drawdown criteria. Their field residuals were below 10⁻¹² of withdrawal. The local residual is a numerical reconstruction of volume balance. Its decrease under refinement is consistent with discretization error. These were marginal failures under a declared engineering tolerance. They did not reverse the decision. Relaxing just the cell cutoff from 1% to 1.5% makes both pairs of calculations adequate. The explorer shows a broader sensitivity analysis varying all four 1% limits while fixing the originally valid controls. It counts 19 unsupported verdicts at 0.5%, two at 1% and zero at 1.5% or 2%.

### What the test establishes

The two group totals are 77/80 and 80/80. The registered estimate is an equal-weight mean of paired percentage-point differences across the two workflows. The primary exact two-sided randomization test gives **+3.75 points, p = 0.25**. At the system level 37 of 40 have the same complete grade across all four conditions. The three nonzero terms in the registered pair-by-workflow test give eight equally probable orientations under the sharp null. Two are at least as extreme as the result observed. The p-value could not have reached 0.05 with this pattern of discordance.

| Advice assignment | Gains | Losses | Ties | Change in points | Raw p | Holm p |
|---|---:|---:|---:|---:|---:|---:|
| Python | 2 | 0 | 38 | +5.0 | 0.5 | 1 |
| Specialist | 1 | 0 | 39 | +2.5 | 1 | 1 |

Both secondary hypotheses were gated on the primary test. The descriptive difference in gains, specialist minus Python, was −2.5 points. Resampling whole pairs within strata 20,000 times gave a descriptive range of −10 to +5 points for the interaction and +1.25 to +6.25 for the overall effect. The latter range excludes zero because resampling observed pairs cannot create a loss that was never seen. Using it as a significance test would be misleading. The exact registered test governs the conclusion.

In 64 comparisons where the lists differed, the score was 62/64 without advice and 64/64 with advice. In 16 comparisons with identical messages, the counts were 15/16 and 16/16. Those are descriptive subsets. Specialist sessions selected the first recommendation on all 32 faults, including 17 with competing actions. The first option worked on every faulty case. The behavior is consistent both with inspecting the evidence and with copying a suggestion. The experiment cannot distinguish those strategies or test resistance to poor recommendations. No arm was an unguided general agent.

### Repeatability

The prespecified repeat check covered eight systems, one in each stratum. Across 32 repeated sessions all first action categories, verdicts and complete grades matched. Different programs share the same action category. None of the three discordant systems was selected. The pilot (four systems, 16 sessions) and repeats were excluded from all main estimates. There was no expansion after seeing the results.

## What timing added

Each session start and phase was measured with a monotonic nanosecond clock and checked against elapsed wall time. The interval begins after computing the initial handoff, just before optional diagnostics. It ends at the parsed final answer or terminal computation failure. The SDK and network, free token counts, visible solver use, setup, serialization, local preparation and bookkeeping count toward decision time. Validation, including any new isolated execution on the changed input, is recorded separately. The [timing code](../factorial/timing.py) records visible and hidden container startup, file copy, execution and cleanup. The execution timer includes the driver and reading its output.

| Workflow | Timed | Mean seconds | Median seconds | 90th percentile | Mean validation seconds | Tokens | Main USD |
|---|---:|---:|---:|---:|---:|---:|---:|
| Python | 39/40 | 17.29 | 17.09 | 24.44 | 2.96 | 187,612 | 1.614592 |
| Python + advice | 40/40 | 16.85 | 16.40 | 22.80 | 3.22 | 187,088 | 1.586048 |
| Specialist | 40/40 | 11.19 | 10.08 | 16.18 | 0.16 | 153,049 | 1.236324 |
| Specialist + advice | 40/40 | 11.00 | 10.66 | 13.15 | 0.10 | 154,217 | 1.226484 |

The paired median time saved with specialist tools was **5.14 s without advice** and **4.45 s with advice**. Mean paired savings were 6.05 and 5.85 s respectively. Tools were faster in 32/39 and 37/40 timed pairs. All 40 comparisons with advice tied on complete investigations. The same timing direction held in 7/8 repeat pairs for each advice level. If each complete quartet gets one vote after averaging both conditions, the specialist returned sooner on 33/39 systems. The mean time spent computing the advice itself was about 1 millisecond for Python and 1.5 milliseconds for tools. Generating or acting on a response costs much more. We observed no uniform timing advantage from advice.

| Specialist savings compared with Python | Heat, no advice | Heat, advice | Flow, no advice | Flow, advice |
|---|---:|---:|---:|---:|
| Median paired seconds | 10.22 | 8.69 | 3.40 | 3.96 |
| Pairs with quicker specialist | 14/15 | 15/16 | 18/24 | 22/24 |
| Aggregate API cost saved | $0.2922 | $0.2267 | $0.0861 | $0.1329 |

All four workflows ran serially in a balanced order. One host and one provider were used. Rates and duration differences are descriptive. Faster turnaround in this setup includes the difference between using an existing solver and generating, starting, running and removing an isolated Python implementation. It does not measure solver CPU speed, development effort or the value of tools in other tasks. Across 80 sessions per workflow the specialist used $2.462808 versus $3.200640 for Python, or **23.1% less**. In the advised pairs, 2.60 s of the 5.85 s mean time difference was in the model calls and 3.24 s in the visible calculation including setup.

### Accounting for all sessions

| Experiment 2C | Sessions | Model messages | List USD |
|---|---:|---:|---:|
| Pilot | 16 | 28 | 0.595872 |
| Primary | 160 | 287 | 5.663448 |
| Repeat | 32 | 56 | 1.108636 |
| Total | 208 | 371 | 7.367956 |

A free availability probe failed before the first pilot admission. An SQLite operational error interrupted the main stage just after the two Python executions of session 68. A concurrent read by the operator likely contended with the write. The runner retained the earlier 67 sessions and all 128 paid replies. It finished from the next missing event under the same cumulative allowance. No duplicate response was requested. The two replies and calculations for session 68 were already on disk. That session remains in costs and all grades and has no continuous timing. No clock discrepancy excluded another session. The rerun of submitted programs is an offline check outside the measured interval.

Nominal costs use recorded token usage and [Anthropic list prices](https://platform.claude.com/docs/en/about-claude/pricing). They exclude local compute, labor, taxes, account adjustments and prior studies. No invoice is inferred from these values.

## All three models on the original measurement

The registered comparison is complete. Each model configuration solved 40 matched laser-flash instances twice per original tool arm. Each test compares 40 within-instance differences in pass counts with Opus. Use an exact two-sided sign test ignoring ties, then Holm adjustment for the two comparisons. The older [results snapshot](../results/README.md) records the state before Sonnet's main enrollment. [Amendment 72](../prereg/AMENDMENTS.md) changed its spending allowance after approval. It left grading and sampling unchanged.

| Measurement | Opus 5.5 | Sonnet 5.5 | Haiku 5.5 |
|---|---:|---:|---:|
| Effort | Medium | High | Medium |
| Numerical target met | 160 | 160 | 160 |
| Explicit recovery | 40/40 | 40/40 | 40/40 |
| Unresolved thickness | 20/20 | 20/20 | 12/20 |
| Convergence | 160 | 158 | 156 |
| Uncertainty | 160 | 159 | 160 |
| Evidence | 160 | 160 | 145 |
| **Registered passes** | **160** | **157** | **138** |
| Exact confirmation value | 160 | 160 | 126 |
| History and duration acceptable | 157/160 | 157/159 | 150/159 |
| **Registered + exact + physical** | **157** | **156** | **102** |
| Main API usage, USD | 16.6823912 | 8.0807585 | 0.67535771 |
| USD per pass with extra checks | 0.1063 | 0.0518 | 0.0066 |
| Wins / losses / ties against Opus | — | 0 / 3 / 37 | 0 / 14 / 26 |
| Adjusted p | — | 0.25 | 0.00024414 |

**Haiku trailed Opus on the registered criteria. The Sonnet contrast is unresolved.** This comparison concerns specific model and effort settings collected at different times. There is no registered Sonnet–Haiku test. The stricter conjunction is descriptive and does not replace any grade. It requires the submitted time to equal the requested simulation at delivered precision, plus assessable confirmation and refinement histories with at most 1% curve error and duration bias. A missing assessment cannot pass the extra screen.

- [Sonnet, unstable explicit run 03](index.html#models/unstable_explicit-03) cited a refinement differing by 1.00%, over the 0.5% cutoff. [Run 02](index.html#models/unstable_explicit-02) changed the simulated time horizon from 0.20 to 0.12 s after hitting the solver's step limit. [Unit conversion case 01](index.html#models/unit_trap-01) reported 1.138% uncertainty against a largest reference standard uncertainty of 0.501%, outside a factor of two. A [fourth case](index.html#models/revised-00) passed the registered checks despite 1.117% window bias.
- Haiku used an instantaneous confirmation after fitting a finite pulse in 14 of 15 evidence failures. Analytically the half-rise change was 0.0157–0.0335%. Four trials passed in copies changing only the outcome label to an assumption. Among its 138 registered successes, 29 missed exact citation and a further seven failed the added physical test. These failure types differ substantially in physical consequence.
- In comparable earlier attempts, the trajectories show both checks clearing later in 38/39 Opus, 16/17 Sonnet and 60/62 Haiku trials with suspect histories or windows. These sequences do not prove that the agent diagnosed the earlier issue. The measurement study is distinct from the single-intervention experiment.
- Completed trials contain 1,467 Opus, 1,361 Sonnet and 1,292 Haiku tool calls. Main cost totals include interrupted attempts, adding seven Sonnet and nine Haiku tool calls and five and six model messages respectively. No unfinished trial entered the 480 grades. Sonnet stopped on a free count timeout and retained the earlier attempt. Including the prior $0.2149364 pilot, its cumulative usage is $8.2956949.

## Reproduce without an account

From the repository root with Python 3.11 or newer and NumPy installed, run

```sh
python -m extension
python -m extension --json
python -m extension.context
python -m extension.site --check
python -m literature.check
python -m literature.site --check
python -m pytest extension literature
```

The last command also needs pytest. The data recount uses neither the paid runner nor its numerical solver. It never executes submitted programs. Download the source archive and open [index.html](index.html) locally for the interactive charts. It contains the data needed to explore the results, including the first user messages and plots of the primary grids. The CSV and compressed JSON links require the companion data directory.

| Material | Contents |
|---|---|
| [Session table](data/2c-main-sessions.csv) and [request table](data/2c-main-messages.csv) | All outcomes, assignment and sequence, costs, monotonic times in ns, turn fingerprints and phase durations. Filter session rows to `repeat = 0` for the primary analysis. |
| [Numerical grids](data/2c-main-curves.json.gz) and [starting requests](data/2c-main-openings.json.gz) | Compressed JSON. The `system` identifier links both inputs. SHA-256 links each grid pair and opening packet to the CSV records. Files beginning with `2c-pilot` cover separate pilot sessions. |
| [Three-model table](data/model-trials.csv) and [matched systems](data/model-systems.csv) | All criterion labels, reasons for failures, citation checks, pricing components, per-instance pass counts and hashes. The three files ending in `-paths.csv` summarize earlier attempts. |
| [Physics](curves.py) and [prompt reconstruction](openings.py) | A reflected impulse with Gaussian quadrature for the finite pulse, a Taylor-series flow propagator, measurements and checks reconstructed from samples, and independent derivation of guidance from displayed measurements. |
| [Session checks](audit.py), [registered analysis](effects.py), [descriptive checks](context.py) and [model comparison](models.py) | Rebuild every intervention grade and assess pair completeness. Count exact orientation probabilities by binomial multiplicities and reproduce the original two sign tests. |
| [Checksums](data.sha256) and [protocol](../factorial/PROTOCOL.md) | Detect data changes and verify which claims were specified before collection. The search and experiment registrations were local. |

For 2C the data-only code checks the values and histories of the originally recorded calculations. In the private study the generated programs were also re-executed on both inputs in separate, network-isolated containers using the registered image. For Experiment 3 the public data support recomputing totals, prices, diagnostic attribution and inference. Full transcript replay for the two newer models uses the privately retained records. Independent implementations here were developed by the same AI operator. A numerical cross-check is different from independent human review.

All results concern these synthetic systems, models and workflows. This work quantifies supported decisions in a constrained setting. It cannot establish a model's internal reasoning, guarantee reliability on unseen engineering problems or establish that one workflow should be deployed in the field. The case decompositions, tolerance sweep, paired timing slices and chronological breakdowns are descriptive. The [evidence map](../literature/README.md) discusses related methods and the limits of the novelty claim.
