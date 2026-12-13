"""Numerical invariants and a second implementation of the tiny reference grids."""

import json
from pathlib import Path
from xml.etree import ElementTree

import numpy as np
import pytest

from checked_flash.guard import StepLimit, solve
from checked_flash.split import split_step

from .__main__ import check_files, diagram, main
from .compare import HERE, error
from .trial import summarize, transfer, trial

BASE = {"alpha_m2_s": 1e-6, "thickness_m": 0.001, "n_cells": 16, "t_end_s": 0.61234}


@pytest.mark.parametrize("n", [15, 16])
@pytest.mark.parametrize("width", [0.0, 0.3, 1.0, 1.5, 2.0, 5.0])
def test_dense_neumann_stencil_and_energy_agree_at_every_step(n, width):
    # Independent scalar update. Reflect the boundary and integrate the rectangular flux.
    dt = 0.5 / n**2
    pulse = dt * width
    s = split_step({**BASE, "n_cells": n, "pulse_s": pulse}, track_energy=True)
    t = s.run.fo
    assert np.all(np.diff(t) > 0) and t[-1] == pytest.approx(BASE["t_end_s"])
    assert s.run.energy is not None
    np.testing.assert_allclose(s.run.energy, np.minimum(t / pulse, 1) if pulse else np.ones(len(t)), atol=1e-12, rtol=1e-12)
    k = int(np.ceil(width))
    assert t[k] == pytest.approx(k * dt) and t[k + 1] == pytest.approx((k + 0.5) * dt)
    assert t[k + 2] == pytest.approx((k + 1) * dt)
    old = [0.0] * (n + 1)
    if pulse == 0:
        old[0] = 2 * n
    for j, h in enumerate(np.diff(t)):
        v = [u + (h * n**2) * (old[i - 1 if i else 1] - 2 * u + old[i + 1 if i < n else n - 1]) for i, u in enumerate(old)]
        if pulse:
            v[0] += 2 * n * max(0, min(t[j + 1], pulse) - t[j]) / pulse
        assert s.run.rear[j + 1] == pytest.approx(v[-1], abs=1e-10)
        old = v


def test_low_steps_match_original_bit_for_bit_and_the_original_input_is_untouched():
    a = {**BASE, "dt_s": 0.25 / 16**2}
    result = split_step(a)
    np.testing.assert_array_equal(result.run.rear, solve(a).run.rear)
    assert a == BASE | {"dt_s": 0.25 / 16**2}


def test_budget_and_source_exhaustion_are_visible():
    with pytest.raises(StepLimit, match="room"):
        split_step({**BASE, "n_cells": 100, "t_end_s": 3.0})
    with pytest.raises(StepLimit, match="interval"):
        split_step({**BASE, "pulse_s": BASE["t_end_s"] - 0.0001})
    with pytest.raises(ValueError, match="insulated"):
        split_step({**BASE, "bi": 0.1})


def test_split_and_uniform_halving_have_distinct_tradeoffs():
    new = list(transfer())
    assert len(new) == len({c.name for c in new}) == 96 and new == list(transfer())
    coarse = trial(new[3])
    assert coarse["split_usable"] == 0 and coarse["half_usable"] == 1
    rows = [trial(new[i]) for i in (0, 3)]
    tot = summarize(rows)
    assert tot["split"]["steps"] == tot["original"]["steps"] + 2
    assert tot["half"]["steps"] > tot["split"]["steps"]


def test_example_has_one_more_update_and_is_checked_at_the_midpoint():
    args = json.loads((HERE / "input.json").read_text())
    baseline = solve(args)
    split = split_step(args)
    assert split.steps == baseline.steps + 1 == 11767
    assert error(baseline) == pytest.approx(0.378208, abs=1e-6)
    assert error(split) < 0.00038
    assert abs(split.output["t_half_s"] - baseline.output["t_half_s"]) < 0.0005


def test_read_only_checks_report_missing_changed_and_matching_files(tmp_path: Path):
    payload = {"a": "1\n"}
    assert check_files(payload, tmp_path) == ["a"]
    (tmp_path / "a").write_text("2\n")
    assert check_files(payload, tmp_path) == ["a"]
    assert (tmp_path / "a").read_text() == "2\n"
    (tmp_path / "a").write_text("1\n")
    assert not check_files(payload, tmp_path)


def test_cli_reports_actual_split_and_the_diagram_is_generated(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    inp = tmp_path / "case.json"
    inp.write_text(json.dumps(BASE))
    assert main(["--simulate", str(inp)]) == 0
    assert json.loads(capsys.readouterr().out)["steps"] == solve(BASE).steps + 1
    inp.write_text('{"bi":1}')
    with pytest.raises(SystemExit) as exc:
        main(["--simulate", str(inp)])
    assert exc.value.code == 2
    assert main([]) == 0
    assert "11,767 steps" in capsys.readouterr().out
    svg = diagram()
    assert ElementTree.fromstring(svg).tag.endswith("svg") and "37.82%" in svg and "0.038%" in svg
