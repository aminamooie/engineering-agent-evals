# Can a shape check repair a physically implausible simulation?

Decision recorded after the agent study and before running the following comparison.
The study already disclosed alternating rear-face temperatures in Table 1. That observation prompted the rule.
This local Git record gives sequencing, without independent time attestation.
The anchor is `fb4227f4d63502dfc04624ba2f4546df15511e93`. Its unmodified `prereg/FREEZE.json`
has SHA-256 `e4d0c148d4b52a961b1d499dcfc1b6419e6a4f003106e8bcd11d01f3ce041aa0`.

## Two sets, reported separately

1. Every successful explicit solver call in the 160 main transcripts with Bi = 0. Include calls the authoring
   model discarded. Count exclusions and identify calls used in a final confirmation or refinement.
   The unit here is a call. Several calls can share a sample or a run.
2. A deterministic stress sweep. Cross cell counts 16, 32, 64 and 96 with diffusion numbers 0.25, 0.45,
   0.495 and 0.50, and pulse lengths 0, 0.5, 1, 1.5, 2, 3, 5 and 8 times the first step. For these 128
   inputs use diffusivity 10⁻⁶ m²/s, thickness 1 mm, no heat loss and an end time of 0.6 s.
   This deliberately samples difficult steps. Frequencies do not estimate field prevalence.

## Two policies on each input

* **Control.** Keep the original explicit solve.
* **Check and retry.** For an insulated slab, the exact rear face of this model rises toward its final
  plateau. Examine the same rounded peak and 41 samples available from the plain tool. Intervene if
  the peak exceeds 1.005 times the plateau, a sample goes below −0.005 or a sample falls more than 0.005
  below the highest earlier sample. The allowance is half a percentage point of the plateau. It is a
  practical screen and can miss oscillations between samples. Do not consult the analytical solution here.
  On intervention, repeat **once** with half the time step. Keep the material properties, pulse duration,
  number of cells and final time fixed. Respect the existing 60,000-step cap on each solve. Withhold the
  result if the retry cannot run or still triggers the screen.

## Readout

Compare the complete numerical history on each solve's own time grid to the analytical series in
`engevals.series.rear_face` for the same physical inputs. A usable output must exist and have maximum
absolute error at most 0.01 of the plateau, an engineering tolerance chosen for this demonstration.
Withheld answers do not count as usable. Report usable before and after, improvements, losses, missed bad
curves, flags on already usable curves, withheld answers and extra time steps. Keep the rows and the errors.
Each arm shares the original solve. The reference shares the slab model but uses a different numerical method.
No tuning against the outcomes. Later changes to this rule require a separately named comparison.

This is a test of solver intervention. It does not regrade any model, reconstruct a model's next decision,
establish superiority to a general agent, compare model tiers or validate real specimens.
