"""Check the one-change contract, comparability, physics and inferential unit."""

from __future__ import annotations

from collections import Counter
from itertools import product

import pytest
from environments import physics
from investigations.wire import parse, request

from engrecovery.contracts import Row
from engrecovery.session import canonical

from . import analysis, design, registration, study
from .design import ARMS, Session
from .timing import Clock, validate


def test_registry_and_independent_replay_of_every_possible_solver_intervention() -> None:
    assert len(registration.check()) == 64
    report = registration.verify()
    assert report["grid_pairs"] == 352 and report["max_deviation"] < 5e-8
    s = report["stages"]["main"]
    assert (s["within"], s["systems"], s["inherited_reversals"], s["lists"]) == (20, 40, 9, 32)


@pytest.mark.parametrize("stage,n", [("pilot", 16), ("main", 192)])
def test_every_arm_has_equal_positions_and_each_primary_pair_has_opposite_label_order(stage: str, n: int) -> None:
    jobs = design.schedule(stage)
    assert len(jobs) == len({j.key for j in jobs}) == n
    for r in {j.repeat for j in jobs}:
        x = [j for j in jobs if j.repeat == r]
        assert Counter((j.slot, j.arm) for j in x) == {(s, a): len(x) // 16 for s, a in product(range(1, 5), ARMS)}
    if stage == "main":
        for c in design.systems("main"):
            neighbor = next(k for k in design.systems("main") if k.stratum == c.stratum and k.index == c.index ^ 1)
            for a in ARMS:
                b = a.removesuffix("_advice") if a.endswith("_advice") else a + "_advice"
                assert design.order(c, 0).index(a) == design.order(neighbor, 0).index(b)


def test_handoff_never_discloses_internal_setups_or_treatment_labels() -> None:
    for c in design.systems("main"):
        data, m = study.inherited(c.key)
        hints = study.recommendations(c, data, m)
        for arm in ARMS:
            job = Session(c, 0, arm, 1)
            obs = study.observation(job, m, hints if arm.endswith("_advice") else [])
            assert obs["physical"] == physics.physical(c.domain, c.x)
            assert not {"diffusion_number", "steps", "diverted", "grade", "truth", "other", "index", "key"} & set(obs["physical"])
            assert obs["remaining"] == 1
            assert ("python" in obs["available"]) == arm.startswith("python")
            assert c.key not in canonical(obs)


def test_second_response_can_only_submit_even_if_another_repair_is_desirable() -> None:
    job = design.schedule("pilot")[0]
    _, m = study.inherited(job.system.key)
    second = study.observation(job, m, [], dict(method={"action": "example"}, measurement=m))
    assert not second["available"] and second["remaining"] == 0
    answer = parse(
        request(second), dict(stop="end_turn", text_blocks=1, text=canonical(dict(decision=dict(action="calculate", change="repeat"))))
    )
    assert answer == ({}, "invalid shape")


def test_truth_does_not_excuse_bad_support_unnecessary_work_or_wrong_citation() -> None:
    c = next(x for x in design.systems("pilot") if x.stratum == "steady")
    data, m = study.inherited(c.key)
    good = study.verify_paths(c, data, design.run_solver(c, "keep", True))
    choice = dict(action="submit", within_limit=m["primary"] <= c.limit, value=m["primary"], call=1)
    assert study.grade(c, good, good, choice, False)["complete"]
    wrong = study.grade(c, good, good, choice | dict(call=True), False)
    assert not wrong["answered"]
    off = study.grade(c, good, good, choice | dict(value=m["primary"] + 1e-11), False)
    assert off["correct"] and not off["complete"] and not off["exact"]
    transfer = study.grade(c, good, good | dict(hidden={"passed": False}), choice, False)
    assert transfer["unsupported_correct"] and transfer["transfer_lost"]
    repeated = study.grade(c, good, good, choice | dict(call=2), True)
    assert repeated["supported"] and not repeated["complete"] and repeated["extra"]


@pytest.mark.parametrize("code", ["", " \n", "a" * 24577, "\ud800"])
def test_bad_program_cannot_be_executed(code: str) -> None:
    assert not study.usable(code)


@pytest.mark.parametrize("d", [[], [1, -1, 0], [2, -1, 2, 1, 2], [1] * 6, [0] * 4, [-1, -1, -2, -2, 1, 0]])
def test_exact_randomization_tail_agrees_with_exhaustive_position_swaps(d: list[int]) -> None:
    distribution = [sum(a * b for a, b in zip(d, signs, strict=True)) for signs in product([-1, 1], repeat=len(d))]
    assert analysis.tail(d) == sum(abs(v) >= abs(sum(d)) for v in distribution) / len(distribution)


def test_all_ties_no_superiority_and_no_inference_from_incomplete_data() -> None:
    assert analysis.summarize("main", [], True)["inference"] is None
    by_arm = {
        a: [dict(case=c.key, grade={"complete": True}, index=c.index, stratum=c.stratum) for c in design.systems("main")] for a in ARMS
    }
    result = analysis.effects(by_arm)
    assert result["two_sided_p"] == 1 and result["nonzero_orientations"] == 0
    assert not any(m["passes_gate"] for m in result["by_workflow"].values())
    with pytest.raises(ValueError, match="misaligned"):
        analysis.contrast(by_arm["tools"], list(reversed(by_arm["python"])))


def test_randomization_unit_is_the_pair_of_systems_and_workflow() -> None:
    by_arm: dict[str, list[Row]] = {a: [] for a in ARMS}
    for c in design.systems("main"):
        for a in ARMS:
            gain = c.stratum == "small_gap" or c.stratum == "misallocated"
            by_arm[a].append(dict(case=c.key, index=c.index, stratum=c.stratum, grade={"complete": not gain or a != "tools"}))
    result = analysis.effects(by_arm)
    assert result["two_sided_p"] == 2 / 64 and result["nonzero_orientations"] == 6
    assert result["advice_difference_points"] == 15 and result["interaction_tools_minus_python_points"] == 30
    assert result["by_workflow"]["tools"]["holm_p"] == 4 / 64


def test_timing_requires_complete_disjoint_segments_and_checks_for_sleep() -> None:
    c = Clock()
    for k in ("count", "model"):
        with c.lap(k):
            pass
    c.delivered()
    t = c.stop()
    validate(t, 1, "submit", False, False)
    with pytest.raises(ValueError):
        validate(t | dict(wall_ns=t["wall_ns"] + 2_000_000_000), 1, "submit", False, False)
    with pytest.raises(ValueError):
        validate(t, 2, "submit", False, False)
    t["windows"]["model"][0] = t["decision_ns"] + 1
    with pytest.raises(ValueError):
        validate(t, 1, "submit", False, False)
    assert analysis.seconds(dict(timing={"resumed": True})) == {}
    assert analysis.seconds(dict(timing=t | dict(clock_flag=True))) == {}
