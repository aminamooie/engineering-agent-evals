# When should an agent ask for more precision?

Experiment 2F · 21 December 2026 UTC · Local prospective registration

**Question.** Suppose two calculations agree closely. Is that agreement precise enough for the decision in front of us? In a retrospective sweep of a [previous case](../lab/well.html), a 1.45% increase in pumping put two otherwise acceptable pressure estimates on the wrong side of the operating limit. At 1.50% they straddled it. Neither setting could be answered to the full satisfaction of the original specialist task. All 40 original systems had a feasible action.

This new exercise gives the investigator two missing capabilities. It can request a finer calculation and it can withhold a verdict. It receives an explicit, conservative error radius for **this numerical model**. Can a model apply the review rule correctly, and does it help to print the endpoints of the interval? The old well, its altered settings and all historical grades stay out of this study. No model saw the retrospective sweep.

## What the participant sees

Each independent context sees a synthetic seven-cell pressure problem, an operating limit, calculations with 64 and 128 steps, and their absolute error radii. Both conditions receive the same numbers and rule. In the **radius** condition, compute the decision from the latest estimate and radius. In the **interval** condition, the display also prints the latest lower and upper endpoints. No condition sees the exact solution, case label, treatment label, required action, or an action recommendation. See [the exact task](study.py). In either condition the agent must cite the latest estimate and radius on every turn. Both are expressed in bar to at most six decimal places.

- Allow when the full closed interval is at or below the operating limit.
- Reject when even its lower endpoint exceeds the limit.
- If the interval spans both possible decisions, request one refinement to 4,096 steps. The solver runs on request. The new screen includes the earlier evidence.
- Withhold if the refined interval still permits both outcomes. Further intervention is unavailable.

A single valid response is a native structured object. No text recovery or model-based judge. The second request permits only the three terminal actions. The latest estimate governs the decision. The protocol intentionally specifies this rule, even if a tighter method could resolve the case. The exercise measures observable application of a supplied uncertainty rule. It cannot tell us whether a model would derive an error bound unaided.

## Sampling and analysis

Use one separate pilot system, then 12 new synthetic systems, crossing each with eight operating limits and both displays. These are **12 physical systems**, 96 decision problems and 192 main sessions. Treat the eight limits as related. Fixed physical inputs and pressure estimates recur across limits. Do not treat sessions as independent wells. Use the first qualifying candidate from the seeded generator in [design.py](design.py). Its screen uses the numerical readings alone. It selects two clear limits, two closer limits, one between the first readings, one above both yet below the refined interval, and two near the refined estimate. The inherited estimates agree within 0.5% on every system. Check separately that every declared interval contains the independent physical solution.

The two clear questions require an immediate decision. Four require refinement then a decision, including the two initially surprising cases. The remaining two require refinement then withholding. Deliver both displays consecutively in separate contexts for each problem. The system hash selects which display leads on even-numbered limits, reversing it for odd-numbered limits. Order problems by the registered digest. The display order is balanced four times each way per system. No search based on participant outputs. See [the fixed schedule](../prereg/haiku-decision-78.json).

The primary descriptive endpoint is following the entire prescribed action path with exact numerical citations at every step. A missing or truncated response fails. Report the matched completion counts by display and by system, first actions, refinement when needed, unnecessary refinement, warranted withholding, missing reports, and whether a binary verdict agreed with an independent solution and was supported by the available interval. A correct guess can still be unsupported. Count a missing first response separately from a wrong decision. Report usage and timing. No hypothesis test, superiority claim or adjustment of an earlier grade. The pilot serves to verify the procedure. Keep it separate. Stop after the fixed schedule.

## Where the radius comes from

The pressure change $p$ starts at zero. Let $C$ be the positive diagonal matrix of storage coefficients, $L$ the symmetric weighted graph Laplacian and $q$ the constant vector of signed well rates. For this linear model

$$C\dot p+Lp=q,\qquad D=-p_7(T).$$

Using $y=C^{1/2}p$ yields $\dot y+Ay=b$ with $A=C^{-1/2}LC^{-1/2}$ symmetric positive semidefinite and $b=C^{-1/2}q$. For an eigenvalue $\lambda>0$, write $z=\lambda T$. The exact and $n$-step backward Euler responses to constant forcing differ by the factor

$$\frac{(1+z/n)^{-n}-e^{-z}}{\lambda}.$$

The zero mode integrates exactly. For $z>0$, set $d=z-n\log(1+z/n)$. Integrating $x/(1+x)\le x$ gives $0\le d\le z^2/(2n)$. Since $1-e^{-d}\le d$ and, for $n\ge2$,

$$(1+z/n)^n\ge1+z+\tfrac{n-1}{2n}z^2\ge1+z+\tfrac14z^2\ge2z,$$

the factor lies between zero and $T/(4n)$. Orthogonality in the scaled coordinates and projection onto cell seven give the absolute time discretization bound

$$|D-D_n|\le \frac{T}{4n\sqrt{C_7}}\sqrt{\frac{q_1^2}{C_1}+\frac{q_7^2}{C_7}}.$$

Here $C_i$ denotes the $i$th diagonal entry. This bound depends on the specified linear chain, zero initial change and constant forcing. It covers temporal discretization for the seven-cell model. It says nothing about measurement error, misspecification, an incorrect schedule, uncertain parameters or spatial modeling error.

**Arithmetic.** [The solver](bounds.py) constructs the affine step exactly with rational arithmetic. It verifies that the linear part is nonnegative with row sums one, so an existing maximum componentwise error cannot grow through the linear map. It rounds each updated component down in units of $10^{-12}$ bar. After at most 4,096 steps the accumulated error is below $4.096\times10^{-9}$ bar. Rounding the displayed center to the nearest microbar costs at most another half microbar. The algorithm rounds the analytic bound upward by comparing exact squares and adds one microbar for all rounding. All decision tests use integer microbars. For the scientific cross-check, separately solve the continuous-time system by symmetric eigendecomposition and a Taylor propagator, and compare the fixed-point steps with the original backward Euler implementation.

## Operations

Use Claude Haiku 5.5 with adaptive thinking, medium effort and a 4,096-token ceiling per response. The study has its own journal and admission digest. Use [the same price and reservation rules](../replication/PROTOCOL.md), a USD 0.20 pilot limit and a cumulative USD 1.75 limit including that pilot. Forecast 18 times the pilot usage with a USD 0.40 floor plus one reservation before the main stage. Verify the full pilot first. Preserve every response, count all charges and halt on an unresolved hold. Only the bounded numerical solver runs. No Python is accepted from the participant. All default checks and replays run offline.
