"""Bind the new evidence inventory and the two reader PDFs to their post-study entries."""

from hashlib import sha256
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("name", ("advice/manifest.json", "report/independent/Guide.pdf", "report/independent/Report.pdf"))
def test_retrospective_release_entry_matches_file(name: str):
    path = ROOT / name
    assert path.is_file() and not path.is_symlink()
    log = (ROOT / "prereg/AMENDMENTS.md").read_text(encoding="utf-8")
    amendment = 81 if name == "report/independent/Report.pdf" else 80
    after = log.split(f"\n## {amendment}. ", 1)[1].split("\n## ", 1)[0]
    assert after.count(f"{name} SHA-256 = {sha256(path.read_bytes()).hexdigest()}") == 1
    if name.endswith(".pdf"):
        assert path.read_bytes().startswith(b"%PDF-")
