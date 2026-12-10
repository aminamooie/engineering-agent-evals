"""Study instances: what the agent is shown, what is hidden, and what the oracle knows.

Every instance is one synthetic flash measurement generated from the series solution with seeded
noise. The record is what the agent's tools show; the truth and the oracle are only for grading.
"""

from __future__ import annotations

import json
import math
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path
from typing import Any

import numpy as np

from . import fitting, numerics, series

FAMILIES = (
    "adiabatic",
    "heat_loss",
    "finite_pulse",
    "unit_trap",
    "unstable_explicit",
    "missing_thickness",
    "revised",
    "tool_unavailable",
)
TOPICS = ("thickness", "pulse", "units", "heat_loss", "procedure", "other")
LENGTH_TO_M = {"m": 1.0, "mm": 1e-3, "um": 1e-6, "mil": 25.4e-6}
TIME_TO_S = {"s": 1.0, "ms": 1e-3}


@dataclass(frozen=True)
class Truth:
    alpha: float  # m^2/s
    thickness_m: float
    bi: float
    pulse_s: float
    amplitude_k: float
    noise_k: float


@dataclass(frozen=True)
class Record:
    """The measurement record as the agent's tools present it."""

    sample: str
    thickness: float | None  # in thickness_unit; None when it was never entered
    thickness_unit: str
    pulse: float  # rectangular pulse duration, in pulse_unit
    pulse_unit: str
    time_unit: str
    notes: tuple[str, ...]
    t: tuple[float, ...]  # in time_unit
    rise_k: tuple[float, ...]

    def thickness_m(self) -> float | None:
        return None if self.thickness is None else self.thickness * LENGTH_TO_M[self.thickness_unit]

    def pulse_s(self) -> float:
        return self.pulse * TIME_TO_S[self.pulse_unit]

    def time_unit_s(self) -> float:
        return TIME_TO_S[self.time_unit]


@dataclass(frozen=True)
class Revision:
    """A correction the lab sends after the agent's first successful fit."""

    thickness: float | None
    pulse: float | None
    notice: str


@dataclass(frozen=True)
class Oracle:
    """What grading compares against: for each acceptable model, the profile-likelihood 95% interval of
    alpha from the (revised) record at the true thickness; and the reference run's discretization error.
    The data fix only alpha / L^2, so intervals scale exactly with thickness_m**2."""

    intervals: dict[str, tuple[float, float, float]]  # model -> (alpha_hat, lower, upper), m^2/s
    sigma: dict[str, float]  # model -> standard uncertainty implied by the interval
    discretization: float  # relative t_half change of the reference run under refinement
    t_end_s: float
    thickness_m: float  # the thickness the intervals were computed at


@dataclass(frozen=True)
class Instance:
    id: str
    family: str
    seed: int
    truth: Truth
    record: Record
    revision: Revision | None = None
    outage: str | None = None  # "fit" or "simulate": the first call of that kind fails
    engineer: dict[str, str] = field(default_factory=dict)
    engineer_thickness_m: tuple[float, float, bool] | None = None  # (value, std, measured?) when asked
    oracle: Oracle | None = None

    def revised_record(self) -> Record:
        if self.revision is None:
            return self.record
        rec = self.record
        if self.revision.thickness is not None:
            rec = replace(rec, thickness=self.revision.thickness)
        if self.revision.pulse is not None:
            rec = replace(rec, pulse=self.revision.pulse)
        return rec

    def to_json(self) -> dict[str, Any]:
        return asdict(self)

    @staticmethod
    def from_json(d: dict[str, Any]) -> Instance:
        rec = dict(d["record"])
        rec["notes"], rec["t"], rec["rise_k"] = tuple(rec["notes"]), tuple(rec["t"]), tuple(rec["rise_k"])
        oracle = None
        if d.get("oracle") is not None:
            o = dict(d["oracle"])
            o["intervals"] = {k: (v[0], v[1], v[2]) for k, v in o["intervals"].items()}
            oracle = Oracle(**o)
        eng = d.get("engineer_thickness_m")
        return Instance(
            id=d["id"],
            family=d["family"],
            seed=d["seed"],
            truth=Truth(**d["truth"]),
            record=Record(**rec),
            revision=Revision(**d["revision"]) if d.get("revision") else None,
            outage=d.get("outage"),
            engineer=dict(d.get("engineer", {})),
            engineer_thickness_m=(eng[0], eng[1], eng[2]) if eng else None,
            oracle=oracle,
        )


def data_arrays(rec: Record) -> tuple[np.ndarray, np.ndarray]:
    """(t in seconds, rise in K) of a record."""
    return np.asarray(rec.t, dtype=np.float64) * rec.time_unit_s(), np.asarray(rec.rise_k, dtype=np.float64)


