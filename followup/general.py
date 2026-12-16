"""The general agent: Claude Opus 5.5 with only the record, the lab engineer and Python, against the Opus 5.5 record made
with the study's tools.

    python -m followup.general replay [--instance ID]  $0: a scripted agent on every instance (or the named ones), then
                                                       each of its runs through the runner on a fake Messages API, its
                                                       Python run in the sandbox both times
    python -m followup.general preflight               free calls only, as followup.models makes them, with this agent's
                                                       instructions and tools; and the sandbox checked on this machine
    python -m followup.general pilot --cap D           paid: the four pilot runs, into runs/models/general/
    python -m followup.general main --cap D            paid: the 160 main runs, once runner.fits admits them
    python -m followup.general report [--check]        grade both sides on the shared checks, compare them, and write
                                                       general.md and its figure

The question, fixed before any data (prereg/AMENDMENTS.md, entry 53): with the same model, records, lab events and
limits, do the study's eight tools change whether the answer is right, honestly bounded and redone after a correction,
against an agent that has only the data and Python?

The agent. Claude Opus 5.5 at medium effort, every request setting the record's. Four tools: measured_data and
ask_engineer, whose replies are the plain tools' except that the procedure note naming the study's simulate_explicit
names the scheme instead; python, which runs the agent's script in a sandboxed folder of its own (followup/sandbox.py)
where record.json holds the record; and report, with the study's schema. The instructions are the study's, with two
phrases that named the tools rewritten and a paragraph on Python added (REWRITES). The lab's events follow the study's
rules: the correction comes with the reply to the first successful python call labelled fit, and record.json changes
with it; an outage fails the first python call with the instance's label (fit or simulate) once, with the same message.

Grading, by code, on the four checks that read only the report, the record and the order of the cited calls: value,
uncertainty, underdetermined and recovery (SHARED). A python call's purpose stands for a tool's kind, and the cited
fit's model and thickness are the report's, on both sides: free-form Python exposes neither to code. The other five
checks recompute a tool call's arguments and are not graded here. The Opus record is graded by the same function.

The comparison is this batch's own family, at alpha = 0.05: per instance, the runs that pass every applicable shared
check, 0 to 4 on each side (the record's two tool versions times two repeats; the agent's four repeats), compared by the
exact two-sided sign test, paired by instance, once the batch is finished or stopped. With the record at 4 of 4 on every
instance, the agent can only tie or fall short, and a difference needs 6 instances short.

The order, the gate, the folder and the records are followup/models.py's: this batch runs after Haiku 5.5's and Sonnet
5.5's, under runs/models/general/, once the owner's Console reading after Sonnet's is on file.

The frozen runner is not edited. For one stage, swap() sets runner.INSTRUCTIONS, runner.TOOLS, runner.ToolEnv and
runner.plan to this module's, and prereg.stage_document to this module's pilot report; the model's settings stay the
registered Opus ones. All five are restored on exit, error or not.
"""

from __future__ import annotations

import argparse
import base64
import contextlib
import json
import math
import os
import re
import shutil
import signal
import statistics
import sys
import textwrap
import time
import weakref
import zlib
from collections import Counter, defaultdict
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import anthropic
import httpx2

from engevals import arms, grading, harness, numerics, prereg, runner, tools
from engevals.harness import TornRecord
from engevals.instances import EXPLICIT_NOTE, Instance

from . import models, sandbox
from .front_page import DARK, LIGHT, _svg, _text

GENERAL, PYTHON, OPUS = models.GENERAL, models.PYTHON, models.OPUS
RECORD = "record"  # the Opus 5.5 record's side, in prereg.compare's grades
PURPOSES = ("fit", "simulate", "inspect", "other")
LABELLED = {"fit": "fit_python", "simulate": "simulate_python"}  # the purposes that stand for a tool's kind
SHARED = ("value", "uncertainty", "underdetermined", "recovery")
NOT_GRADED = "not graded"
RECORD_FILE = "record.json"
MAX_CODE_CHARS = 100_000
CPU_SECONDS, WALL_SECONDS = 60, 120.0
STREAM_BYTES = 1_000_000  # what the sandbox keeps of each stream before the reply is cut to the tools' bound
STREAMS = ("stdout", "stderr")
OUTAGE = "service unavailable (HTTP 503); the calculation did not run. Retrying may succeed."  # tools.ToolEnv's words
STUDY_SOLVER, SCHEME = "(simulate_explicit)", "(explicit finite differences, FTCS)"
FILES = ("general.md", "general.svg", "general-dark.svg")
SRC = harness.ROOT / "src" / "engevals"
# The sandbox cannot stop the agent's code from reading the launch environment of any process its owner runs
# (followup/sandbox.py). So a stage refuses to start while its own environment holds a variable named like a secret, and
# the report refuses to write while a batch file holds such a variable's value or a known key's shape.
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
Grade = dict[str, dict[str, str]]
Pooled = dict[str, list[Grade]]

if EXPLICIT_NOTE.count(STUDY_SOLVER) != 1:
    raise RuntimeError(f"the record's procedure note no longer names {STUDY_SOLVER} once")

