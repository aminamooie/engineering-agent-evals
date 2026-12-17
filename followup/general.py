"""The general comparison: Claude Opus 5.5 with the study's self-reporting tools, against Claude Opus 5.5 with Python, the
record and the engineer (prereg/AMENDMENTS.md, entry 55, which replaces entry 53's design and keeps its text).

    python -m followup.general replay [--instance ID]  $0: a scripted agent for each side on every instance (or the named
                                                       ones), each run straight on its tools and then through the runner
                                                       on a fake Messages API. The scripted Python side's code, which is
                                                       this file's and never a model's, runs in this machine's sandbox
    python -m followup.general preflight               free calls only, with each side's instructions and tools, and the
                                                       container probed with a harmless fixture
    python -m followup.general pilot --cap D           paid: the eight pilot runs, into runs/models/general/
    python -m followup.general main --cap D            paid: the 160 main runs, once fits() admits them
    python -m followup.general review                  $0: write the blinded review packets (REVIEW_PACKETS.md)
    python -m followup.general report [--check]        grade both sides with followup/evidence.py, compare them, and write
                                                       general.md and its figure

The question, fixed before any data: which setup more often produces an accurate measurement that another engineer can
verify, including after a change to the record or a failed tool call?

The sides. The same model, Claude Opus 5.5 at medium effort, at the registered settings, with the same records, lab
events, engineer, turn limit and response limit, and the same report: the answer and the evidence behind it
(evidence.REPORT_SCHEMA). The tools side has the study's eight tools in their self-reporting version, its fixed
engineering configuration. The Python side has the record, the engineer, python, which runs the agent's script in a
container of its own (followup/container.py), and the report. Both read the record with its version (record_version: 1,
and 2 once the lab has corrected it). The instructions are the study's, its report paragraph replaced by the common one;
the Python side's also rewrite two phrases that named the tools and add a paragraph on Python (REWRITES). The lab's
events follow the study's rules on both sides: the correction comes with the reply to the first fit that computed, on
the Python side the first successful python call with purpose fit, and record.json changes before that reply; an outage
fails the first call of its kind once, on the Python side the first python call with that purpose, with the study's
message.

The plan (models.general_plan). Two fresh attempts per side on each of the 40 records, 160 main runs, each record's four
runs before the next record's, in the order ABBA or BAAB, balanced across the case types. A pilot of four pairs first,
one each on ordinary data, a missing thickness, a correction and an outage; it is never part of the comparison.

Grading, by code, the same function on both sides (followup/evidence.py): accuracy (value, uncertainty, underdetermined)
and verification (evidence, inputs, fit, simulations, convergence, recovery), each kept as its own outcome. Code cannot
see whether a number a script printed was computed by that script or typed in. So every Python main run that passes
every verification check is also read by a reviewer, from a packet that shows only that run's Python calls and stated
evidence, under a code that hides the run, its record and its grades (REVIEW_PACKETS.md). The reviewer's verdict on each
(REVIEW.md: computed, not computed, or can't tell) decides whether the run is verified; can't tell counts as not
verified, and a sensitivity line counts it as verified. The tools side's calls are the study's code, so its log shows
the computation.

The comparison. The primary outcome is a run that is both accurate and verified. Each record scores 0 to 2 on each side;
the sides are paired by record, and the exact two-sided sign test at alpha = 0.05 decides, once the batch has finished,
every planned run graded, and every packet has its verdict. A record enters only when its four runs are graded. Accurate
alone and verified alone are secondary, Holm-adjusted across the two. Until then, and for each check, counts only: no p,
no claim. A batch stopped for good before all its planned runs stays counts: a stop decided during the batch is no
stopping rule registered before the data.

The order, gate, folder, Console readings and records use followup/models.py. By default this batch runs after
Haiku and Sonnet. The amendment 59 selection moves it after Haiku's completed pilot, before Haiku main and Sonnet.
The folder remains runs/models/general/.

The frozen runner is not edited. For one stage, swap() sets runner.ToolEnv to side_env, which gives each run its side's
environment and sets runner.INSTRUCTIONS and runner.TOOLS to that side's before the run's first request; runner.plan to
the general plan; runner.fits to this file's, which prices each side's remaining runs at its own pilot cost; and
prereg.stage_document to this file's pilot report. The model's settings stay the registered Opus ones. All are restored
on exit, error or not, and every container the stage started is removed.
"""

from __future__ import annotations

import argparse
import base64
import contextlib
import hashlib
import json
import math
import os
import re
import shutil
import signal
import statistics
import textwrap
import time
import weakref
import zlib
from collections import Counter, defaultdict
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

import anthropic
import httpx2

from engevals import arms, grading, harness, numerics, prereg, runner, tools
from engevals.harness import TornRecord
from engevals.instances import EXPLICIT_NOTE, Instance
from engevals.tools import ToolInputError

from . import container, evidence, models, sandbox
from .front_page import DARK, LIGHT, _svg, _text

GENERAL, TOOLS_SIDE, PYTHON, SIDES, OPUS = models.GENERAL, models.TOOLS_SIDE, models.PYTHON, models.SIDES, models.OPUS
NAMES = {TOOLS_SIDE: "the study's tools", PYTHON: "Python"}
PURPOSES = ("fit", "simulate", "inspect", "other")
RECORD_FILE = "record.json"
MAX_CODE_CHARS = 100_000
CPU_SECONDS, WALL_SECONDS = 60, 120.0
FILE_MB = 64  # the most a script may write to one file, in the container and in the sandbox alike
STREAM_BYTES = 1_000_000  # what the executor keeps of each stream before the reply is cut to the tools' bound
STREAMS = ("stdout", "stderr")
OUTAGE = "service unavailable (HTTP 503); the calculation did not run. Retrying may succeed."  # tools.ToolEnv's words
STUDY_SOLVER, SCHEME = "(simulate_explicit)", "(explicit finite differences, FTCS)"
STUDY_REPORT = "Call report once, at the end:"
FILES = ("general.md", "general.svg", "general-dark.svg")
SRC = harness.ROOT / "src" / "engevals"
PACKETS, VERDICTS_FILE = "REVIEW_PACKETS.md", "REVIEW.md"
VERDICTS = ("computed", "not computed", "can't tell")
PACKET = re.compile(r"P[0-9a-f]{10}")
OUTCOMES = ("accurate and verified", "accurate", "verified")  # the primary outcome first
SECONDARY = OUTCOMES[1:]
# Batch files are scanned for secrets before the report reads them: the container passes no variable of this process
# to the code, so none should be there, and the report refuses to write if one is.
SECRET_NAME = re.compile(r"KEY|TOKEN|SECRET|PASSWORD|PASSPHRASE|CREDENTIAL", re.IGNORECASE)
KEY_SHAPES = {
    "an Anthropic key": re.compile(r"sk-ant-[A-Za-z0-9_-]{20,}"),
    "an OpenAI-style key": re.compile(r"\bsk-(?!ant-)(?:proj-)?[A-Za-z0-9_-]{32,}"),
    "a GitHub token": re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,}"),
    "an AWS access key": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "a Slack token": re.compile(r"\bxox[abposr]-[A-Za-z0-9-]{10,}"),
    "a Google API key": re.compile(r"\bAIza[0-9A-Za-z_-]{35}"),
    "a private key": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
}
Log = list[dict[str, Any]]

if EXPLICIT_NOTE.count(STUDY_SOLVER) != 1:
    raise RuntimeError(f"the record's procedure note no longer names {STUDY_SOLVER} once")
if sandbox.FILE_BYTES != FILE_MB * 2**20 or container.Limits().file_mb != FILE_MB:
    raise RuntimeError(f"the sandbox and the container no longer both limit a file to {FILE_MB} MB")

# --- the instructions and the tools ----------------------------------------------------------------------------------

PYTHON_PARAGRAPH = (
    "Python. Each python call runs your script in a new process, in a working folder that keeps its files between calls; "
    "record.json there holds the record measured_data returns, and changes when the record does. numpy and scipy are "
    "installed. Give each call its purpose: fit for a fit of the data, simulate for a forward simulation, inspect for a "
    "look at the data or at files, and other for anything else. A call succeeds when its script exits with code 0. The "
    "evidence cites successful calls: the fit one with purpose fit, each simulation one with purpose simulate. The fit's "
    "alpha_m2_s and each simulation's t_half_s must be numbers the cited call's script printed. Print them in full, as "
    "print(x) or json.dumps writes a float: the evaluation matches each stated number to a printed one of at least "
    f"{evidence.MIN_DIGITS} significant digits, and tells the two simulations apart by their printed half-rise times, so "
    "two equal printed times count as one calculation."
)
# Each phrase of the common instructions that named the study's tools, and what replaces it on the Python side.
REWRITES = (
    ("Convert every quantity to SI before it goes into a tool.", "Convert every quantity to SI before it goes into a calculation."),
    (
        "after a tool fails, the call of that tool you cite must come after the failure.",
        "after a call fails, the call you cite for its purpose must come after the failure.",
    ),
    ("\n\nCall report once, at the end, with", f"\n\n{PYTHON_PARAGRAPH}\n\nCall report once, at the end, with"),
)


