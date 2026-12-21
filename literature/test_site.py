"""Browser artifacts agree with the registered search map."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from .check import BASE, rows
from .site import inline, page, render


def test_search_browser_has_the_actual_log_and_only_existing_local_links() -> None:
    text = page()
    assert "@@" not in text
    objects = text.split('<script id="corpus" type="application/json">')[1].split("</script>")[0]
    assert json.loads(objects) == rows("records")
    links = re.findall(r'<a href="([^"]+)"', text.split('<script id="corpus"')[0])
    assert sum(item.startswith("https://") for item in links) >= 26
    local = [name for name in links if not name.startswith("https://")]
    assert "records.csv" in local and "../factorial/PROTOCOL.md" in local
    for name in local:
        assert (BASE / name.split("#")[0]).is_file()


def test_check_mode_detects_a_stale_page_without_fixing_it(tmp_path: Path) -> None:
    path = tmp_path / "test.html"
    render(path)
    render(path, True)
    path.write_text("different")
    with pytest.raises(ValueError, match="does not match"):
        render(path, True)
    assert path.read_text() == "different"


def test_handles_article_text_and_rejects_non_http_external_links() -> None:
    assert inline("A < B & **C**") == "A &lt; B &amp; <strong>C</strong>"
    with pytest.raises(ValueError):
        inline("[location](other:abc)")