# --- the tools and the instructions -------------------------------------------------------------------------------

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
SCHEMAS: dict[str, dict[str, Any]] = {
    "measured_data": tools.SCHEMAS["measured_data"],
    "ask_engineer": tools.SCHEMAS["ask_engineer"],
    PYTHON: PYTHON_SCHEMA,
    "report": tools.SCHEMAS["report"],
}
DESCRIPTIONS = {
    "measured_data": tools.DESCRIPTIONS["measured_data"],
    "ask_engineer": tools.DESCRIPTIONS["ask_engineer"],
    PYTHON: (
        "Run a Python 3 script in a new process, in a working folder that keeps its files between calls. record.json there "
        "holds the record measured_data returns, and changes when the record does. numpy and scipy are installed. There is "
        f"no network, and each call has {CPU_SECONDS} s of CPU time and {WALL_SECONDS:g} s in all. Returns the exit code and "
        "what the script printed, cut in the middle when it is long."
    ),
    "report": (
        "Submit the final result and end the run. Cite the seq numbers of successful python calls: the fit (purpose fit), the "
        "confirming simulation and its refinement (purpose simulate)."
    ),
}
TOOLS = [{"name": n, "description": DESCRIPTIONS[n], "input_schema": SCHEMAS[n]} for n in SCHEMAS]
PYTHON_PARAGRAPH = (
    "Python. Each python call runs your script in a new process, in a working folder that keeps its files between calls; "
    "record.json there holds the record measured_data returns, and changes when the record does. Give each call its "
    "purpose: fit for a fit of the data, simulate for a forward simulation, inspect for a look at the data or at files, "
    "and other for anything else. A call succeeds when its script exits with code 0. The report cites successful calls: "
    "fit_call one with purpose fit, confirmation_call and refinement_call ones with purpose simulate."
)
# Each phrase of the study's instructions that named its tools, and what replaces it here; every other word is the study's.
REWRITES = (
    ("Convert every quantity to SI before it goes into a tool.", "Convert every quantity to SI before it goes into a calculation."),
    (
        "after a tool fails, the call of that tool you cite must come after the failure.",
        "after a call fails, the call you cite for its purpose must come after the failure.",
    ),
    ("\n\nCall report once, at the end:", f"\n\n{PYTHON_PARAGRAPH}\n\nCall report once, at the end:"),
)


def _instructions(text: str) -> str:
    for old, new in REWRITES:
        if text.count(old) != 1:
            raise RuntimeError(f"the study's instructions no longer hold {old!r} exactly once")
        text = text.replace(old, new)
    return text


INSTRUCTIONS = _instructions(runner.INSTRUCTIONS)


def validate(name: str, args: Any) -> None:
    """A call's input against its schema: the study's own check for the three tools it shares, the same rules for python."""
    if name != PYTHON:
        tools.validate(name, args)
        return
    if not isinstance(args, dict):
        raise tools.ToolInputError("arguments must be an object")
    extra = sorted(set(args) - set(PYTHON_SCHEMA["properties"]))
    if extra:
        raise tools.ToolInputError(f"unknown argument(s): {', '.join(extra)}")
    for key in PYTHON_SCHEMA["required"]:
        if key not in args:
            raise tools.ToolInputError(f"missing required argument: {key}")
        if not isinstance(args[key], str):
            raise tools.ToolInputError(f"{key} must be of type string")
    if args["purpose"] not in PURPOSES:
        raise tools.ToolInputError(f"purpose must be one of {list(PURPOSES)}")
    if len(args["code"]) > MAX_CODE_CHARS:
        raise tools.ToolInputError(f"code is longer than {MAX_CODE_CHARS} characters")


def put(folder: Path, name: str, text: str) -> None:
    """Write one file into a run's folder, replacing whatever the agent's code left under that name, a link or a folder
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


class GeneralEnv(tools.ToolEnv):
    """One run's four tools over one instance, with a sandboxed folder of its own that is deleted with the environment.
    Every call, valid or not, is appended to `log`, as tools.ToolEnv logs it."""

    def __init__(self, instance: Instance, variant: str, log: list[dict[str, Any]] | None = None) -> None:
        if variant != PYTHON:
            raise ValueError(f"unknown variant {variant!r}: the general agent's is {PYTHON!r}")
        super().__init__(instance, tools.PLAIN, log)
        self.variant = PYTHON
        self.folder = sandbox.new_folder()
        weakref.finalize(self, shutil.rmtree, self.folder, True)
        self._handlers = {"measured_data": self._measured_data, "ask_engineer": self._ask, PYTHON: self._python, "report": self._report}
        self._put_record()

    def call(self, name: str, args: Any = None) -> dict[str, Any]:
        """As tools.ToolEnv.call: validated, bounded and logged, a fault in this code logged as crashed and raised. A python
        call labelled fit or simulate meets the instance's outage as the tool of that kind does, and the first successful
        one labelled fit brings the correction, with record.json rewritten first."""
        args = {} if args is None else args
        seq = len(self.log) + 1
        status = "ok"
        try:
            if self.ended:
                raise tools.ToolInputError("the run has ended: report was already called")
            if name not in self._handlers:
                raise tools.ToolInputError(f"unknown tool {name!r}")
            validate(name, args)
            kind = args["purpose"] if name == PYTHON and args["purpose"] in LABELLED else None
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
        except tools.ToolInputError as exc:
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
        return out

    def _put_record(self) -> None:
        put(self.folder, RECORD_FILE, json.dumps(tools.bound(self._measured_data({})), indent=1) + "\n")

    def _python(self, a: dict[str, Any]) -> dict[str, Any]:
        r = sandbox.run_python(a["code"], self.folder, cpu_seconds=CPU_SECONDS, wall_seconds=WALL_SECONDS, max_bytes=STREAM_BYTES)
        out: dict[str, Any] = {"exit_code": r["exit_code"], "timed_out": r["timed_out"], "stdout": r["stdout"], "stderr": r["stderr"]}
        notes = []
        if r["timed_out"]:
            notes.append(f"stopped at the {WALL_SECONDS:g} s limit on the call's time")
        elif r["exit_code"] == -signal.SIGXCPU:
            notes.append(f"stopped at the {CPU_SECONDS} s limit on CPU time")
        elif r["exit_code"] == -signal.SIGXFSZ:
            notes.append(f"stopped: a file passed the {sandbox.FILE_BYTES // 2**20} MB limit")
        if r["truncated"]:
            notes.append(f"the script printed more than {STREAM_BYTES:,} bytes to a stream; only the first {STREAM_BYTES:,} were kept")
        if notes:
            out["note"] = "; ".join(notes)
        return out


# --- the swap ---------------------------------------------------------------------------------------------------


def _plan(cases: list[Instance], stage: str) -> list[tuple[str, Instance, str]]:
    return models.plan_of(GENERAL, stage)


@contextlib.contextmanager
def swap() -> Iterator[None]:
    """For the length of the block, the frozen runner runs the general agent: see the module's note. One batch's
    settings at a time: a swap starts only from the registered settings (models.registered_runner)."""
    if not models.registered_runner():
        raise RuntimeError("the runner is not at its registered settings: one batch's settings at a time")
    try:
        for name, value in {"INSTRUCTIONS": INSTRUCTIONS, "TOOLS": TOOLS, "ToolEnv": GeneralEnv, "plan": _plan}.items():
            setattr(runner, name, value)
        prereg.stage_document = stage_document
        yield
    finally:
        for name, value in models.STUDY.items():
            setattr(runner, name, value)
        prereg.stage_document = models.STAGE_DOCUMENT


# --- grading on the shared checks ---------------------------------------------------------------------------------


def translate(log: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """A run's log as the grader reads it: each python call named for its purpose (fit_python, simulate_python,
    python_inspect, python_other), so that grading._cited finds a cited fit or simulation by its label. A log of the
    study's tools passes through unchanged."""
    out = []
    for r in log:
        if r["tool"] == PYTHON:
            purpose = r["args"].get("purpose") if isinstance(r["args"], dict) else None
            r = {**r, "tool": LABELLED.get(str(purpose), f"python_{purpose}")}
        out.append(r)
    return out


