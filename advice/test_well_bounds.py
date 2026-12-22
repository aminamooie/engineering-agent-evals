"""Verify the exploratory bridge between R2.2 and the later uncertainty exercise."""

import csv
import io
import json
from collections import Counter
from fractions import Fraction as F
from math import sqrt

import numpy as np
import pytest
from decision import bounds
from lab import rates

from . import well_bounds as w
from .certificate import Band


def test_all_306_grid_solutions_against_the_unscaled_equations():
    table, js = w.build()
    assert table == (w.HERE / "well-bounds.csv").read_text()
    assert js == (w.HERE / "well-bounds.js").read_text()
    browser = json.loads(js.removeprefix("window.wellBounds = ").removesuffix(";\n"))
    assert len(browser) == 51
    rows = list(csv.DictReader(io.StringIO(table)))
    reference = list(csv.DictReader(io.StringIO((w.HERE / "reference.csv").read_text())))[:51]
    assert len(rows) == 306
    _, x, limit = rates.inputs()
    c = np.asarray(x["storage_m3_per_bar"])
    t = x["days"]
    # Keep the original decimal parameters, build the continuous operator
    # from edge differences and take a power of the augmented affine map.
    gradient = np.diff(np.eye(7), axis=0)
    laplace = gradient.T @ np.diag(x["conductance_m3_per_day_bar"]) @ gradient
    wrong, pending = Counter(), Counter()
    for index, ref in enumerate(reference):
        q = np.zeros(7)
        q[0], q[6] = x["injection_m3_day"], -x["withdrawal_m3_day"] * (1 + index / 2000)
        for k, n in enumerate(w.STEPS):
            r = rows[6 * index + k]
            step = np.eye(8)
            transition = np.diag(c) + laplace * (t / n)
            step[:7, :7] = np.linalg.solve(transition, np.diag(c))
            step[:7, -1] = np.linalg.solve(transition, q * (t / n))
            direct = -np.linalg.matrix_power(step, n)[6, -1]
            radius = t / (4 * n * sqrt(c[-1])) * np.linalg.norm(q / np.sqrt(c))
            assert r["increase_pct"] == ref["setting"] and int(r["steps"]) == n
            assert r["reference_verdict"] == ref["reference"]
            center = int(r["estimate_microbar"])
            width = int(r["radius_microbar"])
            assert abs(direct * 1e6 - center) < 0.51
            assert width - 2 < radius * 1e6 <= width - 1
            assert int(r["lower_microbar"]) == center - width
            assert int(r["upper_microbar"]) == center + width
            assert r["point_verdict"] == ("allow" if center / 1e6 <= limit else "reject")
            if r["point_verdict"] != ref["reference"]:
                wrong[n] += 1
            choice = "allow" if center + width <= limit * 1e6 else "reject" if center - width > limit * 1e6 else "withhold"
            assert r["bounded_verdict"] == choice
            if choice == "withhold":
                pending[n] += 1
            else:
                assert choice == ref["reference"]
            assert browser[index][k] == dict(steps=n, estimate=center, radius=width, choice=choice)
    assert [wrong[n] for n in w.STEPS] == [2, 1, 0, 0, 0, 0]
    assert [pending[n] for n in w.STEPS] == [17, 8, 4, 2, 1, 1]


def test_each_stop_rule_pays_for_all_previous_attempts_and_keeps_its_deferral():
    source = (w.HERE / "well-bounds.csv").read_text()
    data = w.work(source)
    assert data == (w.HERE / "well-work.csv").read_text()
    rows = list(csv.DictReader(io.StringIO(data)))
    assert len(rows) == 153
    totals = {"double": (83, 27264), "jump": (68, 76160), "finest": (51, 208896)}
    for name, budget in totals.items():
        group = [r for r in rows if r["schedule"] == name]
        assert [r["increase_pct"] for r in group if r["decision"] == "withhold"] == ["1.40"]
        assert Counter(r["decision"] for r in group) == {"reject": 22, "allow": 28, "withhold": 1}
        assert (sum(int(r["solves"]) for r in group), sum(int(r["total_steps"]) for r in group)) == budget
        if name == "double":
            assert [(r["last_steps"], r["decision"]) for r in group[27:31]] == [
                ("1024", "allow"),
                ("4096", "withhold"),
                ("2048", "reject"),
                ("1024", "reject"),
            ]
    with pytest.raises(ValueError, match="incomplete"):
        w.work(source.splitlines()[0])
    with pytest.raises(ValueError, match="unmatched"):
        w.work(source.replace("0.00,128,", "0.00,127,", 1))
    with pytest.raises(ValueError, match="disagree"):
        w.work(source.replace("allow,allow,allow", "allow,reject,allow", 1))


def test_no_rounding_of_limit_and_no_reference_substitution():
    r = bounds.Reading(128, 12_000_000, 1_000_000)
    assert w.decide(r, F(13)) == "allow"
    assert w.decide(r, F("12.9999999")) == "withhold"
    assert w.decide(r, F("10.9999999")) == "reject"
    assert w.decide(r, F(11)) == "withhold"
    assert w.check(r, F(12), Band(F("11.01"), F("11.02"))) == "withhold"
    with pytest.raises(ValueError, match="outside"):
        w.check(r, F(12), Band(F(14), F(15)))
    with pytest.raises(ValueError, match="sweep"):
        w.normalize({}, 51)
    _, x, _ = rates.inputs()
    with pytest.raises(ValueError, match="positive"):
        w.normalize({**x, "days": 0}, 0)