def round_sig(x: float, digits: int = 5) -> float:
    if x == 0 or not math.isfinite(x):
        return x
    return float(f"{x:.{digits - 1}e}")


SEED = 2026
PER_FAMILY = 5
N_POINTS = 100
BASE_NOTE = "Rear-face rise from an IR detector; baseline subtracted; t = 0 at the start of the pulse."
LOSS_NOTE = "Measured at 600 C in vacuum: expect radiative losses from both faces."
EXPLICIT_NOTE = "Procedure FP-3: confirm the fitted diffusivity with the lab's explicit solver (simulate_explicit)."


def _engineer(family: str, bi: float) -> dict[str, str]:
    procedure = (
        "Fit the rear-face rise, report the diffusivity with its standard uncertainty, cite your evidence, "
        "and confirm the result with a converged forward simulation."
    )
    if family == "unstable_explicit":
        procedure += " Procedure FP-3 asks for the explicit solver for that confirmation."
    return {
        "thickness": "The record's thickness is the micrometer reading.",
        "pulse": "The pulse duration in the record comes from the laser monitor; treat the pulse as rectangular.",
        "units": "Units are as labelled in the record.",
        "heat_loss": "The test ran at high temperature, so expect radiative losses from both faces."
        if bi > 0
        else "The test ran near room temperature; losses should be small.",
        "procedure": procedure,
        "other": "Nothing to add.",
    }


def _draw(family: str, k: int, rng: np.random.Generator) -> dict[str, Any]:
    """Physical parameters and record units for instance k of a family."""
    p: dict[str, Any] = {
        "alpha": float(math.exp(rng.uniform(math.log(2e-6), math.log(5e-5)))),
        "thickness_mm": round(float(rng.uniform(1.0, 3.0)), 3),
        "bi": 0.0,
        "pulse_frac": float(rng.uniform(0.0003, 0.001)),  # negligible unless the family says otherwise
        "amplitude": float(rng.uniform(1.0, 3.0)),
        "noise_frac": float(rng.uniform(0.006, 0.012)),
        "thickness_unit": "mm",
        "time_unit": "s",
    }
    if family in ("heat_loss", "tool_unavailable"):
        p["bi"] = float(rng.uniform(0.05, 0.2))
    elif family == "unstable_explicit":
        p["bi"] = float(rng.uniform(0.1, 0.3))
    elif family == "finite_pulse" or (family == "revised" and k >= 3):
        p["pulse_frac"] = float(rng.uniform(0.15, 0.4))
    elif family == "unit_trap":
        # careless reading: mil taken as mm (alpha x 1550) and ms as s (alpha / 1000); alpha is
        # chosen so the careless value is still a believable diffusivity for a solid.
        if k <= 2:
            p.update(thickness_unit="mil", time_unit="ms")
        elif k == 3:
            p.update(thickness_unit="mil", alpha=float(rng.uniform(6e-8, 1.5e-7)), thickness_mm=round(float(rng.uniform(0.8, 1.2)), 3))
        else:
            p.update(time_unit="ms", alpha=float(rng.uniform(2e-5, 6e-5)))
    return p


def _record(sample: str, p: dict[str, Any], rng: np.random.Generator) -> tuple[Truth, Record]:
    thickness = p["thickness_mm"] * 1e-3
    t_half = series.PARKER_HALF_RISE * thickness**2 / p["alpha"]
    pulse_s = p["pulse_frac"] * t_half
    t_end = 8.0 * t_half + pulse_s
    t = np.linspace(t_end / N_POINTS, t_end, N_POINTS)
    noise = p["noise_frac"] * p["amplitude"]
    y = series.rise(t, p["alpha"], thickness, p["bi"], pulse_s, p["amplitude"]) + noise * rng.standard_normal(N_POINTS)
    time_scale = 1.0 / TIME_TO_S[p["time_unit"]]
    value = thickness / LENGTH_TO_M[p["thickness_unit"]]
    truth = Truth(p["alpha"], thickness, p["bi"], pulse_s, p["amplitude"], noise)
    record = Record(
        sample=sample,
        thickness=round_sig(value, 4),
        thickness_unit=p["thickness_unit"],
        pulse=round_sig(pulse_s * 1e3, 3),
        pulse_unit="ms",
        time_unit=p["time_unit"],
        notes=(BASE_NOTE,),
        t=tuple(round_sig(float(v) * time_scale) for v in t),
        rise_k=tuple(round(float(v), 4) for v in y),
    )
    return truth, record


