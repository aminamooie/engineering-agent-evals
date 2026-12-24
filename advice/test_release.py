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
    "distances.csv",
    "What-the-checks-caught.html",
)


@pytest.mark.parametrize("name", ("advice/manifest.json", *(f"report/independent/{file}" for file in EDITION)))
def test_retrospective_release_entry_matches_file(name: str) -> None:
    path = ROOT / name
    assert path.is_file() and not path.is_symlink()
    log = (ROOT / "prereg/AMENDMENTS.md").read_text(encoding="utf-8")
    amendment = 80 if name == "advice/manifest.json" else 84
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
        article = {name: source.read(name).decode() for name in names if name.startswith("Article/sections/")}
        included = re.findall(r"\\input\{(sections/[^}]+)\}", source.read("Article/Paper.tex").decode())
        assert {f"Article/{name}.tex" for name in included} == article.keys()
        assert "Report.pdf" in article["Article/sections/references.tex"]
        assert "103" in article["Article/sections/haiku.tex"] and "109" in article["Article/sections/withholding.tex"]


def expanded(source: zipfile.ZipFile, name: str) -> str:
    """Return a file of the report with everything that it includes."""

    def include(match: re.Match[str]) -> str:
        path = "Report/" + match[1].removesuffix(".tex") + ".tex"
        return expanded(source, path) if path in source.namelist() else match[0]

    return re.sub(r"\\input\{([^}]+)\}", include, source.read(name).decode())


def test_every_report_section_cited_in_the_paper_exists() -> None:
    with zipfile.ZipFile(REPORT / "Source.zip") as source:
        article = "".join(source.read(name).decode() for name in source.namelist() if name.startswith("Article/sections/"))
        body = expanded(source, "Report/main.tex").split("\\begin{document}", 1)[1]
    main, supplement = body.split("\\appendix", 1)
    sections = {str(k + 1) for k in range(main.count("\\section{"))}
    appendices = {chr(ord("A") + k) for k in range(supplement.count("\\section{"))}
    assert len(sections) == 11 and max(appendices) == "R"
    places = re.findall(r"\\crossref\{((?:Sec|App)s?)\.~([^}]+)\}", article)
    assert len(places) == article.count("\\crossref{") >= 7
    for kind, numbers in places:
        assert set(re.split(r"\s*and[\s~]*", numbers)) <= (sections if kind.startswith("Sec") else appendices)


def test_the_threshold_figure_in_the_typesetting_archive_reproduces_the_numerical_checks() -> None:
    with zipfile.ZipFile(REPORT / "Source.zip") as source:
        chart = source.read("Report/sections/radius.tex").decode()
    with (REPORT / "multipliers-2f.csv").open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    series = re.findall(r"coordinates \{([^}]+)\}", chart)
    assert len(series) == 2
    for key, points in zip(("original_paths_matched", "scripted_paths_matched"), series, strict=True):
        assert re.findall(r"\((\d+),(\d+)\)", points) == [(row["radius_percent"], row[key]) for row in rows]
