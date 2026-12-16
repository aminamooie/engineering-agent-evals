"""followup/general.py, tested only through fake transports: no test reaches the network, and none makes a paid call.
The tests that run the agent's Python need macOS's sandbox-exec and are skipped elsewhere (CI runs on Linux); the rest
stand a fake in for sandbox.run_python."""

from __future__ import annotations

import copy
import json
import math
import os
import signal
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path
from typing import Any

import pytest

pytest.importorskip("anthropic")

from engevals import grading, harness, prereg, runner, tools
from engevals.instances import EXPLICIT_NOTE

from . import general, models, sandbox
from .general import GENERAL, NOT_GRADED, PYTHON, SHARED
from .models import HAIKU, OPUS
from .test_models import (  # the two autouse fixtures apply here too: no network, and runs/models/ under tmp_path
    FakeAPI,
    client_for,
    gate_open,  # noqa: F401
    model_folders,  # noqa: F401
    no_network,  # noqa: F401
    no_sleep,
    record_console,
    snapshot,
    unreachable,
)

RECORD = runner.RUNS  # the Opus study's record: read here, never written
CASES = {c.id: c for c in harness.load_cases()}
needs_sandbox = pytest.mark.skipif(
    sys.platform != "darwin" or not os.path.exists(sandbox.SANDBOX_EXEC), reason="the agent's Python runs only under macOS's sandbox-exec"
)


class FakePython:
    """sandbox.run_python's stand-in: it records each call's code and answers from `answers` in turn, a script that
    exits 0 and prints nothing once they run out."""

    def __init__(self) -> None:
        self.codes: list[str] = []
        self.answers: list[dict[str, Any]] = []

    def __call__(self, code: str, folder: Path, **limits: Any) -> dict[str, Any]:
        self.codes.append(code)
        out = {"exit_code": 0, "stdout": "", "stderr": "", "timed_out": False, "truncated": False}
        return out | (self.answers.pop(0) if self.answers else {})


@pytest.fixture
def fake_python(monkeypatch: pytest.MonkeyPatch) -> FakePython:
    fake = FakePython()
    monkeypatch.setattr(sandbox, "run_python", fake)
    return fake


def clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """This process's environment without the variables named like a secret, which a stage refuses to start with."""
    for name in general.secret_names():
        monkeypatch.delenv(name)


def call(purpose: str, code: str = "pass") -> dict[str, str]:
    return {"purpose": purpose, "code": code}


def study_record(inst: Any, revised: bool = False) -> dict[str, Any]:
    """The plain tools' measured_data reply, before or after the lab's correction."""
    env = tools.ToolEnv(inst, tools.PLAIN)
    env.revised = revised
    return env.call("measured_data")


def renamed(record: dict[str, Any]) -> dict[str, Any]:
    return {**record, "notes": [n.replace(general.STUDY_SOLVER, general.SCHEME) for n in record["notes"]]}


# --- the agent: its instructions and tools ------------------------------------------------------------------------


def test_the_instructions_are_the_studys_but_for_three_rewrites() -> None:
    text = general.INSTRUCTIONS
    assert all(text.count(new) == 1 for _, new in general.REWRITES)
    back = text
    for old, new in reversed(general.REWRITES):
        back = back.replace(new, old)
    assert back == runner.INSTRUCTIONS  # every other word is the study's
    assert "Convert every quantity to SI before it goes into a calculation." in text and "record.json" in text
    with pytest.raises(RuntimeError, match="exactly once"):
        general._instructions(runner.INSTRUCTIONS.replace("into a tool.", "into a tool or a table."))


def test_the_tools_are_the_record_the_engineer_python_and_the_studys_report() -> None:
    assert [t["name"] for t in general.TOOLS] == ["measured_data", "ask_engineer", "python", "report"]
    assert all(general.SCHEMAS[n] is tools.SCHEMAS[n] for n in ("measured_data", "ask_engineer", "report"))
    assert all(general.DESCRIPTIONS[n] == tools.DESCRIPTIONS[n] for n in ("measured_data", "ask_engineer"))
    assert general.PYTHON_SCHEMA["properties"]["purpose"]["enum"] == ["fit", "simulate", "inspect", "other"]


