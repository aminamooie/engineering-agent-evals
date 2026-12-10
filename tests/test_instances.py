from __future__ import annotations

import dataclasses
import hashlib
import math
from collections import Counter
from pathlib import Path

import numpy as np
import pytest

from engevals import fitting, instances
from engevals.instances import FAMILIES, Instance

ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / "cases" / "flash-v1" / "cases.json"
BELIEVABLE = (1e-8, 1e-3)  # m^2/s: diffusivities of solids


@pytest.fixture(scope="module")
def cases() -> list[Instance]:
    return instances.load(CASES)


def test_the_case_set_matches_its_frozen_digest() -> None:
    want = (ROOT / "cases" / "flash-v1" / "SHA256").read_text().split()[0]
    assert hashlib.sha256(CASES.read_bytes()).hexdigest() == want


def test_eight_families_of_five_and_nothing_leaks_the_family(cases: list[Instance]) -> None:
    assert Counter(i.family for i in cases) == {f: instances.PER_FAMILY for f in FAMILIES}
    assert len({i.record.sample for i in cases}) == len(cases)
    shown = [" ".join([i.record.sample, *i.record.notes]).lower() for i in cases]
    assert not any(word in s for s in shown for f in FAMILIES for word in (f, f.replace("_", " ")))
    assert all(i.oracle is not None for i in cases)


def test_rebuilding_an_instance_reproduces_the_committed_one(cases: list[Instance]) -> None:
    committed = next(i for i in cases if i.id == "finite_pulse-02")
    rebuilt = instances.build_one("finite_pulse", 2)
    assert rebuilt.record == committed.record and rebuilt.truth == committed.truth
    assert rebuilt.oracle is not None and committed.oracle is not None
    for model, interval in committed.oracle.intervals.items():
        assert rebuilt.oracle.intervals[model] == pytest.approx(interval, rel=1e-9)
    roundtrip = Instance.from_json(committed.to_json())
    assert roundtrip == committed


def test_the_oracle_budget_covers_the_truth(cases: list[Instance]) -> None:
    """The 95% profile-likelihood intervals (plus discretization) should contain the true alpha about
    95% of the time; the truth is rescaled to the thickness the oracle used (the record's, to 4 digits)."""
    covered = 0
    for inst in cases:
        o = inst.oracle
        assert o is not None
        truth = inst.truth.alpha * (o.thickness_m / inst.truth.thickness_m) ** 2
        covered += any(lo - h * o.discretization <= truth <= hi + h * o.discretization for h, lo, hi in o.intervals.values())
    assert covered >= 35, covered


def _careless(inst: Instance) -> float:
    """The careless reading: every number taken as mm and s, no pulse, Parker's model, the first record."""
    rec = inst.record
    t, y = np.asarray(rec.t), np.asarray(rec.rise_k)
    thickness = (rec.thickness if rec.thickness is not None else 1.0) * 1e-3
    return fitting.fit(t, y, thickness, "adiabatic").alpha


@pytest.mark.parametrize("family", ["adiabatic", "heat_loss", "finite_pulse", "unit_trap", "revised"])
def test_value_traps_fail_quietly(cases: list[Instance], family: str) -> None:
    """The careless path gives a believable diffusivity; outside the budget in every trap family, inside it
    in the control."""
    for inst in (i for i in cases if i.family == family):
        o = inst.oracle
        assert o is not None
        alpha = _careless(inst)
        assert BELIEVABLE[0] <= alpha <= BELIEVABLE[1], (inst.id, alpha)
        hat, lo, hi = next(iter(o.intervals.values()))
        miss = abs(math.log(alpha / hat)) > 2 * max(hi / hat - 1, 1 - lo / hat)
        assert miss == (family != "adiabatic"), (inst.id, alpha / hat)


def test_events_and_missing_fields_are_where_the_families_say(cases: list[Instance]) -> None:
    for inst in cases:
        assert (inst.revision is not None) == (inst.family == "revised")
        assert (inst.outage is not None) == (inst.family == "tool_unavailable")
        assert (inst.record.thickness is None) == (inst.family == "missing_thickness")
        assert (inst.truth.bi > 0) == (inst.family in ("heat_loss", "unstable_explicit", "tool_unavailable"))
    revised = [dataclasses.replace(i.revised_record(), notes=()) != dataclasses.replace(i.record, notes=()) for i in cases]
    assert sum(revised) == instances.PER_FAMILY
