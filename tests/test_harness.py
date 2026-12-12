from __future__ import annotations

import importlib.util
import json
import shutil
import socket
import sys
from collections import Counter
from pathlib import Path

import pytest

from engevals import grading, harness
from engevals.instances import Instance
from engevals.tools import VARIANTS


@pytest.fixture(scope="module")
def cases() -> list[Instance]:
    return harness.load_cases()


def test_no_test_can_reach_the_network() -> None:
    # conftest.no_network guards every test; 192.0.2.1 is a documentation address that routes nowhere.
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s, pytest.raises(AssertionError, match="reach the network"):
        s.connect(("192.0.2.1", 9))
    with pytest.raises(AssertionError, match="reach the network"):
        socket.getaddrinfo("example.invalid", 443)


def test_a_changed_case_set_is_refused(tmp_path: Path) -> None:
    bad = tmp_path / "cases.json"
    bad.write_text(harness.CASES.read_text().replace('"S-101"', '"S-999"', 1))
    with pytest.raises(harness.FrozenMismatch):
        harness.load_cases(bad, harness.CASES_DIGEST)


def test_committed_transcripts_regrade_identically(cases: list[Instance]) -> None:
    assert harness.regrade(cases) == []


def test_every_committed_run_separates_the_arms() -> None:
    grades = json.loads(harness.GRADES.read_text())
    assert len(grades) == 2 * len(VARIANTS) * 40
    passes: Counter[tuple[str, str, str]] = Counter()
    for key, g in grades.items():
        arm, variant, _ = key.split("/")
        results = [v["result"] for v in g.values()]
        assert (grading.FAIL not in results) if arm == "careful" else (grading.FAIL in results), key
        passes.update((arm, variant, c) for c, v in g.items() if v["result"] == grading.PASS)
    for variant in VARIANTS:
        for check in grading.CHECKS:
            assert passes[("hasty", variant, check)] < passes[("careful", variant, check)], (variant, check)


def test_replay_reproduces_transcripts_and_catches_a_changed_output(cases: list[Instance], tmp_path: Path) -> None:
    families = ("heat_loss", "revised", "tool_unavailable", "unstable_explicit")
    sample = [harness.transcript_path(a, v, f"{f}-01") for a in ("careful", "hasty") for v in VARIANTS for f in families]
    assert harness.replay(cases, sample) == []
    header, log = harness.read_transcript(sample[0])
    fit = next(r for r in log if r["tool"].startswith("fit_") and r["status"] == "ok")
    fit["output"]["alpha_m2_s"] *= 1.001
    harness.write_transcript(tmp_path / "t.jsonl", header, log)
    assert harness.replay(cases, [tmp_path / "t.jsonl"]) == [f"careful/plain/heat_loss-01: seq {fit['seq']} differs"]