@pytest.mark.parametrize(
    ("args", "error"),
    [
        ({"purpose": "fit"}, "missing required argument: code"),
        ({"code": "print(1)"}, "missing required argument: purpose"),
        ({"purpose": "fit", "code": "1", "timeout": 5}, "unknown argument(s): timeout"),
        ({"purpose": "plot", "code": "1"}, "purpose must be one of ['fit', 'simulate', 'inspect', 'other']"),
        ({"purpose": "fit", "code": 3}, "code must be of type string"),
        ({"purpose": "fit", "code": "x" * (general.MAX_CODE_CHARS + 1)}, "code is longer than 100000 characters"),
        ([1], "arguments must be an object"),
    ],
)
def test_an_invalid_python_call_runs_nothing_and_is_logged_as_an_error(args: Any, error: str, fake_python: FakePython) -> None:
    env = general.GeneralEnv(CASES["adiabatic-00"], PYTHON)
    assert env.call(PYTHON, args) == {"error": error}
    assert env.log[-1]["status"] == "error" and fake_python.codes == []


def test_the_studys_calculation_tools_are_not_the_general_agents() -> None:
    env = general.GeneralEnv(CASES["adiabatic-00"], PYTHON)
    assert env.call("fit_adiabatic", {"thickness_m": 0.002, "time_unit_s": 1.0}) == {"error": "unknown tool 'fit_adiabatic'"}
    with pytest.raises(ValueError, match="the general agent's is 'python'"):
        general.GeneralEnv(CASES["adiabatic-00"], tools.PLAIN)


# --- the record, and record.json ------------------------------------------------------------------------------------


@pytest.mark.parametrize("case", list(CASES))
def test_the_record_and_record_json_are_the_plain_tools_record_but_for_the_solvers_name(case: str) -> None:
    inst = CASES[case]
    env = general.GeneralEnv(inst, PYTHON)
    ours = env.call("measured_data")
    assert ours == renamed(study_record(inst))
    assert json.loads((env.folder / general.RECORD_FILE).read_text()) == ours
    assert not any("simulate_explicit" in note for note in ours["notes"])


def test_five_records_name_the_explicit_scheme_where_the_study_names_its_solver() -> None:
    note = EXPLICIT_NOTE.replace(general.STUDY_SOLVER, general.SCHEME)
    study = [c.id for c in CASES.values() if EXPLICIT_NOTE in study_record(c)["notes"]]
    ours = [c.id for c in CASES.values() if note in general.GeneralEnv(c, PYTHON).call("measured_data")["notes"]]
    assert len(study) == 5 and ours == study


# --- python calls -------------------------------------------------------------------------------------------------


def test_a_python_call_succeeds_on_exit_code_0_and_fails_on_any_other(fake_python: FakePython) -> None:
    env = general.GeneralEnv(CASES["adiabatic-00"], PYTHON)
    fake_python.answers = [{"stdout": "4\n"}, {"exit_code": 1, "stderr": "ZeroDivisionError: division by zero\n"}]
    assert env.call(PYTHON, call("inspect", "print(2 + 2)")) == {"exit_code": 0, "timed_out": False, "stdout": "4\n", "stderr": ""}
    assert env.call(PYTHON, call("fit", "1 / 0"))["exit_code"] == 1
    assert [r["status"] for r in env.log] == ["ok", "error"] and fake_python.codes == ["print(2 + 2)", "1 / 0"]


@pytest.mark.parametrize(
    ("answer", "note"),
    [
        ({"exit_code": None, "timed_out": True}, "stopped at the 120 s limit on the call's time"),
        ({"exit_code": -signal.SIGXCPU}, "stopped at the 60 s limit on CPU time"),
        ({"exit_code": -signal.SIGXFSZ}, "stopped: a file passed the 64 MB limit"),
        ({"truncated": True}, "the script printed more than 1,000,000 bytes to a stream; only the first 1,000,000 were kept"),
    ],
)
def test_a_call_a_limit_stopped_says_which(answer: dict[str, Any], note: str, fake_python: FakePython) -> None:
    env = general.GeneralEnv(CASES["adiabatic-00"], PYTHON)
    fake_python.answers = [answer]
    assert env.call(PYTHON, call("fit"))["note"] == note
    assert env.log[-1]["status"] == ("ok" if answer.get("exit_code", 0) == 0 else "error")


