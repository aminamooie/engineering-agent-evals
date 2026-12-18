import csv
from pathlib import Path

import pytest

from .independent import System, verify
from .recount import validate

FRESH = Path(__file__).with_name("trend-fresh.csv")


def test_check_every_fresh_path():
    assert verify(FRESH) == dict(original=162, revised=162, trend=192, cases=192, grids=1536)
    for label, n in (("earlier", 24), ("fresh", 32)):
        validate("trend-" + label, ("original", "revised", "trend"), (n * 6, n, n * 48))


@pytest.mark.parametrize("field", ("offered", "available", "adequate", "numerical_estimate", "changes"))
def test_changed_policy_record_fails(tmp_path: Path, field: str):
    with FRESH.open(newline="") as f:
        rows = list(csv.DictReader(f))
    rows[0][field] = "999"
    table = tmp_path / "copy.csv"
    with table.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)
    with pytest.raises(ValueError, match=field):
        verify(table)


def test_unknown_rule_is_never_used():
    with pytest.raises(ValueError, match="unknown rule"):
        System.make(2).path("coarse", 0).advise("unknown")