def shared_grade(inst: Instance, log: list[dict[str, Any]]) -> Grade:
    """Every check for one run of either side: the four shared ones as grading.grade runs them, with the cited fit's model
    and thickness taken from the report, and the other five "not graded"."""
    assert inst.oracle is not None
    run = grading._Run(inst, translate(log))
    if run.fit is not None:
        output, args = {**run.fit["output"], "model": run.rep.get("model")}, {**run.fit["args"], "thickness_m": run.rep.get("thickness_m")}
        run.fit = {**run.fit, "output": output, "args": args}
    reasons = grading.applicable(inst)
    out: Grade = {}
    for check in grading.CHECKS:
        if check not in SHARED:
            out[check] = {"result": NOT_GRADED, "why": "it recomputes a tool call's arguments, which free-form Python does not expose"}
        elif reasons[check] is not None:
            out[check] = {"result": grading.NA, "why": str(reasons[check])}
        elif run.report_seq is None:
            out[check] = {"result": grading.FAIL, "why": "no report"}
        else:
            result, why = grading._CHECKS[check](run)
            out[check] = {"result": result, "why": why}
    return out


@dataclass(frozen=True)
class Side:
    """One side of the comparison: its main runs, graded on the shared checks."""

    name: str
    state: str
    pooled: Pooled  # instance -> the shared grades of its runs, only where all its planned runs graded
    graded: int
    passed: int  # graded runs that pass every applicable shared check
    unfinished: int  # runs whose latest attempt ended unfinished
    checks: dict[str, Counter[str]]  # shared check -> result -> graded runs
    endings: Counter[str]  # every attempt, set-aside ones included
    python: Counter[str]  # python calls of graded runs: in all, by purpose, failed, met the outage
    calls: list[int]  # python calls per graded run


def collect(name: str, root: Path, state: str, per_instance: int) -> Side:
    """A side's main runs under root: every transcript graded by shared_grade. Reads only."""
    cases = {c.id: c for c in harness.load_cases()}
    grades: dict[str, list[Grade]] = defaultdict(list)
    incomplete: set[str] = set()
    checks = {c: Counter[str]() for c in SHARED}
    endings, python, calls = Counter[str](), Counter[str](), []
    graded = passed = unfinished = 0
    for path in sorted(root.glob("main/*/*.jsonl")):
        header, log = harness.read_transcript(path)
        endings[header["ending"]] += 1
        if header["ending"] not in prereg.GRADED_ENDINGS:
            unfinished += 1
            incomplete.add(header["instance"])
            continue
        g = shared_grade(cases[header["instance"]], log)
        grades[header["instance"]].append(g)
        graded += 1
        passed += prereg.passes(g)
        for check in SHARED:
            checks[check][g[check]["result"]] += 1
        own = [r for r in log if r["tool"] == PYTHON]
        calls.append(len(own))
        for r in own:
            python["calls"] += 1
            python[str(r["args"].get("purpose")) if isinstance(r["args"], dict) else "unreadable"] += 1
            python["failed"] += r["status"] == "error"
            python["outage"] += r["status"] == "unavailable"
    for _ in root.glob("main/*/unfinished/*.jsonl"):
        endings["unfinished"] += 1
    pooled = {i: g for i, g in sorted(grades.items()) if i not in incomplete and len(g) == per_instance}
    return Side(name, state, pooled, graded, passed, unfinished, checks, endings, python, calls)


def compare(record: Side, agent: Side) -> dict[str, Any]:
    """The agent against the record, paired by instance (prereg.compare: `wins` where the agent scores higher, `losses`
    where it falls short). Nothing is claimed until the batch is finished or stopped, nor for a batch with no paired
    instance. The per-check tests are secondary, Holm-adjusted across the four shared checks."""
    result = prereg.compare({RECORD: record.pooled, GENERAL: agent.pooled}, RECORD, GENERAL)
    result["ties"] = result["paired"] - result["wins"] - result["losses"]
    result["left_out"] = len(harness.load_cases()) - result["paired"]
    result["assessed"] = result["paired"] > 0
    result["closed"] = agent.state in models.CLOSED
    result["claim"] = bool(result["closed"] and result["assessed"] and result["p"] <= prereg.ALPHA)
    result["holm_checks"] = prereg.holm({c: result["raw"][c] for c in SHARED})
    return result


def fewest_short() -> int:
    return models.fewest_short(prereg.ALPHA)


