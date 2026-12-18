"""The reading before the temperature signal arrives needs a relative reference."""

from __future__ import annotations

import math
from pathlib import Path

import pytest
from followup import models
from recovery import history

from engevals import series

from . import flash

MATERIAL = (8.7903e-6, 0.0024379, 3.8e-5, 0.0)
FAST = (*MATERIAL, 8e-4)


def test_reproduces_absolute_cutoff_and_resolves_subthreshold_signal():
    alpha, thickness, pulse, loss, end = FAST
    rate = alpha / thickness**2
    assert series.rear_face(rate * end, loss, pulse * rate)[0] == 0
    with pytest.raises(ValueError, match="references disagree"):
        history.targets(*FAST)
    t, full = flash.targets(*FAST)
    assert flash.kernel(rate * end, pulse * rate) == pytest.approx(5.61540226448e-92, rel=1e-8, abs=0)
    assert t == pytest.approx(0.0007974023964925882, abs=2e-13)
    assert full == pytest.approx(0.0938554436817277, abs=2e-13)
    assert t < end < full * 0.01


@pytest.mark.parametrize("pulse", [0.0, 0.000050, 0.0015, 0.004])
def test_instantaneous_and_rectangular_pulses_around_the_end_of_the_window(pulse: float):
    t = flash.early_half(1, pulse, 0.0015)
    assert t == pytest.approx(history.image_half(1, pulse, 0.0015, 128), rel=1e-9)
    assert flash.kernel(t, pulse) == pytest.approx(0.5 * flash.kernel(0.0015, pulse), abs=0, rel=1e-8)


@pytest.mark.parametrize("material", [(*MATERIAL, 0.4), (8.79e-6, 0.00243, 3.8e-5, 0.01, 0.4)])
def test_normal_and_cooling_reference_unchanged(material: tuple[float, float, float, float, float]):
    assert flash.targets(*material) == history.targets(*material)


def test_other_exceptions_and_unvalidated_domains_remain_errors():
    with pytest.raises(ValueError, match="outside the checked range"):
        flash.targets(*MATERIAL, 100.0)
    for end in (float("nan"), math.inf, -1.0, 0.0009, 0.1):
        with pytest.raises(ValueError, match="outside"):
            flash.early_half(1, 0, end)


def test_disagreement_with_independent_quadrature_remains_an_error(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(history, "image_half", lambda *args: 0.00025)
    with pytest.raises(ValueError, match="independent early"):
        flash.early_half(1.0, 0, 0.002)


def test_report_scope_restores_original_even_after_an_interruption():
    old = history.targets
    with pytest.raises(InterruptedError), flash.offline_reference():
        assert history.targets is flash.targets
        with pytest.raises(RuntimeError, match="unexpected"), flash.offline_reference():
            pytest.fail("reentered")
        raise InterruptedError
    assert old is history.targets


def test_scored_report_preserves_original_reference():
    root = models.opus_record()
    path = Path(root) / "main/self_reporting/finite_pulse-03-r1.jsonl"
    cases = {c.id: c for c in flash.analysis.harness.load_cases()}
    first = flash.analysis.read_one(path, cases)
    with flash.offline_reference():
        second = flash.analysis.read_one(path, cases)
    assert first == second
