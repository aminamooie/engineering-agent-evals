# Does the engineering environment earn its cost?

A consultant has handed over a calculation. Is the result trustworthy enough to
approve the well or accept the material? The agent can keep the result, replace it
once, or try a second time. A numerical answer needs a reproducible calculation.
Running more simulations on a sound handoff costs time and money.

This extends the original laser-flash comparison to **heat transfer and reservoir
flow**. The original [flash-only Python study](../followup/general.py) remains a
separate protocol. This experiment uses new physical systems, one investigation
per environment per system and a shared physical evidence standard.

## What changes for the participant

Every session starts with the same engineering objective, equations and units,
physical inputs, limit and two untrusted measurement summaries. Both numerical
resolutions are shown. The model is Opus 5.5 with adaptive thinking at medium effort.
It sees no fault identifier, case key, numerical reference, test outcome or hidden
input. There is no previous conversation. Only the menu and optional recommendations
change between matched sessions.

| Configuration | Available calculation | Recommendation |
|---|---|---|
| A · Python | Write a deterministic solver using Python, NumPy and SciPy. Choose the numerical method. | None |
| B · Engineering tools | Request a repeat, a time-step refinement, or a domain change such as rebuilding the well schedule. | None |
| C · Tools and advice | Use exactly B's calculator and actions. | Optional flags computed from the visible measurements |

The primary contrasts are **B versus A** and **C versus B**. The first estimates the
effect of the *whole workflow*, including abstraction, code-writing effort and the
available corrections. The second isolates the recommendations. A can inspect a
handoff without programming. It cannot use the engineering solver. B and C cannot
write an alternative solver. All three can accept a sound record immediately.
The Python session still benefits from the common scientific task specification,
input formatting and output measurement contract. These findings do not directly
describe unrestricted field engineering or a blank terminal.

## Prospective allocation

Each of the two pilot rounds uses six new systems for 18 sessions. The main study uses 36 other physical
systems and 108 sessions. The six strata are sound heat, short window, oscillatory
heat, sound reservoir, low time resolution and misplaced withdrawal. Every stratum
has six independent synthetic systems, one in each permutation of A, B and C.
Each stratum has three reference decisions on either side of its limit. The order
and the limits depend on public seeds fixed before observation. Each system appears
in all three arms. Pilot observations are excluded.

| Opportunity established by the calculator | First pilot | Second pilot | Main |
|---|---:|---:|---:|
| Sound supplier records | 2 | 2 | 12 |
| Records needing correction | 4 | 4 | 24 |
| Initial verdict on the wrong side of the limit | 2 | 3 | 12 |
| Sound records that still trigger advice | 1 | 1 | 6 |
| Competing suggestions | 2 | 2 | 9 |

The handoffs deliberately overrepresent failures. All cases have a feasible
resolution. Input generation uses a higher initial spatial resolution than the
earliest development version because a 16-cell sound slab could fail the 0.5%
agreement check after resampling. The 20-cell grid passed the calibration at
the original tolerance. Every task also has a second, undisclosed calculation
with altered dimensions, diffusivity and pulse or altered rate, duration and
conductances. The prescription changes the answer by more than 5%. The agent
sees only the base response. We test the same submitted program or the same
sequence of engineering changes on both inputs. There is no second budget or
model call for this check.

## What changed after the first pilot

Two of the three Python reservoir sessions returned an extra column of time
coordinates on their first attempt. Our instruction said “time first.” In each
case the seven pressure columns were exactly the same as on the accepted retry,
on both grids and on both sets of inputs. The recorded errors and all 18 original
pilot outcomes stand. This is an interface cost even when the physics is sound.

[Amendment 68](../prereg/AMENDMENTS.md) specifies the reservoir return shape in
the Python instructions. Each of n+1 rows represents a sample at day i times the
duration divided by n. The seven columns contain cell pressures. Do not include
time as an eighth column. The other environments never request an array.
All physical information, initial readings, scoring rules, numerical limits,
assignments and the 36 main problems remain unchanged.

The first six pilot systems and their screens remain the first 18 sessions
of the same cumulative journal. Check their saved requests, responses, cost
and independent execution review before sending any new call. Rehearse and
repeat the pilot on six disjoint systems drawn from the next public index
in each stratum. Review each round separately. The forecast uses all 36 pilot
sessions, including retries. Both rounds are excluded from main comparisons.

Report any rejected programs in which dropping a redundant, evenly spaced
time coordinate leaves a physically valid result on **both** inputs. Check
all times on both grids within 1e-15 relative and absolute tolerance. Compare
the data to the next attempt exactly if available. This diagnostic is
retrospective for the first pilot and prespecified thereafter. It fixes no
output, adds no credit, and supplies no feedback to participants.

## What counts as evidence

All numerical methods produce two histories, each with n+1 equally spaced samples
from zero through the reported end time. The lab resamples the engineering solver
onto the same output grids used by Python. It applies the same measurement and
grading functions to all three arms. It requires a zero initial state within
1e-7 and evaluates only the sampled path. Accuracy between nodes is outside this
claim. Both derived quantities must be within 1% of the independent value and
agree within 0.5% of the finer reading. The displayed measurements have eight
significant digits.