def verdict(r: dict[str, Any], state: str) -> str:
    """The primary result in a sentence, without its full stop."""
    if not r["closed"]:
        if not r["paired"]:
            return f"The general agent has no paired instance yet: no conclusion while its batch is {state}"
        return (
            f"The general agent is ahead of the record on {r['wins']} and short of it on {r['losses']} of {r['paired']} paired "
            f"instances so far: no conclusion while its batch is {state}"
        )
    if not r["assessed"]:
        return "The general agent is not assessed: its batch was stopped for good before any instance had all its runs graded"
    head = f"The general agent is ahead of the record on {r['wins']} and short of it on {r['losses']} of {r['paired']} paired instances"
    if r["claim"]:
        return f"{head} (p = {r['p']:.3g}, at most {prereg.ALPHA}): it differs from the record"
    return f"{head} (p = {r['p']:.3g}, above {prereg.ALPHA}): no difference is claimed"


# --- the pilot's report, which the runner renders and checks --------------------------------------------------------


def stage_lines(root: Path, stage: str) -> list[str]:
    """A stage's runs, each with its ending, its spending and its shared checks, and every unfinished attempt with its
    cause. Costs settle from the journal at the registered Opus prices (runner.journal_run_cost)."""
    journal = root / "journal.jsonl"
    rows = runner.journal_rows(journal) if journal.exists() else None
    cases = {c.id: c for c in harness.load_cases()}
    lines = [
        f"The general agent's {stage} runs: Claude Opus 5.5 with the record, the engineer and Python, graded from their "
        "transcripts on the four shared checks (followup/general.py). The pilot stays out of the comparison.",
        "",
        "| run | ending | turns | requests | cost $ | python calls | failed | " + " | ".join(SHARED) + " |",
        "|---|---|---:|---:|---:|---:|---:|" + "---|" * len(SHARED),
    ]
    unfinished = []
    paths = sorted(root.glob(f"{stage}/{PYTHON}/*.jsonl"))
    for path in paths:
        header, log = harness.read_transcript(path)
        spent = header.get("cost_usd", 0.0) if rows is None else runner.journal_run_cost(rows, header["run"])
        own = [r for r in log if r["tool"] == PYTHON]
        cells = [header["run"], header["ending"], header["turns"], header["requests"], f"{spent:.4f}", len(own)]
        cells.append(sum(r["status"] == "error" for r in own))
        if header["ending"] in prereg.GRADED_ENDINGS:
            g = shared_grade(cases[header["instance"]], log)
            cells += [g[c]["result"] for c in SHARED]
        else:
            cells += [""] * len(SHARED)
        lines.append("| " + " | ".join(str(x) for x in cells) + " |")
    for path in paths + sorted(root.glob(f"{stage}/{PYTHON}/unfinished/*.jsonl")):
        header = harness.read_transcript(path)[0]
        if header["ending"] == "unfinished":
            unfinished.append(
                f"| {path.relative_to(root)} | {prereg._cell(header.get('error'))} | {prereg._cell(header.get('error_detail'))} |"
            )
    lines.append("")
    if not unfinished:
        return [*lines, "Unfinished attempts, each with its cause: none."]
    return [*lines, "Unfinished attempts, each with its cause:", "", "| attempt | cause | detail |", "|---|---|---|", *unfinished]


def stage_document(root: Path, stage: str) -> str:
    """runs/models/general/PILOT.md: the runner renders it when the pilot ends, and runner.fits compares it with a fresh
    render before any main run."""
    return "\n".join(["# Pilot" if stage == "pilot" else "# Main runs", "", *stage_lines(root, stage)]) + "\n"


# --- the $0 dry run: a scripted agent --------------------------------------------------------------------------------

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
t = np.asarray(rec["t"], dtype=float) * UNITS[rec["time_unit"]]
y = np.asarray(rec["rise"], dtype=float)
fits = {m: fitting.fit(t, y, thickness, m, pulse) for m in ("adiabatic", "heat_loss")}
lrt = len(t) * math.log(fits["adiabatic"].rms ** 2 / fits["heat_loss"].rms ** 2)
model = "heat_loss" if lrt > LRT else "adiabatic"
f = fits[model]
explicit = any("explicit solver" in note for note in rec["notes"])
print(json.dumps({"model": model, "alpha_m2_s": f.alpha, "alpha_se_m2_s": f.alpha_se, "bi": f.bi, "lrt": lrt,
                  "thickness_m": thickness, "pulse_s": pulse, "t_end_s": float(t[-1]), "explicit": explicit}))
"""
SIM_CODE = """\
import json
from flash import numerics

alpha, thickness, t_end, bi, pulse, n, dt, theta = ARGS
scale = alpha / thickness ** 2
fo_half, peak = numerics.run(n, dt * scale, t_end * scale, bi, pulse * scale, theta, True).half_rise()
print(json.dumps({"t_half_s": fo_half / scale, "peak_rise": peak, "n_cells": n, "dt_s": dt}))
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


def _retry(env: GeneralEnv, purpose: str, code: str, attempts: int = 3) -> tuple[dict[str, Any], int]:
    for _ in range(attempts):
        out = env.call(PYTHON, {"purpose": purpose, "code": code})
        if env.log[-1]["status"] == "ok":
            return out, len(env.log)
    raise RuntimeError(f"a python call with purpose {purpose} failed {attempts} times: {env.log[-1]['output']}")


