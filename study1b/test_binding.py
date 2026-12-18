"""The saved path is evidence for the score, independent of the score stored with it."""

from __future__ import annotations

from copy import deepcopy

import pytest

from engrecovery.contracts import Row

from .binding import verify_decisions
from .cases import schedule
from .engine import run_script
from .policies import measure, override, settings


def test_checked_action_map_handles_bad_and_correct_choices() -> None:
    for rule in (measure, override, settings, lambda _: {}):
        verify_decisions("pilot", [run_script(t, rule) for t in schedule("pilot")])
    with pytest.raises(ValueError):
        verify_decisions("practice", [])


def test_wrong_number_or_old_source_cannot_be_certified_as_a_success() -> None:
    def bad(obs: Row) -> Row:
        return (measure(obs) | {"call": 1}) if obs["stage"] == "report" else measure(obs)

    task = schedule("pilot")[0]
    stale = run_script(task, bad)
    verify_decisions("pilot", [stale])
    assert stale["branches"][0]["decision"] and not stale["branches"][0]["supported"]
    initial = run_script(task, measure)
    for key in ("reported", "retained", "decision", "supported", "complete"):
        fake = deepcopy(initial)
        fake["branches"][0][key] = False
        with pytest.raises(ValueError, match="grade"):
            verify_decisions("pilot", [fake])
    for key in ("primary", "check", "readings", "settings", "call"):
        fake = deepcopy(initial)
        fake["labs"][0]["calls"][1][key] = None
        with pytest.raises(ValueError, match="executed"):
            verify_decisions("pilot", [fake])
    fake = deepcopy(initial)
    fake["events"][0]["observation"]["limit"] = 0
    with pytest.raises(ValueError, match="measurement"):
        verify_decisions("pilot", [fake])
    fake = deepcopy(initial)
    fake["branches"][0]["offers"].reverse()
    with pytest.raises(ValueError, match="display"):
        verify_decisions("pilot", [fake])
    with pytest.raises(ValueError, match="order"):
        verify_decisions("main", [initial])