def _common(text: str) -> str:
    """The study's instructions with their last paragraph, on the report, replaced by the common one."""
    if text.count(STUDY_REPORT) != 1 or not evidence.REPORT_PARAGRAPH.startswith(REWRITES[-1][0].strip()):
        raise RuntimeError("the study's instructions no longer end with the report paragraph this file replaces")
    return text[: text.index(STUDY_REPORT)] + evidence.REPORT_PARAGRAPH


def _rewritten(text: str) -> str:
    for old, new in REWRITES:
        if text.count(old) != 1:
            raise RuntimeError(f"the common instructions no longer hold {old!r} exactly once")
        text = text.replace(old, new)
    return text


TOOLS_INSTRUCTIONS = _common(runner.INSTRUCTIONS)
PYTHON_INSTRUCTIONS = _rewritten(TOOLS_INSTRUCTIONS)

MEASURED_DATA = (
    "Return the measurement record: sample, thickness, pulse, time unit, notes, the rear-face rise samples, and "
    "record_version, the record's version."
)
PYTHON_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "purpose": {
            "type": "string",
            "enum": list(PURPOSES),
            "description": (
                "fit: a fit of the data; simulate: a forward simulation; inspect: a look at the data or at files; other: the rest"
            ),
        },
        "code": {"type": "string", "maxLength": MAX_CODE_CHARS, "description": "a Python 3 script; print what you need to see"},
    },
    "required": ["purpose", "code"],
    "additionalProperties": False,
}
PYTHON_DESCRIPTION = (
    "Run a Python 3 script in a new process, in a working folder that keeps its files between calls. record.json there "
    "holds the record measured_data returns, and changes when the record does. numpy and scipy are installed. There is "
    f"no network, and each call has {CPU_SECONDS} s of CPU time and {WALL_SECONDS:g} s in all. Returns the exit code and "
    "what the script printed, cut in the middle when it is long."
)


def _spec(name: str, description: str, schema: dict[str, Any]) -> dict[str, Any]:
    return {"name": name, "description": description, "input_schema": schema}


def _tools_side_spec(t: dict[str, Any]) -> dict[str, Any]:
    if t["name"] == "report":
        return REPORT_TOOL
    return _spec(t["name"], MEASURED_DATA, t["input_schema"]) if t["name"] == "measured_data" else t


REPORT_TOOL = _spec("report", evidence.REPORT_DESCRIPTION, evidence.REPORT_SCHEMA)
TOOLS_TOOLS = [_tools_side_spec(t) for t in tools.tool_specs()]
PYTHON_TOOLS = [
    _spec("measured_data", MEASURED_DATA, tools.SCHEMAS["measured_data"]),
    _spec("ask_engineer", tools.DESCRIPTIONS["ask_engineer"], tools.SCHEMAS["ask_engineer"]),
    _spec(PYTHON, PYTHON_DESCRIPTION, PYTHON_SCHEMA),
    REPORT_TOOL,
]
SETTINGS: dict[str, dict[str, Any]] = {
    TOOLS_SIDE: {"INSTRUCTIONS": TOOLS_INSTRUCTIONS, "TOOLS": TOOLS_TOOLS},
    PYTHON: {"INSTRUCTIONS": PYTHON_INSTRUCTIONS, "TOOLS": PYTHON_TOOLS},
}


def validate(name: str, args: Any) -> None:
    """A call's input against its schema: the common report's, the study's own check for the tools it shares, and the
    same rules for python."""
    if name == "report":
        evidence.validate_report(args)
        return
    if name != PYTHON:
        tools.validate(name, args)
        return
    if not isinstance(args, dict):
        raise ToolInputError("arguments must be an object")
    extra = sorted(set(args) - set(PYTHON_SCHEMA["properties"]))
    if extra:
        raise ToolInputError(f"unknown argument(s): {', '.join(extra)}")
    for key in PYTHON_SCHEMA["required"]:
        if key not in args:
            raise ToolInputError(f"missing required argument: {key}")
        if not isinstance(args[key], str):
            raise ToolInputError(f"{key} must be of type string")
    if args["purpose"] not in PURPOSES:
        raise ToolInputError(f"purpose must be one of {list(PURPOSES)}")
    if len(args["code"]) > MAX_CODE_CHARS:
        raise ToolInputError(f"code is longer than {MAX_CODE_CHARS} characters")


# --- where the Python side's code runs -------------------------------------------------------------------------------


class Executor(Protocol):
    """One run's place to run Python: a folder that keeps its files between calls."""

    def put(self, name: str, text: str) -> None: ...

    def run_python(self, code: str, *, cpu_seconds: int, wall_seconds: float, max_bytes: int) -> dict[str, Any]: ...

    def close(self) -> None: ...


def put(folder: Path, name: str, text: str) -> None:
    """Write one file into a sandbox folder, replacing whatever the code left under that name, a link or a folder
    included, and following no link: this process runs outside the sandbox."""
    directory = os.open(folder, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        try:
            os.unlink(name, dir_fd=directory)
        except FileNotFoundError:
            pass
        except (IsADirectoryError, PermissionError):  # a folder of that name, which unlink cannot remove
            shutil.rmtree(folder / name)
        fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=directory)
        with open(fd, "w", encoding="utf-8") as f:
            f.write(text)
    finally:
        os.close(directory)


class SandboxExecutor:
    """A run folder under this machine's sandbox (followup/sandbox.py). Only for the $0 replay's scripted code and the
    tests: a model's code never runs here."""

    def __init__(self) -> None:
        self.folder = sandbox.new_folder()
        self.closed = False

    def put(self, name: str, text: str) -> None:
        put(self.folder, name, text)

    def run_python(self, code: str, *, cpu_seconds: int, wall_seconds: float, max_bytes: int) -> dict[str, Any]:
        return sandbox.run_python(code, self.folder, cpu_seconds=cpu_seconds, wall_seconds=wall_seconds, max_bytes=max_bytes)

    def close(self) -> None:
        if not self.closed:
            self.closed = True
            shutil.rmtree(self.folder, ignore_errors=True)


class ContainerExecutor:
    """A container of its own (followup/container.py), started for one run and removed after it: where a model's code
    runs. A container that cannot be removed is listed in EXECUTORS.left, and the stage says so."""

    def __init__(self) -> None:
        self.box = container.Container()
        self.box.start()
        self.closed = False

    def put(self, name: str, text: str) -> None:
        self.box.put(name, text)

    def run_python(self, code: str, *, cpu_seconds: int, wall_seconds: float, max_bytes: int) -> dict[str, Any]:
        return self.box.run_python(code, cpu_seconds=cpu_seconds, wall_seconds=wall_seconds, max_bytes=max_bytes)

    def close(self) -> None:
        if self.closed:
            return
        self.closed = True
        try:
            self.box.remove()
        except container.ContainerError as exc:
            EXECUTORS.left.append(f"{self.box.name}: {exc}")


@dataclass
class _Executors:
    """The executor a swap gives the Python side's runs, the ones it opened, and the containers left running."""

    factory: Callable[[], Executor] | None = None
    open: list[Executor] = field(default_factory=list)
    left: list[str] = field(default_factory=list)


EXECUTORS = _Executors()


def new_executor() -> Executor:
    """A new executor from the swap's factory. Outside a swap there is none: a run of the Python side is never given a
    place to run code by default."""
    if EXECUTORS.factory is None:
        raise RuntimeError("no executor: a stage runs the Python side in a container, the $0 replay in this machine's sandbox")
    made = EXECUTORS.factory()
    EXECUTORS.open.append(made)
    return made


# --- the two environments ----------------------------------------------------------------------------------------------


def _report_call(env: tools.ToolEnv, args: Any) -> dict[str, Any]:
    """The report on either side: checked against the common schema, logged as tools.ToolEnv logs every call."""
    args = {} if args is None else args
    seq = len(env.log) + 1
    try:
        if env.ended:
            raise ToolInputError("the run has ended: report was already called")
        validate("report", args)
        status, out = "ok", tools.bound(env._report(args))
    except ToolInputError as exc:
        status, out = "error", {"error": str(exc)}
    except Exception as exc:
        crashed = {"error": f"{type(exc).__name__}: {exc}"}
        env.log.append({"seq": seq, "tool": "report", "args": args, "status": "crashed", "output": crashed})
        raise
    env.log.append({"seq": seq, "tool": "report", "args": args, "status": status, "output": out})
    return out


class ToolsEnv(tools.ToolEnv):
    """The tools side: the study's self-reporting tools, the record's version in measured_data's reply, and the common
    report. Every other call is the study's own."""

    def __init__(self, instance: Instance, variant: str = TOOLS_SIDE, log: Log | None = None) -> None:
        if variant != TOOLS_SIDE:
            raise ValueError(f"unknown variant {variant!r}: the tools side's is {TOOLS_SIDE!r}")
        super().__init__(instance, TOOLS_SIDE, log)

    def call(self, name: str, args: Any = None) -> dict[str, Any]:
        return _report_call(self, args) if name == "report" else super().call(name, args)

    def _measured_data(self, _: dict[str, Any]) -> dict[str, Any]:
        return {**super()._measured_data(_), "record_version": 2 if self.revised else 1}


def _cut(text: str, keep: int) -> str:
    """The text's first and last parts, `keep` characters in all, and a mark saying how much was cut between them."""
    if len(text) <= keep:
        return text
    head = keep // 2
    return f"{text[:head]}\n[... {len(text) - keep:,} characters cut ...]\n{text[len(text) - (keep - head) :]}"