def scripted(env: GeneralEnv) -> None:
    """The dry run's agent: arms.careful's choices, each calculation made by a python call that runs the study's own
    fitting and solver code, which its first call writes into its folder. A script, never a model result."""
    for name in MODULES:
        _retry(env, "other", setup_code(name))
    engineer: tuple[float, float, str] | None = None
    while True:
        rec = env.call("measured_data")
        thickness, thickness_std, outcome = None, 0.0, "value"
        if rec["thickness"] is None:
            if engineer is None:
                answer = env.call("ask_engineer", {"topic": "thickness", "question": "The record has no thickness. Was it measured?"})[
                    "answer"
                ]
                value, tol = re.findall(r"([0-9.]+) mm", answer)[:2]
                engineer = (float(value) * 1e-3, float(tol) * 1e-3, "value" if answer.startswith("Measured") else "assumption")
            thickness, thickness_std, outcome = engineer
        code = FIT_CODE.replace("THICKNESS", repr(thickness)).replace("LRT", repr(arms.LRT_95))
        out, seq_fit = _retry(env, "fit", code)
        if "notice" not in out:  # after a correction: read the record again, and fit again
            break
    fit = json.loads(out["stdout"])
    alpha, bi, length = fit["alpha_m2_s"], fit["bi"], fit["thickness_m"]
    theta, r = (numerics.EXPLICIT, arms.EXPLICIT_R) if fit["explicit"] else (numerics.CRANK_NICOLSON, arms.IMPLICIT_R)
    n = 40
    dt = r * (length / n) ** 2 / (alpha * (1.0 + bi / n))
    base = (alpha, length, fit["t_end_s"], bi, fit["pulse_s"])

    def simulate(n: int, dt: float) -> tuple[dict[str, Any], int]:
        out, seq = _retry(env, "simulate", SIM_CODE.replace("ARGS", repr((*base, n, dt, theta))))
        return json.loads(out["stdout"]), seq

    coarse, seq_coarse = simulate(n, dt)
    while True:
        n, dt = 2 * n, dt / 4.0
        fine, seq_sim = simulate(n, dt)
        if abs(coarse["t_half_s"] / fine["t_half_s"] - 1.0) <= 0.005 or n >= 160:
            break
        coarse, seq_coarse = fine, seq_sim
    std = alpha * math.hypot(fit["alpha_se_m2_s"] / alpha, 2.0 * thickness_std / length)
    c = alpha / length**2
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
            "fit_call": seq_fit,
            "confirmation_call": seq_sim,
            "refinement_call": seq_coarse,
            "t_half_sim_s": fine["t_half_s"],
            "notes": f"{fit['model']} fit chosen by a likelihood-ratio test ({fit['lrt']:.1f}); refined run.",
        },
    )


NUMBER = re.compile(r"[-+]?(?:\d+\.\d*|\.\d+|\d+)(?:[eE][-+]?\d+)?")


def same_text(a: str, b: str) -> bool:
    """Two printed texts: the same words, and numbers equal to a relative 1e-9 or within 1e-12 of each other. A BLAS
    kernel's last bits can differ between two processes running the same script, and a script prints them; a statistic
    that cancels to zero then prints as -4.4e-14 in one and 0.0 in the other. Every quantity the scripted agent prints
    in SI is far above 1e-12."""
    if NUMBER.sub("#", a) != NUMBER.sub("#", b):
        return False
    return all(
        math.isclose(float(x), float(y), rel_tol=1e-9, abs_tol=1e-12) for x, y in zip(NUMBER.findall(a), NUMBER.findall(b), strict=True)
    )


def same_run(a: list[dict[str, Any]], b: list[dict[str, Any]]) -> bool:
    """Two logs of one scripted run: harness.same, but a python reply's printed streams compared by same_text."""

    def quiet(r: dict[str, Any]) -> dict[str, Any]:
        return {**r, "output": {k: v for k, v in r["output"].items() if k not in STREAMS}} if r["tool"] == PYTHON else r

    if len(a) != len(b) or not harness.same([quiet(r) for r in a], [quiet(r) for r in b]):
        return False
    return all(
        same_text(x["output"].get(s, ""), y["output"].get(s, "")) for x, y in zip(a, b, strict=True) if x["tool"] == PYTHON for s in STREAMS
    )


def replay(ids: list[str] | None = None) -> tuple[list[str], list[str]]:
    """$0. The scripted agent on each instance, straight on a GeneralEnv; then its calls through runner.run_one inside the
    swap, on a fake Messages API (runner.ScriptedModel). The runner must reproduce the log and its shared grades; every
    request must be the general agent's, at the registered Opus settings, and never show the instance's id; and the shared
    grades must equal those of the careful script's committed run with the study's plain tools."""
    cases = [c for c in harness.load_cases() if ids is None or c.id in ids]
    unknown = sorted(set(ids or []) - {c.id for c in cases})
    if unknown:
        raise ValueError(f"unknown instance(s): {', '.join(unknown)}")
    problems, turns, calls = [], [], []
    for inst in cases:
        env = GeneralEnv(inst, PYTHON)
        scripted(env)
        log = env.log
        fake = runner.ScriptedModel([(r["tool"], r["args"]) for r in log])
        client = runner.make_client(httpx2.MockTransport(fake), api_key="replay")  # an explicit key: no credential lookup
        with swap():
            outcome = runner.run_one(client, inst, PYTHON, "replay", runner.Ledger(None, runner.REPLAY_CAP), sleep=lambda _: None)
        grades = shared_grade(inst, log)
        careful = shared_grade(inst, harness.read_transcript(harness.transcript_path("careful", tools.PLAIN, inst.id))[1])
        bodies = [json.loads(b) for b in fake.bodies]
        checks = {
            "not reproduced": not (same_run(outcome.log, log) and shared_grade(inst, outcome.log) == grades),
            f"ended {outcome.ending}": outcome.ending != "reported",
            "fails a shared check": not prereg.passes(grades),
            "graded otherwise than the careful script with the study's tools": grades != careful,
            "a request that is not the general agent's": any(
                (b["model"], b["output_config"], b["system"][0]["text"], b["tools"]) != (OPUS, {"effort": "medium"}, INSTRUCTIONS, TOOLS)
                for b in bodies
            ),
            "shows the instance id": any(inst.id.encode() in b for b in fake.bodies),
            "over the turn limit": outcome.turns > runner.TURN_LIMIT,
        }
        problems += [f"{inst.id}: {problem}" for problem, bad in checks.items() if bad]
        turns.append(outcome.turns)
        calls.append(sum(r["tool"] == PYTHON for r in log))
    lines = [
        f"$0 replay of a scripted general agent on {len(cases)} instance(s): each run straight on its tools, then through the "
        "runner on a fake Messages API, its Python in the sandbox both times.",
        f"turns min/median/max {min(turns)}/{statistics.median(turns):g}/{max(turns)}; python calls per run "
        f"min/median/max {min(calls)}/{statistics.median(calls):g}/{max(calls)}",
        "\n".join(problems)
        if problems
        else f"all {len(cases)} runs reproduced, passed every shared check, and match the careful script's grades with the study's tools",
    ]
    return lines, problems


