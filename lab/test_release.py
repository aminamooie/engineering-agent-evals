"""Preserve recorded results, constrain derived output and keep entry points usable offline."""

from __future__ import annotations

import json
import math
import re
from html.parser import HTMLParser
from pathlib import Path
from xml.etree import ElementTree

import pytest

from . import compute, provenance
from .__main__ import export, main
from .lessons import ROOT

LAB = ROOT / "lab"
SNAPSHOT = ROOT / "prereg/after-74"


def test_sample_output_in_the_readme_matches_the_command(capsys, monkeypatch):
    monkeypatch.setattr("sys.argv", ["lab"])
    main()
    printed = capsys.readouterr().out
    sample = (ROOT / "README.md").read_text(encoding="utf-8").split("```text\n", 1)[1].split("```", 1)[0]
    results, ending = sample.split("...\n")
    assert results.count("\n") == 5 and results in printed
    assert ending and printed.endswith(ending)


def test_original_files_and_dashboard_payload_survive_export():
    assert provenance.verify() == 1171
    source = provenance.manifest((SNAPSHOT / "source.sha256").read_bytes(), provenance.SOURCE)
    assert sum(name.startswith("runs/") for name in source) == 331
    assert all(not name.startswith(("runs/", "src/", "extension/data/", "tests/")) for name in provenance.REPLACED)


def test_changed_ledger_or_removed_original_amendment_is_rejected():
    log = (ROOT / provenance.LOG).read_bytes()
    base = (SNAPSHOT / "source.sha256").read_bytes()
    source = provenance.manifest(base, provenance.SOURCE)
    with pytest.raises(ValueError, match="earlier amendment"):
        provenance.check_log(log.replace(b"## 74.", b"## 72."), source[provenance.LOG])
    with pytest.raises(ValueError, match="missing release"):
        provenance.check_log(log.replace(provenance.CURRENT_RESULTS.encode(), b""), source[provenance.LOG])
    with pytest.raises(ValueError, match="changed manifest"):
        provenance.manifest(base[:-1], provenance.SOURCE)


@pytest.mark.parametrize("name", ["../before", "/before", ".", ""])
def test_manifest_paths_stay_local(name):
    raw = ("0" * 64 + "  " + name + "\n").encode()
    with pytest.raises(ValueError, match="invalid path"):
        provenance.manifest(raw, provenance.sha(raw))


def test_no_duplicate_rows_or_digests_in_the_wrong_format():
    line = b"0" * 64 + b"  sample\n"
    for raw in [line + line, line[1:]]:
        with pytest.raises(ValueError, match="invalid digest"):
            provenance.manifest(raw, provenance.sha(raw))


def test_registration_cannot_be_extended_or_replaced_by_updating_the_digest():
    old = (SNAPSHOT / "FREEZE.json").read_bytes()
    now = json.loads((ROOT / provenance.FREEZE).read_bytes())
    actual = now["sha256"].copy()
    path = "prereg/criteria.json"
    actual[path] = "0" * 64
    with pytest.raises(ValueError, match="frozen file changed"):
        provenance.frozen(old, json.dumps(now).encode(), actual)
    now["sha256"][path] = actual[path]
    with pytest.raises(ValueError, match="unexpected change"):
        provenance.frozen(old, json.dumps(now).encode(), actual)
    del now["sha256"][path]
    with pytest.raises(ValueError, match="coverage"):
        provenance.frozen(old, json.dumps(now).encode(), actual)


def test_dashboard_changes_must_preserve_single_original_data_block():
    html = (ROOT / "results/index.html").read_bytes()
    provenance.check_payload(b"<!-- navigation -->" + html)
    for text in [html + html, html.replace(b'{"metrics":', b'{"metrics2":', 1), b""]:
        with pytest.raises(ValueError, match="explorer evidence"):
            provenance.check_payload(text)


def test_result_manifest_allows_exactly_three_presentation_differences():
    raw = (SNAPSHOT / "results.sha256").read_bytes()
    earlier = provenance.manifest(raw, provenance.sha(raw))
    current = provenance.manifest((ROOT / "results/SHA256SUMS").read_bytes(), provenance.CURRENT_RESULTS)
    actual = {"results/" + k: v for k, v in current.items()}
    actual["results/cases.csv"] = "changed"
    with pytest.raises(ValueError, match="file changed"):
        provenance.check_results(earlier, current, actual)
    current["cases.csv"] = "changed"
    with pytest.raises(ValueError, match="unexpected change"):
        provenance.check_results(earlier, current, actual)
    del current["cases.csv"]
    with pytest.raises(ValueError, match="coverage"):
        provenance.check_results(earlier, current, actual)


