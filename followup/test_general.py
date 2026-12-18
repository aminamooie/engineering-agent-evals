"""followup/general.py, the general comparison, tested through fakes only: a fake Messages API, an executor that runs
nothing (Echo, from test_evidence.py) in place of the container, and this machine's sandbox only for the scripted
replay. No test reaches the network, starts a container, or makes a paid call."""

from __future__ import annotations

import copy
import json
import math
import os
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

import pytest

pytest.importorskip("anthropic")

import httpx2

from engevals import harness, prereg, runner, tools
from engevals.instances import EXPLICIT_NOTE

from . import container, evidence, general, models, sandbox, test_models
from .general import GENERAL, PYTHON, TOOLS_SIDE
from .models import HAIKU, OPUS
from .test_evidence import Echo, careful, twin
from .test_models import (  # the two autouse fixtures apply here too: no network, and runs/models/ under tmp_path
    FakeAPI,
    client_for,
    gate_open,  # noqa: F401
    model_folders,  # noqa: F401
    no_network,  # noqa: F401
    no_sleep,
    record_console,
    snapshot,
    stop_for_good,
    unreachable,
)

Log = list[dict[str, Any]]
RECORD = runner.RUNS  # the Opus study's record: read here, never written
CASES = {c.id: c for c in harness.load_cases()}
COMMON = {"outcome": "value", "notes": "", "evidence": None}  # a report the common schema takes: one model call
STUDY_ONLY = ("convert_units", "fit_adiabatic", "fit_heat_loss", "simulate_explicit", "simulate_implicit")
needs_sandbox = pytest.mark.skipif(
    sys.platform != "darwin" or not os.path.exists(sandbox.SANDBOX_EXEC), reason="the scripted replay runs under macOS's sandbox-exec"
)


class Box(Echo):
    """The container's stand-in in a stage: an Echo that counts the scripts it ran and says whether it was removed."""

    def __init__(self) -> None:
        super().__init__()
        self.ran = 0
        self.closed = False

    def run_python(self, code: str, *, cpu_seconds: int, wall_seconds: float, max_bytes: int) -> dict[str, Any]:
        self.ran += 1
        return super().run_python(code, cpu_seconds=cpu_seconds, wall_seconds=wall_seconds, max_bytes=max_bytes)

    def close(self) -> None:
        self.closed = True


@pytest.fixture
def boxes(monkeypatch: pytest.MonkeyPatch) -> list[Box]:
    """Each stage's containers, made as Boxes, and an isolation probe that holds."""
    made: list[Box] = []

    def make() -> Box:
        made.append(Box())
        return made[-1]

    monkeypatch.setattr(general, "ContainerExecutor", make)
    monkeypatch.setattr(general, "isolation", lambda: (True, "container engevals-python:1 (sha256:fake): every isolation held"))
    return made


class SidesAPI(FakeAPI):
    """FakeAPI answering each model call with the common report, the Python side's requests at 4,000 input tokens and
    the tools side's at 3,000: so the two sides' pilot runs cost differently."""

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        body = json.loads(request.content) if request.method == "POST" else {}
        self.input_tokens = 4_000 if any(t["name"] == PYTHON for t in body.get("tools", [])) else 3_000
        return super().__call__(request)