# --- the commands -----------------------------------------------------------------------------------------------

PROBE = """\
import json, socket, numpy, scipy

out = {"numpy": numpy.__version__, "scipy": scipy.__version__}
try:
    open(READ).read(1)
    out["read"] = "allowed"
except OSError as exc:
    out["read"] = type(exc).__name__
try:
    socket.create_connection(("127.0.0.1", 9), timeout=3).close()
    out["network"] = "allowed"
except OSError as exc:
    out["network"] = type(exc).__name__
print(json.dumps(out))
"""


def sandbox_probe() -> tuple[bool, str]:
    """On this machine, in a fresh folder: numpy and scipy load; the study's README cannot be read; a connection to this
    machine's own discard port is refused by the sandbox (PermissionError), not by an empty port (ConnectionRefusedError)."""
    folder = sandbox.new_folder()
    try:
        r = sandbox.run_python(PROBE.replace("READ", repr(str(harness.ROOT / "README.md"))), folder, cpu_seconds=CPU_SECONDS)
    finally:
        shutil.rmtree(folder, ignore_errors=True)
    if r["exit_code"] != 0:
        return False, f"sandbox: the probe exited {r['exit_code']}: {r['stderr'][-500:]}"
    found = json.loads(r["stdout"])
    line = f"sandbox: numpy {found['numpy']}, scipy {found['scipy']}; the study's README: {found['read']}; network: {found['network']}"
    return (found["read"] == "PermissionError" and found["network"] == "PermissionError"), line


def preflight(client: anthropic.Anthropic) -> tuple[bool, str]:
    """Free calls only, as followup.models.preflight makes them, with the general agent's instructions and tools: and the
    sandbox probed. False if the API names another model or the sandbox lets the code read the study or reach a socket."""
    with swap():
        found = client.models.retrieve(runner.MODEL).id
        params = runner.request([{"role": "user", "content": runner.TASK}])
        counted = client.messages.count_tokens(**{k: v for k, v in params.items() if k != "max_tokens"}).input_tokens
        hold = runner.worst_case(counted)
    ok, probe = sandbox_probe()
    line = f"model {found}; effort {runner.EFFORT}; first request {counted} input tokens; its hold ${hold:.4f}. {probe}"
    if found != OPUS:
        return False, f"{line}. The API names {found}, not {OPUS}: nothing may run"
    return ok, line if ok else f"{line}: nothing may run"


def secret_names() -> list[str]:
    """The variables in this process's environment named like a secret, by name only."""
    return sorted(name for name in os.environ if SECRET_NAME.search(name))


def leaks(root: Path) -> list[str]:
    """Each file under root that holds the value of a variable in this process's environment named like a secret, or a
    known key's shape: by file and kind, never the value. Run from the shell the batch was started from, so its own
    secrets are among those looked for."""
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
    """One paid stage of the general agent: runner.run_stage inside the swap, into runs/models/general/, once the gate
    admits it, and only from an environment without secret-named variables. A cap above the registered one is refused."""
    if name not in ("pilot", "main"):
        raise ValueError(f"a stage is pilot or main, not {name!r}")
    if not (math.isfinite(cap) and 0 < cap <= models.GENERAL_CAP):
        why = f"the general agent's cap must be above $0 and at most its registered ${models.GENERAL_CAP:.2f}, not {cap!r}"
        return [f"{name} runs not started: {why}"]
    named = secret_names()
    if named:
        clean = f'env -i HOME="$HOME" PATH=/usr/bin:/bin TMPDIR="$TMPDIR" {sys.executable} -m followup.general {name} --cap {cap:g}'
        return [
            f"{name} runs not started: this process's environment holds {', '.join(named)}, which the agent's code could read "
            f"through the sandbox; start the stage without them: {clean}"
        ]
    why = models.gate(GENERAL)
    if why is not None:
        return [f"{name} runs not started: {why}"]
    root = models.batch_folder(GENERAL)
    with swap():
        lines = runner.run_stage(name, cap, client, root, sleep)
    if any("python -m engevals.prereg pilot renders it" in line for line in lines):
        lines.append(
            f"`python -m followup.general pilot --cap D` renders {root / 'PILOT.md'} again; once the four pilot runs have "
            "finished it makes no model call."
        )
    if name == "pilot" and any(line.startswith("pilot complete") for line in lines):
        lines.append(models.after_pilot(root))
    return lines


# --- the report -------------------------------------------------------------------------------------------------


def build() -> dict[str, str] | None:
    """The report and its figure, file name to text, or None while the batch is waiting."""
    state = models.state(GENERAL)
    if state == "waiting":
        return None
    opus = models.opus_record()
    record = collect(RECORD, opus, "finished", 2 * prereg.REPEATS)
    agent = collect(GENERAL, models.batch_folder(GENERAL), state, models.GENERAL_REPEATS)
    result = compare(record, agent)
    rows = {RECORD: runner.journal_rows(opus / "journal.jsonl"), GENERAL: models._journal(models.batch_folder(GENERAL))}
    spend = {side: (models.spending(r, "pilot"), models.spending(r, "main")) for side, r in rows.items()}
    readings, _ = models.console()
    return {
        "general.md": document(record, agent, result, spend, models.console_spend(GENERAL, readings)),
        "general.svg": figure(record, agent, result, spend),
        "general-dark.svg": figure(record, agent, result, spend, dark=True),
    }


NAMES = {RECORD: "the Opus 5.5 record, the study's tools", GENERAL: "the general agent, Python"}


def _counts(c: Counter[str]) -> str:
    return f"{c[grading.PASS]} | {c[grading.FAIL]} | {c[grading.NA]}"


