"""Check the exact-test lesson against counts obtained by a separate combinatorial method."""

import csv
import json
from collections import Counter
from math import comb

import pytest

from . import assignment as a


@pytest.mark.parametrize("code", a.FILES)
def test_tail_and_every_bin_from_the_case_tables(code: str):
    data = a.read(code)
    changes = [q - p + s - r for p, q, r, s in (g["scores"] for g in data["groups"])]
    n, m = sum(abs(x) == 1 for x in changes), sum(abs(x) == 2 for x in changes)
    mass: Counter[int] = Counter()
    for i in range(n + 1):
        for j in range(m + 1):
            mass[2 * i - n + 4 * j - 2 * m] += comb(n, i) * comb(m, j)
    assert data["mass"] == [[k, str(v)] for k, v in sorted(mass.items())]
    assert int(data["total"]) == sum(mass.values()) == 2 ** data["nonzero"]
    assert int(data["tail"]) == sum(v for k, v in mass.items() if abs(k) >= abs(sum(changes)))
    assert data["p"] == int(data["tail"]) / int(data["total"])
    if code == "2C":
        assert (data["nonzero"], data["total"], data["tail"], data["p"]) == (3, "8", "2", 0.25)
    packaged = (a.HERE / "assignment-data.js").read_text().split("window.assignmentData = ")[1].removesuffix(";\n")
    assert json.loads(packaged)[code] == data


def test_tied_scores_leave_no_evidence_against_null_or_opportunity_to_flip():
    with a.FILES["2C"].open() as f:
        rows = list(csv.DictReader(f))
    out = a.assignments("2C", [dict(r, complete="0") for r in rows])
    assert out["p"] == 1 and out["mass"] == [[0, "1"]]
    with pytest.raises(ValueError, match="allocation"):
        a.assignments("2C", [dict(r, slot="1") for r in rows])
    with pytest.raises(ValueError, match="initial sample"):
        a.assignments("2C", rows[1:])
    with pytest.raises(ValueError, match="binary grade"):
        a.assignments("2C", [dict(r, complete="2") for r in rows])
    with pytest.raises(ValueError, match="unknown experiment"):
        a.assignments("2F", rows)
