"""Different mathematics should reject a misleading answer even if the original grade is copied."""

import json
from copy import deepcopy

import numpy as np
import pytest

from .reference_check import HERE, back, check_problem, main


def test_independent_reference_reproduces_the_full_exercise(capsys):
    main()
    text = capsys.readouterr().out
    assert text.count("288 calculations and 48 first choices match") == 2
    assert "288 action outcomes" in text


def test_heat_reference_declares_its_applicability():
    with pytest.raises(ValueError, match="short-pulse"):
        back(np.array([0.1]), 0)
    with pytest.raises(ValueError, match="short-pulse"):
        back(np.array([2.2]), 0.0001)


def test_continuous_and_discrete_checks_reject_changed_values_or_decisions():
    data = json.loads((HERE / "judgment.html").read_text().split('<script type="application/json" id="dataset">')[1].split("</script>")[0])
    original = data["groups"]["flow0"][0]
    for target in ("truth", "primary", "steps", "book", "support", "best", "omission", "condition"):
        p = deepcopy(original)
        record = p["options"]["accept"]
        if target == "truth":
            p["truth"] *= 1.0001
        if target == "primary":
            record["primary"] = 0
        if target == "steps":
            record["readings"]["check"]["steps"] += 1
        if target == "book":
            record["readings"]["primary"]["face_volume_m3"][2] *= 1.1
        if target == "support":
            record["supported"] = True
        if target == "best":
            p["best"] = ["refine"]
        if target == "omission":
            p["options"].pop("refine")
        with pytest.raises(ValueError):
            check_problem(p, "misplaced" if target != "condition" else "clean")
    curve = deepcopy(data["groups"]["heat0"][0])
    curve["options"]["accept"]["readings"]["primary"]["largest_drop"] = 0
    with pytest.raises(ValueError, match="largest_drop"):
        check_problem(curve, "oscillation")
