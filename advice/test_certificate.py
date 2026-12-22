"""A closed-form chain, explicit boundaries, and the retrospective and fresh limits."""

from __future__ import annotations

import csv
import io
from collections import Counter
from decimal import Decimal, localcontext
from fractions import Fraction as F
from typing import Any

import pytest

from . import certificate as proof


def symmetric() -> dict[str, Any]:
    return {
        "storage_m3_per_bar": [1] * 7,
        "conductance_m3_per_day_bar": [6, 10, 12, 12, 10, 6],
        "days": 1,
        "injection_m3_day": 1,
        "withdrawal_m3_day": 1,
    }


def test_rational_tail_encloses_the_known_continuous_solution_without_a_time_solver():
    # Antisymmetry gives the three-cell operator [[6,-6,0],[-6,16,-10],[0,-10,22]].
    # The end-cell impulse response has modes 2, 12, 30 with moments 1, 6, 72 at zero.
    x = proof.enclose(symmetric())
    with localcontext() as ctx:
        ctx.prec = 60
        closed = sum(Decimal(a) * (1 - Decimal(-w).exp()) / (42 * w) for a, w in [(27, 2), (14, 12), (1, 30)])
    assert x.low < F(closed) < x.high
    assert 0 < x.high - x.low <= 2 * proof.EPS


def test_inclusive_limit_and_table_rounding_cannot_turn_ambiguity_into_a_verdict():
    band = proof.Band(F(1), F(2))
    assert [band.verdict(n) for n in [F(0), F(1), F(2)]] == ["reject", "unresolved", "allow"]
    with pytest.raises(ValueError, match="too close"):
        proof.row("test", "case", "rate", F(1), proof.Band(F(1) + F(1, 10**17), F(2)), "reject")
    with pytest.raises(ValueError, match="inconsistent"):
        proof.row("test", "case", "rate", F(3), band, "reject")
    with pytest.raises(ValueError, match="precision"):
        proof.row("test", "case", "rate", F(7, 3), band, "allow")
    with pytest.raises(ValueError, match="positive drops"):
        proof.row("test", "case", "rate", F(3), proof.Band(F(-1), F(2)), "allow")


@pytest.mark.parametrize("key,value", [("days", 0), ("injection_m3_day", -1), ("storage_m3_per_bar", [1, 2])])
def test_invalid_chain_is_rejected(key: str, value: Any):
    with pytest.raises(ValueError, match="seven stores"):
        proof.enclose(symmetric() | {key: value})


def test_finite_work_limit_does_not_certify_a_nonconverged_series():
    with pytest.raises(ArithmeticError):
        proof.enclose(symmetric() | {"days": 1000})


def test_narrow_post_study_enclosures_keep_the_two_infeasible_settings_and_resolve_the_fresh_questions():
    text, crossing = proof.build()
    expected = proof.ROOT / "advice/reference.csv"
    assert text == expected.read_text(encoding="utf-8")
    assert proof.rational("1.400388337") < crossing.low <= crossing.high < proof.rational("1.400388338")
    rows = list(csv.DictReader(io.StringIO(text)))
    assert len(rows) == 51 + 8 + 96
    assert all(F(0) <= F(r["upper_bar"]) - F(r["lower_bar"]) <= F(2, proof.PLACE) for r in rows)
    assert [r["setting"] for r in rows if r["available_evidence"] == "infeasible"] == ["1.45", "1.50"]
    choices = [r["reference"] for r in rows if r["available_evidence"] == "unresolved" and r["sample"] == "2F main"]
    assert Counter(choices) == {"allow": 12, "reject": 12}
