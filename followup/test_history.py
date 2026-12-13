"""The completed study must remain verifiable independently of the new solver work."""

import hashlib
import json

from .compare import HERE, records


def test_complete_previous_snapshot_and_unchanged_registered_files():
    root = HERE.parent
    original = root / "prereg/after-main"
    manifest = (original / "FREEZE.json").read_bytes()
    assert hashlib.sha256(manifest).hexdigest() == "e4d0c148d4b52a961b1d499dcfc1b6419e6a4f003106e8bcd11d01f3ce041aa0"
    previous = json.loads(manifest)["sha256"]
    current = json.loads((root / "prereg/FREEZE.json").read_text())["sha256"]
    assert len(previous) == 202 and previous.keys() == current.keys()
    changed = {p for p in previous if previous[p] != current[p]}
    assert changed == {"README.md", "prereg/AMENDMENTS.md", ".github/workflows/ci.yml"}
    for p, expected in previous.items():
        f = root / p
        if p in changed:
            f = original / (f.name + ".txt")
        assert hashlib.sha256(f.read_bytes()).hexdigest() == expected, p
    assert records()[1]["runs"] == 160
