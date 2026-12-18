"""Scripted, partial, pilot and completed outputs have different claims."""

from __future__ import annotations

from pathlib import Path

import pytest

from .analysis import contrast
from .journal import journal
from .reporting import example, markdown
from .test_transport import FIRST, NOW, REG, Offline
from .trial import admit, execute, review


def test_preserved_rescued_and_lost_are_visible() -> None:
    q = example("override", REG)
    s = q["summary"]
    t = markdown(q)
    assert "programmed demonstration" in t and "primary result" not in t.lower()
    assert "| Right plan lost | 0 | 2 |" in t and "| Wrong plan corrected | 0 | 0 |" in t
    assert "heat 00 · short" in t and "Reversed" in t
    assert s["same_prompt"]["both_actions_observed"] == 1
    assert sum(v["control"]["cases"] for v in s["by_consequence"].values()) == 4
    assert "| Wrong plan corrected | 0 | 4 |" in markdown(example("prompted", REG))
    s["inference"] = contrast(6, 0, 42, 6)
    with pytest.raises(ValueError, match="inference"):
        markdown(q)


def test_sample_render_of_the_registered_test() -> None:
    # Unit-test copy only. The CLI never imports an externally supplied summary.
    data = example("measure", REG)
    s = data["summary"]
    s.update(
        stage="main", systems=48, source="live journal", cases=144, planned=144, wins=0, losses=0, ties=48, inference=contrast(0, 0, 48, 0)
    )
    assert "undefined with no differing systems" in markdown(data)
    s.update(wins=0, losses=6, ties=42, inference=contrast(0, 6, 42, -6))
    t = markdown(data)
    assert "more systems favor the second look" in t and "0.03125" in t and "-4.2 percentage points" in t


def test_unfinished_report_retains_requests_without_private_admissions(tmp_path: Path) -> None:
    with journal(tmp_path / "x", REG, simulated=True, create=True) as j:
        admit(j, "pilot", FIRST, NOW)
        with pytest.raises(RuntimeError):
            execute(j, "pilot", Offline(interrupt=2, timeout=True))
        r = review(j, "pilot")
        assert [e["kind"] for e in r["receipts"]] == ["hold", "answer", "hold"]
        msg = markdown(r)
        assert "Incomplete" in msg and "Saved replies in an unfinished case — 1" in msg and j.book.pending in msg
        assert "primary result" not in msg.lower() and "pilot only" not in msg.lower()
        assert "credit_usd" not in str(r)
        assert "mock1b" not in msg
