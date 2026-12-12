"""The report's tables (scripts/report.py, amendment 41): they regenerate byte for byte from the committed runs, hold
exactly the 160 main runs with the counts FINDINGS.md registers, and take each run's estimated elapsed time from the
completion times the main stage's machine recorded, never from a checkout's file times."""

from __future__ import annotations

import csv
import importlib.util
import io
import re
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest

from engevals import grading, harness

ROOT = harness.ROOT
DATA = ROOT / "report" / "data"
ARMS = ("plain", "self_reporting")


@pytest.fixture(scope="module")
def report() -> Any:
    spec = importlib.util.spec_from_file_location("report_under_test", ROOT / "scripts" / "report.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def tables(report: Any) -> dict[str, str]:
    return report.tables()


def _rows(text: str) -> list[dict[str, str]]:
    return list(csv.DictReader(io.StringIO(text)))


def _run(completion: dict[str, str]) -> str:
    """'runs/main/plain/adiabatic-00-r0.jsonl' -> 'main/plain/adiabatic-00-r0'."""
    return completion["path"][len("runs/") : -len(".jsonl")]


def _main_completions() -> list[dict[str, str]]:
    """The main runs' transcripts in completion_times.csv, in the order they completed."""
    rows = [r for r in _rows((DATA / "completion_times.csv").read_text()) if r["path"].startswith("runs/main/")]
    return sorted((r for r in rows if r["path"].endswith(".jsonl")), key=lambda r: int(r["mtime_ns"]))


def _stamp(line: str, word: str) -> datetime:
    return datetime.fromisoformat(line.split(word, 1)[1].split()[0].replace("Z", "+00:00"))


def test_the_committed_tables_regenerate_byte_for_byte(report: Any, tables: dict[str, str]) -> None:
    assert set(tables) == {"runs.csv", "calls.csv", "turns.csv", "scripted.csv", "SOURCES.md"}
    for name, text in tables.items():
        assert (DATA / name).read_text() == text, name
    assert not set(tables) & set(report.GIVEN)  # the two given files are read, never written


def test_a_table_that_differs_is_missing_or_is_no_longer_written_is_named(report: Any, tables: dict[str, str], tmp_path: Path) -> None:
    fresh, kept = tmp_path / "fresh", tmp_path / "kept"
    for folder in (fresh, kept):
        folder.mkdir()
        for name, text in tables.items():
            (folder / name).write_text(text)
    (kept / "completion_times.csv").write_text("given, so not compared\n")
    assert report.compare(fresh, kept, report.GIVEN) == []
    (kept / "runs.csv").write_text(tables["runs.csv"].replace(",reported,", ",unfinished,", 1))
    (kept / "turns.csv").unlink()
    (kept / "old.csv").write_text("")
    shown = kept.relative_to(report.ROOT) if kept.is_relative_to(report.ROOT) else kept  # a temporary folder may lie inside
    assert report.compare(fresh, kept, report.GIVEN) == [
        f"{shown / 'old.csv'} is no longer written: delete it",
        f"{shown / 'runs.csv'} differs from a fresh render: run python scripts/report.py",
        f"{shown / 'turns.csv'} is missing: run python scripts/report.py",
    ]


def test_check_compares_the_tables_and_says_when_the_figures_were_not_redrawn(
    report: Any, tables: dict[str, str], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(report, "tables", lambda: tables)
    monkeypatch.setattr(report.VALIDATE, "off_lock", lambda: ["numpy 0.0 is installed; pylock.toml pins another version"])
    assert report.main(["--check"]) == 0
    out = capsys.readouterr().out
    assert "the figures were not redrawn: this is not the environment pylock.toml pins (numpy 0.0 is installed" in out
    assert "the report's tables match the committed runs" in out


def test_runs_csv_holds_the_160_main_runs_with_the_counts_findings_registers(tables: dict[str, str]) -> None:
    rows = _rows(tables["runs.csv"])
    names = sorted(p.relative_to(ROOT / "runs").with_suffix("").as_posix() for p in (ROOT / "runs").glob("main/*/*.jsonl"))
    assert [r["run"] for r in rows] == names and len(rows) == 160
    findings = (ROOT / "FINDINGS.md").read_text()
    pattern = r"^\| (main/\S+) \| (\w+) \| (\d+) \| (\d+) \| ([\d.]+) \| (\w+) \|$"
    listed = {m[0]: m[1:] for m in re.findall(pattern, findings, re.MULTILINE)}
    assert sorted(listed) == names
    for r in rows:
        ending, turns, requests, cost, passes = listed[r["run"]]
        assert (r["ending"], r["model_turns"], r["requests"]) == (ending, turns, requests), r["run"]
        assert float(r["cost_usd"]) == pytest.approx(float(cost), abs=5.1e-5), r["run"]  # 6 figures here, 4 decimals there
        assert ("yes" if r["passes"] == "true" else "no") == passes, r["run"]
    for check in grading.CHECKS:
        line = re.search(rf"^\| {check} \| (\d+) \| (\d+) \| (\d+) \| (\d+) \| (\d+) \| (\d+) \|$", findings, re.MULTILINE)
        assert line is not None, check
        results = (grading.PASS, grading.FAIL, grading.NA)
        counts = [sum(r["arm"] == arm and r[f"check_{check}"] == result for r in rows) for arm in ARMS for result in results]
        assert [int(x) for x in line.groups()] == counts, check
    endings = {arm: sum(r["arm"] == arm and r["ending"] == "reported" for r in rows) for arm in ARMS}
    assert f"Endings, in runs: plain: reported {endings['plain']}; self_reporting: reported {endings['self_reporting']}." in findings


def test_each_estimated_elapsed_time_is_the_gap_between_successive_completion_times(tables: dict[str, str]) -> None:
    console = (DATA / "main_console.txt").read_text().splitlines()
    start, end = _stamp(console[0], "start "), _stamp(console[-1], "end ")
    completions = _main_completions()
    order = [_run(c) for c in completions]
    assert order == [line.split(":", 1)[0] for line in console if line.startswith("main/")]  # one run at a time, in this order
    by_run = {r["run"]: r for r in _rows(tables["runs.csv"])}
    previous = int(start.timestamp()) * 10**9  # the first run's is counted from the start stamp
    for c in completions:
        assert by_run[_run(c)]["estimated_elapsed_s"] == f"{(int(c['mtime_ns']) - previous) / 1e9:.6g}", _run(c)
        assert by_run[_run(c)]["completion_utc"] == c["mtime_utc"], _run(c)
        previous = int(c["mtime_ns"])
    assert previous < (int(end.timestamp()) + 1) * 10**9  # the last run completed before the end stamp's second ran out


def test_the_estimated_elapsed_times_come_from_completion_times_csv_and_not_from_the_files(
    report: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # A clone sets new modification times, so the runs' files cannot say when each run ended: the script reads the
    # times the main stage's machine recorded. Moving one run's recorded completion a second later moves two estimates.
    text = (DATA / "completion_times.csv").read_text()
    first, second = _main_completions()[:2]
    assert text.count(first["mtime_ns"]) == 1
    (tmp_path / "completion_times.csv").write_text(text.replace(first["mtime_ns"], str(int(first["mtime_ns"]) + 10**9)))
    before = dict(report.timing())
    monkeypatch.setattr(report, "TIMES", tmp_path / "completion_times.csv")
    report.timing.cache_clear()
    try:
        after = dict(report.timing())
    finally:
        monkeypatch.undo()
        report.timing.cache_clear()
    assert after[_run(first)][1] == pytest.approx(before[_run(first)][1] + 1.0)
    assert after[_run(second)][1] == pytest.approx(before[_run(second)][1] - 1.0)
    moved = {_run(first), _run(second)}
    assert {k: v for k, v in after.items() if k not in moved} == {k: v for k, v in before.items() if k not in moved}