def test_replay_takes_a_folder_of_paid_runs_and_finds_a_changed_output(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    # Amendment 41: `harness replay runs/main` re-runs the paid runs' tool calls at no cost. A folder holds other files
    # too (the journal, each run's messages); only a *.jsonl whose first line is a header is a transcript.
    kept = harness.ROOT / "runs" / "main" / "self_reporting" / "tool_unavailable-00-r0.jsonl"
    folder = tmp_path / "main" / "self_reporting"
    folder.mkdir(parents=True)
    shutil.copy(kept, folder / kept.name)
    shutil.copy(kept.with_name(f"{kept.stem}.messages.json"), folder)
    with (harness.ROOT / "runs" / "journal.jsonl").open() as journal:
        (tmp_path / "journal.jsonl").write_text(journal.readline())
    (tmp_path / "notes.jsonl").write_text("not JSON\n")
    assert harness.transcripts_under([tmp_path]) == harness.transcripts_under([folder / kept.name]) == [folder / kept.name]
    assert harness.main(["replay", str(tmp_path)]) == 0
    assert capsys.readouterr().out == "replay: all transcripts match (1 replayed)\n"
    twice = [folder / kept.name, folder / ".." / "self_reporting" / kept.name]  # one file, spelled two ways
    assert harness.transcripts_under(twice) == [folder / kept.name]
    assert harness.main(["replay", *map(str, twice)]) == 0
    assert capsys.readouterr().out == "replay: all transcripts match (1 replayed)\n"
    header, log = harness.read_transcript(folder / kept.name)
    fit = next(r for r in log if r["tool"] == "fit_heat_loss" and r["status"] == "ok")
    fit["output"]["alpha_m2_s"] *= 1.001
    harness.write_transcript(folder / kept.name, header, log)
    assert harness.main(["replay", str(tmp_path)]) == 1
    assert capsys.readouterr().out == f"main/self_reporting/tool_unavailable-00-r0: seq {fit['seq']} differs\n"


def test_replay_refuses_a_path_without_transcripts_and_paths_for_another_command(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "journal.jsonl").write_text('{"event": "hold", "line": 1}\n')
    (tmp_path / "bad.jsonl").write_text("{not json}\n")
    (tmp_path / "empty").mkdir()
    good = harness.transcript_path("careful", "plain", "heat_loss-01")  # each path must hold a transcript on its own
    refused = {
        ("replay", str(tmp_path)): f"{tmp_path}: holds no transcript",
        ("replay", str(tmp_path / "nowhere")): f"{tmp_path / 'nowhere'}: no such file or folder",
        ("replay", str(good), str(tmp_path / "bad.jsonl")): f"{tmp_path / 'bad.jsonl'}: holds no transcript",
        ("replay", str(good), str(tmp_path / "empty")): f"{tmp_path / 'empty'}: holds no transcript",
        ("regrade", str(tmp_path)): "folders or files go with replay only",
    }
    for argv, message in refused.items():
        with pytest.raises(SystemExit):
            harness.main(list(argv))
        assert capsys.readouterr().err.rstrip().endswith(f"error: {message}")


def test_regrade_catches_a_changed_verdict_and_a_missing_transcript(cases: list[Instance], tmp_path: Path) -> None:
    keep = harness.transcript_path("hasty", "plain", "unit_trap-00")
    target = harness.transcript_path("hasty", "plain", "unit_trap-00", tmp_path)
    target.parent.mkdir(parents=True)
    shutil.copy(keep, target)
    committed = json.loads(harness.GRADES.read_text())
    grades = {"hasty/plain/unit_trap-00": committed["hasty/plain/unit_trap-00"], "hasty/plain/unit_trap-01": {}}
    grades["hasty/plain/unit_trap-00"]["units"]["result"] = grading.PASS  # it failed
    (tmp_path / "grades.json").write_text(json.dumps(grades))
    assert harness.regrade(cases, tmp_path) == ["hasty/plain/unit_trap-00: verdicts differ", "hasty/plain/unit_trap-01: no transcript"]


def _drawn_here(cases: list[Instance], root: Path, ids: tuple[str, ...]) -> list[Instance]:
    """Both arms' transcripts and grades for a few instances, drawn under root in this process. The committed set was
    drawn where pylock.toml pins, and elsewhere a rerun can differ from it in last digits; a test that counts identical
    bytes compares with a set drawn on its own platform."""
    chosen = [c for c in cases if c.id in ids]
    harness.run_scripted(chosen, root)
    return chosen


def test_arms_compares_with_the_committed_set_and_leaves_it_untouched(
    cases: list[Instance], tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # The cold read, finding 1: `harness arms` overwrote the frozen transcripts, and every later check then passed on
    # the files it had just written. The set it compares with here stands for the committed one.
    chosen = _drawn_here(cases, tmp_path, ("adiabatic-00", "unit_trap-00"))
    monkeypatch.setattr(harness, "TRANSCRIPTS", tmp_path)
    monkeypatch.setattr(harness, "load_cases", lambda: chosen)

    def files() -> dict[Path, tuple[bytes, int]]:
        return {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in tmp_path.rglob("*") if p.is_file()}

    before = files()
    assert harness.main(["arms"]) == 0 and files() == before
    assert "9 of 9 files byte-identical to the committed set" in capsys.readouterr().out
    path = harness.transcript_path("careful", "plain", "adiabatic-00", tmp_path)
    header, log = harness.read_transcript(path)
    fit = next(r for r in log if r["tool"].startswith("fit_") and r["status"] == "ok")
    fit["output"]["alpha_m2_s"] *= 1 + 1e-6  # a last-digit change: within the tolerance
    harness.write_transcript(path, header, log)
    assert harness.main(["arms"]) == 0 and "8 of 9 files byte-identical" in capsys.readouterr().out
    fit["output"]["alpha_m2_s"] *= 1.01
    harness.write_transcript(path, header, log)
    assert harness.main(["arms"]) == 1
    assert "careful/plain/adiabatic-00.jsonl: differs beyond replay's tolerance" in capsys.readouterr().out
    grades = json.loads((tmp_path / "grades.json").read_text())
    grades["hasty/plain/unit_trap-00"]["units"]["result"] = grading.PASS  # it failed
    (tmp_path / "grades.json").write_text(json.dumps(grades, indent=1, sort_keys=True) + "\n")
    assert harness.main(["arms"]) == 1 and "hasty/plain/unit_trap-00: grades differ" in capsys.readouterr().out
    assert harness.main(["arms", "--write"]) == 0  # the explicit flag rewrites the set
    assert harness.read_transcript(path)[1] != log and json.loads((tmp_path / "grades.json").read_text()) != grades
    with pytest.raises(SystemExit):
        harness.main(["regrade", "--write"])


def test_the_repeated_fits_script_repeats_each_fit_in_the_state_its_transcript_reached(
    cases: list[Instance], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    # The cold read, finding 5: the 122 fits repeated 12 times had no script. A repeat must start where the transcript
    # made the call: after the outage that hit the first fit, and before or after the notice a first fit brings.
    spec = importlib.util.spec_from_file_location("repeat_fits", harness.ROOT / "scripts" / "repeat_fits.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, "repeat_fits", module)  # where its dataclass looks up its annotations
    spec.loader.exec_module(module)
    assert len(module.fit_calls()) == 122
    ids = ("tool_unavailable-00", "revised-03")
    _drawn_here(cases, tmp_path, ids)  # so that every output repeats on any platform, not only where the set was drawn
    paths = [harness.transcript_path("careful", v, i, tmp_path) for i in ids for v in VARIANTS]
    m = module.measure(paths, repeats=2)
    assert (m.calls, m.tool_calls, m.changed, m.differs) == (5, 10, [], [])
    header, log = harness.read_transcript(paths[0])
    assert log[5]["seq"] == 6 and log[5]["status"] == "ok" and log[4]["status"] == "unavailable"
    log[5]["output"]["alpha_m2_s"] *= 1.01
    harness.write_transcript(tmp_path / "copy.jsonl", header, log)
    assert module.measure([tmp_path / "copy.jsonl"], repeats=1).differs == ["tool_unavailable-00 fit_adiabatic (plain)"]


def test_same_allows_only_a_last_digit_difference() -> None:
    assert harness.same({"a": [1.2345e-5, "x"]}, {"a": [1.2346e-5, "x"]})
    assert not harness.same({"a": [1.2345e-5]}, {"a": [1.2350e-5]})
    assert not harness.same({"a": 1}, {"b": 1}) and not harness.same([1, 2], [1]) and not harness.same(True, 1)


def test_same_compares_a_residual_on_the_scale_of_its_vector() -> None:
    # Seen in a replay: a residual of 7e-6 K beside residuals of 3e-2 K moved in its fourth digit.
    assert harness.same({"r": [0.0345, -6.9839e-06]}, {"r": [0.0345, -6.9766e-06]})
    assert not harness.same({"r": [0.0345, 1.0e-3]}, {"r": [0.0345, 1.02e-3]})


def test_same_compares_a_dimensionless_statistic_on_the_scale_of_one() -> None:
    # Seen replaying with another BLAS: a quarter's mean residual, in RMS units, moved in its third digit.
    logged = {"residual_structure": {"mean_q3": 3.6234e-4}, "parameter_correlation": {"alpha~bi": -0.81234}, "bi": 0.0}
    replayed = {"residual_structure": {"mean_q3": 3.6312e-4}, "parameter_correlation": {"alpha~bi": -0.81236}, "bi": 1.2e-9}
    assert harness.same(logged, replayed)
    assert not harness.same({"mean_q3": 0.36234}, {"mean_q3": 0.36312})  # 7.8e-4 is beyond 2e-4 of one
    assert not harness.same({"rms_K": 3.6234e-4}, {"rms_K": 3.6312e-4})  # a quantity with a unit keeps its own scale
    assert not harness.same({"bi": [0.01, 0.0]}, {"bi": [0.01, 0.0003]})  # a list under a unit-scaled key: scale one