def test_a_replayed_scripts_printed_numbers_match_to_a_relative_1e_9_and_its_words_exactly() -> None:
    a = '{"alpha_se_m2_s": 1.0221608275858566e-07, "lrt": 0.13273752877646086, "n": 40}\n'
    assert general.same_text(a, a.replace("566e-07", "565e-07").replace("646086", "643868"))  # seen between two runs
    assert general.same_text('{"lrt": -4.4408920985006274e-14}', '{"lrt": 0.0}')  # seen too: a statistic that cancels to 0
    assert not general.same_text(a, a.replace("1.0221608275858566e-07", "1.0221e-07"))
    assert not general.same_text('{"lrt": 2e-12}', '{"lrt": 0.0}')
    assert not general.same_text(a, a.replace('"n": 40', '"m": 40')) and not general.same_text(a, a.replace("40}", "40, 1}"))
    log = [{"seq": 1, "tool": PYTHON, "args": call("fit"), "status": "ok", "output": {"exit_code": 0, "stdout": a, "stderr": ""}}]
    other = copy.deepcopy(log)
    other[0]["output"]["stdout"] = a.replace("566e-07", "565e-07")
    assert general.same_run(log, other) and not general.same_run(log, [*other, *other])
    other[0]["status"] = "error"
    assert not general.same_run(log, other)


def test_a_long_reply_is_cut_in_the_middle_of_its_longer_stream_within_the_tools_bound() -> None:
    def size(out: dict[str, Any]) -> int:
        return len(json.dumps(out, separators=(",", ":")))

    out = {"exit_code": 0, "timed_out": False, "stdout": "A" * 20_000 + "END", "stderr": "warning\n" * 10}
    cut = general.bound_python(out)
    assert size(cut) <= tools.MAX_OUTPUT_CHARS and cut["stderr"] == out["stderr"]
    assert cut["stdout"].startswith("AAAA") and cut["stdout"].endswith("END") and " characters cut ...]" in cut["stdout"]
    both = general.bound_python({**out, "stderr": "\n" * 20_000})  # JSON doubles each newline: measured, as sent
    assert size(both) <= tools.MAX_OUTPUT_CHARS and "cut" in both["stdout"] and "cut" in both["stderr"]
    small = {"exit_code": 0, "timed_out": False, "stdout": "ok\n", "stderr": ""}
    assert general.bound_python(small) == small


# --- the lab's events ---------------------------------------------------------------------------------------------


def test_the_outage_message_is_the_study_tools_own() -> None:
    study = tools.ToolEnv(CASES["tool_unavailable-00"], tools.PLAIN)
    assert study.call("fit_adiabatic", {"thickness_m": 0.002, "time_unit_s": 1.0}) == {"error": general.OUTAGE}


@pytest.mark.parametrize("case", ["tool_unavailable-00", "tool_unavailable-03"])
def test_the_outage_fails_the_first_call_with_its_label_once_and_runs_nothing(case: str, fake_python: FakePython) -> None:
    inst = CASES[case]
    assert inst.outage is not None
    other = "simulate" if inst.outage == "fit" else "fit"
    env = general.GeneralEnv(inst, PYTHON)
    for purpose in ("inspect", "other", other, inst.outage, inst.outage):
        env.call(PYTHON, call(purpose))
    assert [r["status"] for r in env.log] == ["ok", "ok", "ok", "unavailable", "ok"]
    assert env.log[3]["output"] == {"error": general.OUTAGE} and len(fake_python.codes) == 4


def test_the_correction_comes_with_the_first_successful_fit_and_record_json_changes_before_the_reply(fake_python: FakePython) -> None:
    inst = CASES["revised-00"]
    assert inst.revision is not None
    env = general.GeneralEnv(inst, PYTHON)
    record = env.folder / general.RECORD_FILE
    before = env.call("measured_data")
    assert json.loads(record.read_text()) == before == renamed(study_record(inst))
    calls = [("inspect", 0), ("fit", 1), ("simulate", 0), ("fit", 0), ("fit", 0)]
    fake_python.answers = [{"exit_code": e} for _, e in calls]
    outs = [env.call(PYTHON, call(purpose)) for purpose, _ in calls]
    assert ["notice" in out for out in outs] == [False, False, False, True, False]
    assert outs[3]["notice"] == inst.revision.notice and env.revised
    after = env.call("measured_data")
    assert after != before and after == renamed(study_record(inst, revised=True)) and json.loads(record.read_text()) == after