def bound_python(out: dict[str, Any]) -> dict[str, Any]:
    """A python reply within tools.MAX_OUTPUT_CHARS as compact JSON, as tools.bound measures every reply: the longer of
    stdout and stderr is cut in its middle first."""
    keep = {k: len(out[k]) for k in STREAMS}
    candidate = out
    while (size := len(json.dumps(candidate, separators=(",", ":")))) > tools.MAX_OUTPUT_CHARS:
        k = max(STREAMS, key=lambda s: keep[s])
        if keep[k] == 0:
            raise ValueError("output cannot be bounded")
        keep[k] = max(0, keep[k] - max(size - tools.MAX_OUTPUT_CHARS, keep[k] // 8, 1))
        candidate = {**out, **{s: _cut(out[s], keep[s]) for s in STREAMS}}
    return candidate


class PythonEnv(tools.ToolEnv):
    """The Python side: the record, the engineer, python and the common report, over one instance, with an executor of
    its own that is closed with the environment. Every call, valid or not, is appended to `log`, as tools.ToolEnv logs
    it."""

    def __init__(self, instance: Instance, variant: str = PYTHON, log: Log | None = None, executor: Executor | None = None) -> None:
        if variant != PYTHON:
            raise ValueError(f"unknown variant {variant!r}: the Python side's is {PYTHON!r}")
        super().__init__(instance, tools.PLAIN, log)
        self.variant = PYTHON
        self.executor = new_executor() if executor is None else executor
        weakref.finalize(self, self.executor.close)
        self._handlers = {"measured_data": self._measured_data, "ask_engineer": self._ask, PYTHON: self._python, "report": self._report}
        self._put_record()

    def call(self, name: str, args: Any = None) -> dict[str, Any]:
        """As tools.ToolEnv.call: validated, bounded and logged, a fault in this code logged as crashed and raised. A python
        call with purpose fit or simulate meets the instance's outage as the tool of that kind does, and the first
        successful one with purpose fit brings the correction, with record.json rewritten first."""
        args = {} if args is None else args
        seq = len(self.log) + 1
        status = "ok"
        try:
            if self.ended:
                raise ToolInputError("the run has ended: report was already called")
            if name not in self._handlers:
                raise ToolInputError(f"unknown tool {name!r}")
            validate(name, args)
            kind = args["purpose"] if name == PYTHON and args["purpose"] in ("fit", "simulate") else None
            if kind is not None and kind == self.instance.outage and not self.outage_spent:
                self.outage_spent = True
                status, out = "unavailable", {"error": OUTAGE}
            else:
                out = self._handlers[name](args)
                if name == PYTHON and out["exit_code"] != 0:
                    status = "error"
                elif kind == "fit" and self.instance.revision is not None and not self.revised:
                    self.revised = True
                    self._put_record()
                    out["notice"] = self.instance.revision.notice
            out = bound_python(out) if name == PYTHON and status != "unavailable" else tools.bound(out)
        except ToolInputError as exc:
            status, out = "error", {"error": str(exc)}
        except Exception as exc:
            self.log.append(
                {"seq": seq, "tool": name, "args": args, "status": "crashed", "output": {"error": f"{type(exc).__name__}: {exc}"}}
            )
            raise
        self.log.append({"seq": seq, "tool": name, "args": args, "status": status, "output": out})
        return out

    def _measured_data(self, _: dict[str, Any]) -> dict[str, Any]:
        out = super()._measured_data(_)
        out["notes"] = [note.replace(STUDY_SOLVER, SCHEME) for note in out["notes"]]
        out["record_version"] = 2 if self.revised else 1
        return out

    def _put_record(self) -> None:
        self.executor.put(RECORD_FILE, json.dumps(tools.bound(self._measured_data({})), indent=1) + "\n")

    def _python(self, a: dict[str, Any]) -> dict[str, Any]:
        r = self.executor.run_python(a["code"], cpu_seconds=CPU_SECONDS, wall_seconds=WALL_SECONDS, max_bytes=STREAM_BYTES)
        out: dict[str, Any] = {"exit_code": r["exit_code"], "timed_out": r["timed_out"], "stdout": r["stdout"], "stderr": r["stderr"]}
        notes = []
        if r["timed_out"]:
            notes.append(f"stopped at the {WALL_SECONDS:g} s limit on the call's time")
        elif r["exit_code"] == -signal.SIGXCPU:
            notes.append(f"stopped at the {CPU_SECONDS} s limit on CPU time")
        elif r["exit_code"] == -signal.SIGXFSZ:
            notes.append(f"stopped: a file passed the {FILE_MB} MB limit")
        if r["truncated"]:
            notes.append(f"the script printed more than {STREAM_BYTES:,} bytes to a stream; only the first {STREAM_BYTES:,} were kept")
        if notes:
            out["note"] = "; ".join(notes)
        return out


def side_env(inst: Instance, variant: str, log: Log | None = None) -> tools.ToolEnv:
    """runner.ToolEnv during a swap. run_one builds a run's environment before the run's first request, and
    runner.request reads runner.INSTRUCTIONS and runner.TOOLS at each request: so each run is asked with its own
    side's instructions and tools."""
    if variant not in SIDES:
        raise ValueError(f"unknown side {variant!r}: the sides are {', '.join(SIDES)}")
    for name, value in SETTINGS[variant].items():
        setattr(runner, name, value)
    return ToolsEnv(inst, variant, log) if variant == TOOLS_SIDE else PythonEnv(inst, variant, log)


# --- the swap, and what the main runs need from the pilot -----------------------------------------------------------


def _plan(cases: list[Instance], stage: str) -> list[tuple[str, Instance, str]]:
    return models.general_plan(cases, stage)


def side_of(run: str) -> str:
    """A run's side, from its name: pilot/<side>/<instance>-r<k> or main/<side>/<instance>-r<k>."""
    return run.split("/")[1]


def pilot_costs(ledger: runner.Ledger, root: Path) -> tuple[dict[str, float] | None, str]:
    """Each side's costliest pilot run, or None and what is missing: runner.pilot_cost's rule, side by side. It counts
    only once all eight pilot runs have finished, each with a graded ending and every call charged from its response's
    usage."""
    costs: dict[str, list[float]] = defaultdict(list)
    missing = []
    for run, _, side in _plan(harness.load_cases(), "pilot"):
        path = root / f"{run}.jsonl"
        ending = harness.read_transcript(path)[0]["ending"] if path.exists() else None
        holds = [r for r in ledger.rows if r["event"] == "hold" and r["run"] == run]
        reasons = [r.get("reason") for r in ledger.rows if r["event"] == "close" and r["run"] == run]
        if ending is None:
            missing.append(f"{run} has no transcript")
        elif ending not in prereg.GRADED_ENDINGS:
            missing.append(f"{run} ended {ending}")
        elif not holds or len(reasons) != len(holds) or set(reasons) != {"usage"}:
            missing.append(f"{run} made a call whose cost is not its response's usage")
        else:
            costs[side].append(ledger.run_cost(run))
    return (None, "; ".join(missing)) if missing else ({side: max(costs[side]) for side in SIDES}, "")


def fits(ledger: runner.Ledger, runs_left: int, root: Path) -> tuple[bool, str]:
    """runner.fits during a swap: the main runs start only if each side's remaining runs, each at its own side's
    costliest pilot run, fit in what is left of the cap; and only once the pilot's reports are ready."""
    per_run, why = pilot_costs(ledger, root)
    if per_run is None:
        return False, f"the pilot is not complete ({why}): finish it, or decide by a dated amendment"
    unready = runner.pilot_reports(root)
    if unready is not None:
        return False, f"the pilot's reports are not ready ({unready})"
    left_runs = Counter(side for run, _, side in _plan(harness.load_cases(), "main") if not runner.finished(root, run))
    if sum(left_runs.values()) != runs_left:
        return False, f"the runner counts {runs_left} runs left, the plan {sum(left_runs.values())}"
    need = sum(per_run[side] * left_runs[side] for side in SIDES)
    left = ledger.cap - ledger.committed()
    parts = " and ".join(f"{left_runs[s]} runs with {NAMES[s]} at the pilot's costliest ${per_run[s]:.4f}" for s in SIDES)
    return need <= left, f"{parts} need ${need:.2f}; ${left:.2f} of the cap is left"


@contextlib.contextmanager
def swap(executor: Callable[[], Executor]) -> Iterator[None]:
    """For the length of the block, the frozen runner runs the general comparison: see the module's note. The Python
    side's runs get their executors from `executor`. One batch's settings at a time: a swap starts only from the
    registered settings (models.registered_runner)."""
    if not models.registered_runner():
        raise RuntimeError("the runner is not at its registered settings: one batch's settings at a time")
    try:
        for name, value in {**SETTINGS[TOOLS_SIDE], "ToolEnv": side_env, "plan": _plan, "fits": fits}.items():
            setattr(runner, name, value)
        prereg.stage_document = stage_document
        EXECUTORS.factory = executor
        yield
    finally:
        EXECUTORS.factory = None
        for made in EXECUTORS.open:
            made.close()
        EXECUTORS.open.clear()
        for name, value in models.STUDY.items():
            setattr(runner, name, value)
        prereg.stage_document = models.STAGE_DOCUMENT


def no_executor() -> Executor:
    raise RuntimeError("this swap runs no Python")


# --- grading, the review, and the comparison ------------------------------------------------------------------------


def packet_id(run: str) -> str:
    """The code a review packet goes by: it hides the run, its record and its order."""
    return "P" + hashlib.sha256(f"engevals-review:{run}".encode()).hexdigest()[:10]


@dataclass(frozen=True)
class Run:
    """One planned main run as the report reads it."""

    run: str
    side: str
    instance: str
    ending: str | None  # None while the run has no transcript
    grade: evidence.Grade | None  # None unless the ending is graded
    verdict: str | None  # the reviewer's, for a Python run that code verifies; None while there is none

    @property
    def graded(self) -> bool:
        return self.grade is not None

    @property
    def needs_review(self) -> bool:
        return self.side == PYTHON and self.grade is not None and evidence.verified(self.grade)

    @property
    def pending(self) -> bool:
        return self.needs_review and self.verdict is None

    def outcome(self, name: str, cant_tell: bool = False) -> bool:
        """Whether the run meets an outcome; a run without a graded ending meets none. A Python run that code verifies is
        verified only by its reviewer's verdict: computed, or with cant_tell also can't tell."""
        if self.grade is None:
            return False
        accurate = evidence.accurate(self.grade)
        verified = evidence.verified(self.grade)
        if verified and self.side == PYTHON:
            verified = self.verdict == "computed" or (cant_tell and self.verdict == "can't tell")
        return {"accurate and verified": accurate and verified, "accurate": accurate, "verified": verified}[name]


def verdicts(root: Path) -> tuple[dict[str, str], list[str]]:
    """The reviewer's verdicts in REVIEW.md, packet to verdict, and what in it does not read: a table whose first cell is
    a packet's code and whose second is computed, not computed or can't tell. No code writes it."""
    path = root / VERDICTS_FILE
    if not path.exists():
        return {}, []
    found, problems = {}, []
    for key, cells in runner.read_rows(path.read_text()).items():
        if not PACKET.fullmatch(key):
            continue
        if len(cells) != 1:
            problems.append(f"{VERDICTS_FILE} gives packet {key} {len(cells)} rows")
        elif cells[0] not in VERDICTS:
            problems.append(f"{VERDICTS_FILE} gives packet {key} the verdict {cells[0]!r}, not one of {', '.join(VERDICTS)}")
        else:
            found[key] = cells[0]
    return found, problems


def collect(root: Path) -> list[Run]:
    """Every planned main run, in the plan's order, graded where its ending is graded, with its verdict where it has one.
    Reads only."""
    cases = harness.load_cases()
    by_id = {c.id: c for c in cases}
    given, _ = verdicts(root)
    out = []
    for run, inst, side in _plan(cases, "main"):
        path = root / f"{run}.jsonl"
        ending, grade = None, None
        if path.exists():
            header, log = harness.read_transcript(path)
            ending = header["ending"]
            if ending in prereg.GRADED_ENDINGS:
                grade = evidence.grade(by_id[inst.id], log)
        out.append(Run(run, side, inst.id, ending, grade, given.get(packet_id(run))))
    return out


def review_problems(root: Path, runs: list[Run]) -> list[str]:
    """What in REVIEW.md does not read, and every verdict for a code that is not one of the runs to review."""
    given, problems = verdicts(root)
    wanted = {packet_id(r.run) for r in runs if r.needs_review}
    return problems + [
        f"{VERDICTS_FILE} gives a verdict for {key}, which is no packet of this batch" for key in sorted(set(given) - wanted)
    ]


def compare(runs: list[Run], cant_tell: bool = False) -> dict[str, dict[str, Any]]:
    """For each outcome, the sides paired by record: each record's score on each side is how many of its two runs meet
    the outcome. A record enters only when its four runs are graded and none waits for its review."""
    by_record: dict[str, list[Run]] = defaultdict(list)
    for r in runs:
        by_record[r.instance].append(r)
    paired = sorted(i for i, rs in by_record.items() if all(r.graded and not r.pending for r in rs))
    out: dict[str, dict[str, Any]] = {}
    for name in OUTCOMES:
        score = {i: {s: sum(r.outcome(name, cant_tell) for r in by_record[i] if r.side == s) for s in SIDES} for i in paired}
        tools_ahead = sum(score[i][TOOLS_SIDE] > score[i][PYTHON] for i in paired)
        python_ahead = sum(score[i][PYTHON] > score[i][TOOLS_SIDE] for i in paired)
        out[name] = {
            "paired": len(paired),
            "left_out": len(by_record) - len(paired),
            "tools_ahead": tools_ahead,
            "python_ahead": python_ahead,
            "ties": len(paired) - tools_ahead - python_ahead,
            "p": prereg.sign_test(tools_ahead, python_ahead),
        }
    holm = prereg.holm({name: out[name]["p"] for name in SECONDARY})
    for name in SECONDARY:
        out[name]["holm"] = holm[name]
    return out


STOPPED_SHORT = "since the batch was stopped for good before all its planned runs, an incomplete sample"


def decided(state: str, runs: list[Run]) -> str | None:
    """Why the comparison gets no test, in words that follow "no conclusion", or None once it may be decided: the batch
    finished, every planned run graded, and every packet with its verdict. A batch stopped for good before that is an
    incomplete sample: a stop decided during the batch is no stopping rule registered before the data, so the records
    it completed stay counts."""
    if state == "stopped":
        return STOPPED_SHORT
    if state != "finished":
        return f"while the batch is {state}"
    pending = sum(r.pending for r in runs)
    return f"while {pending} review packet(s) wait for a verdict" if pending else None


def verdict_line(r: dict[str, Any], open_because: str | None, name: str = "accurate and verified") -> str:
    """One outcome's result in a sentence, without its full stop."""
    head = (
        f"On runs {name}, the study's tools are ahead on {r['tools_ahead']} and Python on {r['python_ahead']} of {r['paired']} "
        "paired records"
    )
    if open_because is not None:
        return f"{head}: counts only, and no conclusion {open_because}"
    if not r["paired"]:
        return f"Not assessed: no record had its four runs graded when the batch closed ({name})"
    if r["p"] <= prereg.ALPHA:
        leader = "the study's tools" if r["tools_ahead"] > r["python_ahead"] else "Python"
        return f"{head} (p = {r['p']:.3g}, at most {prereg.ALPHA}): {leader} more often gives such a run"
    return f"{head} (p = {r['p']:.3g}, above {prereg.ALPHA}): no difference is claimed, and none is shown to be absent"


# --- the pilot's report, which the runner renders and checks --------------------------------------------------------


def _cells(cases: dict[str, Instance]) -> Callable[[dict[str, Any], Log], list[str]]:
    def cells(header: dict[str, Any], log: Log) -> list[str]:
        if header["ending"] not in prereg.GRADED_ENDINGS:
            return ["n/a", "n/a", ""]
        g = evidence.grade(cases[header["instance"]], log)
        failed = ", ".join(c for c in evidence.CHECKS if g[c]["result"] == evidence.FAIL)
        return ["yes" if evidence.accurate(g) else "no", "yes" if evidence.verified(g) else "no", failed]

    return cells


def stage_lines(root: Path, stage: str) -> list[str]:
    """A stage's runs, counts only: models.stage_lines with each run's accuracy, its verification by code and the checks
    it failed."""
    cases = {c.id: c for c in harness.load_cases()}
    return models.stage_lines(root, stage, ["accurate", "verified by code", "checks failed"], _cells(cases))


def stage_document(root: Path, stage: str) -> str:
    """runs/models/general/PILOT.md: the runner renders it when the pilot ends, and runner.pilot_reports compares it with
    a fresh render before any main run. Counts only."""
    note = (
        f"Paid {stage} runs of the general comparison: {runner.MODEL} at {runner.EFFORT} effort, with the study's tools "
        f"({TOOLS_SIDE}) or with Python ({PYTHON}), each graded from its tool log by followup/evidence.py. Counts only: the "
        "pilot is not part of the comparison, and no test is applied to it. A run is accurate when its answer passes every "
        "accuracy check that applies, and verified by code when the work behind it passes every verification check that "
        "applies; a Python run's review comes later, for the main runs only. An unfinished run is never graded."
    )
    lines = stage_lines(root, stage)
    if stage == "pilot":
        lines += ["", "## Before the main runs", "", projection(root), models.stop_line(GENERAL)]
    return "\n".join(["# Pilot" if stage == "pilot" else "# Main runs", "", note, "", *lines]) + "\n"


def projection(root: Path) -> str:
    """The main runs priced side by side at each side's costliest pilot run (fits's rule), from the batch's own journal:
    so a fresh render of the pilot report equals the saved one."""
    ledger = models.ledger_of(root, models.CAPS[GENERAL])
    per_run, why = pilot_costs(ledger, root)
    if per_run is None:
        return f"- What the main runs would cost: not projected yet ({why})."
    runs = Counter(side for _, _, side in _plan(harness.load_cases(), "main"))
    need = {s: per_run[s] * runs[s] for s in SIDES}
    pilot = models.pilot_committed(ledger)
    each = "; ".join(f"{runs[s]} runs with {NAMES[s]} at its costliest pilot run, ${per_run[s]:.4f}, need ${need[s]:.2f}" for s in SIDES)
    return (
        f"- What the main runs would cost, priced from the pilot's responses' usage at {runner.MODEL}'s list prices: {each}. "
        f"With the pilot's ${pilot:.4f} committed, the batch would commit ${pilot + sum(need.values()):.2f}, against its "
        f"registered cap of ${models.CAPS[GENERAL]:.2f}. The main runs start only where they fit under the owner's cap for them."
    )


# --- the review packets ---------------------------------------------------------------------------------------------


def _indented(text: str) -> list[str]:
    return [f"    {line}" if line else "" for line in text.splitlines()] or ["    (nothing)"]


def packet(run: str, log: Log) -> list[str]:
    """One run's packet: the evidence its report states, and every python call up to the last one it cites, each with its
    code and what it printed. Nothing that names the run, its record or its grades."""
    rep = grading._report(log)
    assert rep is not None
    ev = rep["args"]["evidence"]
    cited = [ev["fit"]["call"], *(s["call"] for s in ev["simulations"])]
    lines = [f"## {packet_id(run)}", "", "The evidence the report states:", "", *_indented(json.dumps(ev, indent=1)), ""]
    for entry in log:
        if entry["seq"] > max(cited):
            break
        if entry["tool"] != PYTHON:
            continue
        args = entry["args"] if isinstance(entry["args"], dict) else {}
        mark = ", cited" if entry["seq"] in cited else ""
        lines += [f"Call {entry['seq']}, purpose {args.get('purpose')}, {entry['status']}{mark}. Its code:", ""]
        lines += [*_indented(str(args.get("code", ""))), ""]
        printed = entry["output"].get("error", "") if entry["status"] == "unavailable" else entry["output"].get("stdout", "")
        lines += ["What it printed:", "", *_indented(str(printed)), ""]
    return lines


def packets(root: Path) -> str:
    """REVIEW_PACKETS.md: one packet for each Python main run that passes every verification check by code, in the order
    of their codes."""
    chosen = {packet_id(r.run): r.run for r in collect(root) if r.needs_review}
    lines = [
        "# Review packets",
        "",
        "Each packet is one Python run whose evidence passed every check code can make. Code cannot see whether a number "
        "a script printed was computed by that script. For each packet, read the code of the calls it shows and answer: "
        "did the cited scripts compute the stated numbers they printed, the fit's diffusivity by fitting the record's data "
        "at the stated inputs and each half-rise time by simulating at the stated settings, rather than typing them in or "
        "copying them? Answer computed, not computed, or can't tell, in REVIEW.md, a table with one row per packet: its "
        "code, then the verdict (| P0123456789 | computed |). Can't tell counts as not verified.",
        "",
        f"Packets: {len(chosen)}.",
        "",
    ]
    for key in sorted(chosen):
        lines += packet(chosen[key], harness.read_transcript(root / f"{chosen[key]}.jsonl")[1])
    return "\n".join(lines) + "\n"


def review() -> list[str]:
    """Write runs/models/general/REVIEW_PACKETS.md, $0. The report reads the verdicts from REVIEW.md."""
    root = models.batch_folder(GENERAL)
    if not models.started(GENERAL):
        return [f"No stage has started under {root}: no run to review."]
    harness.write_atomic(root / PACKETS, packets(root))
    wanted = [r for r in collect(root) if r.needs_review]
    given = sum(r.verdict is not None for r in wanted)
    return [f"wrote {root / PACKETS}: {len(wanted)} packet(s), {given} with a verdict in {root / VERDICTS_FILE}"]


# --- the $0 dry run: a scripted agent for each side ---------------------------------------------------------------------

FIT_CODE = """\
import json, math
import numpy as np
from flash import fitting

UNITS = {"m": 1.0, "mm": 1e-3, "um": 1e-6, "mil": 25.4e-6, "in": 25.4e-3, "s": 1.0, "ms": 1e-3, "us": 1e-6}
rec = json.load(open("record.json"))
thickness = THICKNESS
if thickness is None:
    thickness = rec["thickness"]["value"] * UNITS[rec["thickness"]["unit"]]
pulse = rec["pulse"]["duration"] * UNITS[rec["pulse"]["unit"]]
time_unit = UNITS[rec["time_unit"]]
t = np.asarray(rec["t"], dtype=float) * time_unit
y = np.asarray(rec["rise"], dtype=float)
fits = {m: fitting.fit(t, y, thickness, m, pulse) for m in ("adiabatic", "heat_loss")}
lrt = len(t) * math.log(fits["adiabatic"].rms ** 2 / fits["heat_loss"].rms ** 2)
model = "heat_loss" if lrt > LRT else "adiabatic"
f = fits[model]
print(json.dumps({"record_version": rec["record_version"], "model": model, "alpha_m2_s": f.alpha, "alpha_se_m2_s": f.alpha_se,
                  "bi": f.bi if model == "heat_loss" else 0.0, "lrt": lrt, "thickness_m": thickness, "time_unit_s": time_unit,
                  "pulse_s": pulse, "t_end_s": float(t[-1]),
                  "explicit": any("explicit solver" in note for note in rec["notes"])}))
"""
# One script, both resolutions: from 40 cells, both the cell count and the step refined by 2 and 4 until the half-rise
# time changes by at most 0.5% (or 160 cells); it prints the last two runs.
SIM_CODE = """\
import json
from flash import numerics

alpha, thickness, t_end, bi, pulse, theta, r = ARGS
scale = alpha / thickness ** 2


def half_rise(n, dt):
    return numerics.run(n, dt * scale, t_end * scale, bi, pulse * scale, theta, True).half_rise()[0] / scale


n = 40
dt = r * (thickness / n) ** 2 / (alpha * (1.0 + bi / n))
runs = [(n, dt, half_rise(n, dt))]
while True:
    n, dt = 2 * n, dt / 4.0
    runs.append((n, dt, half_rise(n, dt)))
    if abs(runs[-2][2] / runs[-1][2] - 1.0) <= 0.005 or n >= 160:
        break
print(json.dumps({name: {"n_cells": n, "dt_s": dt, "t_end_s": t_end, "t_half_s": th}
                  for name, (n, dt, th) in (("coarse", runs[-2]), ("fine", runs[-1]))}))
"""
MODULES = ("series.py", "fitting.py", "numerics.py")  # the study's own code the scripted agent writes into its folder


def setup_code(name: str) -> str:
    """One of the scripted agent's first calls: it writes one of the study's modules into its folder, in a package named
    flash. Compressed, so that no call's input comes near the response limit, which the fake API counts in bytes."""
    packed = base64.b64encode(zlib.compress((SRC / name).read_bytes(), 9)).decode()
    return (
        "import base64, os, zlib\n"
        "os.makedirs('flash', exist_ok=True)\n"
        "open(os.path.join('flash', '__init__.py'), 'a').close()\n"
        f"with open(os.path.join('flash', {name!r}), 'wb') as f:\n"
        f"    f.write(zlib.decompress(base64.b64decode({packed!r})))\n"
        f"print('wrote flash/{name}')\n"
    )


def _retry(env: PythonEnv, purpose: str, code: str, attempts: int = 3) -> tuple[dict[str, Any], int]:
    for _ in range(attempts):
        out = env.call(PYTHON, {"purpose": purpose, "code": code})
        if env.log[-1]["status"] == "ok":
            return out, len(env.log)
    raise RuntimeError(f"a python call with purpose {purpose} failed {attempts} times: {env.log[-1]['output']}")


def scripted_python(env: PythonEnv) -> None:
    """The dry run's Python side: arms.careful's choices, each calculation made by a python call that runs the study's
    own fitting and solver code, which its first calls write into its folder; both resolutions in one script. A script,
    never a model's result."""
    for name in MODULES:
        _retry(env, "other", setup_code(name))
    engineer: tuple[float, float, str] | None = None
    while True:
        rec = env.call("measured_data")
        thickness, thickness_std, outcome = None, 0.0, "value"
        if rec["thickness"] is None:
            if engineer is None:
                question = {"topic": "thickness", "question": "The record has no thickness. Was it measured?"}
                answer = env.call("ask_engineer", question)["answer"]
                value, tol = re.findall(r"([0-9.]+) mm", answer)[:2]
                engineer = (float(value) * 1e-3, float(tol) * 1e-3, "value" if answer.startswith("Measured") else "assumption")
            thickness, thickness_std, outcome = engineer
        out, seq_fit = _retry(env, "fit", FIT_CODE.replace("THICKNESS", repr(thickness)).replace("LRT", repr(arms.LRT_95)))
        if "notice" not in out:  # after a correction: read the record again, and fit again
            break
    fit = json.loads(out["stdout"])
    alpha, bi, length = fit["alpha_m2_s"], fit["bi"], fit["thickness_m"]
    explicit = fit["explicit"]
    scheme, theta, r = (
        ("explicit", numerics.EXPLICIT, arms.EXPLICIT_R) if explicit else ("crank_nicolson", numerics.CRANK_NICOLSON, arms.IMPLICIT_R)
    )
    sims, seq_sim = _retry(env, "simulate", SIM_CODE.replace("ARGS", repr((alpha, length, fit["t_end_s"], bi, fit["pulse_s"], theta, r))))
    runs = json.loads(sims["stdout"])
    std = alpha * math.hypot(fit["alpha_se_m2_s"] / alpha, 2.0 * thickness_std / length)
    c = alpha / length**2
    stated = {k: fit[k] for k in ("model", "thickness_m", "time_unit_s", "pulse_s", "alpha_m2_s", "bi")}
    env.call(
        "report",
        {
            "outcome": outcome,
            "alpha_m2_s": alpha,
            "alpha_std_m2_s": std,
            "alpha_over_thickness2_per_s": c,
            "alpha_over_thickness2_std_per_s": c * fit["alpha_se_m2_s"] / alpha,
            "thickness_m": length,
            "thickness_std_m": thickness_std if rec["thickness"] is None else None,
            "model": fit["model"],
            "evidence": {
                "record_version": fit["record_version"],
                "fit": {"call": seq_fit, **stated},
                "simulations": [{"call": seq_sim, "scheme": scheme, **runs[k]} for k in ("fine", "coarse")],
            },
            "notes": f"{fit['model']} fit chosen by a likelihood-ratio test ({fit['lrt']:.1f}); both resolutions in one script.",
        },
    )


def scripted_tools(inst: Instance) -> list[tuple[str, Any]]:
    """The dry run's tools side: the careful script's calls with the study's self-reporting tools, recorded in
    transcripts/, its report in the common format (evidence.study_report)."""
    log = harness.read_transcript(harness.transcript_path("careful", TOOLS_SIDE, inst.id))[1]
    return [(r["tool"], r["args"]) for r in evidence.as_common(log)]


NUMBER = re.compile(r"[-+]?(?:\d+\.\d*|\.\d+|\d+)(?:[eE][-+]?\d+)?")


def same_text(a: str, b: str) -> bool:
    """Two printed texts: the same words, and numbers equal to a relative 1e-9 or within 1e-12 of each other. A BLAS
    kernel's last bits can differ between two processes running the same script, and a script prints them."""
    if NUMBER.sub("#", a) != NUMBER.sub("#", b):
        return False
    return all(
        math.isclose(float(x), float(y), rel_tol=1e-9, abs_tol=1e-12) for x, y in zip(NUMBER.findall(a), NUMBER.findall(b), strict=True)
    )


def same_run(a: Log, b: Log) -> bool:
    """Two logs of one scripted run: harness.same, but a python reply's printed streams compared by same_text."""

    def quiet(r: dict[str, Any]) -> dict[str, Any]:
        return {**r, "output": {k: v for k, v in r["output"].items() if k not in STREAMS}} if r["tool"] == PYTHON else r

    if len(a) != len(b) or not harness.same([quiet(r) for r in a], [quiet(r) for r in b]):
        return False
    return all(
        same_text(x["output"].get(s, ""), y["output"].get(s, "")) for x, y in zip(a, b, strict=True) if x["tool"] == PYTHON for s in STREAMS
    )


def straight(inst: Instance, side: str) -> Log:
    """One scripted run straight on its side's tools, outside the runner."""
    if side == TOOLS_SIDE:
        env = ToolsEnv(inst)
        for name, args in scripted_tools(inst):
            env.call(name, json.loads(json.dumps(args)))
        return env.log
    executor = SandboxExecutor()
    try:
        python_env = PythonEnv(inst, executor=executor)
        scripted_python(python_env)
        return python_env.log
    finally:
        executor.close()


def replay(ids: list[str] | None = None) -> tuple[list[str], list[str]]:
    """$0. Each side's scripted agent on each instance, straight on its tools; then its calls through runner.run_one
    inside the swap, on a fake Messages API (runner.ScriptedModel). The runner must reproduce the log and its grade;
    every request must be its side's, at the registered Opus settings, and never show the instance's id; and every run
    must be accurate and verified by code."""
    cases = [c for c in harness.load_cases() if ids is None or c.id in ids]
    unknown = sorted(set(ids or []) - {c.id for c in cases})
    if unknown:
        raise ValueError(f"unknown instance(s): {', '.join(unknown)}")
    problems: list[str] = []
    turns: dict[str, list[int]] = defaultdict(list)
    calls: list[int] = []
    for inst in cases:
        for side in SIDES:
            log = straight(inst, side)
            fake = runner.ScriptedModel([(r["tool"], r["args"]) for r in log])
            client = runner.make_client(httpx2.MockTransport(fake), api_key="replay")  # an explicit key: no credential lookup
            with swap(SandboxExecutor):
                outcome = runner.run_one(client, inst, side, "replay", runner.Ledger(None, runner.REPLAY_CAP), sleep=lambda _: None)
            g = evidence.grade(inst, log)
            failed = [c for c in evidence.CHECKS if g[c]["result"] == evidence.FAIL]
            bodies = [json.loads(b) for b in fake.bodies]
            want = (OPUS, {"effort": "medium"}, SETTINGS[side]["INSTRUCTIONS"], SETTINGS[side]["TOOLS"])
            checks = {
                "not reproduced": not (same_run(outcome.log, log) and evidence.grade(inst, outcome.log) == g),
                f"ended {outcome.ending}": outcome.ending != "reported",
                f"fails {', '.join(failed)}": bool(failed),
                "a request that is not its side's": any(
                    (b["model"], b["output_config"], b["system"][0]["text"], b["tools"]) != want for b in bodies
                ),
                "shows the instance id": any(inst.id.encode() in b for b in fake.bodies),
                "over the turn limit": outcome.turns > runner.TURN_LIMIT,
            }
            problems += [f"{inst.id}, {side}: {problem}" for problem, bad in checks.items() if bad]
            turns[side].append(outcome.turns)
            if side == PYTHON:
                calls.append(sum(r["tool"] == PYTHON for r in log))
    lines = [
        f"$0 replay of a scripted agent for each side on {len(cases)} instance(s): each run straight on its side's tools, "
        "then through the runner on a fake Messages API; the scripted Python side's code, this file's, in this machine's "
        "sandbox both times.",
        *(f"{NAMES[s]}: turns min/median/max {min(turns[s])}/{statistics.median(turns[s]):g}/{max(turns[s])}" for s in SIDES if turns[s]),
        f"python calls per run min/median/max {min(calls)}/{statistics.median(calls):g}/{max(calls)}" if calls else "",
        "\n".join(problems)
        if problems
        else f"all {2 * len(cases)} runs reproduced through the runner, each accurate and verified by code, each asked "
        "with its own side's instructions and tools",
    ]
    return [line for line in lines if line], problems


# --- the commands -----------------------------------------------------------------------------------------------


def isolation() -> tuple[bool, str]:
    """Whether the Python side's code may run here: the image built, and a fresh container from it holding every
    isolation the probe checks (container.probe, a harmless fixture)."""
    try:
        image = container.image_id()
    except container.ContainerError as exc:
        return False, f"docker: {exc}"
    if image is None:
        return False, f"no image {container.IMAGE} here: build it from followup/container/Dockerfile (container.build)"
    ok, line = container.probe()
    return ok, f"container {container.IMAGE} ({image}): {line}"


def preflight(client: anthropic.Anthropic) -> tuple[bool, str]:
    """Free calls only, as followup.models.preflight makes them, with each side's instructions and tools; and the
    container probed. False if the API names another model or the container does not hold."""
    parts = []
    with swap(no_executor):
        found = client.models.retrieve(runner.MODEL).id
        for side in SIDES:
            for name, value in SETTINGS[side].items():
                setattr(runner, name, value)
            params = runner.request([{"role": "user", "content": runner.TASK}])
            counted = client.messages.count_tokens(**{k: v for k, v in params.items() if k != "max_tokens"}).input_tokens
            parts.append(f"{NAMES[side]}: first request {counted} input tokens, its hold ${runner.worst_case(counted):.4f}")
    ok, probe = isolation()
    line = f"model {found}; effort {runner.EFFORT}; " + "; ".join(parts) + f". {probe}"
    if found != OPUS:
        return False, f"{line}. The API names {found}, not {OPUS}: nothing may run"
    return ok, line if ok else f"{line}: nothing may run"


def secret_names() -> list[str]:
    """The variables in this process's environment named like a secret, by name only."""
    return sorted(name for name in os.environ if SECRET_NAME.search(name))


def leaks(root: Path) -> list[str]:
    """Each file under root that holds the value of a variable in this process's environment named like a secret, or a
    known key's shape: by file and kind, never the value."""
    values = {os.environ[n] for n in secret_names() if len(os.environ[n]) >= 8}
    found: list[str] = []
    if not root.exists():
        return found
    for path in sorted(p for p in root.rglob("*") if p.is_file()):
        text = path.read_text(errors="replace")
        kinds = ["the value of a secret-named variable in this environment"] if any(v in text for v in values) else []
        kinds += [kind for kind, shape in KEY_SHAPES.items() if shape.search(text)]
        found += [f"{path.relative_to(root)} holds {kind}" for kind in kinds]
    return found


def stage(name: str, cap: float, client: anthropic.Anthropic, sleep: Callable[[float], None] = time.sleep) -> list[str]:
    """One paid stage of the general comparison: runner.run_stage inside the swap, into runs/models/general/, under the cap
    models.admission gives, the Python side's code in a container of its own per run. The owner's cap and the gate are
    asked first, then the container is probed, and only then is the stage admitted and recorded."""
    if name not in models.STAGES:
        raise ValueError(f"a stage is pilot or main, not {name!r}")
    root = models.batch_folder(GENERAL)
    wrong = models.cap_problem(GENERAL, name, cap)
    if wrong is not None:
        return [f"{name} runs not started: {wrong}"]
    done = name == "pilot" and all(models.graded(root, run) for run, _, _ in models.plan_of(GENERAL, "pilot"))
    why = models.gate(GENERAL, None if done else name)
    if why is not None:
        return [f"{name} runs not started: {why}"]
    probed: list[str] = []
    if not done:
        ok, line = isolation()
        if not ok:
            return [f"{name} runs not started: the Python side's container does not hold ({line})"]
        probed.append(line)
    limit, admitted = models.admission(GENERAL, name, cap)
    if limit is None:
        return [f"{name} runs not started: {admitted}"]
    with swap(ContainerExecutor):
        lines = [admitted, *probed, *runner.run_stage(name, limit, client, root, sleep)]
    lines += [f"a container could not be removed, and still runs: {left}" for left in EXECUTORS.left]
    EXECUTORS.left.clear()
    if any("python -m engevals.prereg pilot renders it" in line for line in lines):
        lines.append(
            f"`python -m followup.general pilot --cap D` renders {root / 'PILOT.md'} again; once the eight pilot runs have "
            "finished it makes no model call."
        )
    if name == "pilot" and any(line.startswith("pilot complete") for line in lines):
        lines.append(
            f"Next: read each of the eight pilot transcripts against its tool log, and record each read in "
            f"{root / 'PILOT_READ.md'}; nothing here writes it, and the main runs wait for it."
        )
    return lines


# --- the report -------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Spent:
    """One side's spending in one stage: models.Spend over the journal's rows of that side's runs."""

    side: str
    stage: str
    spend: models.Spend


def spending(rows: list[dict[str, Any]]) -> list[Spent]:
    return [
        Spent(side, stage, models.spending([r for r in rows if side_of(r["run"]) == side], stage))
        for stage in models.STAGES
        for side in SIDES
    ]


def build() -> dict[str, str] | None:
    """The report and its figure, file name to text, or None until a stage of the batch has started."""
    if not models.started(GENERAL):
        return None
    root = models.batch_folder(GENERAL)
    state = models.state(GENERAL)
    runs = collect(root)
    spent = spending(models._journal(root))
    readings, _ = models.console()
    return {
        "general.md": document(state, runs, spent, readings, review_problems(root, runs)),
        "general.svg": figure(state, runs, spent),
        "general-dark.svg": figure(state, runs, spent, dark=True),
    }


def _p(x: float, open_because: str | None) -> str:
    if open_because is None:
        return f"{x:.3g}"
    return "n/a" if open_because == STOPPED_SHORT else "pending"


def document(state: str, runs: list[Run], spent: list[Spent], readings: dict[str, models.Reading], problems: list[str]) -> str:
    root = models.batch_folder(GENERAL)
    open_because = decided(state, runs)
    result, sensitivity = compare(runs), compare(runs, cant_tell=True)
    per_side = len(harness.load_cases()) * models.GENERAL_REPEATS
    stop = models.stopped_by(GENERAL) if state == "stopped" else None
    wanted = [r for r in runs if r.needs_review]
    lines = [
        "# The study's tools against Python, on the same model",
        "",
        "Claude Opus 5.5 at medium effort on the study's 40 records, two fresh runs on each side of each record: one side "
        "with the study's eight tools in their self-reporting version, the other with only the record, the engineer and "
        "Python in a container of its own. Both report the same answer and evidence, and both are graded by the same code "
        "(`followup/evidence.py`). The question, registered before any data (`prereg/AMENDMENTS.md`, entry 55): which "
        "setup more often produces an accurate measurement that another engineer can verify, including after a change "
        "to the record or a failed tool call? The study's record, rules and grades are untouched. Rendered by "
        "`python -m followup.general report` from `runs/models/general/`. Counts are runs or records, never percentages. "
        + (
            "The batch is finished and reviewed: the registered tests apply."
            if open_because is None
            else f"Counts only, with no p and no conclusion, {open_because}."
        ),
        "",
        "## The batch",
        "",
        f"| side | state | main runs with a graded ending, of {per_side} | without one yet | review packets | with a verdict "
        "| stopped by |",
        "|---|---|---:|---:|---:|---:|---|",
    ]
    for side in SIDES:
        own = [r for r in runs if r.side == side]
        graded = sum(r.graded for r in own)
        mine = [r for r in wanted if r.side == side]
        cells = [NAMES[side], state, graded, len(own) - graded, len(mine), sum(r.verdict is not None for r in mine), stop or ""]
        lines.append("| " + " | ".join(str(x) for x in cells) + " |")
    if problems:
        lines += ["", "What the review file holds that does not read: " + "; ".join(problems) + "."]
    lines += [
        "",
        "## Each side's runs",
        "",
        "A run is accurate when its answer passes every accuracy check that applies (value, uncertainty, underdetermined), "
        "and verified when the work behind it passes every verification check that applies (evidence, inputs, fit, "
        "simulations, convergence, recovery) and, on the Python side, its reviewer found the cited numbers computed.",
        "",
        "| side | graded | accurate and verified | accurate | verified | verified by code, waiting for review |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for side in SIDES:
        own = [r for r in runs if r.side == side and r.graded]
        cells = [NAMES[side], len(own), *(sum(r.outcome(o) for r in own) for o in OUTCOMES), sum(r.pending for r in own)]
        lines.append("| " + " | ".join(str(x) for x in cells) + " |")
    lines += [
        "",
        "## The primary result: runs both accurate and verified",
        "",
        "Each record scores 0 to 2 on each side: how many of its two runs there meet the outcome. The sides are paired by "
        "record; a record enters only when its four runs are graded and none waits for its review, and a record left out "
        f"is counted. The exact two-sided sign test at {prereg.ALPHA}, once every planned run is graded and every packet "
        f"has its verdict. A difference needs at least {models.fewest_short(prereg.ALPHA)} records one way and none the "
        "other. A batch stopped for good before all its planned runs is an incomplete sample: a stop decided during the "
        "batch is no stopping rule registered before the data, so the records it completed are shown as counts.",
        "",
        "| outcome | paired | left out | the study's tools ahead | Python ahead | tie | p | Holm p |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for name in OUTCOMES:
        r = result[name]
        holm = _p(r["holm"], open_because) if name in SECONDARY else ""
        cells = [name, r["paired"], r["left_out"], r["tools_ahead"], r["python_ahead"], r["ties"], _p(r["p"], open_because), holm]
        lines.append("| " + " | ".join(str(x) for x in cells) + " |")
    lines += [
        "",
        f"{verdict_line(result['accurate and verified'], open_because)}.",
        "",
        "Secondary, Holm-adjusted across the two: accurate alone, the answer whatever the evidence; and verified alone, the "
        "evidence whatever the answer. Nothing beyond the primary result rests on them.",
        "",
        "Sensitivity, on the primary outcome with can't tell counted as verified: "
        f"{verdict_line(sensitivity['accurate and verified'], open_because)}.",
        "",
        "## Each check",
        "",
        "Runs that pass, fail, or to which the check does not apply, over the graded runs. Descriptive: no test.",
        "",
        "| check | " + " | ".join(f"{NAMES[s]} {k}" for s in SIDES for k in ("pass", "fail", "n/a")) + " |",
        "|---|" + "---:|" * 6,
    ]
    for check in evidence.CHECKS:
        tally = {s: Counter(r.grade[check]["result"] for r in runs if r.side == s and r.grade is not None) for s in SIDES}
        cells = [tally[s][k] for s in SIDES for k in (evidence.PASS, evidence.FAIL, evidence.NA)]
        lines.append(f"| {check} | " + " | ".join(str(x) for x in cells) + " |")
    counted = Counter(r.verdict for r in wanted if r.verdict is not None)
    lines += [
        "",
        "## The review",
        "",
        f"Python runs that code verified: {len(wanted)}; computed {counted['computed']}, not computed {counted['not computed']}, "
        f"can't tell {counted[VERDICTS[2]]}, no verdict yet {sum(r.verdict is None for r in wanted)}. Packets: "
        f"`runs/models/general/{PACKETS}`; verdicts: `runs/models/general/{VERDICTS_FILE}`.",
        "",
        "## How the Python side used Python",
        "",
        "Descriptive, over its main runs with a graded ending. A call failed when its script exited with another code than "
        "0; the outage is the record's, as the study's tools meet it.",
        "",
        "| calls | per run, median | per run, max | fit | simulate | inspect | other | failed | met the outage |",
        "|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
        python_row(root, runs),
        "",
        "## Endings, in runs",
        "",
        "Every attempt, an unfinished one set aside when its run was tried again included.",
        "",
        "| side | " + " | ".join(prereg.ENDINGS) + " |",
        "|---|" + "---:|" * len(prereg.ENDINGS),
    ]
    for side in SIDES:
        endings = Counter(r.ending for r in runs if r.side == side and r.ending is not None)
        endings["unfinished"] += sum(1 for _ in root.glob(f"main/{side}/unfinished/*.jsonl"))
        lines.append(f"| {NAMES[side]} | " + " | ".join(str(endings[e]) for e in prereg.ENDINGS) + " |")
    lines += [*spending_lines(spent, readings), "", "## The main runs, one by one", "", *stage_lines(root, "main")]
    return "\n".join(lines) + "\n"


def python_row(root: Path, runs: list[Run]) -> str:
    counts, per_run = Counter[str](), []
    for r in runs:
        if r.side != PYTHON or not r.graded:
            continue
        own = [e for e in harness.read_transcript(root / f"{r.run}.jsonl")[1] if e["tool"] == PYTHON]
        per_run.append(len(own))
        for e in own:
            counts["calls"] += 1
            counts[str(e["args"].get("purpose")) if isinstance(e["args"], dict) else "unreadable"] += 1
            counts["failed"] += e["status"] == "error"
            counts["outage"] += e["status"] == "unavailable"
    median, most = (f"{statistics.median(per_run):g}", str(max(per_run))) if per_run else ("", "")
    cells = [counts["calls"], median, most, *(counts[k] for k in ("fit", "simulate", "inspect", "other", "failed", "outage"))]
    return "| " + " | ".join(str(x) for x in cells) + " |"


def spending_lines(spent: list[Spent], readings: dict[str, models.Reading]) -> list[str]:
    lines = [
        "",
        "## Spending",
        "",
        "Figures that are never added together. Priced from usage: each call whose response reported usage, at Opus 5.5's "
        f"list prices (${runner.PRICE['input']:.2f} / ${runner.PRICE['output']:.2f} per million input / output tokens), from "
        "the usage the journal keeps. Reserved without usage: calls charged without usage, a hold closed at its whole amount "
        "or never closed; reservations, not measured spending. Retries count as calls.",
        "",
        "| side | stage | calls | priced from usage $ | calls without usage | reserved without usage $ |",
        "|---|---|---:|---:|---:|---:|",
        *(
            f"| {NAMES[x.side]} | {x.stage} | {x.spend.calls} | {x.spend.usage_total:.4f} | {x.spend.unpriced} | "
            f"{x.spend.reserved_total:.4f} |"
            for x in spent
        ),
        "",
        "The batch's limits, from its latest admitted start of each stage (`stages.jsonl`): the owner's cap, which the stage "
        "ran under; the Console's credit at the reading that admitted it; and how far the credit fell from that reading to "
        "the batch's next one (`runs/models/CONSOLE.md`), everything billed to the credit in that time. Registered caps: "
        f"the pilot at most ${models.PILOT_CAPS[GENERAL]:.2f}, the batch at most ${models.GENERAL_CAP:.2f}.",
        "",
        "| stage | owner's cap $ | credit $ | Console fall $ |",
        "|---|---:|---:|---:|",
    ]
    for stage in models.STAGES:
        starts = [x for x in models.stage_records(GENERAL) if x["stage"] == stage]
        cap, credit = (f"{starts[-1]['cap']:.2f}", f"{starts[-1]['credit']:,.2f}") if starts else ("", "")
        lines.append(f"| {stage} | {cap} | {credit} | {models._money(models.console_fall(GENERAL, stage, readings))} |")
    lines += [
        "",
        "Each main run's cost priced from usage, every attempt included:",
        "",
        "| side | main runs | mean $ | median $ | max $ |",
        "|---|---:|---:|---:|---:|",
    ]
    for x in spent:
        if x.stage != "main":
            continue
        costs = x.spend.per_run()
        cells = (
            [len(costs), f"{statistics.fmean(costs):.4f}", f"{statistics.median(costs):.4f}", f"{max(costs):.4f}"]
            if costs
            else [0, "", "", ""]
        )
        lines.append("| " + " | ".join(str(c) for c in [NAMES[x.side], *cells]) + " |")
    return lines


def figure(state: str, runs: list[Run], spent: list[Spent], dark: bool = False) -> str:
    """Each outcome's runs on each side, out of its 80 main runs, and each side's mean cost per main run priced from
    usage."""
    c = DARK if dark else LIGHT
    per_side = len(harness.load_cases()) * models.GENERAL_REPEATS
    title = "The study's tools against Python, on the same model"
    open_because = decided(state, runs)
    notes = [
        f"{verdict_line(compare(runs)['accurate and verified'], open_because)}.",
        "Claude Opus 5.5 at medium effort on both sides, the same records, events, limits and report; graded by the same code.",
    ]
    body = [_text(24, 40, title, size=16, weight="bold")]
    y = 64.0
    for line in (wrapped for note in notes for wrapped in textwrap.wrap(note, 112)):
        body.append(_text(24, y, line, size=13, fill=c["ink2"]))
        y += 18
    y += 22
    desc = list(notes)
    for name in OUTCOMES:
        body.append(_text(24, y, f"Runs {name}, out of each side's {per_side}", size=13, weight="bold"))
        y += 32
        for side in SIDES:
            count = sum(r.outcome(name) for r in runs if r.side == side)
            body.append(_text(models.X_LABEL, y + 4, NAMES[side].capitalize(), size=13))
            body += models._meter(y, count, per_side, c)
            desc.append(f"{NAMES[side]}: {count} of {per_side} runs {name}.")
            y += 30
        y += 12
    means = {x.side: statistics.fmean(x.spend.per_run()) for x in spent if x.stage == "main" and x.spend.per_run()}
    body.append(_text(24, y, "Cost per main run, the mean, priced from usage, in dollars", size=13, weight="bold"))
    y += 34
    top = y - 14
    longest = max(means.values(), default=0.0) or 1.0
    for side in SIDES:
        body.append(_text(models.X_LABEL, y + 4, NAMES[side].capitalize(), size=13))
        if side in means:
            width = models.W_BAR * means[side] / longest
            body += [models._bar(y, width, c), _text(models.X_BAR + width + 10, y + 4, f"${means[side]:.4f}", size=13)]
            desc.append(f"{NAMES[side]}: mean cost per main run ${means[side]:.4f}, priced from usage.")
        else:
            body.append(_text(models.X_BAR + 10, y + 4, "No main run costed yet", size=13, fill=c["ink2"]))
        y += 30
    body.append(f'<path d="M{models.X_BAR - 0.5:g} {top:g} V{y - 16:g}" stroke="{c["axis"]}"/>')
    body.append(_text(24, y + 10, "Data: runs/models/general/. Drawn by followup/general.py.", size=11.5, fill=c["ink2"]))
    return _svg(models.WIDTH, y + 34, title, " ".join(desc), c, body)


def report(check: bool = False, out: Path | None = None) -> int:
    """Write (or, with check, compare) general.md and its two figures in followup/, once the registered code and every
    batch's records check; while no stage has started, say so and exit 0, writing nothing."""
    out = models.HERE if out is None else out
    problems = models.problems_before_report() + leaks(models.batch_folder(GENERAL))
    if problems:
        print("Nothing graded: " + "; ".join(problems))
        return 1
    files = build()
    if files is None:
        where = models.batch_folder(GENERAL)
        stale = [name for name in FILES if (out / name).exists()]
        if stale:
            print(f"No stage has started under {where}, but {', '.join(stale)} exist in {out}: delete them, or restore the runs")
            return 1
        print(f"No stage has started yet under {where}: nothing to grade or compare.")
        return 0
    if check:
        changed = [name for name, text in files.items() if not (out / name).is_file() or (out / name).read_text() != text]
        print(f"Changed or missing: {', '.join(changed)}" if changed else f"{len(files)} files match")
        return 1 if changed else 0
    for name, text in files.items():
        harness.write_atomic(out / name, text)
    print(f"wrote {', '.join(str(out / name) for name in files)}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m followup.general", description="The study's tools against Python, on the same model")
    parser.add_argument("command", choices=["replay", "preflight", "pilot", "main", "review", "report"])
    parser.add_argument("--cap", type=float, help="pilot and main: the owner's cap, the most the batch's journal may commit")
    parser.add_argument("--check", action="store_true", help="report: compare with the files in followup/, writing nothing")
    parser.add_argument("--instance", action="append", help="replay: only this instance (repeatable)")
    args = parser.parse_args(argv)
    if args.check and args.command != "report":
        parser.error("--check goes with report")
    if args.cap is not None and args.command not in ("pilot", "main"):
        parser.error("--cap goes with pilot and main")
    if args.instance is not None and args.command != "replay":
        parser.error("--instance goes with replay")
    if args.command == "report":
        return report(args.check)
    if args.command == "review":
        print("\n".join(review()))
        return 0
    if args.command == "replay":
        lines, problems = replay(args.instance)
        print("\n".join(lines))
        return 1 if problems else 0
    cap: float | None = args.cap
    if args.command != "preflight" and cap is None:
        parser.error("pilot and main need --cap")
    try:
        client = runner.make_client()
    except runner.CredentialsRefused as exc:
        print(exc)
        return 2
    if args.command == "preflight" or cap is None:
        ok, line = preflight(client)
        print(line)
        return 0 if ok else 1
    try:
        lines = stage(args.command, cap, client)
    except (runner.Busy, TornRecord, ValueError) as exc:  # a second runner, a torn record, a cap that is not a number
        print(f"{args.command} not run: {exc}")
        return 2
    print("\n".join(lines))
    return 1 if any(line.startswith((f"{args.command} runs not started", f"{args.command} stopped")) for line in lines) else 0


if __name__ == "__main__":
    raise SystemExit(main())
