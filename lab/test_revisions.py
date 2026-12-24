"""Offline checks of historical identifiers and the reader's summary."""

from __future__ import annotations

import json
import re

import pytest

from . import revisions
from .__main__ import report
from .lessons import ROOT
from .provenance import ARCHIVE, LOG, REPLACED, SOURCE, manifest

SAVED = ROOT / "prereg/after-74"


def source_files():
    paths = manifest((SAVED / "source.sha256").read_bytes(), SOURCE)
    sources = {name: (ROOT / name).read_bytes() for name in paths.keys() - REPLACED}
    sources.update({name: (SAVED / archived).read_bytes() for name, archived in ARCHIVE.items()})
    sources[LOG] = (ROOT / LOG).read_bytes().split(b"\n## 75. ")[0]
    return {k: revisions.object_id("blob", v) for k, v in sources.items()}


def test_git_object_names_match_a_known_blob_and_directory():
    # Expected output of Git's hash-object and mktree for one plain file.
    file_id = revisions.object_id("blob", b"test content\n")
    assert file_id == "d670460b4b4aece5915caf5c68d12f560a9fe3e4"
    assert revisions.tree_id({"foo.txt": file_id}) == "da209477345ef912e08275578a544514c3c4844d"


@pytest.mark.parametrize("invalid", ["", "/a", "a/../b", "a/./c", "a//b", "\0"])
def test_invalid_paths_and_ambiguous_trees(invalid):
    with pytest.raises(ValueError, match="invalid source path"):
        revisions.tree_id({invalid: "0" * 40})
    with pytest.raises(ValueError, match="file conflicts"):
        revisions.tree_id({"a": "1" * 40, "a/b": "2" * 40})
    with pytest.raises(ValueError, match="invalid Git"):
        revisions.tree_id({"b": "abc"})


def test_the_registered_protocol_precedes_the_recorded_result():
    ids = revisions.verify(source_files(), SAVED)
    assert [i[:7] for i in ids] == ["cecad5f", "764b9ee", "92c7107", "e5df3cb", "e0ca0ea", "52f406f", "22716ba"]
    steps = json.loads((SAVED / "revisions.json").read_text())["history"]
    assert "prereg/factorial-73.json" in steps[3]["added"]
    assert "extension/data/2c-main-sessions.csv" in steps[-1]["added"]


def test_source_check_rejects_a_changed_measurement_or_file_id():
    files = source_files()
    record = json.loads((SAVED / "revisions.json").read_text())
    files["extension/data/2c-main-sessions.csv"] = "f" * 40
    with pytest.raises(ValueError, match="22716b"):
        revisions.reconstruct(files, record)
    record["presentation"].pop("results/Engineering-judgment.pdf")
    with pytest.raises(ValueError, match="presentation"):
        revisions.reconstruct(files, record)


def test_metadata_and_old_files_matter_even_with_an_unchanged_release_tree(tmp_path):
    record = json.loads((SAVED / "revisions.json").read_text())
    files = source_files()
    for change, error in (
        ({"message": "different\n"}, "e5df3cb"),
        ({"added": ["not-in-the-tree"]}, "unrecorded addition"),
        ({"previous": {"not-in-the-tree": "0" * 40}}, "unrecorded edit"),
        ({"previous": {"README.md": "0" * 40}}, "92c7107"),
    ):
        modified = json.loads(json.dumps(record))
        modified["history"][3].update(change)
        with pytest.raises(ValueError, match=error):
            revisions.reconstruct(files, modified)
    with pytest.raises(ValueError, match="original parent"):
        revisions.reconstruct(files, {**record, "before": "0" * 40})
    (tmp_path / "revisions.json").write_text("{}")
    with pytest.raises(ValueError, match="receipt changed"):
        revisions.verify(files, tmp_path)


def test_summary_counts_come_from_the_products():
    products = {
        k: (ROOT / "lab/data" / k).read_text()
        for k in ("repair-map.json", "trace-data.js", "flash-checks.csv", "paired-precision.csv", "rates.csv")
    }
    actual = report(products)
    for text in ("90 of 92", "36 of 36", "157 of 160", "69 of 79", "Python 31 of 32, tools 16 of 32", "23.1%", "+1.45%", "+1.50%"):
        assert text in actual
    assert re.search(r"Sound +31 of 32\n", actual)
    groups = json.loads(products["repair-map.json"])
    groups["same"]["H2.1"][0] = "kept"
    changed = report({**products, "repair-map.json": json.dumps(groups)})
    assert "89 of 92" in changed and "156 of 160" in changed