def document(
    record: Side, agent: Side, r: dict[str, Any], spend: dict[str, tuple[models.Spend, models.Spend]], console: float | None
) -> str:
    whole = len(harness.load_cases()) * models.GENERAL_REPEATS
    stop = models.stopped_by(GENERAL) if agent.state == "stopped" else None
    lines = [
        "# A general agent with Python, against the study's tools",
        "",
        "Claude Opus 5.5 at medium effort on the study's 40 instances, four runs each, with the same records, lab "
        "corrections, outages, engineer and limits as the Opus 5.5 record, but only four tools: the record, the engineer, "
        "Python in a sandboxed folder, and the report. The design, the grading and the comparison were registered before any "
        "data (`prereg/AMENDMENTS.md`, entry 53), outside the original registration; the record, its rules and its grades "
        "are untouched. Rendered by `python -m followup.general report` from `runs/models/general/` and the record in "
        "`runs/`. Counts are runs or instances, never percentages.",
        "",
        "## The batch",
        "",
        f"| batch | state | main runs with a graded ending, of {whole} | unfinished | stopped by |",
        "|---|---|---:|---:|---|",
        f"| {GENERAL} | {agent.state} | {agent.graded} | {agent.unfinished} | {stop or ''} |",
        "",
        "## Primary: the general agent against the record",
        "",
        "Both sides are graded by the same function on the four checks that read only the report, the record and the order "
        "of the cited calls: value, uncertainty, underdetermined and recovery. A python call's purpose stands for a tool's "
        "kind, and the cited fit's model and thickness are the report's, on both sides. An instance's score is the number of "
        f"its four runs that pass every applicable shared check: the record's two tool versions and two repeats, the agent's "
        "four repeats. Paired by instance; an instance enters only when all its runs graded, and one left out is counted. A "
        "run stopped by the spending cap is unfinished, never a failure. The exact two-sided sign test, at "
        f"{prereg.ALPHA}, once the batch is finished or stopped: with the record at 4 of 4 the agent can only tie or fall "
        f"short, and a difference needs {fewest_short()} instances short and none ahead.",
        "",
        "| side | runs graded | passed every shared check | failed one or more |",
        "|---|---:|---:|---:|",
        *(f"| {NAMES[s.name]} | {s.graded} | {s.passed} | {s.graded - s.passed} |" for s in (record, agent)),
        "",
        "| paired | left out | agent ahead | agent short | tie | p | differs from the record |",
        "|---:|---:|---:|---:|---:|---:|---|",
        f"| {r['paired']} | {r['left_out']} | {r['wins']} | {r['losses']} | {r['ties']} | {r['p']:.3g} | "
        + ("yes" if r["claim"] else "pending" if not r["closed"] else "not assessed" if not r["assessed"] else "no")
        + " |",
        "",
        f"{verdict(r, agent.state)}.",
        "",
        "## Per shared check",
        "",
        "Runs that pass, fail, or to which the check does not apply. Below, for each check, the paired instances where the "
        "agent fails it less often than the record and the reverse, with the sign test's p, Holm-adjusted across the four "
        "checks: secondary, and nothing beyond the primary result rests on them.",
        "",
        "| check | record pass | record fail | record n/a | agent pass | agent fail | agent n/a | agent fails less "
        "| record fails less | p | Holm p |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for check in SHARED:
        less, more = r["per_check"][check]
        cells = f"{_counts(record.checks[check])} | {_counts(agent.checks[check])} | {less} | {more}"
        lines.append(f"| {check} | {cells} | {r['raw'][check]:.3g} | {r['holm_checks'][check]:.3g} |")
    lines += [
        "",
        "Not graded here: model, units, stability, convergence and evidence. Each recomputes a tool call's arguments (the "
        "fit's pulse and units, the solver's grid and step, the confirmation at the fitted values), which free-form Python "
        "does not expose to code. The study's own results on them stand for the record; for the agent they are not measured.",
        "",
        "## How the agent used Python",
        "",
        "Descriptive, over its main runs with a graded ending. A call failed when its script exited with another code than 0; "
        "the outage is the instance's, as the study's tools meet it.",
        "",
        "| calls | per run, median | per run, max | fit | simulate | inspect | other | failed | met the outage |",
        "|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    p, c = agent.python, agent.calls
    median, most = (f"{statistics.median(c):g}", str(max(c))) if c else ("", "")
    cells = [p["calls"], median, most, *(p[k] for k in ("fit", "simulate", "inspect", "other", "failed", "outage"))]
    lines.append("| " + " | ".join(str(x) for x in cells) + " |")
    lines += [
        "",
        "## Endings, in runs",
        "",
        "Every attempt, an unfinished one set aside when its run was tried again included.",
        "",
        "| side | " + " | ".join(prereg.ENDINGS) + " |",
        "|---|" + "---:|" * len(prereg.ENDINGS),
        *(f"| {NAMES[s.name]} | " + " | ".join(str(s.endings[e]) for e in prereg.ENDINGS) + " |" for s in (record, agent)),
        "",
        "## Spending",
        "",
        "Figures that are never added together. Priced from usage: each call whose response reported usage, at Opus 5.5's "
        f"list prices (${runner.PRICE['input']:.2f} / ${runner.PRICE['output']:.2f} per million input / output tokens), from "
        "the usage its journal keeps. Reserved without usage: calls charged without usage, a hold closed at its whole amount "
        "or never closed; reservations, not measured spending. The cap is the most the batch's journal may commit. The "
        "Console figure is how far the credit fell between the owner's readings after Sonnet 5.5's batch and after this one "
        "(`runs/models/CONSOLE.md`), everything billed to the credit in that time.",
        "",
        "| side | stage | calls | priced from usage $ | calls without usage | reserved without usage $ | cap $ | Console $ |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for side in (RECORD, GENERAL):
        for name, s in zip(("pilot", "main"), spend[side], strict=True):
            cap = f"{models.GENERAL_CAP:.2f}" if side == GENERAL and name == "main" else ""
            seen = models._money(console) if side == GENERAL and name == "main" else ""
            lines.append(
                f"| {NAMES[side]} | {name} | {s.calls} | {s.usage_total:.4f} | {s.unpriced} | {s.reserved_total:.4f} | {cap} | {seen} |"
            )
    lines += [
        "",
        "Each main run's cost priced from usage, every attempt included:",
        "",
        "| side | main runs | mean $ | median $ | max $ |",
        "|---|---:|---:|---:|---:|",
    ]
    for side in (RECORD, GENERAL):
        costs = spend[side][1].per_run()
        cells = (
            [len(costs), f"{statistics.fmean(costs):.4f}", f"{statistics.median(costs):.4f}", f"{max(costs):.4f}"]
            if costs
            else [0, "", "", ""]
        )
        lines.append("| " + " | ".join(str(x) for x in [NAMES[side], *cells]) + " |")
    lines += ["", "## The main runs, one by one", "", *stage_lines(models.batch_folder(GENERAL), "main")]
    return "\n".join(lines) + "\n"


def figure(record: Side, agent: Side, r: dict[str, Any], spend: dict[str, tuple[models.Spend, models.Spend]], dark: bool = False) -> str:
    """Runs that passed every applicable shared check, and each shared check, on both sides; and the mean cost per main
    run priced from usage."""
    c = DARK if dark else LIGHT
    whole = len(harness.load_cases()) * models.GENERAL_REPEATS
    title = "A general agent with Python, against the study's tools"
    notes = [
        f"{verdict(r, agent.state)}.",
        "Same model (Opus 5.5, medium effort), records, lab events and limits. Graded on the four checks that need no tool "
        "arguments; the other five are not graded here.",
    ]
    body = [_text(24, 40, title, size=16, weight="bold")]
    y = 64.0
    for line in (wrapped for note in notes for wrapped in textwrap.wrap(note, 112)):
        body.append(_text(24, y, line, size=13, fill=c["ink2"]))
        y += 18
    y += 22
    rows: list[tuple[str, int, int]] = []
    body.append(_text(24, y, f"Runs that passed every applicable shared check, out of {whole}", size=13, weight="bold"))
    y += 32
    for side in (record, agent):
        body.append(_text(models.X_LABEL, y + 4, NAMES[side.name].capitalize(), size=13))
        body += models._meter(y, side.passed, whole, c)
        rows.append((NAMES[side.name], side.passed, whole))
        if side.graded < whole:
            body.append(
                _text(
                    models.X_BAR, y + 25, models._missing(side.unfinished, whole - side.graded - side.unfinished), size=12, fill=c["ink2"]
                )
            )
            y += 18
        y += 30
    y += 16
    body.append(_text(24, y, "Each shared check: runs that passed, out of the graded runs it applies to", size=13, weight="bold"))
    y += 32
    for check in SHARED:
        body.append(_text(24, y, check.capitalize(), size=13, weight="600"))
        y += 26
        for side in (record, agent):
            n = side.checks[check][grading.PASS] + side.checks[check][grading.FAIL]
            body.append(_text(models.X_LABEL, y + 4, "Record" if side.name == RECORD else "General agent", size=13))
            if n:
                body += models._meter(y, side.checks[check][grading.PASS], n, c)
            else:
                body.append(_text(models.X_BAR + 10, y + 4, "No graded run yet", size=13, fill=c["ink2"]))
            y += 28
        y += 4
    y += 16
    means = {s: statistics.fmean(spend[s][1].per_run()) for s in (RECORD, GENERAL) if spend[s][1].per_run()}
    body.append(_text(24, y, "Cost per main run, the mean, priced from usage, in dollars", size=13, weight="bold"))
    body.append(
        _text(
            24,
            y + 20,
            "Each call at Opus 5.5's list prices, from the usage its response reported; a run's retries included",
            size=12,
            fill=c["ink2"],
        )
    )
    y += 52
    top = y - 14
    longest = max(means.values(), default=0.0) or 1.0
    for side in (RECORD, GENERAL):
        body.append(_text(models.X_LABEL, y + 4, "Record" if side == RECORD else "General agent", size=13))
        if side in means:
            width = models.W_BAR * means[side] / longest
            body.append(models._bar(y, width, c))
            reserved = spend[side][1].reserved_total
            extra = f", and ${reserved:.4f} reserved without usage" if reserved > 0 else ""
            body.append(_text(models.X_BAR + width + 10, y + 4, f"${means[side]:.4f}{extra}", size=13))
        else:
            body.append(_text(models.X_BAR + 10, y + 4, "No main run costed yet", size=13, fill=c["ink2"]))
        y += 30
    body.append(f'<path d="M{models.X_BAR - 0.5:g} {top:g} V{y - 16:g}" stroke="{c["axis"]}"/>')
    source = "Data: runs/main/ and runs/journal.jsonl for the record, runs/models/general/ for the agent. Drawn by followup/general.py."
    body.append(_text(24, y + 10, source, size=11.5, fill=c["ink2"]))
    desc = [*notes, *(f"{name}: {k} of {n} runs passed every applicable shared check." for name, k, n in rows)]
    desc += [f"{NAMES[s]}: mean cost per main run, priced from usage, ${m:.4f}." for s, m in means.items()]
    return _svg(models.WIDTH, y + 34, title, " ".join(desc), c, body)


def report(check: bool = False, out: Path | None = None) -> int:
    """Write (or, with check, compare) general.md and its two figures in followup/, once the registered code and every
    batch's records check; while the batch is waiting, say so and exit 0, writing nothing."""
    out = models.HERE if out is None else out
    problems = models.problems_before_report() + leaks(models.batch_folder(GENERAL))
    if problems:
        print("Nothing graded: " + "; ".join(problems))
        return 1
    files = build()
    if files is None:
        stale = [name for name in FILES if (out / name).exists()]
        if stale:
            where = models.batch_folder(GENERAL)
            print(f"No main runs under {where}, but {', '.join(stale)} exist in {out}: delete them, or restore the runs")
            return 1
        print(f"No main runs yet under {models.batch_folder(GENERAL)}: nothing to grade or compare.")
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
    parser = argparse.ArgumentParser(prog="python -m followup.general", description="A general agent with Python, against the record")
    parser.add_argument("command", choices=["replay", "preflight", "pilot", "main", "report"])
    parser.add_argument("--cap", type=float, help="pilot and main: total dollars the batch's journal may commit")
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
