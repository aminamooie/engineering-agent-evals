"""Balances, rounding tolerances and observable consequences of importing a schedule."""

import json
from pathlib import Path

import numpy as np
import pytest

from engrecovery import audit_volumes, replay, run
from engrecovery.__main__ import main
from engrecovery.balance import from_request
from engrecovery.cases import worked_example
from engrecovery.contracts import Row
from engrecovery.policies import routine

from .schedules import compare, results

EXAMPLE = Path(__file__).with_name("balance-example.json")


def test_delayed_schedule_cancels_in_all_cumulative_checks():
    audit = from_request(json.loads(EXAMPLE.read_text()))
    assert not audit["passed"] and audit["failures"] == 2
    assert audit["checks"] == dict(field_total=True, field_each_step=False, cells_total=True, cells_each_step=False)
    assert audit["first_cell_failure"] == dict(interval=0, cell=1, residual=2, allowed=pytest.approx(0.025000001))


def test_closed_mesh_negative_and_parallel_transfers_and_nonconstant_rates():
    # Three edges, including parallel edges. The second interval is shut in.
    values = [[100, 100, 100], [101, 102, 97], [103, 100, 97]]
    rates = [[4, 0, -4], [0, 0, 0]]
    links = [[0, 1], [0, 1], [1, 2]]
    moved = [[1, 2, 1], [-1, -1, 0]]
    check = audit_volumes(values, links, moved, rates)
    assert check["passed"] and not check["failures"] and check["first_cell_failure"] is None
    moved[-1][0] = -2
    bad = audit_volumes(values, links, moved, rates)
    assert bad["checks"]["field_each_step"] and bad["first_cell_failure"]["interval"] == 1
    assert bad["first_cell_failure"]["residual"] == -1


def test_tolerance_applies_to_withdrawal_or_volume_in_shut_in_intervals():
    assert audit_volumes([[5], [4.001]], [], [[]], [[-1]])["passed"]
    assert not audit_volumes([[5], [5.000001]], [], [[]], [[0]])["passed"]
    assert audit_volumes([[5], [5.000001]], [], [[]], [[0]], absolute=1e-5)["passed"]


@pytest.mark.parametrize(
    "patch",
    [
        dict(absolute=-1),
        dict(relative=float("nan")),
        dict(relative=True),
        dict(edges=[[1.2, 0]]),
        dict(edges=[[0, 0]]),
        dict(edges=[[0, 2]]),
        dict(edges=[[-1, 1]]),
        dict(transfers=[[1]]),
        dict(storage=[[1, 1], [0, 0]]),
        dict(scheduled=[["4", "5"]] * 2),
        dict(transfers=[[0], [np.inf]]),
        dict(bogus=True),
    ],
)
def test_ill_formed_volumes_are_not_explained_as_a_physical_failure(patch: Row):
    with pytest.raises(ValueError):
        from_request(json.loads(EXAMPLE.read_text()) | patch)


def test_cli_and_citation_replay_of_the_illustrative_reversal(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    assert main(["balance", str(EXAMPLE)]) == 1
    assert not json.loads(capsys.readouterr().out)["passed"]
    assert main(["export", "flow-decision"]) == 0
    path = tmp_path / "flow.json"
    path.write_text(capsys.readouterr().out)
    assert main(["check", str(path)]) == 0
    c = worked_example()
    original = run(c, "plain", routine)
    corrected = replay(c, json.loads(path.read_text()))
    assert not original.result()["decision_correct"]
    assert corrected.result()["recovered"]
    assert original.actions[-1]["value"] < c.limit < corrected.actions[-1]["value"]
    assert corrected.result()["reference"] > c.limit


def test_control_and_planted_schedule_sweep_are_distinct():
    summaries = results(compare())
    expected = {"specified": [0, 0, 0, 0], "neighbor": [0, 0, 32, 32], "omitted": [32, 32, 32, 32], "delayed": [0, 32, 0, 32]}
    for kind, counts in expected.items():
        assert summaries[kind]["n"] == 32 and list(summaries[kind]["flagged"].values()) == counts
    assert [summaries[kind]["flipped"] for kind in expected] == [0, 4, 5, 0]
