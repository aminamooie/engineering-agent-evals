"""Verify each retrospective deliverable against the corresponding post-study log entry."""

import csv
import re
import zipfile
from hashlib import sha256
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "report/independent"
EDITION = (
    "Guide.pdf",
    "Paper.pdf",
    "Report.pdf",
    "Source.zip",
    "limits.py",
    "limits.json",
    "limits.html",
    "limits.template",
    "systems-2g.csv",
    "controls-2f.csv",
    "multipliers-2f.csv",
    "What-the-checks-caught.html",
)


@pytest.mark.parametrize("name", ("advice/manifest.json", *(f"report/independent/{file}" for file in EDITION)))
def test_retrospective_release_entry_matches_file(name: str) -> None:
    path = ROOT / name
    assert path.is_file() and not path.is_symlink()
    log = (ROOT / "prereg/AMENDMENTS.md").read_text(encoding="utf-8")
    amendment = 80 if name == "advice/manifest.json" else 82
    after = log.split(f"\n## {amendment}. ", 1)[1].split("\n## ", 1)[0]
    assert after.count(f"{name} SHA-256 = {sha256(path.read_bytes()).hexdigest()}") == 1
    if name.endswith(".pdf"):
        assert path.read_bytes().startswith(b"%PDF-")


def test_all_typesetting_sources_are_available_and_the_paper_cites_the_full_report() -> None:
    with zipfile.ZipFile(REPORT / "Source.zip") as source:
        names = source.namelist()
        assert len(names) == len(set(names)) and source.testzip() is None
        for name in names:
            assert not Path(name).is_absolute() and ".." not in Path(name).parts
            assert name.endswith((".tex", ".md", ".sh")) or (name.startswith("Report/art/") and name.endswith(".pdf"))
        for path in ("Article/Paper.tex", "Guide/Guide.tex", "Report/main.tex", "build.sh", "README.md"):
            assert path in names
        assert b"Report.pdf" in source.read("Article/refs.tex")
        pages = [source.read(f"Article/p{k}.tex") for k in range(1, 11)]
        assert b"103" in pages[6] and b"109" in pages[8]
        assert sum(b"crossref" in content for content in pages) >= 7


def test_figure_s60_in_the_typesetting_archive_reproduces_the_numerical_checks() -> None:
    with zipfile.ZipFile(REPORT / "Source.zip") as source:
        chart = source.read("Report/sections/radius.tex").decode()
    with (REPORT / "multipliers-2f.csv").open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    series = re.findall(r"coordinates \{([^}]+)\}", chart)
    assert len(series) == 2
    for key, points in zip(("original_paths_matched", "scripted_paths_matched"), series, strict=True):
        assert re.findall(r"\((\d+),(\d+)\)", points) == [(row["radius_percent"], row[key]) for row in rows]