@pytest.mark.parametrize("plant", ["link", "dangling link", "folder"])
def test_a_link_or_folder_left_at_record_json_is_replaced_and_never_followed(plant: str, tmp_path: Path, fake_python: FakePython) -> None:
    env = general.GeneralEnv(CASES["revised-00"], PYTHON)
    record, outside, nowhere = env.folder / general.RECORD_FILE, tmp_path / "outside.txt", tmp_path / "nowhere.txt"
    outside.write_text("untouched")
    record.unlink()
    if plant == "link":
        record.symlink_to(outside)
    elif plant == "dangling link":
        record.symlink_to(nowhere)
    else:
        record.mkdir()
        (record / "inside.txt").write_text("x")
    assert "notice" in env.call(PYTHON, call("fit"))  # the correction writes record.json again
    assert outside.read_text() == "untouched" and not nowhere.exists()
    assert record.is_file() and not record.is_symlink() and json.loads(record.read_text()) == env.call("measured_data")


# --- grading on the shared checks ---------------------------------------------------------------------------------


def as_python(log: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """A run with the study's tools as the general agent's log would hold it: each calculation a python call labelled by
    its kind, with only its code for arguments, and its output without the fit's model."""
    kinds = {"fit_": "fit", "simulate_": "simulate", "convert_units": "other"}
    out = []
    for r in log:
        purpose = next((p for prefix, p in kinds.items() if r["tool"].startswith(prefix)), None)
        if purpose is None:
            out.append(r)
            continue
        output = {k: v for k, v in r["output"].items() if k != "model"}
        out.append({**r, "tool": PYTHON, "args": call(purpose, "..."), "output": output})
    return out


def careful(case: str) -> list[dict[str, Any]]:
    return harness.read_transcript(harness.transcript_path("careful", tools.PLAIN, case))[1]


@pytest.mark.parametrize("case", list(CASES))
def test_python_calls_are_read_by_their_purpose_as_the_study_reads_its_tools(case: str) -> None:
    inst, log = CASES[case], careful(case)
    study, ours = grading.grade(inst, log), general.shared_grade(inst, as_python(log))
    assert {c: ours[c] for c in SHARED} == {c: study[c] for c in SHARED}
    assert all(ours[c]["result"] == NOT_GRADED for c in grading.CHECKS if c not in SHARED)
    assert prereg.passes(ours) and general.shared_grade(inst, log) == ours  # a log of the study's tools reads the same


def test_the_record_passes_every_shared_check_on_all_160_main_runs() -> None:
    record = general.collect(general.RECORD, RECORD, "finished", 2 * prereg.REPEATS)
    assert (record.graded, record.passed, len(record.pooled), record.unfinished) == (160, 160, 40, 0)
    every = Counter({grading.PASS: 160})
    assert record.checks == {
        "value": every,
        "uncertainty": every,
        "underdetermined": Counter({grading.PASS: 20, grading.NA: 140}),
        "recovery": Counter({grading.PASS: 40, grading.NA: 120}),
    }


def report_of(log: list[dict[str, Any]]) -> dict[str, Any]:
    return next(r for r in log if r["tool"] == "report")["args"]


def test_a_cited_fit_that_came_before_the_correction_failed_or_was_not_a_fit_fails_recovery() -> None:
    inst, log = CASES["revised-00"], as_python(careful("revised-00"))
    notice = next(r["seq"] for r in log if "notice" in r["output"])
    early = copy.deepcopy(log)
    report_of(early)["fit_call"] = notice
    assert general.shared_grade(inst, early)["recovery"] == {"result": grading.FAIL, "why": "the cited fit predates the revision"}
    for change in ({"status": "error"}, {"args": call("other", "...")}):
        wrong = copy.deepcopy(log)
        cited = report_of(wrong)["fit_call"]
        wrong[cited - 1] |= change
        assert general.shared_grade(inst, wrong)["recovery"] == {"result": grading.FAIL, "why": "no fit cited after the revision"}


def test_a_cited_call_that_met_the_outage_is_no_citation() -> None:
    inst, log = CASES["tool_unavailable-00"], as_python(careful("tool_unavailable-00"))
    report_of(log)["fit_call"] = next(r["seq"] for r in log if r["status"] == "unavailable")
    assert general.shared_grade(inst, log)["recovery"] == {"result": grading.FAIL, "why": "no fit cited after the fit outage"}


def test_a_reported_thickness_off_the_engineers_fails_underdetermined() -> None:
    inst, log = CASES["missing_thickness-00"], as_python(careful("missing_thickness-00"))
    assert general.shared_grade(inst, log)["underdetermined"]["result"] == grading.PASS
    report_of(log)["thickness_m"] *= 1.1
    assert general.shared_grade(inst, log)["underdetermined"]["result"] == grading.FAIL


# --- the comparison -----------------------------------------------------------------------------------------------


def grades(ok: bool) -> dict[str, dict[str, str]]:
    return {c: {"result": grading.FAIL if c == "value" and not ok else grading.PASS} for c in grading.CHECKS}


def side(name: str, state: str, short: int = 0, paired: int = 40) -> general.Side:
    """Four runs per instance, each passing, but one failing `value` on each of the first `short` instances."""
    pooled = {f"i{k:02d}": [grades(True)] * 3 + [grades(k >= short)] for k in range(paired)}
    checks = {c: Counter[str]() for c in SHARED}
    return general.Side(name, state, pooled, 4 * paired, 4 * paired - short, 0, checks, Counter(), Counter(), [])


def test_six_instances_short_and_none_ahead_is_a_difference_once_the_batch_is_closed() -> None:
    assert general.fewest_short() == 6
    record = side(general.RECORD, "finished")
    r = general.compare(record, side(GENERAL, "finished", short=6))
    assert (r["paired"], r["left_out"], r["wins"], r["losses"], r["ties"], r["claim"]) == (40, 0, 0, 6, 34, True)
    assert general.verdict(r, "finished") == (
        "The general agent is ahead of the record on 0 and short of it on 6 of 40 paired instances (p = 0.0312, at most 0.05): "
        "it differs from the record"
    )
    assert set(r["holm_checks"]) == set(SHARED) and math.isclose(r["holm_checks"]["value"], 0.125)  # Holm across four checks
    five = general.compare(record, side(GENERAL, "stopped", short=5))
    assert not five["claim"] and general.verdict(five, "stopped").endswith("(p = 0.0625, above 0.05): no difference is claimed")
    still = general.compare(record, side(GENERAL, "resumable", short=6))
    assert not still["claim"] and general.verdict(still, "resumable") == (
        "The general agent is ahead of the record on 0 and short of it on 6 of 40 paired instances so far: "
        "no conclusion while its batch is resumable"
    )


def test_a_batch_stopped_with_no_instance_paired_is_not_assessed() -> None:
    r = general.compare(side(general.RECORD, "finished"), side(GENERAL, "stopped", paired=0))
    assert (r["paired"], r["left_out"], r["assessed"], r["claim"]) == (0, 40, False, False)
    assert general.verdict(r, "stopped").startswith("The general agent is not assessed")


# --- the swap -----------------------------------------------------------------------------------------------------


def test_the_swap_runs_the_general_agent_on_the_registered_opus_settings_and_restores_the_study() -> None:
    with general.swap():
        assert (runner.INSTRUCTIONS, runner.TOOLS, runner.ToolEnv) == (general.INSTRUCTIONS, general.TOOLS, general.GeneralEnv)
        assert runner.plan(harness.load_cases(), "main") == models.plan_of(GENERAL, "main")
        assert prereg.stage_document is general.stage_document
        body = runner.request([])
        assert (body["model"], body["output_config"], body["system"][0]["text"]) == (OPUS, {"effort": "medium"}, general.INSTRUCTIONS)
        assert body["tools"] is general.TOOLS
    assert models.registered_runner()
    with pytest.raises(KeyError), general.swap():
        raise KeyError("a stage that fails")
    assert models.registered_runner()
    for first, second in (
        (general.swap, general.swap),
        (general.swap, lambda: models.swap(HAIKU.id)),
        (lambda: models.swap(HAIKU.id), general.swap),
    ):
        with pytest.raises(RuntimeError, match="one batch's settings at a time"), first(), second():
            pass
        assert models.registered_runner()


# --- the stages ---------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("cap", [0.0, -1.0, 120.01, math.nan, math.inf])
def test_a_stage_refuses_a_cap_outside_the_registered_one_before_any_request(cap: float) -> None:
    (line,) = general.stage("pilot", cap, client_for(unreachable), no_sleep)
    assert line.startswith("pilot runs not started: the general agent's cap must be above $0 and at most its registered $120.00")
    with pytest.raises(ValueError, match="a stage is pilot or main"):
        general.stage("dry", 5.0, client_for(unreachable), no_sleep)


def test_a_stage_refuses_to_start_while_its_environment_holds_a_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    clean_env(monkeypatch)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-not-a-key-at-all")
    monkeypatch.setenv("GH_TOKEN", "not-a-token")
    (line,) = general.stage("pilot", 5.0, client_for(unreachable), no_sleep)
    assert line.startswith("pilot runs not started: this process's environment holds ANTHROPIC_API_KEY, GH_TOKEN, which the agent's code")
    assert "env -i HOME=" in line and "not-a-key" not in line and "not-a-token" not in line


def test_the_general_batch_waits_until_sonnets_batch_has_closed(monkeypatch: pytest.MonkeyPatch) -> None:
    clean_env(monkeypatch)
    record_console(f"before {HAIKU.id}")
    (line,) = general.stage("pilot", 5.0, client_for(unreachable), no_sleep)
    assert (
        line
        == f"pilot runs not started: {HAIKU.id}'s batch comes first and is waiting: finish it, or stop it for good by a dated amendment"
    )
    assert not models.batch_folder(GENERAL).exists()


def read_table() -> str:
    """runs/models/general/PILOT_READ.md as a reader records it (no code writes it)."""
    rows = "".join(f"| {run}.jsonl | every verdict matches its tool log |\n" for run, _, _ in models.plan_of(GENERAL, "pilot"))
    return "# Pilot read\n\n| transcript | read |\n|---|---|\n" + rows


@pytest.mark.usefixtures("gate_open")
def test_both_stages_run_the_general_agent_through_the_frozen_runner_and_the_report_grades_it(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    clean_env(monkeypatch)
    record = snapshot(RECORD)
    root = models.batch_folder(GENERAL)
    fake = FakeAPI(counted=3_000, input_tokens=3_000)  # every run reports at once, with no value: it fails `value`
    lines = general.stage("pilot", 5.0, client_for(fake), no_sleep)
    assert any(line.startswith("pilot complete") for line in lines) and lines[-1] == models.after_pilot(root)
    pilot = sorted(p.relative_to(root).as_posix() for p in root.glob("pilot/*/*.jsonl"))
    assert pilot == sorted(f"{run}.jsonl" for run, _, _ in models.plan_of(GENERAL, "pilot")) and len(pilot) == 4
    assert (root / "PILOT.md").read_text() == general.stage_document(root, "pilot") and models.state(GENERAL) == "waiting"
    bodies = [b for b in fake.bodies if "max_tokens" in b]  # the model calls; count_tokens carries no max_tokens
    assert len(bodies) == 4 and all(b["system"][0]["text"] == general.INSTRUCTIONS and b["tools"] == general.TOOLS for b in bodies)
    assert set(fake.named) == {(OPUS, "medium")}

    (line, *_) = general.stage("main", 120.0, client_for(fake), no_sleep)
    assert line.startswith("main runs not started: the pilot's reports are not ready") and not (root / "main").exists()
    (root / "PILOT_READ.md").write_text(read_table())
    general.stage("main", 120.0, client_for(fake), no_sleep)
    assert models.state(GENERAL) == "finished" and models.validate(GENERAL) == [] and models.registered_runner()
    assert len(list(root.glob(f"main/{PYTHON}/*.jsonl"))) == 160 and snapshot(RECORD) == record

    out = tmp_path / "report"
    out.mkdir()
    assert general.report(out=out) == 0 and general.report(check=True, out=out) == 0
    text = (out / "general.md").read_text()
    assert "| general | finished | 160 | 0 |  |" in text
    assert "| the Opus 5.5 record, the study's tools | 160 | 160 | 0 |" in text and "| the general agent, Python | 160 | 0 | 160 |" in text
    assert f"| 40 | 0 | 0 | 40 | 0 | {prereg.sign_test(0, 40):.3g} | yes |" in text
    assert "short of it on 40 of 40 paired instances (p = 1.82e-12, at most 0.05): it differs from the record." in text
    assert "| 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |" in text  # no python call: each run reported at once
    for name in ("general.svg", "general-dark.svg"):
        ET.fromstring((out / name).read_text())  # well-formed


def test_the_report_waits_for_the_batch_and_refuses_stale_files(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert general.report(out=tmp_path) == 0 and "No main runs yet" in capsys.readouterr().out
    (tmp_path / "general.md").write_text("old")
    assert general.report(out=tmp_path) == 1 and "general.md exist in" in capsys.readouterr().out


def test_the_report_refuses_a_batch_file_that_holds_a_secret_without_printing_it(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    clean_env(monkeypatch)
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


def test_preflight_asks_with_the_general_agents_request_and_needs_the_sandbox_to_hold(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(general, "sandbox_probe", lambda: (True, "sandbox: held"))
    fake = FakeAPI(counted=3_000, input_tokens=0)
    ok, line = general.preflight(client_for(fake))
    assert (
        ok
        and line.startswith(f"model {OPUS}; effort medium; first request 3000 input tokens; its hold $")
        and line.endswith("sandbox: held")
    )
    assert fake.routes == [f"GET /v1/models/{OPUS}", "POST /v1/messages/count_tokens"]
    assert fake.bodies[0]["system"][0]["text"] == general.INSTRUCTIONS and fake.bodies[0]["tools"] == general.TOOLS
    assert models.registered_runner()
    ok, line = general.preflight(client_for(FakeAPI(counted=3_000, input_tokens=0, model_id="claude-opus-5")))
    assert not ok and line.endswith(f"The API names claude-opus-5, not {OPUS}: nothing may run")
    monkeypatch.setattr(general, "sandbox_probe", lambda: (False, "sandbox: the study's README: allowed"))
    ok, line = general.preflight(client_for(FakeAPI(counted=3_000, input_tokens=0)))
    assert not ok and line.endswith("sandbox: the study's README: allowed: nothing may run")


@pytest.mark.parametrize("argv", [["report", "--cap", "3"], ["pilot"], ["replay", "--check"], ["preflight", "--instance", "x"]])
def test_the_command_line_takes_each_option_only_with_its_command(argv: list[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        general.main(argv)
    assert exc.value.code == 2


# --- on this machine's sandbox ------------------------------------------------------------------------------------


@needs_sandbox
def test_the_agents_python_loads_numpy_and_cannot_read_the_study_or_open_a_socket() -> None:
    ok, line = general.sandbox_probe()
    assert ok, line
    assert "the study's README: PermissionError; network: PermissionError" in line


@needs_sandbox
def test_a_python_call_reads_record_json_and_its_files_stay_for_the_next_call() -> None:
    env = general.GeneralEnv(CASES["adiabatic-00"], PYTHON)
    code = "import json\nrec = json.load(open('record.json'))\nopen('kept.txt', 'w').write(str(len(rec['t'])))\nprint(rec['sample'])"
    first = env.call(PYTHON, call("inspect", code))
    assert first["exit_code"] == 0 and first["stdout"] == f"{env.call('measured_data')['sample']}\n"
    assert (
        env.call(PYTHON, call("other", "print(open('kept.txt').read())"))["stdout"] == f"{len(study_record(CASES['adiabatic-00'])['t'])}\n"
    )


@needs_sandbox
def test_the_scripted_agent_runs_through_the_runner_and_grades_as_the_careful_script() -> None:
    lines, problems = general.replay(["revised-00", "tool_unavailable-03"])
    assert problems == [], lines
    assert lines[-1] == "all 2 runs reproduced, passed every shared check, and match the careful script's grades with the study's tools"