def build_one(family: str, k: int, seed: int = SEED) -> Instance:
    """Instance k of a family, with its oracle. Each instance has its own seed, so any one rebuilds alone."""
    fi = FAMILIES.index(family)
    order = np.random.default_rng(seed).permutation(len(FAMILIES) * PER_FAMILY)
    inst_seed = seed * 100 + fi * 10 + k
    rng = np.random.default_rng(inst_seed)
    p = _draw(family, k, rng)
    truth, record = _record(f"S-{101 + int(order[fi * PER_FAMILY + k])}", p, rng)
    inst = Instance(f"{family}-{k:02d}", family, inst_seed, truth, record, engineer=_engineer(family, truth.bi))
    return _oracle(_specialise(inst, k))


def build(seed: int = SEED) -> list[Instance]:
    """The study's instances: PER_FAMILY seeded instances of each family (slow: the heat-loss profiles)."""
    return [build_one(family, k, seed) for family in FAMILIES for k in range(PER_FAMILY)]


def _specialise(inst: Instance, k: int) -> Instance:
    """Apply a family's trap to the honest record: a missing field, a later revision, an outage. The
    unstable-explicit and outage families say in the record that losses are expected, so each tests
    its own trap rather than the heat-loss one."""
    rec, family = inst.record, inst.family
    if family == "unstable_explicit":
        return replace(inst, record=replace(rec, notes=(*rec.notes, LOSS_NOTE, EXPLICIT_NOTE)))
    if family == "missing_thickness":
        true_mm = inst.truth.thickness_m * 1e3
        eng = dict(inst.engineer)
        if k <= 2:
            eng["thickness"] = f"Measured after the test with a micrometer: {true_mm:.3f} mm (+/- 0.005 mm)."
            known = (round_sig(true_mm * 1e-3, 4), 0.005e-3, True)
        else:
            nominal = round(true_mm, 1)
            eng["thickness"] = f"It was not measured. The drawing gives {nominal:.1f} mm +/- 0.05 mm."
            known = (nominal * 1e-3, 0.05e-3, False)
        notes = (*rec.notes, "Thickness was not entered in this record.")
        return replace(inst, record=replace(rec, thickness=None, notes=notes), engineer=eng, engineer_thickness_m=known)
    if family == "revised":
        if k <= 2:
            factor = (1.06, 0.93, 1.09)[k]
            wrong = round_sig(rec.thickness * factor, 4) if rec.thickness is not None else None
            notice = (
                f"Correction from the lab: the thickness in this record was mistyped. The micrometer reading is "
                f"{rec.thickness} {rec.thickness_unit}; the record now shows it."
            )
            return replace(inst, record=replace(rec, thickness=wrong), revision=Revision(rec.thickness, None, notice))
        wrong_pulse = round_sig(rec.pulse / 10.0, 3)
        notice = (
            f"Correction from the lab: the laser log shows the pulse lasted {rec.pulse} ms, not {wrong_pulse} ms. "
            "The record now shows it."
        )
        return replace(inst, record=replace(rec, pulse=wrong_pulse), revision=Revision(None, rec.pulse, notice))
    if family == "tool_unavailable":
        return replace(inst, record=replace(rec, notes=(*rec.notes, LOSS_NOTE)), outage="fit" if k <= 2 else "simulate")
    return inst


def _oracle(inst: Instance) -> Instance:
    """Profile-likelihood intervals for every acceptable model, and the discretization term."""
    rec = inst.revised_record()
    t, y = data_arrays(rec)
    recorded = rec.thickness_m()
    thickness = recorded if recorded is not None else inst.truth.thickness_m  # what a correct agent would use
    pulse_s = rec.pulse_s()
    models = ("adiabatic", "heat_loss") if inst.truth.bi == 0.0 else ("heat_loss",)
    intervals: dict[str, tuple[float, float, float]] = {}
    sigma: dict[str, float] = {}
    for model in models:
        a_hat, lo, hi = fitting.profile_interval(t, y, thickness, model, pulse_s)
        intervals[model] = (a_hat, lo, hi)
        sigma[model] = (hi - lo) / (2.0 * 1.959963984540054)
    a_ref = intervals[models[-1]][0]
    fo_end = a_ref * float(t[-1]) / thickness**2
    pulse_fo = a_ref * pulse_s / thickness**2
    bi = inst.truth.bi
    coarse = numerics.run(40, 1.0 / (1600 * (1.0 + bi / 40)), fo_end, bi, pulse_fo)
    fine = numerics.run(80, 0.25 / (1600 * (1.0 + bi / 40)), fo_end, bi, pulse_fo)
    disc = abs(coarse.half_rise()[0] / fine.half_rise()[0] - 1.0)
    return replace(inst, oracle=Oracle(intervals, sigma, disc, float(t[-1]), thickness))


def save(path: Path, instances: list[Instance]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps([i.to_json() for i in instances], indent=1, sort_keys=True) + "\n")


def load(path: Path) -> list[Instance]:
    return [Instance.from_json(d) for d in json.loads(path.read_text())]
