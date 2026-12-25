"""Skip one comparison of digests on systems other than macOS.

On Linux, some generated inputs differ in their last digit from those recorded on a Mac, which
changes the digest of the whole list. See "Exact comparisons on another computer" in
docs/verification.md.
"""

import platform

import pytest

EXACT = "test_registry_and_independent_replay_of_every_possible_solver_intervention"


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    if platform.system() == "Darwin":
        return
    for item in items:
        if item.name == EXACT:
            item.add_marker(pytest.mark.skip(reason="compares digests that were recorded on a Mac"))