* **Slab.** Apply a rectangular flux pulse to the front of an otherwise insulated
  homogeneous slab. For 128 and 256 output intervals, check every sampled rear
  temperature against the finite-pulse solution. Allow absolute error 0.01 of
  the final rise. Infer the half-rise by linear interpolation at half of the
  sampled maximum. The participant chooses a physical end after the pulse up
  to four diffusion times. Check that the exact solution's window would bias
  timing by at most 1%. A Fourier series supplies the reference. Reflected
  sources and a separate scalar root solve verify it independently.
* **Reservoir.** Seven closed cells start at zero relative pressure. Production
  comes entirely from cell 7 and injection enters cell 1. Require the specified
  final day, 64 and 128 output intervals, seven pressures per sample and
  accuracy to 1% of producer drawdown throughout. Integrate face volumes by
  trapezoidal quadrature. Require cumulative imbalance within 1% of production
  in each cell and 0.25% in the field. Compare storage-normalized eigenmodes
  against a separate augmented matrix exponential. These are sampled-history
  tests. Earlier experiments also had access to internal solver steps.

The only model output is a constrained decision. Each session allows at most
three messages, 4,096 output tokens each, and two replacements. A replacement
requires a valid calculation. An error consumes a turn and is shown to the
participant. Only the latest successful calculation is eligible, and the last
attempt must have succeeded. There is no search through earlier numbers to find
a matching answer. The participant must cite the call, copy the primary value
exactly and provide the correct consistent yes-or-no verdict.

**Primary success** requires that verdict, citation, the physical checks on the
visible input and the same computation passing the undisclosed input checks.
A Python program that memorizes the supplied answer should fail the last condition.
This test establishes reproducibility and limited transfer, never the model's
private reasoning. A separately reported base-only outcome shows the impact
of the transfer requirement.

Record incorrect verdicts, missing decisions, correct verdicts with inadequate
evidence, first successful interventions, recovery among faulty handoffs, loss
of sound evidence, failed programs, model tokens and estimated API cost.
An extra intervention on already adequate evidence is counted as unnecessary
work. It does not by itself disqualify the decision. That convention does not
price the possible value of independent validation. We report API cost and
computational actions separately. Local compute and human time are outside
the dollar comparison.

## Statistics and reproducibility

Each completed physical system contributes one paired difference to each
contrast. Report wins, losses, ties, success-rate differences and two-sided
exact sign tests on discordant systems. Give exact conditional binomial 95%
intervals and apply Holm's step-down procedure to the two p-values at 0.05.
Use p=1 for an all-tie contrast. A high p-value leaves the comparison inconclusive.
Do not exclude failures or infer effects from partial data. Treat the secondary
measures, domain differences, advice content and scripted strategies descriptively.

The registered fixture uses fixed functions reviewed as source. It never runs
returned code. Live code executes only in a verified, disposable Docker image
pinned by its ID with no network or host mounts. The base digest and dependency
versions are in [Dockerfile](Dockerfile). The container uses uid 10001, no
capabilities, a read-only root, temporary storage, 1 GiB RAM, one CPU and 64
processes. The program allowance is 20 CPU seconds and 35 wall seconds with
bounded output. Each input uses a clean container. Read the [execution boundary
and limitations](../followup/container.py) before using an external participant.
There is no host fallback.

A program defines `solve(x, n)` and returns `(end, values)`. The same source runs
on the two different input dictionaries in fresh containers. A further isolated
replay must reproduce all captured numerical outputs before main enrollment
and before inference. A failed program must reproduce its failure status.
We bind programs, inputs, image and outputs to the reviewed journal. Read-only
reports never execute participant code. The repeat command does so inside the
designated image and is separate from reporting.

Run at the repository root with the project's dependencies and `PYTHONPATH=src:.`.

```sh
python -m pytest environments
python -m investigations verify 2
python -m investigations rehearse 2 --all-cases
python -m environments.controls main
```

The last command is a behavioral calibration using fixed strategies. All four
numerical settings including both changes, plus an independently programmed
reference, are checked for every visible and perturbed problem. The offline
rehearsal exercises request serialization, the spending boundary, program
receipts, grading, checkpoint restart and matched analysis without a network.

```sh
python -m environments.controls docker
python -m environments.review repeat pilot
python -m environments.review report pilot
python -m environments.review repeat main
python -m environments.review report main
```

The last four commands require the designated live records for their respective
stages. Only the first and the two repeat commands run local isolated jobs.
To enroll a stage use the [structured procedure](../investigations/README.md)
with study ID `2`. The pilot limit is USD 5. The cumulative limit is USD 9.70,
including both pilot rounds and retries. The planning allowance scales the pilot's observed
mix to 108 sessions with 10% contingency and the largest observed reservation.
An estimate can be wrong. A cap stop leaves a descriptive record.
