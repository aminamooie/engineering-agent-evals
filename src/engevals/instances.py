"""Study instances: what the agent is shown, what is hidden, and what the oracle knows.

Every instance is one synthetic flash measurement generated from the series solution with seeded
noise. The record is what the agent's tools show; the truth and the oracle are only for grading.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field, replace
from typing import Any

import numpy as np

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
    """What grading compares against. Intervals are profile-likelihood 95% intervals widened by the
    discretization term; a model is acceptable when its interval is listed."""

    intervals: dict[str, tuple[float, float, float]]  # model -> (alpha_hat, lower, upper), m^2/s
    sigma: dict[str, float]  # model -> standard uncertainty implied by the interval
    discretization: float  # relative t_half change of the reference run under refinement
    t_end_s: float
    identifiable: float  # alpha / L^2 (1/s), what the data fix without the thickness
    careless_alpha: float  # what the careless path reports, for the "fails quietly" tests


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
