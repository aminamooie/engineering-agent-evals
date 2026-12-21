"""Offline consistency tests for the review and logged pagination."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest

from . import check, deduplicate, search


def test_reconcile_original_routes_and_followups() -> None:
    result = check.check()
    assert result["included"] == 228
    assert result["assessed"] + sum(result["screened_out"].values()) == 722
    assert result["attempts"] == 16
    assert sum(result["retrieved"].values()) == 1165


def test_connect_publication_and_preprint_across_a_third_record() -> None:
    entries = [
        {"title": "Tést, one", "doi": "10.999/123", "arxiv": "", "source_id": "x"},
        {"title": "Test ONE", "doi": "", "arxiv": "1234.56789", "source_id": "y"},
        {"title": "Renamed paper", "doi": "", "arxiv": "1234.56789", "source_id": "z"},
        {"title": "Test two", "doi": "", "arxiv": "", "source_id": "zz"},
    ]
    rows = [dict(x, author="A", abstract="", date="2026", href="h", source="ss") for x in entries]
    result = deduplicate.collect(rows)
    assert [r["routes"] for r in result] == [3, 1]
    assert result[0]["arxiv"] == "1234.56789"


def test_empty_title_does_not_group_unrelated_articles() -> None:
    first = deduplicate.parse(
        dict(id="one", publication_date="2026", title="", authorships=[], abstract_inverted_index={"A": [0, 2], "B": [1]}), "oa"
    )
    assert first["abstract"] == "A B A"
    rows = [dict(first, source="oa", source_id=s) for s in ("a", "b")]
    assert len(deduplicate.collect(rows)) == 2


def test_bad_record_without_secondary_link_stops_recount() -> None:
    work = check.rows("records")
    next(r for r in work if r["decision"] == "D")["companion_of"] = "R9999"
    with pytest.raises(ValueError, match="duplicate target"):
        check.chart(work, {r["record"] for r in check.rows("routes")}, check.rows("referrals"))


def test_every_feature_needs_an_included_report() -> None:
    work = check.rows("records")
    next(r for r in work if r["decision"] == "U")["advice"] = "+"
    with pytest.raises(ValueError, match="feature labels"):
        check.chart(work, {r["record"] for r in check.rows("routes")}, check.rows("referrals"))


def test_logged_page_cannot_lose_a_result() -> None:
    pages = check.rows("requests")
    pages[0]["returned"] = "0"
    with pytest.raises(ValueError, match="response count"):
        check.routes(check.rows("routes"), pages)


def test_openalex_numbered_page_preserves_terms() -> None:
    a, b = [parse_qs(urlsplit(search.build("oa", "Q2", p)).query) for p in ("", "2")]
    assert a.pop("cursor") == ["*"]
    assert b.pop("page") == ["2"]
    assert a == b
    assert parse_qs(urlsplit(search.build("ss", "Q3", "next")).query)["token"] == ["next"]


def test_failed_page_is_logged_and_never_cached(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(search.time, "sleep", lambda _: None)
    monkeypatch.setattr(search.subprocess, "run", lambda *args, **kwargs: subprocess.CompletedProcess([], 0, b"{}\n401"))
    assert search.fetch(tmp_path, "oa-Q1-001", "https://example.org") == {}
    assert json.loads((tmp_path / "requests.jsonl").read_text())["code"] == "401"
    assert not (tmp_path / "oa-Q1-001.json").exists()
