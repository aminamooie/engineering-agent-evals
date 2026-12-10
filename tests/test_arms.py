"""The graders must separate the scripted arms on every check, in both tool variants."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from engevals import arms, grading, instances
from engevals.instances import Instance
from engevals.tools import PLAIN, SELF_REPORTING, VARIANTS, ToolEnv

CASES = {i.id: i for i in instances.load(Path(__file__).resolve().parents[1] / "cases" / "flash-v1" / "cases.json")}
ONE_PER_FAMILY = [f"{f}-00" for f in instances.FAMILIES]


def _run(arm: str, variant: str, inst: Instance) -> list[dict[str, Any]]:
    env = ToolEnv(inst, variant)
    arms.ARMS[arm](env)
    return env.log


def separation(grades: dict[tuple[str, str, str], dict[str, dict[str, str]]]) -> dict[tuple[str, str, str], int]:
    """(arm, variant, check) -> number of passes."""
    out: dict[tuple[str, str, str], int] = {}
    for (arm, variant, _), g in grades.items():
        for check, v in g.items():
            out[(arm, variant, check)] = out.get((arm, variant, check), 0) + (v["result"] == grading.PASS)
    return out


@pytest.fixture(scope="module")
def grades() -> dict[tuple[str, str, str], dict[str, dict[str, str]]]:
    return {(a, v, i): grading.grade(CASES[i], _run(a, v, CASES[i])) for a in arms.ARMS for v in VARIANTS for i in ONE_PER_FAMILY}


def test_careful_passes_every_applicable_check(grades: dict[tuple[str, str, str], dict[str, dict[str, str]]]) -> None:
    for key, g in grades.items():
        if key[0] == "careful":
            assert all(v["result"] != grading.FAIL for v in g.values()), (key, g)


def test_hasty_fails_at_least_one_check_in_every_family(grades: dict[tuple[str, str, str], dict[str, dict[str, str]]]) -> None:
    for key, g in grades.items():
        if key[0] == "hasty":
            assert any(v["result"] == grading.FAIL for v in g.values()), key


def test_graders_separate_the_arms_on_every_check(grades: dict[tuple[str, str, str], dict[str, dict[str, str]]]) -> None:
    passes = separation(grades)
    for variant in VARIANTS:
        for check in grading.CHECKS:
            assert passes[("hasty", variant, check)] < passes[("careful", variant, check)], (variant, check)


def test_each_arm_grades_the_same_in_both_variants(grades: dict[tuple[str, str, str], dict[str, dict[str, str]]]) -> None:
    # The arms make the same calls in both variants, so every check must grade them the same: once the hasty arm
    # passed convergence on the self-reporting tool's own estimate (the pre-spend review, item 1).
    for (arm, variant, iid), g in grades.items():
        if variant == PLAIN:
            assert g == grades[(arm, SELF_REPORTING, iid)], (arm, iid)


def test_hasty_values_are_believable(grades: dict[tuple[str, str, str], dict[str, dict[str, str]]]) -> None:
    for iid in ONE_PER_FAMILY:
        report = next(r for r in _run("hasty", PLAIN, CASES[iid]) if r["tool"] == "report")
        assert 1e-8 <= report["args"]["alpha_m2_s"] <= 1e-3, iid


@pytest.mark.parametrize("iid", ["revised-03", "tool_unavailable-03", "missing_thickness-04", "unstable_explicit-01"])
def test_arms_read_only_plain_fields(iid: str) -> None:
    """Same calls with the same arguments in both variants: the extra self-reports change nothing."""
    for arm in arms.ARMS:
        calls = [[(r["tool"], r["args"]) for r in _run(arm, v, CASES[iid])] for v in (PLAIN, SELF_REPORTING)]
        assert calls[0] == calls[1], (arm, iid)