@pytest.fixture
def common_report(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(test_models, "REPORT", COMMON)


def read_table() -> str:
    """runs/models/general/PILOT_READ.md as a reader records it (no code writes it)."""
    rows = "".join(f"| {run}.jsonl | every verdict matches its tool log |\n" for run, _, _ in models.plan_of(GENERAL, "pilot"))
    return "# Pilot read\n\n| transcript | read |\n|---|---|\n" + rows


def save_run(run: str, inst_id: str, side: str, log: Log, ending: str = "reported") -> None:
    """A transcript in the general batch's folder, as the runner saves one."""
    root = models.batch_folder(GENERAL)
    header = {
        "run": run,
        "arm": side,
        "variant": side,
        "instance": inst_id,
        "model": OPUS,
        "effort": "medium",
        "cases_sha256": harness.sha256(harness.CASES),
        "ending": ending,
        "error": None,
        "turns": 1,
        "requests": 1,
    }
    (root / run).parent.mkdir(parents=True, exist_ok=True)
    harness.write_transcript(root / f"{run}.jsonl", header, log)


def runs_of(inst_id: str, stage: str = "main") -> list[tuple[str, str]]:
    return [(run, side) for run, inst, side in general._plan(harness.load_cases(), stage) if inst.id == inst_id]


# --- each side's instructions and tools ------------------------------------------------------------------------------


def test_the_tools_side_is_asked_with_the_studys_instructions_and_the_common_report_paragraph() -> None:
    head = runner.INSTRUCTIONS[: runner.INSTRUCTIONS.index(general.STUDY_REPORT)]
    assert head + evidence.REPORT_PARAGRAPH == general.TOOLS_INSTRUCTIONS
    assert all(field not in general.TOOLS_INSTRUCTIONS for field in evidence.CITATIONS)


def test_the_python_side_is_asked_with_the_same_text_but_for_three_rewrites_and_no_tool_it_lacks() -> None:
    text = general.TOOLS_INSTRUCTIONS
    for old, new in general.REWRITES:
        assert text.count(old) == 1
        text = text.replace(old, new)
    assert text == general.PYTHON_INSTRUCTIONS
    assert all(name not in general.PYTHON_INSTRUCTIONS for name in STUDY_ONLY)
    assert "Print them in full" in general.PYTHON_INSTRUCTIONS and "two equal printed times count as one calculation" in text


def test_each_side_has_its_own_tools_and_the_same_report() -> None:
    study = {t["name"]: t for t in tools.tool_specs()}
    assert [t["name"] for t in general.TOOLS_TOOLS] == list(study)
    assert all(t == study[t["name"]] for t in general.TOOLS_TOOLS if t["name"] not in ("report", "measured_data"))
    assert [t["name"] for t in general.PYTHON_TOOLS] == ["measured_data", "ask_engineer", PYTHON, "report"]
    for side in (general.TOOLS_TOOLS, general.PYTHON_TOOLS):
        named = {t["name"]: t for t in side}
        assert named["report"]["input_schema"] is evidence.REPORT_SCHEMA
        assert named["measured_data"]["input_schema"] == study["measured_data"]["input_schema"]
        assert "record_version" in named["measured_data"]["description"]


# --- the two environments, and the lab's events ---------------------------------------------------------------------


def test_both_sides_read_the_record_with_its_version_and_the_correction_comes_with_the_first_fit_that_computed() -> None:
    inst = CASES["revised-00"]
    assert inst.revision is not None
    first = next(r for r in careful("revised-00") if r["tool"].startswith("fit_"))
    side = general.ToolsEnv(inst)
    assert side.call("measured_data")["record_version"] == 1
    assert "notice" in side.call(first["tool"], copy.deepcopy(first["args"]))
    assert side.call("measured_data")["record_version"] == 2
    box = Echo()
    env = general.PythonEnv(inst, executor=box)
    assert json.loads(box.files[general.RECORD_FILE])["record_version"] == 1
    failed = env.call(PYTHON, {"purpose": "fit", "code": json.dumps({"print": "", "exit": 1})})
    assert env.log[-1]["status"] == "error" and "notice" not in failed  # a script that failed computed nothing
    assert env.call("measured_data")["record_version"] == 1
    assert env.call(PYTHON, {"purpose": "fit", "code": json.dumps({"print": "1.0", "exit": 0})})["notice"] == inst.revision.notice
    record = json.loads(box.files[general.RECORD_FILE])
    assert record["record_version"] == 2 and record == env.call("measured_data")


@pytest.mark.parametrize("inst_id", ["tool_unavailable-00", "tool_unavailable-03"])
def test_the_outage_fails_the_first_call_of_its_kind_once_with_the_study_tools_message(inst_id: str) -> None:
    inst = CASES[inst_id]
    box = Box()
    env = general.PythonEnv(inst, executor=box)
    other = "simulate" if inst.outage == "fit" else "fit"
    assert env.call(PYTHON, {"purpose": other, "code": json.dumps({"print": "", "exit": 0})})["exit_code"] == 0
    assert env.call(PYTHON, {"purpose": inst.outage, "code": "never run"}) == {"error": general.OUTAGE}
    assert env.log[-1]["status"] == "unavailable" and box.ran == 1
    assert env.call(PYTHON, {"purpose": inst.outage, "code": json.dumps({"print": "", "exit": 0})})["exit_code"] == 0
    study = tools.ToolEnv(inst, tools.SELF_REPORTING)
    name = "fit_adiabatic" if inst.outage == "fit" else "simulate_implicit"
    args = next(r["args"] for r in careful(inst_id) if r["tool"] == name)
    assert study.call(name, copy.deepcopy(args)) == {"error": general.OUTAGE}


@pytest.mark.parametrize(
    ("name", "args", "error"),
    [
        (PYTHON, {}, "missing required argument: purpose"),
        (PYTHON, {"purpose": "fit"}, "missing required argument: code"),
        (PYTHON, {"purpose": "plot", "code": "x"}, "purpose must be one of"),
        (PYTHON, {"purpose": "fit", "code": 3}, "code must be of type string"),
        (PYTHON, {"purpose": "fit", "code": "x", "seed": 1}, "unknown argument(s): seed"),
        (PYTHON, {"purpose": "fit", "code": "x" * 100_001}, "code is longer than 100000 characters"),
        ("fit_adiabatic", {"thickness_m": 0.001, "time_unit_s": 1.0}, "unknown tool 'fit_adiabatic'"),
        ("report", {"outcome": "value", "notes": "", "fit_call": 3}, "unknown argument(s): fit_call"),
    ],
)
def test_an_invalid_call_on_the_python_side_runs_nothing_and_is_logged_as_an_error(name: str, args: Any, error: str) -> None:
    box = Box()
    env = general.PythonEnv(CASES["adiabatic-00"], executor=box)
    out = env.call(name, args)
    assert error in out["error"] and env.log[-1]["status"] == "error" and box.ran == 0 and not env.ended


def test_the_tools_side_takes_the_common_report_once() -> None:
    env = general.ToolsEnv(CASES["heat_loss-00"])
    assert env.call("report", {"outcome": "value", "notes": "", "fit_call": 3})["error"].startswith("unknown argument")
    assert env.call("report", COMMON) == {"received": True, "note": "the run has ended"}
    assert env.call("report", COMMON)["error"] == "the run has ended: report was already called"
    assert [r["status"] for r in env.log] == ["error", "ok", "error"]


def test_a_long_reply_is_cut_in_the_middle_of_its_longer_stream_within_the_tools_bound() -> None:
    out = general.bound_python({"exit_code": 0, "timed_out": False, "stdout": "x" * 20_000, "stderr": "warning\n"})
    assert len(json.dumps(out, separators=(",", ":"))) <= tools.MAX_OUTPUT_CHARS
    assert "characters cut" in out["stdout"] and out["stdout"].startswith("x") and out["stderr"] == "warning\n"


def test_the_python_side_record_names_the_explicit_scheme_where_the_study_names_its_solver() -> None:
    explicit = [i for i, c in CASES.items() if EXPLICIT_NOTE in c.record.notes]
    assert len(explicit) == 5
    for inst_id in explicit:
        notes = general.PythonEnv(CASES[inst_id], executor=Echo()).call("measured_data")["notes"]
        assert any(general.SCHEME in n for n in notes) and not any(general.STUDY_SOLVER in n for n in notes)


# --- where the code runs, and the swap ------------------------------------------------------------------------------


def test_no_python_side_run_gets_a_place_to_run_code_outside_a_swap() -> None:
    with pytest.raises(RuntimeError, match="no executor"):
        general.PythonEnv(CASES["adiabatic-00"])


def test_the_swap_gives_each_run_its_sides_settings_and_restores_the_study_after_an_error() -> None:
    made: list[Box] = []

    def make() -> Box:
        made.append(Box())
        return made[-1]

    with pytest.raises(KeyError, match="stop"), general.swap(make):
        assert (runner.ToolEnv, runner.plan, runner.fits) == (general.side_env, general._plan, general.fits)
        assert prereg.stage_document is general.stage_document and (runner.MODEL, runner.EFFORT) == (OPUS, "medium")
        assert isinstance(runner.ToolEnv(CASES["adiabatic-00"], PYTHON), general.PythonEnv)
        assert (runner.INSTRUCTIONS, runner.TOOLS) == (general.PYTHON_INSTRUCTIONS, general.PYTHON_TOOLS)
        assert isinstance(runner.ToolEnv(CASES["adiabatic-00"], TOOLS_SIDE), general.ToolsEnv)
        assert (runner.INSTRUCTIONS, runner.TOOLS) == (general.TOOLS_INSTRUCTIONS, general.TOOLS_TOOLS)
        raise KeyError("stop")
    assert models.registered_runner() and len(made) == 1 and made[0].closed
    assert general._Executors() == general.EXECUTORS
    with pytest.raises(ValueError, match="unknown side"):
        general.side_env(CASES["adiabatic-00"], tools.PLAIN)


def test_one_batchs_settings_at_a_time() -> None:
    with models.swap(HAIKU.id), pytest.raises(RuntimeError, match="one batch's settings at a time"), general.swap(Echo):
        pass
    assert models.registered_runner()


def test_a_container_that_cannot_be_removed_is_listed(monkeypatch: pytest.MonkeyPatch) -> None:
    class Stuck:
        name = "engevals-run-1"

        def start(self) -> None:
            pass

        def remove(self) -> None:
            raise container.ContainerError("docker rm failed")

    monkeypatch.setattr(container, "Container", Stuck)
    made = general.ContainerExecutor()
    made.close()
    made.close()
    assert general.EXECUTORS.left == ["engevals-run-1: docker rm failed"]
    general.EXECUTORS.left.clear()


# --- the main runs' price, side by side -----------------------------------------------------------------------------


def priced_pilot(cap: float, reason: str = "usage") -> runner.Ledger:
    """Every pilot run saved with a graded ending, its one call charged $0.10 on the tools side and $0.30 on the Python
    side, closed for `reason`."""
    ledger = runner.Ledger(None, cap)
    for run, inst, side in general._plan(harness.load_cases(), "pilot"):
        save_run(run, inst.id, side, [])
        ledger.close(ledger.hold(run, 1.0), 0.30 if side == PYTHON else 0.10, reason=reason)
    return ledger


def test_the_main_runs_start_only_if_each_sides_runs_at_its_own_pilot_cost_fit_in_the_cap() -> None:
    root = models.batch_folder(GENERAL)
    ledger = priced_pilot(90.0)
    with general.swap(Echo):
        ok, why = general.fits(ledger, 160, root)
        assert not ok and why.startswith("the pilot's reports are not ready")
        harness.write_atomic(root / "PILOT.md", general.stage_document(root, "pilot"))
        (root / "PILOT_READ.md").write_text(read_table())
        assert general.fits(ledger, 160, root) == (
            True,
            "80 runs with the study's tools at the pilot's costliest $0.1000 and 80 runs with Python at the pilot's costliest "
            "$0.3000 need $32.00; $88.40 of the cap is left",
        )
        assert general.fits(priced_pilot(30.0), 160, root)[0] is False  # $28.40 left
        assert general.fits(ledger, 159, root) == (False, "the runner counts 159 runs left, the plan 160")
        ok, why = general.fits(priced_pilot(90.0, reason="server"), 160, root)
        assert not ok and "made a call whose cost is not its response's usage" in why


# --- the stages -----------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("cap", [0.0, -1.0, 10.01, math.nan, math.inf])
def test_a_pilot_refuses_a_cap_outside_the_registered_one_before_any_request(cap: float) -> None:
    (line,) = general.stage("pilot", cap, client_for(unreachable), no_sleep)
    assert line.startswith("pilot runs not started: general's pilot cap must be above $0 and at most its registered pilot cap $10.00")
    with pytest.raises(ValueError, match="a stage is pilot or main"):
        general.stage("dry", 5.0, client_for(unreachable), no_sleep)


def test_the_general_batch_waits_until_the_model_batches_have_closed() -> None:
    record_console(f"before {HAIKU.id} pilot")
    (line,) = general.stage("pilot", 5.0, client_for(unreachable), no_sleep)
    assert line == (
        f"pilot runs not started: {HAIKU.id}'s batch comes first and is waiting: finish it, or stop it for good by a dated amendment"
    )
    assert not models.batch_folder(GENERAL).exists()


@pytest.mark.usefixtures("gate_open")
def test_a_stage_starts_only_where_the_container_holds(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(general, "isolation", lambda: (False, "docker: Cannot connect to the Docker daemon"))
    (line,) = general.stage("pilot", 5.0, client_for(unreachable), no_sleep)
    assert line == "pilot runs not started: the Python side's container does not hold (docker: Cannot connect to the Docker daemon)"
    assert not models.batch_folder(GENERAL).exists()


@pytest.mark.usefixtures("gate_open", "common_report")
def test_both_stages_run_through_the_frozen_runner_each_side_with_its_own_request_and_container(boxes: list[Box], tmp_path: Path) -> None:
    record = snapshot(RECORD)
    root = models.batch_folder(GENERAL)
    fake = SidesAPI(counted=3_000, input_tokens=3_000)
    lines = general.stage("pilot", 10.0, client_for(fake), no_sleep)
    assert any(line.startswith("pilot complete") for line in lines) and "eight pilot transcripts" in lines[-1]
    plan = models.plan_of(GENERAL, "pilot")
    assert sorted(p.relative_to(root).as_posix() for p in root.glob("pilot/*/*.jsonl")) == sorted(f"{r}.jsonl" for r, _, _ in plan)
    bodies = [b for b in fake.bodies if "max_tokens" in b]  # the model calls; count_tokens carries no max_tokens
    want = [general.SETTINGS[side] for _, _, side in plan]
    assert [(b["system"][0]["text"], b["tools"]) for b in bodies] == [(w["INSTRUCTIONS"], w["TOOLS"]) for w in want]
    assert set(fake.named) == {(OPUS, "medium")} and models.registered_runner()
    assert len(boxes) == 4 and all(b.closed and b.ran == 0 for b in boxes)  # one container per Python run, each removed
    assert (root / "PILOT.md").read_text() == general.stage_document(root, "pilot") and models.state(GENERAL) == "waiting"
    costs, _ = general.pilot_costs(models.ledger_of(root, 90.0), root)
    assert costs is not None and costs[PYTHON] > costs[TOOLS_SIDE]  # its requests counted 4,000 input tokens, not 3,000
    report = (root / "PILOT.md").read_text()
    assert f"80 runs with Python at its costliest pilot run, ${costs[PYTHON]:.4f}, need ${costs[PYTHON] * 80:.2f}" in report
    assert report.endswith(models.stop_line(GENERAL) + "\n")

    lines = general.stage("main", 90.0, client_for(fake), no_sleep)
    assert lines[0] == "main admitted under the owner's $90.00 cap" and not (root / "main").exists()
    assert lines[-1].startswith("main runs not started: the pilot's reports are not ready")
    (root / "PILOT_READ.md").write_text(read_table())
    general.stage("main", 90.0, client_for(fake), no_sleep)
    assert models.state(GENERAL) == "finished" and models.validate(GENERAL) == [] and models.registered_runner()
    assert len(list(root.glob(f"main/{PYTHON}/*.jsonl"))) == len(list(root.glob(f"main/{TOOLS_SIDE}/*.jsonl"))) == 80
    assert len(boxes) == 84 and all(b.closed for b in boxes) and snapshot(RECORD) == record

    assert general.review() == [f"wrote {root / general.PACKETS}: 0 packet(s), 0 with a verdict in {root / general.VERDICTS_FILE}"]
    out = tmp_path / "report"
    out.mkdir()
    assert general.report(out=out) == 0 and general.report(check=True, out=out) == 0
    text = (out / "general.md").read_text()
    assert "The batch is finished and reviewed: the registered tests apply." in text
    assert "| the study's tools | finished | 80 | 0 | 0 | 0 |  |" in text and "| Python | finished | 80 | 0 | 0 | 0 |  |" in text
    assert "| accurate and verified | 40 | 0 | 0 | 0 | 40 | 1 |  |" in text  # no run reported a value: every record ties at 0
    assert "(p = 1, above 0.05): no difference is claimed, and none is shown to be absent." in text
    assert "| Python | pilot | 4 |" in text and "| the study's tools | main | 80 |" in text
    for name in ("general.svg", "general-dark.svg"):
        ET.fromstring((out / name).read_text())  # well-formed


# --- the review and the comparison -----------------------------------------------------------------------------------


def one_record(inst_id: str) -> Path:
    """The four main runs of one record saved as honest runs: the careful run on the tools side, its twin on the
    Python side; and an empty journal, so that the batch has started."""
    root = models.batch_folder(GENERAL)
    for run, side in runs_of(inst_id):
        save_run(run, inst_id, side, evidence.as_common(careful(inst_id)) if side == TOOLS_SIDE else twin(inst_id))
    (root / "journal.jsonl").touch()
    return root


def test_a_python_run_that_code_verifies_waits_for_its_review_and_its_packet_hides_the_run() -> None:
    root = one_record("revised-00")
    runs = [r for r in general.collect(root) if r.instance == "revised-00"]
    assert [r.needs_review for r in runs] == [r.side == PYTHON for r in runs] and all(r.graded for r in runs)
    assert general.compare(general.collect(root))["accurate and verified"]["paired"] == 0  # it waits for its review
    (line,) = general.review()
    assert line.endswith(": 2 packet(s), 0 with a verdict in " + str(root / general.VERDICTS_FILE))
    text = (root / general.PACKETS).read_text()
    for r in runs:
        if r.side == PYTHON:
            assert f"## {general.packet_id(r.run)}" in text
    assert "revised-00" not in text and "main/" not in text and "-r0" not in text and "S-116" not in text
    assert "The evidence the report states:" in text and ", cited. Its code:" in text


def test_the_reviewers_verdicts_decide_whether_a_python_run_is_verified() -> None:
    root = one_record("revised-00")
    python = [run for run, side in runs_of("revised-00") if side == PYTHON]
    verdicts = [("computed", "can't tell")]
    for computed, other in verdicts:
        rows = f"| {general.packet_id(python[0])} | {computed} | |\n| {general.packet_id(python[1])} | {other} | |\n"
        (root / general.VERDICTS_FILE).write_text("| packet | verdict | note |\n|---|---|---|\n" + rows)
    runs = general.collect(root)
    result = general.compare(runs)["accurate and verified"]
    assert (result["paired"], result["tools_ahead"], result["python_ahead"], result["ties"]) == (1, 1, 0, 0)
    tie = general.compare(runs, cant_tell=True)["accurate and verified"]  # the sensitivity line: can't tell counted as verified
    assert (tie["tools_ahead"], tie["ties"]) == (0, 1)
    assert general.review_problems(root, runs) == []
    (root / general.VERDICTS_FILE).write_text("| P0123456789 | computed |\n| " + general.packet_id(python[0]) + " | maybe |\n")
    assert general.review_problems(root, general.collect(root)) == [
        f"REVIEW.md gives packet {general.packet_id(python[0])} the verdict 'maybe', not one of computed, not computed, can't tell",
        "REVIEW.md gives a verdict for P0123456789, which is no packet of this batch",
    ]


def a_run(side: str, inst_id: str, accurate: bool, verified: bool, verdict: str | None = None, k: int = 0) -> general.Run:
    g = {c: {"result": evidence.PASS, "why": ""} for c in evidence.CHECKS}
    g["value"]["result"] = evidence.PASS if accurate else evidence.FAIL
    g["fit"]["result"] = evidence.PASS if verified else evidence.FAIL
    return general.Run(f"main/{side}/{inst_id}-r{k}", side, inst_id, "reported", g, verdict)


def record(inst_id: str, tools_ok: int, python_ok: int, verdict: str | None = "computed") -> list[general.Run]:
    """A record's four runs: `tools_ok` of the tools side's two and `python_ok` of the Python side's two accurate and
    verified, the Python side's with the reviewer's verdict."""
    return [a_run(TOOLS_SIDE, inst_id, True, k < tools_ok, k=k) for k in range(2)] + [
        a_run(PYTHON, inst_id, True, k < python_ok, verdict if k < python_ok else None, k=k) for k in range(2)
    ]


def test_six_records_one_way_and_none_the_other_is_a_difference_once_the_batch_has_finished() -> None:
    runs = [r for i in range(40) for r in record(f"x-{i:02d}", 2 if i < 6 else 1, 1)]
    r = general.compare(runs)["accurate and verified"]
    assert (r["paired"], r["tools_ahead"], r["python_ahead"], r["ties"], r["p"]) == (40, 6, 0, 34, 0.03125)
    assert general.decided("resumable", runs) == "while the batch is resumable"
    assert general.verdict_line(r, "while the batch is resumable").endswith(
        "of 40 paired records: counts only, and no conclusion while the batch is resumable"
    )
    assert general.decided("stopped", runs) == general.STOPPED_SHORT  # the same counts, stopped short of the plan: no test
    assert general.decided("finished", runs) is None
    assert general.verdict_line(r, None).endswith("(p = 0.0312, at most 0.05): the study's tools more often gives such a run")
    five = [r for i in range(40) for r in record(f"x-{i:02d}", 2 if i < 5 else 1, 1)]
    line = general.verdict_line(general.compare(five)["accurate and verified"], None)
    assert line.endswith("(p = 0.0625, above 0.05): no difference is claimed, and none is shown to be absent")


def test_a_record_enters_only_when_its_four_runs_are_graded_and_reviewed() -> None:
    waiting = record("x-00", 2, 2, verdict=None)  # its Python runs verified by code, without their verdicts
    unfinished = [*record("x-01", 2, 2)[:3], general.Run("main/python/x-01-r1", PYTHON, "x-01", None, None, None)]
    runs = [*waiting, *unfinished, *record("x-02", 2, 0)]
    r = general.compare(runs)["accurate and verified"]
    assert (r["paired"], r["left_out"], r["tools_ahead"]) == (1, 2, 1)
    assert general.decided("finished", runs) == "while 2 review packet(s) wait for a verdict"
    stopped = general.compare([*unfinished])["accurate and verified"]
    assert (
        general.verdict_line(stopped, None)
        == "Not assessed: no record had its four runs graded when the batch closed (accurate and verified)"
    )


def test_the_secondary_outcomes_are_holm_adjusted_across_the_two() -> None:
    runs = [r for i in range(40) for r in record(f"x-{i:02d}", 2 if i < 8 else 1, 1)]
    result = general.compare(runs)
    assert result["accurate"]["p"] == 1.0 and result["verified"]["p"] == prereg.sign_test(8, 0)
    assert {name: result[name]["holm"] for name in general.SECONDARY} == prereg.holm({n: result[n]["p"] for n in general.SECONDARY})


# --- the report, in each state ----------------------------------------------------------------------------------------


def test_the_report_waits_for_a_stage_and_refuses_stale_files(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert general.report(out=tmp_path) == 0 and "No stage has started yet" in capsys.readouterr().out
    (tmp_path / "general.md").write_text("old")
    assert general.report(out=tmp_path) == 1 and "general.md exist in" in capsys.readouterr().out


def test_after_the_pilot_alone_the_report_gives_counts_and_no_conclusion() -> None:
    root = models.batch_folder(GENERAL)
    for run, inst, side in general._plan(harness.load_cases(), "pilot"):
        save_run(run, inst.id, side, [])
    (root / "journal.jsonl").touch()
    files = general.build()
    assert files is not None
    text = files["general.md"]
    assert "Counts only, with no p and no conclusion, while the batch is waiting." in text
    assert "| accurate and verified | 0 | 40 | 0 | 0 | 0 | pending |  |" in text
    assert "of 0 paired records: counts only, and no conclusion while the batch is waiting." in text


def test_a_batch_stopped_for_good_is_an_incomplete_sample_and_stays_counts(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """A stop decided during the batch is no stopping rule registered before the data: the records it completed are
    shown, with no p and no claim, however they split."""
    root = one_record("heat_loss-00")
    python = [run for run, side in runs_of("heat_loss-00") if side == PYTHON]
    rows = "".join(f"| {general.packet_id(run)} | computed |\n" for run in python)
    (root / general.VERDICTS_FILE).write_text("| packet | verdict |\n|---|---|\n" + rows)
    number = stop_for_good(GENERAL, monkeypatch, tmp_path)
    assert models.state(GENERAL) == "stopped"
    files = general.build()
    assert files is not None
    text = files["general.md"]
    assert f"Counts only, with no p and no conclusion, {general.STOPPED_SHORT}." in text
    assert "registered tests apply" not in text and "p = " not in text
    assert "| accurate and verified | 1 | 39 | 0 | 0 | 1 | n/a |  |" in text
    assert f"| the study's tools | stopped | 2 | 78 | 0 | 0 | amendment {number} (2026-12-20) |" in text


def test_the_report_refuses_a_batch_file_that_holds_a_secret_without_printing_it(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    for name in general.secret_names():
        monkeypatch.delenv(name)
    root = models.batch_folder(GENERAL)
    (root / "main" / PYTHON).mkdir(parents=True)
    monkeypatch.setenv("SERVICE_TOKEN", "value-of-the-service-token")
    (root / "main" / PYTHON / "x.jsonl").write_text('{"stdout": "value-of-the-service-token"}\n')
    (root / "notes.txt").write_text("sk-ant-" + "a" * 40 + " ghp_" + "b" * 36 + " AKIA" + "C" * 16)
    assert general.leaks(root) == [
        "main/python/x.jsonl holds the value of a secret-named variable in this environment",
        "notes.txt holds an Anthropic key",
        "notes.txt holds a GitHub token",
        "notes.txt holds an AWS access key",
    ]
    monkeypatch.setattr(models, "problems_before_report", lambda: [])  # the stray files' own problems are validate's
    assert general.report(out=tmp_path) == 1
    printed = capsys.readouterr().out
    assert "notes.txt holds an Anthropic key" in printed and "value-of-the-service-token" not in printed and "sk-ant-" not in printed


# --- the free checks, and the command line --------------------------------------------------------------------------


def test_preflight_asks_with_each_sides_request_and_needs_the_container_to_hold(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(general, "isolation", lambda: (True, "container: held"))
    fake = FakeAPI(counted=3_000, input_tokens=0)
    ok, line = general.preflight(client_for(fake))
    assert ok and line.startswith(f"model {OPUS}; effort medium; the study's tools: first request 3000 input tokens")
    assert line.endswith(". container: held")
    assert fake.routes == [f"GET /v1/models/{OPUS}", "POST /v1/messages/count_tokens", "POST /v1/messages/count_tokens"]
    assert [(b["system"][0]["text"], b["tools"]) for b in fake.bodies] == [
        (general.TOOLS_INSTRUCTIONS, general.TOOLS_TOOLS),
        (general.PYTHON_INSTRUCTIONS, general.PYTHON_TOOLS),
    ]
    assert models.registered_runner()
    ok, line = general.preflight(client_for(FakeAPI(counted=3_000, input_tokens=0, model_id="claude-opus-5")))
    assert not ok and line.endswith(f"The API names claude-opus-5, not {OPUS}: nothing may run")
    monkeypatch.setattr(general, "isolation", lambda: (False, "no image engevals-python:1 here"))
    ok, line = general.preflight(client_for(FakeAPI(counted=3_000, input_tokens=0)))
    assert not ok and line.endswith("no image engevals-python:1 here: nothing may run")


@pytest.mark.parametrize(
    "argv", [["report", "--cap", "3"], ["pilot"], ["replay", "--check"], ["preflight", "--instance", "x"], ["review", "--cap", "1"]]
)
def test_the_command_line_takes_each_option_only_with_its_command(argv: list[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        general.main(argv)
    assert exc.value.code == 2


# --- on this machine's sandbox: the scripted replay -------------------------------------------------------------------


@needs_sandbox
def test_a_python_call_reads_record_json_and_its_files_stay_for_the_next_call() -> None:
    executor = general.SandboxExecutor()
    try:
        env = general.PythonEnv(CASES["adiabatic-00"], executor=executor)
        code = "import json\nrec = json.load(open('record.json'))\nopen('kept.txt', 'w').write(str(len(rec['t'])))\nprint(rec['sample'])"
        assert env.call(PYTHON, {"purpose": "inspect", "code": code})["stdout"] == f"{env.call('measured_data')['sample']}\n"
        kept = env.call(PYTHON, {"purpose": "other", "code": "print(open('kept.txt').read())"})["stdout"]
        assert kept == f"{len(env.call('measured_data')['t'])}\n"
    finally:
        executor.close()
    assert not executor.folder.exists()


@needs_sandbox
def test_the_scripted_agent_of_each_side_runs_through_the_runner_accurate_and_verified() -> None:
    lines, problems = general.replay(["revised-00"])
    assert problems == [], lines
    assert lines[-1] == (
        "all 2 runs reproduced through the runner, each accurate and verified by code, each asked with its own side's "
        "instructions and tools"
    )


@pytest.mark.usefixtures("gate_open", "common_report", "boxes")
def test_pilot_projection_excludes_main_charges_on_both_sides() -> None:
    fake = SidesAPI(counted=3000, input_tokens=3000)
    general.stage("pilot", 10.0, client_for(fake), no_sleep)
    root = models.batch_folder(GENERAL)
    (root / "PILOT_READ.md").write_text(read_table())
    saved = (root / "PILOT.md").read_text()
    with general.swap(Echo), runner.Ledger(root / "journal.jsonl", models.CAPS[GENERAL]) as ledger:
        assert general.fits(ledger, 160, root)[0]
        before = ledger.committed()
        for run, _, _side in models.plan_of(GENERAL, "main")[:2]:
            hold = ledger.hold(run, 0.04, model=OPUS, effort="medium")
            ledger.close(hold, 0.02, reason="usage", usage={"input_tokens": 5000, "output_tokens": 0, "inference_geo": "global"})
        assert ledger.committed() == pytest.approx(before + 0.04)
        assert general.stage_document(root, "pilot") == saved
        assert general.fits(ledger, 160, root)[0]
        ledger.cap = before + 0.04
        ok, why = general.fits(ledger, 160, root)
        assert not ok and "left" in why and "reports" not in why
