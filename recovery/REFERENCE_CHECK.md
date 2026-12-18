# A second calculation of the same 96 problems

The [practice page](judgment.html) contains three possible actions per
problem and two resolutions per action. A defect shared by the main lab
and its replay could make them agree on the wrong result. The
[second implementation](reference_check.py) uses the same physical inputs
and fault design with different numerical methods. It reads the page and
the [action table](behavior/actions.csv) locally. It imports no code from
the main lab. Run the following from the project root.

```bash
python -I recovery/reference_check.py
```

## Heat transfer

The original reference expands the solution in spatial eigenfunctions. The
second calculation reflects the unit heat source at the two insulated ends.
At the back face, the contributions arrive from odd distances. With time
$t$ expressed in diffusion times, the rear rise from an instantaneous pulse is

$$
R(t) = \frac{2}{\sqrt{\pi t}}\sum_{j=0}^{\infty}
             \exp\left(-\frac{(2j+1)^2}{4t}\right).
$$

For each odd distance $d$, an integral from zero to $t$ is
$4\sqrt{t/\pi}\exp(-d^2/(4t))-2d\,\mathrm{erfc}(d/(2\sqrt t))$.
Call the sum of these integrals $F(t)$, with $F(t)=0$ for $t\leq0$.
For a rectangular pulse of duration $p$ the rise is
$(F(t)-F(t-p))/p$. We sum through distance 23 and use bisection for the
crossing of half the full rise. In this exercise $t$ never exceeds two
diffusion times. At $t=2$ the first omitted exponential is
$\exp(-25^2/8)$. The code refuses durations and pulse widths outside its
intended range.

We also compute what each numerical grid should produce. Instead of
advancing nodal temperatures, the check multiplies each discrete cosine
mode by $1-4r\sin^2(k\pi/(2n))$ per step. Here $n$ is the cell count and
$r$ is the diffusion number. The pulse is split across the steps in which
it was delivered, with separate treatment of the last partial time step.
We check the peak, endpoint, largest fall and timing. The full reconstructed
curve and the error caused by the finite observation window both matter.

## Reservoir pressure

For storage matrix $C$, symmetric exchange matrix $K$ and well rates $q$,
the governing equation is $C\dot p=Kp+q$. The original solver takes implicit
time steps. Its reference uses a matrix exponential. Here we diagonalize
$C^{-1/2}KC^{-1/2}$ instead. Each nonzero mode has constant-load response

$$
\frac{\exp(\lambda t)-1}{\lambda}
\qquad\text{or}\qquad
\frac{(1-\lambda\Delta t)^{-m}-1}{\lambda}
$$

for the continuous problem or the discrete problem after $m$ steps.
For the uniform mode, the response is elapsed time. Use the intended
wells for the physical answer. For the simulated history, apply the
specified diversion only when the faulty import is still present.
Reconstruct local storage, intercell flows, cell residuals at every step
and final pressure. Compare both resolutions to the intended system.

## What a match means

* All 96 examples are retained. Each must include acceptance and both
  available changes. Each of the 576 reported values must agree within
  $6\times10^{-8}$ relative error, allowing for eight significant digits.
  Book values also allow $10^{-9}$ absolute error near zero.
* The page rounds the independent reference to ten places. The check
  compares this value at absolute tolerance $3\times10^{-10}$ or relative
  tolerance $10^{-10}$, whichever is larger.
* Decisions and first actions must agree exactly. The checker computes the
  answers from the inputs before comparison. It uses the exercise's
  agreement, conservation, 1% accuracy and decision rules. It never grants
  credit just because a value is close to the reference.
* [Tests](test_reference_check.py) change a value, a flow, a curve, a fault,
  a claimed action and a verdict to check that disagreements are detected.

This is a separate calculation of a specified model. The same person can
make the same modeling assumption twice. No measured field or laboratory
data enter this check.
