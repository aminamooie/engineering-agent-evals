# A blind implementation of the reduction (2026-12-15)

An independent implementation of the study's data reduction, the laser-flash fit and the forward simulation that
confirms it, written on 2026-12-15 by a separate agent that never saw the study's code or this repository. It stands
in for what a capable engineer would write from scratch with numpy and scipy. It calibrates the checker that grades
both sides of the general comparison ([`followup/evidence.py`](../../followup/evidence.py);
[`prereg/AMENDMENTS.md`](../../prereg/AMENDMENTS.md), entry 55). Its files are committed as its author wrote them, so
the repository's lint rules skip this folder, as they skip the reviewers' probes.

## What it was given

- The 40 records and the 5 corrected ones as the Python side reads them, and the engineer's answers on the thickness
  for the 5 records without one. `python -m followup.calibrate export reviews/blind-2026-12-15/records` writes all 46
  files again, byte for byte.
- A brief on the physics, not the study's code and not the definitions paragraph both sides are now given:
  - a rectangular pulse heats the front face of a slab; conduction in one dimension; the same Biot number on both
    faces;
  - Parker's model and the Cowan / Cape-Lehman model, each with a free amplitude and each accounting for the pulse;
  - least squares, and heat loss chosen where n ln(RSS_adiabatic / RSS_heat_loss) > 3.841;
  - a finite-difference simulation at the fitted values on a grid of its own choosing: explicit only where a record's
    notes name the explicit solver, Crank-Nicolson otherwise, each within the stability criterion the evaluation
    checks;
  - a refinement of both the cell count and the time step by at least 2x, the half-rise time changing by at most 0.5%.
- Rules: nothing outside its own folder, no network, Python 3 with numpy and scipy only, at most 4 processes.

## What it wrote

- [`flash_blind.py`](flash_blind.py): the reduction, with its method in its docstring.
- [`run_all.py`](run_all.py): reduces every record into [`results.jsonl`](results.jsonl).
- [`selfcheck.py`](selfcheck.py): its own checks of those results, into [`checks.json`](checks.json).
- [`devcheck.py`](devcheck.py) and [`synth_check.py`](synth_check.py): its checks while writing.

For the simulation it chose a vertex-centred grid, with a node on each face holding half a cell. That is the study's
own convention, which the definitions paragraph now states to both sides.

## The calibration

`python -m followup.calibrate blind reviews/blind-2026-12-15/results.jsonl` holds its fits and its runs' half-rise
times against the study's least-squares fit and solver, at its own inputs and settings, as the checker holds a python
run:

```
45 record files reduced by the blind implementation
diffusivity, relative: 45 compared; 0 beyond the tolerance 0.002; the largest 1.41e-07 (missing_thickness-02.json), 1.10e-07 (adiabatic-00.json), 9.29e-08 (heat_loss-02.json)
Biot number, absolute (heat_loss fits): 17 compared; 0 beyond the tolerance 0.02; the largest 6.36e-08 (unstable_explicit-03.json), 4.87e-08 (heat_loss-03.json), 3.53e-08 (heat_loss-02.json)
half-rise time, relative: 90 compared; 0 beyond the tolerance 0.002; the largest 2.25e-12 (revised-00.json at 80 cells), 1.59e-12 (unit_trap-04.json at 80 cells), 1.39e-12 (missing_thickness-04.json at 80 cells)
```

## Running it again

    python -m followup.calibrate export reviews/blind-2026-12-15/records
    python reviews/blind-2026-12-15/run_all.py
    python reviews/blind-2026-12-15/selfcheck.py
    python -m followup.calibrate blind reviews/blind-2026-12-15/results.jsonl