def test_computed_roundoff_is_allowed_but_does_not_change_labels_or_counts():
    compute.equal({"value": [1.0]}, {"value": [1.0 + 1e-14]})
    for before, after in [(1, True), (1, 1.0), (2, 3), (1.0, math.nan), (1.0, 1.01), ([], [1]), ({"a": 1}, {"b": 1})]:
        with pytest.raises(ValueError):
            compute.equal(before, after)


@pytest.mark.parametrize(
    "name,source,edit",
    [
        ("a.svg", "<svg/>", "<svg>changed</svg>"),
        ("a.js", "window.a=[1];\n", "window.b=[1];\n"),
        ("a.js", "window.a=[1];\n", "window.a=[0];\n"),
        ("a.csv", "ok\n1\n", "ok\n0\n"),
        ("a.csv", "v\n1.0\n", "v\n1.0\n2.0\n"),
        ("a.csv", "v\n1.0\n", "v\n1.01\n"),
        ("a.csv", "ok\n1\n", "passed\n1\n"),
        ("a.json", '{"repaired": 90}', '{"repaired": 92}'),
    ],
)
def test_stale_plots_scores_and_tables_fail(name, source, edit):
    with pytest.raises(ValueError):
        compute.verify_export(name, source, edit)


def test_export_is_complete_and_refuses_existing_output(tmp_path):
    out = tmp_path / "comparison"
    export(out)
    names = {p.name for p in out.iterdir()}
    assert names == {p.name for p in compute.DATA.iterdir() if p.suffix in {".csv", ".svg", ".json", ".js"}} - {"interventions.csv"}
    for name in names:
        compute.verify_export(name, (out / name).read_text(encoding="utf-8"), (compute.DATA / name).read_text(encoding="utf-8"))
    with pytest.raises(FileExistsError):
        export(out)
    with pytest.raises(FileExistsError):
        export(compute.DATA)


def test_plots_are_standalone_and_mobile_repairs_keep_every_cell():
    for svg in compute.DATA.glob("*.svg"):
        root = ElementTree.fromstring(svg.read_bytes())
        assert root.get("role") == "img"
        assert root.findtext("{*}title") and root.findtext("{*}desc")
        assert not root.findall(".//{*}script") and not root.findall(".//{*}image")
        if svg.stem.startswith("repairs"):
            text = [e.text for e in root.findall(".//{*}text")]
            assert text.count("Kept !") == 2
            assert sum(t in {"Kept !", "Program", "Rebuild", "Extend", "Refine"} for t in text) == 92


class Page(HTMLParser):
    """Extract the link attributes used by the standalone pages."""

    def __init__(self):
        super().__init__()
        self.ids: list[str] = []
        self.links: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        for attr, value in attrs:
            if value and attr == "id":
                self.ids.append(value)
            if value and attr in {"href", "src", "srcset"}:
                self.links.append(value)


def path_and_anchor(base: Path, target: str) -> tuple[Path, str]:
    path, _, fragment = target.partition("#")
    assert ":" not in path and not path.startswith("/")
    resolved = (base.parent / path).resolve() if path else base
    assert resolved.is_relative_to(ROOT) and resolved.exists(), (base, target)
    return resolved, fragment


def test_offline_pages_have_no_duplicate_ids_or_missing_local_sources():
    pages = sorted(LAB.glob("*.html"))
    assert len(pages) == 5
    for path in pages:
        page = Page()
        page.feed(path.read_text(encoding="utf-8"))
        assert len(page.ids) == len(set(page.ids)), path
        for target in page.links:
            resolved, anchor = path_and_anchor(path, target)
            if anchor and resolved == path and not anchor.startswith(("case-", "rate-", "pair-")):
                assert anchor in page.ids, (path, anchor)


def test_readme_routes_and_historical_installation_anchor():
    for page in [ROOT / "README.md", LAB / "README.md", *sorted((ROOT / "docs").glob("*.md"))]:
        text = page.read_text(encoding="utf-8")
        for target in re.findall(r"\]\(([^)]+)\)", text) + re.findall(r'(?:src|srcset)="([^"]+)"', text):
            path, fragment = path_and_anchor(page, target)
            if fragment and path.suffix == ".md":
                titles = re.findall(r"^#+ (.*)$", path.read_text(encoding="utf-8"), re.M)
                identifiers = {re.sub(r"[^\w -]", "", title.lower()).replace(" ", "-") for title in titles}
                assert fragment in identifiers, (path, fragment)
    assert "### Quick start" in (ROOT / "README.md").read_text(encoding="utf-8")
