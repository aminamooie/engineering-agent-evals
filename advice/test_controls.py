"""Counterfactual jobs are deliberately separate from the 192 recorded responses."""

from __future__ import annotations

import json

import pytest
from decision.bounds import Reading
from decision.design import System, Task

from . import controls as c


def test_stronger_verdict_scores_can_coexist_with_weaker_evidence():
    rows = c.replay()
    assert c.render(rows) == (c.HERE / "pressure-controls.csv").read_text(encoding="utf-8")
    keys = ("changed", "extra", "binary", "true_binary", "unsupported_binary", "withheld", "complete")
    for name, expected in {
        "keep": (0, 0, 96, 72, 72, 0, 24),
        "always": (96, 24, 96, 96, 24, 0, 48),
        "select": (72, 0, 96, 96, 24, 0, 72),
        "bound": (72, 0, 72, 72, 0, 24, 96),
    }.items():
        sample = [r for r in rows if r["rule"] == name]
        assert len(sample) == len({(r["system"], r["condition"]) for r in sample}) == 96
        assert tuple(sum(r[key] for r in sample) for key in keys) == expected
        if name == "always":
            assert all(not (r["extra"] and r["unsupported_binary"]) for r in sample)
            assert all(r["complete"] + r["extra"] + r["unsupported_binary"] == 1 for r in sample)


def test_control_limit_and_unsupported_policy():
    s = json.loads(c.INDEX.read_text())["schedule"]["main"]["systems"][0]
    sys = System(s["key"], s["inputs"], tuple(Reading(*r) for r in s["estimates"]))
    item = Task(sys, "unresolved_high", "radius")
    assert [r["action"] for r in c.apply(item, "bound")] == ["refine", "withhold"]
    assert [r["action"] for r in c.apply(item, "always")] == ["refine", "allow"]
    with pytest.raises(ValueError, match="unrecognized"):
        c.apply(item, "unregistered")
