"""The follow-up batches: Claude Haiku 5.5 and Claude Sonnet 5.5 on the study's 160 runs, each compared with the Opus 5.5
record, and the order, gates and records every follow-up batch shares, the general comparison's (followup/general.py)
too.

    python -m followup.models replay --model M          $0: every scripted transcript through the runner with M's
                                                        settings on a fake Messages API, as `runner replay` does
    python -m followup.models preflight --model M       free calls only: models.retrieve, and count_tokens on the
                                                        first request with M's settings
    python -m followup.models pilot --model M --cap D   paid: the four pilot runs, into runs/models/M/
    python -m followup.models main --model M --cap D    paid: the 160 main runs, once runner.fits admits them
    python -m followup.models python-first [--select]   check the alternative order or record it once, after Haiku's
                                                        reviewed pilot and before the next reading (amendment 59)
    python -m followup.models status                    each batch's state, its records checked, and what its next
                                                        stage waits for; writes nothing
    python -m followup.models report [--check]          check every batch's records, grade its runs, compare each model
                                                        with the Opus record, and write models.md and its figure
    python -m followup.models register                  write prereg/followup-code.json, the code an amendment registers

Written and tested against fake transports only. The design was fixed before any data (amendments 51 and 52) and
corrected before any data (amendment 54). It sits outside the original registration: the Opus record, its rules and its
grades are untouched.

The default order is Haiku, Sonnet, general. Amendment 59 permits selecting a single alternative after Haiku's
completed pilot. With that selection, general runs before Haiku main and Sonnet. Each has its own folder
under runs/models/, with its own journal, lock, stage records and cap. No stage of a batch, its pilot included, starts
until the gate admits it:
- the code that runs and reports the batches matches prereg/followup-code.json, whose digest the latest amendment
  registering it names, and the study's freeze checks (prereg.check);
- every earlier batch is finished, or stopped for good, and its records check; a finished one has no attempt left
  unrecorded;
- the batch's own records check (validate);
- runs/models/CONSOLE.md records the owner's Console reading after each earlier batch and before this stage of this
  batch ("before <batch> pilot", "before <batch> main"). Each reading shows a purchased balance of $0, auto-reload off,
  and no other billing: nothing but these batches can bill the organization's credit. Readings are dated in the order
  they are taken. The stage's reading must be the latest one recorded, and must not have been recorded yet when any
  other stage started: a reading taken before a stage cannot vouch for a later one.
The owner's cap (--cap D) is the most the batch's journal may have committed by the end of the stage, at most the
batch's registered cap (CAPS; a pilot's also at most PILOT_CAPS). The stage runs under it only if the reading's credit
covers what it allows beyond what the journal had committed when the reading was first used (the funds left after
commitments); otherwise the stage is refused, never run under a smaller cap. A reading is never a spending decision:
the owner's cap is the only one, and a reading can only refuse it (admit). Each admitted start of a stage appends a
stage record to the batch's stages.jsonl: when it started, the owner's cap, the reading and its credit, and what was
committed. The batch's first admitted start begins its journal, empty, just before that record, so a stage stopped
before its first hold (a count_tokens that fails, or an owner's cap below the hold) leaves records that check and can
resume. A journal missing once a stage has started is never begun again, empty or from the transcripts: the batch
takes no further stage (amendment 56). A pilot whose runs have all ended can make no call, and is admitted with no
reading, to render its report again (admission).
A main stage also needs runner.fits: the pilot's runs finished, PILOT.md rendered from them, each pilot transcript
read against its tool log in PILOT_READ.md (nothing here writes it), and the main runs' projected cost within what is
left of the cap.

A batch is waiting until one of its main runs is attempted, then resumable. It is finished once every planned main run
has one of the five graded endings (prereg.GRADED_ENDINGS); an ending the study does not name is a record error. It is
stopped only by STOPPED.md in its folder, naming a dated amendment that says "Stops the <batch> batch for good." An
amendment that only registers or designs a batch cannot stop it. A family's comparison is drawn only once every batch
in it is finished or stopped; until then each result is shown as counts, with its p and Holm p pending. This file's
family is Haiku and Sonnet, with Holm across the two; the general comparison is its own. Only a finished batch, every
planned pair graded, is assessed. A batch stopped for good is an incomplete sample, since a stop decided during a batch
is no stopping rule registered before the data: the instances it completed are shown as counts, and inside Holm its p
is taken as 1, a placeholder declared before any data. Every other summary of a batch's runs, its pilot report and each
model's plain-against-self-reporting appendix, shows counts only: no test, no verdict.

A run's record is its transcript and its message file (every request's messages as sent). A message file must read,
begin with the study's task, hold one response per turn the transcript counts, and hold the transcript's tool calls,
in order, with their inputs; a call the transcript does not log may only be in the last response of a run that ended at
max_tokens, a refusal, or unfinished. An attempt interrupted before its transcript was saved is recorded as such when its
stage runs again (runner.reconcile); until then interrupted() lists it.

Spending is shown in parts that are never added together, for each stage, the pilot's included. Calls whose response
reported usage are priced from that usage at the model's list prices. Calls charged without usage (a hold closed at its
whole amount, or never closed) are reserved, not measured. The owner's cap is a limit, and the credit at the stage's
reading is what admitted it. The fall in the Console's credit over each stage is a separate measurement.

Each model runs at its own default effort, sent explicitly as the Opus study sent Opus's: medium for Haiku 5.5, high
for Sonnet 5.5. Everything else is the Opus study's: instructions, task and tools, adaptive thinking, max_tokens, the
turn limit, the attempts, the count margin, the geography rule, no fallbacks, the instances, both tool versions, two
repeats and the run order.

The frozen runner (src/engevals/runner.py) is not edited. For the length of one stage, swap(model) sets runner.MODEL,
runner.EFFORT and runner.PRICE to the model's and, for Haiku, replaces runner.cost and runner.worst_case with versions
that choose each request's price tier, and sets prereg.stage_document to this file's counts-only pilot report; it
restores all six on exit, error or not.

What the runner reads, and when, from its source. request, ask, cost, worst_case, save, ScriptedModel, tool_use_stream
and replay_one look these names up when they are called, so the swap reaches them. So do settled, journal_charges,
journal_run_cost, the Ledger's checks, pilot_cost, pilot_reports and fits, and run_stage, which renders the pilot report
through prereg.stage_document: a model's journal is priced, and its pilot report rendered and compared, only inside that
model's swap. The study's own stage_report, with its test and verdict, renders nothing here. INSTRUCTIONS and TOOLS no
model setting changes;
the general comparison's own swap replaces them, with ToolEnv, plan, fits and the pilot report, for its stages only, and
either swap refuses to start inside the other (registered_runner). run_stage's default root is runs/,
the Opus record, bound when the function was defined, so setting runner.RUNS would not move it: every stage here
passes runs/models/<model id>/ explicitly, and nothing here calls runner.main, whose stages use that default.
"""

from __future__ import annotations

import argparse
import contextlib
import datetime
import hashlib
import itertools
import json
import math
import os
import re
import statistics
import textwrap
import time
from collections import Counter, defaultdict
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import anthropic

from engevals import grading, harness, prereg, runner
from engevals.harness import TornRecord
from engevals.instances import Instance
from engevals.tools import VARIANTS

from .compare import LIMIT, error, records
from .front_page import DARK, LIGHT, _svg, _text
from .pair_audit import replay as replay_call

HERE = Path(__file__).resolve().parent
MODELS_ROOT = harness.ROOT / "runs" / "models"  # one folder per batch; the study's own record in runs/ is only read
OPUS = "claude-opus-5-5"
PRICES_CHECKED = "2026-12-15"
PRICES_URL = "https://platform.claude.com/docs/en/about-claude/pricing"
TIER_EDGE = 100_000  # Haiku 5.5 bills a request whose prompt has at most this many tokens at its lower rates
FILES = ("models.md", "models.svg", "models-dark.svg")
Grade = dict[str, dict[str, str]]
Pooled = dict[str, list[Grade]]  # instance -> the grades of its runs, both tool versions and both repeats


@dataclass(frozen=True)
class Model:
    id: str
    name: str
    effort: str  # the model's own default, sent explicitly
    price: dict[str, float]  # $ per million tokens; for Haiku, a prompt of at most TIER_EDGE tokens
    over: dict[str, float] | None  # Haiku's rates for a longer prompt; None where one rate card covers every length
    cap: float  # the most the model's journal may commit, in dollars


HAIKU = Model(
    "claude-haiku-5-5",
    "Claude Haiku 5.5",
    "medium",
    {"input": 0.10, "cache_write_5m": 0.125, "cache_write_1h": 0.20, "cache_read": 0.01, "output": 0.50},
    {"input": 0.50, "cache_write_5m": 0.625, "cache_write_1h": 1.00, "cache_read": 0.05, "output": 2.50},
    5.0,
)
SONNET = Model(
    "claude-sonnet-5-5",
    "Claude Sonnet 5.5",
    "high",
    {"input": 2.00, "cache_write_5m": 2.50, "cache_write_1h": 4.00, "cache_read": 0.10, "output": 10.00},
    None,
    25.0,
)
MODELS = {m.id: m for m in (HAIKU, SONNET)}  # in run order
SHOWN = (SONNET.id, HAIKU.id)  # the order the report and the figure show them in, after the Opus record
SHORT = {OPUS: "Opus 5.5", SONNET.id: "Sonnet 5.5", HAIKU.id: "Haiku 5.5"}
SWAPPED = ("MODEL", "EFFORT", "PRICE", "cost", "worst_case")
FROZEN: dict[str, Any] = {name: getattr(runner, name) for name in SWAPPED}  # the registered Opus settings
PLAN = runner.plan  # the registered plan, kept before any swap: a general stage swaps runner.plan for its own
# The study's agent, its plan and its cost check, which a general stage swaps for its own (followup/general.py), and its
# pilot report.
STUDY: dict[str, Any] = {
    "INSTRUCTIONS": runner.INSTRUCTIONS,
    "TOOLS": runner.TOOLS,
    "ToolEnv": runner.ToolEnv,
    "plan": PLAN,
    "fits": runner.fits,
}
STAGE_DOCUMENT = prereg.stage_document

# --- the batches ----------------------------------------------------------------------------------------------

GENERAL = "general"  # Opus 5.5 with the study's self-reporting tools against Opus 5.5 with Python (followup/general.py)
TOOLS_SIDE = "self_reporting"  # the general comparison's side A: the study's self-reporting tools
PYTHON = "python"  # its side B: Python in a disposable container
SIDES = (TOOLS_SIDE, PYTHON)
GENERAL_REPEATS = 2  # fresh attempts per side on each record
GENERAL_PILOT = ("heat_loss-00", "missing_thickness-03", "revised-00", "tool_unavailable-03")  # ordinary, no thickness, a
# correction, an outage: one pair each
GENERAL_CAP = 90.0  # the most its journal may commit, pilot and main runs together, in dollars
ORDER = (HAIKU.id, SONNET.id, GENERAL)  # default order, before an explicit post-pilot selection
FAMILY = (HAIKU.id, SONNET.id)  # this file's comparison, with Holm across the two
IDENTITY = {HAIKU.id: (HAIKU.id, HAIKU.effort), SONNET.id: (SONNET.id, SONNET.effort), GENERAL: (OPUS, "medium")}
CAPS = {HAIKU.id: HAIKU.cap, SONNET.id: SONNET.cap, GENERAL: GENERAL_CAP}
PILOT_CAPS = {HAIKU.id: 0.50, SONNET.id: 5.0, GENERAL: 10.0}  # the most a batch's journal may commit by its pilot's end
STAGES = ("pilot", "main")
STATES = ("waiting", "resumable", "stopped", "finished")
CLOSED = ("finished", "stopped")  # the states in which a batch can no longer change a result
REGISTRY = prereg.PREREG / "followup-code.json"
# Every file whose bytes can change how the batches run, what they are graded and how they are reported, besides the
# study's frozen code, which prereg.check covers: this package's modules these import, the checked solver that the
# curve check replays through, and the tests that accept them.
REGISTERED = (
    "followup/__init__.py",
    "followup/compare.py",
    "followup/container.py",
    "followup/container/Dockerfile",
    "followup/evidence.py",
    "followup/front_page.py",
    "followup/general.py",
    "followup/models.py",
    "followup/pair_audit.py",
    "followup/sandbox.py",
    "followup/test_container.py",
    "followup/test_evidence.py",
    "followup/test_general.py",
    "followup/test_models.py",
    "followup/test_order.py",
    "followup/test_sandbox.py",
    "src/checked_flash/__init__.py",
    "src/checked_flash/guard.py",
    "src/checked_flash/pair.py",
    "src/checked_flash/split.py",
    "src/checked_flash/tool.py",
)
NAMED = re.compile(r"`prereg/followup-code\.json`\s+has\s+sha256\s+`([0-9a-f]{64})`")
STOP_LINE = re.compile(r"Stopped for good by amendment (\d+) \((\d{4}-\d{2}-\d{2})\)\.")
FINAL = re.compile(r"(?P<run>(?:pilot|main)/[a-z_]+/[a-z_]+-\d+-r\d+)(?:\.jsonl|\.messages\.json)")
ASIDE = re.compile(
    r"(?P<stage>pilot|main)/(?P<variant>[a-z_]+)/unfinished/(?P<name>[a-z_]+-\d+-r\d+)-(?P<k>\d+)(?P<kind>\.jsonl|\.messages\.json)"
)
OWN = frozenset(
    {
        "journal.jsonl",
        "journal.jsonl.lock",
        "stages.jsonl",
        "PILOT.md",
        "PILOT_READ.md",
        "STOPPED.md",
        "REVIEW_PACKETS.md",  # the general comparison's blinded review: its packets, which general.py writes
        "REVIEW.md",  # and the reviewer's verdicts, which no code writes
    }
)
ENDING_NAMES = tuple(prereg.ENDINGS)  # every ending the study names; a transcript with any other is a record error


def _model(model: str) -> Model:
    if model not in MODELS:
        raise ValueError(f"unknown model {model!r}: the models are {', '.join(MODELS)}")
    return MODELS[model]


def _batch(key: str) -> str:
    if key not in ORDER:
        raise ValueError(f"unknown batch {key!r}: the batches are {', '.join(ORDER)}")
    return key


def folder(model: str) -> Path:
    """runs/models/<model id>/: the model's journal, its lock, its transcripts and its pilot reports."""
    return MODELS_ROOT / _model(model).id


def batch_folder(key: str) -> Path:
    """runs/models/<batch>/, for any batch: a model's id, or general."""
    return MODELS_ROOT / _batch(key)


def plan_of(key: str, stage: str) -> list[tuple[str, Instance, str]]:
    """A batch's planned runs, in order. For the two models, the study's (runner.plan). For the general comparison, see
    general_plan."""
    cases = harness.load_cases()
    if _batch(key) != GENERAL:
        return PLAN(cases, stage)
    return general_plan(cases, stage)


def general_plan(cases: list[Instance], stage: str) -> list[tuple[str, Instance, str]]:
    """The general comparison's runs, in order, A the tools side and B the Python side. The pilot: one pair on each of
    GENERAL_PILOT's four records, A first on the first and third, B first on the others. The main runs: every record,
    the fifth of each case type first, then the sixth, and so on (k = 0..4 over the eight types), each record's four runs
    (two fresh attempts per side) before the next record's, in the order ABBA or BAAB: ABBA where the type's position
    plus k is even. So each type has three records in one order and two in the other, and 20 of the 40 records begin
    with each side."""
    by_id = {c.id: c for c in cases}
    a, b = SIDES
    if stage == "pilot":
        pairs = [((a, b) if i % 2 == 0 else (b, a), by_id[iid]) for i, iid in enumerate(GENERAL_PILOT)]
        return [(f"pilot/{v}/{c.id}-r0", c, v) for sides, c in pairs for v in sides]
    families = list(dict.fromkeys(c.id.rsplit("-", 1)[0] for c in cases))
    per_family = len(cases) // len(families)
    runs = []
    for k in range(per_family):
        for f, family in enumerate(families):
            c = by_id[f"{family}-{k:02d}"]
            order = (a, b, b, a) if (f + k) % 2 == 0 else (b, a, a, b)
            seen: Counter[str] = Counter()
            for v in order:
                runs.append((f"main/{v}/{c.id}-r{seen[v]}", c, v))
                seen[v] += 1
    return runs


# --- Haiku 5.5's two rate cards ---------------------------------------------------------------------------------


def tier(prompt: int) -> dict[str, float]:
    """Haiku 5.5's rates for a request whose prompt has this many tokens: the lower ones up to TIER_EDGE."""
    assert HAIKU.over is not None
    return HAIKU.price if prompt <= TIER_EDGE else HAIKU.over


def prompt_tokens(usage: Any) -> int:
    """A request's prompt as Haiku 5.5's tiers count it: uncached input, cache writes and cache reads. Usage the runner
    cannot read raises what runner.cost raises (KeyError, TypeError), so ask() charges the call its worst case."""
    u = usage if isinstance(usage, dict) else usage.to_dict()
    return u["input_tokens"] + (u.get("cache_creation_input_tokens") or 0) + (u.get("cache_read_input_tokens") or 0)


def padded(counted_input: int) -> int:
    """The input a hold provides for, as runner.worst_case computes it: the counted input plus the count margin."""
    return math.ceil(counted_input * (1 + runner.COUNT_MARGIN))


def _at(rates: dict[str, float], rule: Callable[[Any], float], arg: Any) -> float:
    """One of the frozen runner's own rules (its cost or its worst_case) at the given rates: runner.PRICE is set for the
    call and put back after it, error or not."""
    saved = runner.PRICE
    runner.PRICE = rates
    try:
        return rule(arg)
    finally:
        runner.PRICE = saved


def haiku_cost(usage: Any) -> float:
    """runner.cost at the rates of the tier the request's prompt falls in."""
    return _at(tier(prompt_tokens(usage)), FROZEN["cost"], usage)


def haiku_worst_case(counted_input: int) -> float:
    """runner.worst_case at the rates of the tier the counted input, with the count margin, falls in."""
    return _at(tier(padded(counted_input)), FROZEN["worst_case"], counted_input)


def rates(m: Model) -> str:
    def pair(r: dict[str, float]) -> str:
        return f"${r['input']:.2f} / ${r['output']:.2f}"

    if m.over is None:
        return f"{pair(m.price)} per million input / output tokens"
    return f"{pair(m.price)} per million input / output tokens up to a {TIER_EDGE:,}-token prompt, {pair(m.over)} above"


# --- the swap ---------------------------------------------------------------------------------------------------


def registered_runner() -> bool:
    """Whether the runner and the pilot report are at their registered settings: Opus's, and the study's agent."""
    opus = FROZEN["MODEL"] == OPUS and all(getattr(runner, name) == FROZEN[name] for name in SWAPPED)
    return opus and all(getattr(runner, n) is v for n, v in STUDY.items()) and prereg.stage_document is STAGE_DOCUMENT


@contextlib.contextmanager
def swap(model: str) -> Iterator[Model]:
    """For the length of the block, the frozen runner runs with the model's settings: runner.MODEL, runner.EFFORT and
    runner.PRICE, and for Haiku its tier-aware cost and worst_case; and the pilot report is this file's, counts only
    (stage_document). All are restored on exit, error or not. One model at a time: a swap starts only from the
    registered Opus settings."""
    m = _model(model)
    if not registered_runner():
        raise RuntimeError("the runner is not at its registered settings: one batch's settings at a time")
    settings: dict[str, Any] = {"MODEL": m.id, "EFFORT": m.effort, "PRICE": dict(m.price)}
    if m.over is not None:
        settings |= {"cost": haiku_cost, "worst_case": haiku_worst_case}
    try:
        for name, value in settings.items():
            setattr(runner, name, value)
        prereg.stage_document = stage_document
        yield m
    finally:
        for name in SWAPPED:
            setattr(runner, name, FROZEN[name])
        prereg.stage_document = STAGE_DOCUMENT


def priced(key: str) -> contextlib.AbstractContextManager[Any]:
    """The prices a batch's journal settles at: a model's swap, or, for the general agent, the registered Opus settings."""
    return swap(key) if key in MODELS else contextlib.nullcontext()


# --- the registered code -------------------------------------------------------------------------------------------


def digests() -> dict[str, str]:
    """The registered files, by their sha256 now."""
    return {name: harness.sha256(harness.ROOT / name) for name in REGISTERED}


def registered() -> list[str]:
    """What keeps the code that runs and reports the batches from being the registered code, or nothing. The study's
    freeze must check; prereg/followup-code.json must have the digest the latest amendment naming it gives; and every
    file it lists, which must be every file REGISTERED names, must have the digest it lists."""
    problems = prereg.check()
    if problems:
        return [f"the study's freeze does not check: {p}" for p in problems]
    named = NAMED.findall(prereg.AMENDMENTS.read_text())
    if not named:
        return [f"no amendment in {prereg.AMENDMENTS.name} registers prereg/followup-code.json"]
    if not REGISTRY.is_file():
        return [f"{REGISTRY} is missing"]
    if harness.sha256(REGISTRY) != named[-1]:
        return [f"{REGISTRY.name} is not the file the latest amendment naming it registers"]
    listed: dict[str, str] = json.loads(REGISTRY.read_text())["sha256"]
    if sorted(listed) != sorted(REGISTERED):
        return [f"{REGISTRY.name} lists other files than the ones that run and report the batches"]
    return [f"{name} changed since its registration" for name, digest in digests().items() if listed[name] != digest]


def register() -> str:
    """Write prereg/followup-code.json from the files as they are, and return the sentence an amendment gives it."""
    harness.write_atomic(REGISTRY, json.dumps({"sha256": digests()}, indent=1, sort_keys=True) + "\n")
    return f"`prereg/followup-code.json` has sha256 `{harness.sha256(REGISTRY)}`"


# --- the batches' states, the owner's Console readings, and the gate ----------------------------------------------


def amendment(number: int) -> str | None:
    """Amendment `number` of prereg/AMENDMENTS.md, its heading included, or None."""
    for section in re.split(r"(?m)^(?=## \d+\. )", prereg.AMENDMENTS.read_text()):
        if section.startswith(f"## {number}. "):
            return section
    return None


def stop_sentence(key: str) -> str:
    """The sentence by which an amendment stops a batch for good."""
    return f"Stops the {key} batch for good."


def stopped_by(key: str) -> str | None:
    """The dated amendment that stopped the batch for good, as STOPPED.md in its folder names it, or None. A STOPPED.md
    that does not name an amendment of that number and date which says stop_sentence(key) raises ValueError: an
    amendment that registers, designs or merely mentions the batch does not stop it."""
    path = batch_folder(key) / "STOPPED.md"
    if not path.exists():
        return None
    match = STOP_LINE.match(path.read_text())
    if match is None:
        raise ValueError(f"{path} must begin 'Stopped for good by amendment N (YYYY-MM-DD).'")
    number, date = match.groups()
    section = amendment(int(number))
    if section is None or not section.startswith(f"## {number}. {date}"):
        raise ValueError(f"{path} names amendment {number} of {date}, but {prereg.AMENDMENTS.name} has no such entry")
    if stop_sentence(key) not in " ".join(section.split()):
        raise ValueError(
            f"{path} names amendment {number} of {date}, which does not decide to stop the batch: it never says '{stop_sentence(key)}'"
        )
    return f"amendment {number} ({date})"


def _journal(root: Path) -> list[dict[str, Any]]:
    path = root / "journal.jsonl"
    return runner.journal_rows(path) if path.exists() else []


def graded(root: Path, run: str) -> bool:
    """Whether the run's transcript has one of the five graded endings. A torn transcript raises TornRecord."""
    path = root / f"{run}.jsonl"
    return path.exists() and harness.read_transcript(path)[0]["ending"] in prereg.GRADED_ENDINGS


def state(key: str) -> str:
    """waiting, resumable, stopped or finished: see the module's note."""
    root = batch_folder(key)
    if all(graded(root, run) for run, _, _ in plan_of(key, "main")):
        return "finished"
    if stopped_by(key) is not None:
        return "stopped"
    attempted = any(r["event"] == "hold" and r["run"].startswith("main/") for r in _journal(root))
    saved = any((root / "main").glob("*/*.jsonl")) or any((root / "main").glob("*/unfinished/*.jsonl"))
    return "resumable" if attempted or saved else "waiting"


@dataclass(frozen=True)
class Reading:
    point: str  # "before <batch> pilot", "before <batch> main" or "after <batch>"
    date: str
    credit: float  # dollars of included API credit left, as the Console showed it


def console_file() -> Path:
    return MODELS_ROOT / "CONSOLE.md"


def order_file() -> Path:
    return MODELS_ROOT / "PYTHON_FIRST.json"


def execution_order() -> tuple[str, ...]:
    return (GENERAL, *FAMILY) if order_file().exists() else ORDER


def _pilot_anchor() -> str:
    """Bind the already reviewed pilot to the new order while allowing later main rows to append."""
    root = folder(HAIKU.id)
    pilot = f"before {HAIKU.id} pilot"
    readings, bad = console()
    if bad or pilot not in readings:
        raise ValueError(bad[0] if bad else "missing pre-pilot reading")
    reading = readings[pilot]
    starts = [s for s in stage_records(HAIKU.id) if s["stage"] == "pilot"]
    if not starts or any(
        s["batch"] != HAIKU.id
        or s["reading"] != pilot
        or s["points"] != [pilot]
        or s["read_on"] != reading.date
        or s["credit"] != reading.credit
        or cap_problem(HAIKU.id, "pilot", s["cap"])
        for s in starts
    ):
        raise ValueError("the pilot needs its original admissions and reading")
    problems = validate(HAIKU.id)
    if problems:
        raise ValueError(problems[0])
    files = [root / "PILOT.md", root / "PILOT_READ.md", *(p for p in (root / "pilot").rglob("*") if p.is_file())]
    pilot_rows = [r for r in _journal(root) if r["run"].startswith("pilot/")]
    if not pilot_rows or sum(r["event"] == "hold" for r in pilot_rows) * 2 != len(pilot_rows):
        raise ValueError("the pilot has unsettled requests")
    with swap(HAIKU.id):
        ledger = ledger_of(root, CAPS[HAIKU.id])
        cost, why = runner.pilot_cost(ledger, root)
        if cost is None:
            raise ValueError(f"incomplete pilot: {why}")
        if pilot_committed(ledger) > starts[-1]["cap"] or ledger.breaches():
            raise ValueError("reconcile the spending journal first")
        issue = runner.pilot_reports(root)
        if issue:
            raise ValueError(issue)
    proof = {
        "files": {p.relative_to(root).as_posix(): harness.sha256(p) for p in files},
        "journal": pilot_rows,
        "pilot_starts": starts,
        "reading": [reading.point, reading.date, reading.credit],
    }
    digest = hashlib.sha256(json.dumps(proof, sort_keys=True).encode()).hexdigest()
    return json.dumps({"schema": 1, "after_haiku_pilot": [GENERAL, *FAMILY], "pilot_sha256": digest}, sort_keys=True) + "\n"


def order_problem() -> str | None:
    """Refuse a changed pilot, torn marker, mixed order or loss of a selection after any later start."""
    try:
        chosen = order_file().exists()
        if chosen and order_file().read_text() != _pilot_anchor():
            return "order selection or original Haiku pilot changed"
        for key in ORDER:
            for row in stage_records(key):
                original = key == HAIKU.id and row["stage"] == "pilot"
                expected = "python-first" if chosen and not original else None
                if row.get("order") != expected:
                    return "the order selection and the recorded stage starts disagree"
    except (OSError, ValueError, KeyError, TypeError, AttributeError, RuntimeError) as exc:
        return f"cannot verify the order selection: {exc}"
    return None


def choose_python_first(*, select: bool = False) -> str:
    """Read-only unless explicitly selecting. No model client, spending, or change to pilot files."""
    problems = registered()
    if problems:
        raise ValueError(problems[0])
    issue = order_problem()
    if issue:
        raise ValueError(issue)
    if order_file().exists():
        if select:
            raise ValueError("Python first is already selected")
        return "Python first is selected. The Haiku pilot still matches."
    root = folder(HAIKU.id)
    if any(p.is_file() for k in (GENERAL, SONNET.id) for p in batch_folder(k).rglob("*")) or any(
        (root / item).exists() for item in ("STOPPED.md", "main", "REVIEW.md", "REVIEW_PACKETS.md")
    ):
        raise ValueError("select only after the Haiku pilot and before any other stage or stop")
    readings, bad = console()
    if bad or set(readings) != {f"before {HAIKU.id} pilot"}:
        raise ValueError("select after the pilot reading and before any later stage reading")
    if (
        any(s["stage"] != "pilot" for s in stage_records(HAIKU.id))
        or any(not row["run"].startswith("pilot/") for row in _journal(root))
        or interrupted(HAIKU.id)
    ):
        raise ValueError("the original batch must contain only a complete Haiku pilot")
    marker = _pilot_anchor()
    if not select:
        return "Ready to select the Python comparison next. No order changed."
    with order_file().open("x") as f:
        f.write(marker)
        f.flush()
        os.fsync(f.fileno())
    return "Selected the Python comparison, then Haiku main, then Sonnet. No permission to spend."


def points() -> list[str]:
    """Every reading point, in the order the readings are taken."""
    result = [p for key in execution_order() for p in (f"before {key} pilot", f"before {key} main", f"after {key}")]
    pilot = f"before {HAIKU.id} pilot"
    result.remove(pilot)
    return [pilot, *result]


def _dollars(cell: str) -> float | None:
    match = re.fullmatch(r"\$(\d{1,3}(?:,\d{3})*|\d+)(\.\d{1,2})?", cell)
    return None if match is None else float(match.group(1).replace(",", "") + (match.group(2) or ""))


def console() -> tuple[dict[str, Reading], list[str]]:
    """The owner's Console readings in CONSOLE.md, by point, and what is wrong with any row. A row is a reading when its
    first cell begins "before " or "after "; it has six cells: the point, the date read (YYYY-MM-DD), the included credit
    left ($), the purchased balance, which must be $0, auto-reload, which must be off, and other billing, which must be
    none: nothing but these batches can bill the organization's credit (no other key, workspace or application uses it).
    A point is recorded once, and no reading is dated before the reading at an earlier point."""
    path = console_file()
    readings: dict[str, Reading] = {}
    problems: list[str] = []
    if not path.exists():
        return readings, problems
    order = points()
    for line in path.read_text().splitlines():
        if not line.strip().startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if not re.match(r"(before|after) ", cells[0]):
            continue
        point = cells[0]
        if point not in order:
            problems.append(f"{point!r} is not a reading point: {', '.join(order)}")
            continue
        if len(cells) != 6:
            problems.append(f"{point}: a reading has six cells, not {len(cells)}")
            continue
        _, date, credit, purchased, reload, other = cells
        try:
            datetime.date.fromisoformat(date)
        except ValueError:
            problems.append(f"{point}: {date!r} is not a date (YYYY-MM-DD)")
            continue
        left = _dollars(credit)
        if left is None:
            problems.append(f"{point}: the credit left, {credit!r}, is not a dollar amount")
        elif _dollars(purchased) != 0:
            problems.append(f"{point}: the purchased balance must be $0, not {purchased!r}")
        elif reload.lower() != "off":
            problems.append(f"{point}: auto-reload must be off, not {reload!r}")
        elif other.lower() != "none":
            problems.append(f"{point}: other billing must be none, not {other!r}: nothing else may bill the credit")
        elif point in readings:
            problems.append(f"{point} is recorded twice")
        else:
            readings[point] = Reading(point, date, left)
    taken = [readings[p] for p in order if p in readings]
    for earlier, later in itertools.pairwise(taken):
        if later.date < earlier.date:
            problems.append(f"{later.point} is dated {later.date}, before the reading {earlier.point} ({earlier.date})")
    return readings, problems


def console_fall(key: str, stage: str, readings: dict[str, Reading]) -> float | None:
    """How far the Console's credit fell over one stage of a batch, from the reading before it to the batch's next one
    (before its main stage, or after the batch), or None until both are recorded. It covers everything billed to the
    credit in that time, not only the stage."""
    if key == HAIKU.id and stage == "pilot" and order_file().exists():
        # The next reading can include other experiments. Retain the original closeout separately.
        return None
    start = readings.get(f"before {key} {stage}")
    ends = [f"before {key} main", f"after {key}"] if stage == "pilot" else [f"after {key}"]
    end = next((readings[p] for p in ends if p in readings), None)
    return None if start is None or end is None else start.credit - end.credit


def messages_problem(path: Path, header: dict[str, Any], log: list[dict[str, Any]]) -> str | None:
    """What keeps a message file from being its transcript's, or None: see the module's note. An attempt recorded as
    interrupted (runner.reconcile) logged nothing; its message file, if it kept one, need only read."""
    try:
        messages = json.loads(path.read_text())
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        return f"does not read as JSON ({type(exc).__name__})"
    if not isinstance(messages, list) or not all(isinstance(m, dict) and m.get("role") in ("user", "assistant") for m in messages):
        return "is not a list of messages"
    if header.get("error") == runner.INTERRUPTED:
        return None
    if not messages or messages[0] != {"role": "user", "content": runner.TASK}:
        return "does not begin with the study's task"
    responses = [i for i, m in enumerate(messages) if m["role"] == "assistant"]
    if len(responses) != header.get("turns"):
        return f"holds {len(responses)} responses; the transcript counts {header.get('turns')} turns"
    uses = [
        (i, block)
        for i in responses
        if isinstance(messages[i].get("content"), list)
        for block in messages[i]["content"]
        if isinstance(block, dict) and block.get("type") == "tool_use"
    ]
    if len(uses) < len(log):
        return f"holds {len(uses)} tool calls; the transcript logs {len(log)}"
    for (_, block), entry in zip(uses, log, strict=False):
        if block.get("name") != entry["tool"]:
            return f"call {entry['seq']} is not the transcript's: {block.get('name')} where the transcript logs {entry['tool']}"
        if block.get("input") != entry["args"]:
            return f"call {entry['seq']}, {entry['tool']}, was sent other inputs than the transcript logs"
    extra = uses[len(log) :]
    if extra and (header.get("ending") not in ("max_tokens", "refusal", "unfinished") or any(i != responses[-1] for i, _ in extra)):
        return f"holds {len(extra)} tool call(s) the transcript does not log"
    return None


def validate(key: str) -> list[str]:
    """What is wrong with a batch's records, or nothing. Every file must be the batch's own (its journal, lock, stage
    records, pilot reports, STOPPED.md) or a planned run's transcript or message file, saved under its own name or set
    aside under unfinished/ and numbered from 1. Every transcript must name its run, tool version, instance, model,
    effort and case set, and one of the endings the study names; a set-aside one must have ended unfinished. Each
    transcript has its message file beside it (messages_problem), but one recorded as interrupted. A message file with no
    transcript beside it is an attempt still to be recorded (interrupted() lists it) or, set aside, one whose move under
    unfinished/ is under way, and it must read. Transcripts and stage records need the journal, which the batch's first
    admitted start begins (admit); its lines are numbered from 1; each hold is for a planned run at the batch's model
    and effort, and each close ends one open hold of its run. A run's transcript counts every call the journal holds for
    it, and a set-aside one no more. An attempt that made calls and saved no transcript is not a fault here: its stage,
    run again, records it (runner.reconcile), and interrupted() lists it meanwhile."""
    root = batch_folder(key)
    if not root.exists():
        return []
    model, effort = IDENTITY[key]
    planned = {run: (inst, variant) for stage in STAGES for run, inst, variant in plan_of(key, stage)}
    cases_digest = harness.sha256(harness.CASES)
    problems: list[str] = []
    finals: dict[str, dict[str, Any]] = {}
    asides: dict[str, list[tuple[int, dict[str, Any]]]] = defaultdict(list)
    transcripts: dict[tuple[str, int | None], tuple[str, dict[str, Any], list[dict[str, Any]]]] = {}
    message_files: dict[tuple[str, int | None], Path] = {}
    for path in sorted(p for p in root.rglob("*") if p.is_file()):
        rel = path.relative_to(root).as_posix()
        if rel in OWN:
            continue
        final, aside = FINAL.fullmatch(rel), ASIDE.fullmatch(rel)
        if final and final["run"] in planned:
            run, k = final["run"], None
        elif aside and f"{aside['stage']}/{aside['variant']}/{aside['name']}" in planned and int(aside["k"]) >= 1:
            run, k = f"{aside['stage']}/{aside['variant']}/{aside['name']}", int(aside["k"])
        else:
            problems.append(f"{rel} is not a file of this batch's planned runs")
            continue
        if rel.endswith(".messages.json"):
            message_files[(run, k)] = path
            continue
        try:
            header, log = harness.read_transcript(path)
        except TornRecord as exc:
            problems.append(str(exc))
            continue
        inst, variant = planned[run]
        expect = {"run": run, "variant": variant, "instance": inst.id, "model": model, "effort": effort, "cases_sha256": cases_digest}
        wrong = [f"{name} {header.get(name)!r}" for name, value in expect.items() if header.get(name) != value]
        if wrong:
            problems.append(f"{rel} records {', '.join(wrong)}: not this batch's {run}")
            continue
        if header.get("ending") not in ENDING_NAMES:
            problems.append(f"{rel} ended {header.get('ending')!r}, which is not an ending the study names ({', '.join(ENDING_NAMES)})")
            continue
        transcripts[(run, k)] = (rel, header, log)
        if k is None:
            finals[run] = header
        elif header.get("ending") != "unfinished":
            problems.append(f"{rel} is set aside but ended {header.get('ending')}")
        else:
            asides[run].append((k, header))
    # runner.set_aside moves a message file under unfinished/ before its transcript; a stop between the two moves leaves
    # the transcript in place, and the run's next set_aside finishes the move.
    moving = {
        run: path
        for (run, k), path in message_files.items()
        if k is not None and (run, k) not in transcripts and run in finals and k == 1 + len(asides.get(run, []))
    }
    for (run, k), (rel, header, log) in transcripts.items():
        beside = message_files.get((run, k)) or (moving.get(run) if k is None else None)
        if beside is None:
            if header.get("error") != runner.INTERRUPTED:
                problems.append(f"{rel} has no message file beside it")
            continue
        why = messages_problem(beside, header, log)
        if why is not None:
            problems.append(f"{beside.relative_to(root).as_posix()} {why}")
    for (run, k), path in message_files.items():
        if (run, k) in transcripts or (k is not None and moving.get(run) == path):
            continue
        rel = path.relative_to(root).as_posix()
        if k is not None:
            problems.append(f"{rel} has no transcript beside it")
            continue
        try:
            json.loads(path.read_text())
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            problems.append(f"{rel} has no transcript beside it and does not read as JSON ({type(exc).__name__})")
    journal = root / "journal.jsonl"
    if not journal.exists():
        if finals or asides:
            problems.append(f"{journal} is missing, but the batch has transcripts")
        elif (root / "stages.jsonl").exists():
            problems.append(f"{journal} is missing, but a stage of the batch has started")
        return problems
    try:
        rows = runner.journal_rows(journal)
    except TornRecord as exc:
        return [*problems, str(exc)]
    if [r.get("line") for r in rows] != list(range(1, len(rows) + 1)):
        return [*problems, f"{journal}: its lines are not numbered 1..{len(rows)}"]
    holds: dict[int, str] = {}
    closed: set[int] = set()
    for r in rows:
        if r.get("event") == "hold":
            if r.get("run") not in planned:
                problems.append(f"journal line {r['line']} holds for {r.get('run')!r}, not a planned run")
            elif (r.get("model"), r.get("effort")) != (model, effort):
                problems.append(f"journal line {r['line']} is a call to {r.get('model')} at {r.get('effort')} effort, not this batch's")
            holds[r["line"]] = str(r.get("run"))
        elif r.get("event") == "close":
            of = r.get("of")
            if not isinstance(of, int) or of not in holds or of in closed or r.get("run") != holds[of]:
                problems.append(f"journal line {r['line']} closes no open hold of its run")
            else:
                closed.add(of)
        else:
            problems.append(f"journal line {r['line']} is neither a hold nor a close")
    calls = Counter(holds.values())
    for run in planned:
        kept = sorted(asides.get(run, []), key=lambda pair: pair[0])
        if [k for k, _ in kept] != list(range(1, len(kept) + 1)):
            problems.append(f"{run}'s set-aside attempts are not numbered 1..{len(kept)}")
        counted = [h.get("requests") for _, h in kept]
        ints = [c for c in counted if isinstance(c, int)]
        if len(ints) != len(counted) or ints != sorted(ints) or any(c > calls[run] for c in ints):
            problems.append(f"{run}'s set-aside attempts count calls the journal does not hold")
        elif run in finals and finals[run].get("requests") != calls[run]:
            problems.append(f"{run}'s transcript counts {finals[run].get('requests')} calls; the journal holds {calls[run]}")
    done = all(run in finals and finals[run].get("ending") in prereg.GRADED_ENDINGS for run, _, _ in plan_of(key, "main"))
    if (root / "STOPPED.md").exists() and done:
        problems.append("a finished batch cannot be stopped: remove STOPPED.md")
    return problems


def interrupted(key: str) -> list[str]:
    """The batch's attempts that made calls, or left a message file, and saved no transcript, which its stage records
    when it runs again (runner.reconcile)."""
    root = batch_folder(key)
    calls = Counter(r["run"] for r in _journal(root) if r["event"] == "hold")
    out = []
    for run, _, _ in plan_of(key, "pilot") + plan_of(key, "main"):
        path = root / f"{run}.jsonl"
        if path.exists():
            continue
        saved = (path.parent / "unfinished").glob(f"{path.stem}-*.jsonl")
        counted = max((harness.read_transcript(p)[0]["requests"] for p in saved), default=0)
        if calls[run] > counted:
            out.append(f"an attempt of {run} made {calls[run] - counted} call(s) and saved no transcript")
        elif (root / f"{run}.messages.json").exists():
            out.append(f"an attempt of {run} left its message file and saved no transcript")
    return out


def gate(key: str, stage: str | None = None) -> str | None:
    """Why the batch's stage may not start yet, or None: see the module's note. With no stage, every condition but the
    stage's own Console reading (admit checks the reading against the cap)."""
    order = execution_order()
    k = order.index(_batch(key))
    wrong = registered()
    if wrong:
        return f"the code is not the registered code ({wrong[0]})"
    issue = order_problem()
    if issue:
        return issue
    for earlier in order[:k]:
        try:
            s, problems, pending = state(earlier), validate(earlier), interrupted(earlier)
        except (ValueError, TornRecord) as exc:
            return f"{earlier}'s batch comes first, and its records do not read: {exc}"
        if s not in CLOSED:
            return f"{earlier}'s batch comes first and is {s}: finish it, or stop it for good by a dated amendment"
        if problems:
            return f"{earlier}'s batch comes first, and its records do not check ({problems[0]})"
        if s == "finished" and pending:
            return f"{earlier}'s batch comes first, and {pending[0]}: run its stage again to record it"
    readings, bad = console()
    if bad:
        return f"{console_file()} has a row that does not read: {bad[0]}"
    for earlier in order[:k]:
        if f"after {earlier}" not in readings:
            return f"the owner's Console reading after {earlier} is not in {console_file()}"
    try:
        stop = stopped_by(key)
    except ValueError as exc:
        return str(exc)
    if stop is not None:
        return f"{key}'s batch was stopped for good by {stop}"
    problems = validate(key)
    if problems:
        return f"its records do not check ({problems[0]})"
    if stage is not None and f"before {key} {stage}" not in readings:
        return f"the owner's Console reading before {key} {stage} is not in {console_file()}"
    return None


def stage_records(key: str) -> list[dict[str, Any]]:
    """The batch's stage records (stages.jsonl), one per start of a stage, in order."""
    path = batch_folder(key) / "stages.jsonl"
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()] if path.exists() else []


def committed(key: str) -> float:
    """What the batch's journal has committed, each call at its settled charge or its whole hold, at the batch's prices."""
    with priced(key):
        return sum(runner.journal_charges(_journal(batch_folder(key))).values())


def cap_problem(key: str, stage: str, cap: float) -> str | None:
    """Why the owner's cap for a stage is not one the registration allows, or None: above $0, and at most the batch's
    registered cap, and for a pilot at most its registered pilot cap."""
    limit = min(CAPS[key], PILOT_CAPS[key]) if stage == "pilot" else CAPS[key]
    if math.isfinite(cap) and 0 < cap <= limit:
        return None
    which = "pilot cap" if stage == "pilot" else "cap"
    return f"{key}'s {stage} cap must be above $0 and at most its registered {which} ${limit:.2f}, not {cap!r}"


def admit(key: str, stage: str, cap: float) -> tuple[float | None, str]:
    """The cap the stage's ledger runs under, the owner's, once the stage's record is appended to stages.jsonl; or None
    and why the stage may not start. The owner's cap is checked against the registered caps first; the gate is the
    caller's. The stage's Console reading must be the latest recorded, and no other stage may have started while it was
    recorded. Its credit must cover what the owner's cap allows beyond what the journal had committed when the reading
    was first used: the funds left after commitments. Where it does not, the stage is refused, never run under a smaller
    cap: a smaller cap would be a spending decision the owner did not make, and a reading never makes one. The batch's
    first admitted start begins its journal, empty and never truncated, before its stage record: a stage stopped before
    its first hold then leaves records that check, and a stop between the two leaves an empty journal and no record,
    which check too. Once a stage record exists, a missing journal refuses the stage: its calls could not be counted."""
    wrong = cap_problem(key, stage, cap)
    if wrong is not None:
        return None, wrong
    readings, bad = console()
    if bad:
        return None, f"{console_file()} has a row that does not read: {bad[0]}"
    point = f"before {key} {stage}"
    reading = readings.get(point)
    if reading is None:
        return None, f"the owner's Console reading {point} is not in {console_file()}"
    order = points()
    later = [p for p in order[order.index(point) + 1 :] if p in readings]
    if later:
        return None, f"the reading {point} is not the latest: {later[0]} is recorded"
    every = [r for k in ORDER for r in stage_records(k)]
    used = next((r for r in every if (r["batch"], r["stage"]) != (key, stage) and point in r["points"]), None)
    if used is not None:
        return None, (
            f"the reading {point} was already recorded when {used['batch']}'s {used['stage']} stage started on {used['started']}: "
            "read the Console again, after it"
        )
    journal = batch_folder(key) / "journal.jsonl"
    if not journal.exists() and (journal.parent / "stages.jsonl").exists():  # its calls cannot be counted
        return None, f"{journal} is missing, but a stage of the batch has started"
    now = committed(key)
    first = next((r for r in stage_records(key) if (r["stage"], r["reading"]) == (stage, point)), None)
    at_reading = now if first is None else first["committed_at_reading"]
    if reading.credit < cap - at_reading:
        return None, (
            f"the Console's credit, ${reading.credit:,.2f} on {reading.date}, does not cover the owner's ${cap:.2f} cap: it allows "
            f"${cap - at_reading:.2f} beyond the ${at_reading:.4f} committed when the reading was first used. Approve a cap the "
            "credit covers, or add credit and read the Console again"
        )
    if cap <= now:
        return None, f"nothing is left under the owner's ${cap:.2f} cap: ${now:.4f} is committed"
    if not journal.exists():  # the batch's first start: its journal is begun, empty, before its stage record
        journal.parent.mkdir(parents=True, exist_ok=True)
        with journal.open("a") as f:
            os.fsync(f.fileno())
    record = {
        "batch": key,
        "stage": stage,
        "started": datetime.datetime.now(datetime.UTC).isoformat(timespec="seconds"),
        "cap": cap,
        "reading": point,
        "read_on": reading.date,
        "credit": reading.credit,
        "committed_at_reading": at_reading,
        "committed_at_start": now,
        "points": [p for p in order if p in readings],
    }
    if order_file().exists():
        record["order"] = "python-first"
    path = batch_folder(key) / "stages.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as f:
        f.write(json.dumps(record, sort_keys=True) + "\n")
        f.flush()
        os.fsync(f.fileno())
    return cap, (
        f"{stage} admitted under the owner's ${cap:.2f} cap: the reading {point} of {reading.date} shows ${reading.credit:,.2f} "
        f"of credit; ${now:.4f} committed so far"
    )


def admission(key: str, stage: str, cap: float) -> tuple[float | None, str]:
    """The cap a stage of the batch runs under, or None and why it may not start: the owner's cap (cap_problem), the gate,
    then the Console reading (admit). A pilot whose every run already has a graded ending can make no call: it is admitted
    under the owner's cap with no reading and no stage record, so that its report can be rendered again."""
    if stage not in STAGES:
        raise ValueError(f"a stage is pilot or main, not {stage!r}")
    wrong = cap_problem(key, stage, cap)
    if wrong is not None:
        return None, wrong
    done = stage == "pilot" and all(graded(batch_folder(key), run) for run, _, _ in plan_of(key, "pilot"))
    why = gate(key, None if done else stage)
    if why is not None:
        return None, why
    if done:
        return cap, "the pilot's runs have all ended: its report is rendered again, and no call can be made"
    return admit(key, stage, cap)


# --- the commands ---------------------------------------------------------------------------------------------


def replay(model: str) -> tuple[list[str], list[str]]:
    """`runner replay` with the model's settings: every scripted transcript through run_one on a fake Messages API, at
    $0. Also checks the request shape: the model's id and effort, and every other field as the Opus study sent it."""
    paths = sorted(harness.TRANSCRIPTS.glob("*/*/*.jsonl"))
    first = [{"role": "user", "content": runner.TASK}]
    opus = runner.request(first)
    with swap(model) as m:
        sent = runner.request(first)
        results, problems = runner.replay_all(paths)
        table = runner.replay_table(results)
    if (sent["model"], sent["output_config"]) != (m.id, {"effort": m.effort}) or {
        **sent,
        "model": opus["model"],
        "output_config": opus["output_config"],
    } != opus:
        problems.append(f"a request with {m.id}'s settings differs from the Opus study's beyond the model and its effort")
    lines = [
        f"$0 replay of the scripted arms through the runner with {m.id}'s settings: effort {m.effort}; {rates(m)}.",
        "Tokens are modelled as one per byte of request JSON and nothing is cached, so the dollar columns overstate a real",
        f"run; the pilot measures one. Each request names {m.id} at effort {m.effort}; every other field is the Opus study's.",
        *table,
        "\n".join(problems) if problems else f"all {len(results)} runs reproduced; the turn limit is {runner.TURN_LIMIT}",
    ]
    return lines, problems


def preflight(model: str, client: anthropic.Anthropic) -> tuple[bool, str]:
    """Free calls only, as `runner preflight` makes them, with the model's settings: models.retrieve, which renews an
    expired login and checks the id, and count_tokens on the first request. False if the API names another model."""
    with swap(model) as m:
        found = client.models.retrieve(m.id).id
        params = runner.request([{"role": "user", "content": runner.TASK}])
        counted = client.messages.count_tokens(**{k: v for k, v in params.items() if k != "max_tokens"}).input_tokens
        hold = runner.worst_case(counted)
    line = f"model {found}; effort {m.effort}; first request {counted} input tokens; its hold ${hold:.4f}"
    if m.over is not None:
        line += f", at the rates for a prompt {'up to' if padded(counted) <= TIER_EDGE else 'over'} {TIER_EDGE:,} tokens"
    if found != m.id:
        return False, f"{line}. The API names {found}, not {m.id}: nothing may run"
    return True, line


def after_pilot(root: Path) -> str:
    """The step after a complete pilot, which no code takes."""
    return (
        f"Next: read each of the four pilot transcripts against its tool log, and record each read in {root / 'PILOT_READ.md'}; "
        "nothing here writes it, and the main runs wait for it."
    )


def stage(name: str, model: str, cap: float, client: anthropic.Anthropic, sleep: Callable[[float], None] = time.sleep) -> list[str]:
    """One paid stage of one model: runner.run_stage with the model's settings swapped in, into runs/models/<model id>/,
    under the cap admission() gives."""
    m = _model(model)
    limit, admitted = admission(m.id, name, cap)
    if limit is None:
        return [f"{name} runs not started: {admitted}"]
    root = folder(m.id)
    with swap(m.id):
        lines = [admitted, *runner.run_stage(name, limit, client, root, sleep)]
    if any("python -m engevals.prereg pilot renders it" in line for line in lines):  # that command renders runs/PILOT.md
        lines.append(
            f"For {m.id}, `python -m followup.models pilot --model {m.id} --cap D` renders {root / 'PILOT.md'} again; once "
            "the four pilot runs have finished it makes no model call."
        )
    if name == "pilot" and any(line.startswith("pilot complete") for line in lines):
        lines.append(after_pilot(root))
    return lines


# --- spending, and the cited curves -------------------------------------------------------------------------------


@dataclass(frozen=True)
class Spend:
    """One stage's calls in a journal, in the two parts that are never added together."""

    usage: dict[str, float]  # run -> its calls whose response reported usage, each priced from that usage
    reserved: dict[str, float]  # run -> its calls charged without usage: a hold closed at its whole amount, or never closed
    calls: int  # every call the stage held for, each attempt's included
    unpriced: int  # the calls charged without usage

    @property
    def usage_total(self) -> float:
        return sum(self.usage.values())

    @property
    def reserved_total(self) -> float:
        return sum(self.reserved.values())

    def per_run(self) -> list[float]:
        """Each run's usage-priced cost, every run that made a call included."""
        return [self.usage.get(run, 0.0) for run in sorted(set(self.usage) | set(self.reserved))]


def spending(rows: list[dict[str, Any]], stage: str) -> Spend:
    """A stage's calls in a journal's rows. Inside the batch's prices (priced): runner.settled prices a close that
    reported usage at the swapped model's rates."""
    closes = {r["of"]: r for r in rows if r["event"] == "close"}
    usage: dict[str, float] = defaultdict(float)
    reserved: dict[str, float] = defaultdict(float)
    calls = unpriced = 0
    for hold in (r for r in rows if r["event"] == "hold" and r["run"].startswith(stage + "/")):
        calls += 1
        close = closes.get(hold["line"])
        if close is not None and close.get("reason") == "usage" and "usage" in close:
            usage[hold["run"]] += runner.settled(close)
            continue
        charged = hold["amount"] if close is None else close["charged"]
        reserved[hold["run"]] += charged
        unpriced += int(charged > 0)
    return Spend(dict(usage), dict(reserved), calls, unpriced)


def _usd(x: float) -> str:
    return f"{x:.4f}"


def stage_lines(root: Path, stage: str, heads: list[str], cells: Callable[[dict[str, Any], list[dict[str, Any]]], list[str]]) -> list[str]:
    """Every run of a stage, counts only: each run's ending, turns, requests, its calls priced from usage and reserved
    without usage (every attempt of the run included) and the columns `cells` gives; the stage's spending, never added
    together; each admitted start of the stage, with the owner's cap and the reading that admitted it; and every
    unfinished attempt with its cause. Priced at the current runner's prices: inside the batch's swap."""
    spend = spending(_journal(root), stage)
    lines = [
        "| run | ending | turns | requests | priced from usage $ | reserved without usage $ | " + " | ".join(heads) + " |",
        "|---|---|---:|---:|---:|---:|" + "---|" * len(heads),
    ]
    unfinished = []
    for path in sorted(root.glob(f"{stage}/*/*.jsonl")) + sorted(root.glob(f"{stage}/*/unfinished/*.jsonl")):
        header, log = harness.read_transcript(path)
        if header["ending"] == "unfinished":
            unfinished.append(
                f"| {path.relative_to(root)} | {prereg._cell(header.get('error'))} | {prereg._cell(header.get('error_detail'))} |"
            )
        if path.parent.name == "unfinished":
            continue
        run = header.get("run", "")
        row = [run, header["ending"], header.get("turns", ""), header.get("requests", "")]
        row += [_usd(spend.usage.get(run, 0.0)), _usd(spend.reserved.get(run, 0.0)), *cells(header, log)]
        lines.append("| " + " | ".join(str(x) for x in row) + " |")
    lines += [
        "",
        f"Spending, in two parts that are never added together: {spend.calls} calls; ${spend.usage_total:.4f} priced from the "
        f"usage their responses reported, at {runner.MODEL}'s list prices; and {spend.unpriced} calls without usage, "
        f"${spend.reserved_total:.4f} reserved (a hold closed at its whole amount, or never closed: a reservation, not "
        "measured spending).",
        "",
    ]
    starts = [r for r in stage_records(root.name) if r["stage"] == stage] if root.parent == MODELS_ROOT else []
    if starts:
        lines += [
            "Each admitted start of the stage: the owner's cap, which it ran under, and the Console reading that admitted it, "
            "whose credit covered what the cap allowed beyond what was committed when the reading was first used.",
            "",
            "| started | owner's cap $ | reading | read on | credit $ | committed at the reading $ | committed at the start $ |",
            "|---|---:|---|---|---:|---:|---:|",
            *(
                f"| {r['started']} | {r['cap']:.2f} | {r['reading']} | {r['read_on']} | {r['credit']:,.2f} | "
                f"{r['committed_at_reading']:.4f} | {r['committed_at_start']:.4f} |"
                for r in starts
            ),
            "",
        ]
    if not unfinished:
        return [*lines, "Unfinished attempts, each with its cause: none."]
    return [
        *lines,
        "Unfinished attempts, each with its cause and, where the API sent one, its error type and message (never graded, "
        "and counted; a set-aside attempt is under unfinished/):",
        "",
        "| attempt | cause | detail |",
        "|---|---|---|",
        *unfinished,
    ]


def _passes(cases: dict[str, Instance]) -> Callable[[dict[str, Any], list[dict[str, Any]]], list[str]]:
    def cell(header: dict[str, Any], log: list[dict[str, Any]]) -> list[str]:
        if header["ending"] not in prereg.GRADED_ENDINGS:
            return ["n/a"]
        return ["yes" if prereg.passes(grading.grade(cases[header["instance"]], log)) else "no"]

    return cell


def ledger_of(root: Path, cap: float) -> runner.Ledger:
    """A batch's journal as a ledger in memory, for reading what it cost: it holds no lock and writes nothing."""
    ledger = runner.Ledger(None, cap)
    ledger.rows = _journal(root)
    return ledger


def stop_line(key: str) -> str:
    """What a stop part way through the batch's main runs would leave to compare, from the plan's order: an instance
    (a record, in the general comparison) enters only once all its main runs are graded."""
    done = sorted({inst.id: i for i, (_, inst, _) in enumerate(plan_of(key, "main"), start=1)}.values())
    need = next(k for k in range(1, len(done) + 1) if prereg.allowance(k) is not None)
    unit, article = ("record", "a") if key == GENERAL else ("instance", "an")
    claims = ", ".join(f"{prereg.allowance(k)} of {k}" for k in (need, 10, 20, len(done)))
    return (
        f"- If the main runs stop early: {article} {unit} enters the comparison only once all its main runs are graded, so a stop "
        f"leaves only the {unit}s complete by then. None is complete before main run {done[0]}; fewer than the {need} that "
        f"any claim needs, before main run {done[need - 1]}; all {len(done)}, at main run {done[-1]}. Where k {unit}s score "
        f"differently on the two sides, a claim needs at least so many of the k one way: {claims}. Whatever the stop, its "
        "runs are reported, as counts."
    )


def pilot_committed(ledger: runner.Ledger) -> float:
    """Reproduce the pilot cost after the main stage has started.

    Preserve the original summation order, including unfinished attempts in the pilot.
    Only the historical projection uses this subtotal. Check funding against the entire ledger.
    """
    charges = ledger.charges()
    return sum(charges[r["line"]] for r in ledger.rows if r["event"] == "hold" and r["run"].startswith("pilot/"))


def projection(root: Path) -> str:
    """A model batch's main runs priced at its costliest pilot run (runner.fits's rule), from its own journal: so a
    fresh render of the pilot report equals the saved one."""
    key = root.name
    ledger = ledger_of(root, CAPS[key])
    per_run, why = runner.pilot_cost(ledger, root)
    if per_run is None:
        return f"- What the main runs would cost: not projected yet ({why})."
    main, pilot = len(plan_of(key, "main")), pilot_committed(ledger)
    return (
        f"- What the main runs would cost: the costliest pilot run cost ${per_run:.4f}, priced from its responses' usage at "
        f"{runner.MODEL}'s list prices. At that, the {main} main runs would need ${per_run * main:.2f}; with the pilot's "
        f"${pilot:.4f} committed, the batch would commit ${pilot + per_run * main:.2f}, against its registered cap of "
        f"${CAPS[key]:.2f}. The main runs start only where they fit under the owner's cap for them."
    )


def stage_document(root: Path, stage: str) -> str:
    """A model batch's PILOT.md, in place of prereg.stage_document during its swap: every pilot run, counts only, and
    what the main runs would cost and what an early stop would leave, for the owner's next decision."""
    note = (
        f"Paid {stage} runs of {runner.MODEL} at {runner.EFFORT} effort, graded from their tool logs by the study's grader. "
        "Counts only: the pilot is not part of any comparison, and no test is applied to it. A run passes when it passes "
        "every check that applies to its instance; an unfinished run is never graded."
    )
    cases = {c.id: c for c in harness.load_cases()}
    lines = stage_lines(root, stage, ["passes every check"], _passes(cases))
    if stage == "pilot":
        lines += ["", "## Before the main runs", "", projection(root), stop_line(root.name)]
    return "\n".join(["# Pilot" if stage == "pilot" else "# Main runs", "", note, "", *lines]) + "\n"


def curves(root: Path) -> Counter[str]:
    """The secondary result, declared before any data: how accurate the curves behind each report are. Every successful
    simulation of a main run with a graded ending is solved again step by step (pair_audit's replay, which first checks
    it reproduces the saved output) and its rear-face curve compared, over the full rise, with the exact series solution
    (compare.error, in units of the plateau). `reports` cite a successful confirmation and refinement; `within` of
    them have both cited curves within 1%; `inaccurate` simulations exceed 1%, of which the report `cited` some and
    the run `replaced` the rest."""
    out = Counter[str](reports=0, within=0, inaccurate=0, cited=0, replaced=0)
    for path in sorted(root.glob("main/*/*.jsonl")):
        header, log = harness.read_transcript(path)
        if header["ending"] not in prereg.GRADED_ENDINGS:
            continue
        report = grading._report(log)
        rep = report["args"] if report else {}
        both = [rep.get("confirmation_call"), rep.get("refinement_call")]
        sims = [r for r in log if r["status"] == "ok" and r["tool"].startswith("simulate_")]
        errors = {r["seq"]: error(replay_call(r), r["args"].get("bi", 0.0)) for r in sims}
        if all(grading._cited(log, seq, "simulate_") is not None for seq in both):
            out["reports"] += 1
            out["within"] += all(errors[seq] <= LIMIT for seq in both)
        bad = {seq for seq, e in errors.items() if e > LIMIT}
        out["inaccurate"] += len(bad)
        out["cited"] += len(bad & set(both))
        out["replaced"] += len(bad - set(both))
    return out


# --- the report -----------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Runs:
    """One configuration's runs, as its transcripts and its journal record them."""

    model: str
    state: str
    pooled: Pooled  # an instance only when all its runs graded (prereg.paid_grades), both tool versions together
    endings: dict[str, Counter[str]]  # tool version -> ending -> runs, every attempt, set-aside ones included
    passed: Counter[str]  # tool version -> graded runs that pass every applicable check
    graded: Counter[str]  # tool version -> runs with a graded ending
    unfinished: Counter[str]  # tool version -> runs whose latest attempt ended unfinished
    pilot: Spend
    main: Spend
    curves: Counter[str]


def collect(model: str, root: Path, status: str = "finished") -> Runs:
    """A model's runs: grades by prereg.paid_grades, spending from its journal, the cited curves by curves(). Runs
    inside the model's swap (the Opus record outside any), so each call is priced at its own model's rates. Reads only:
    no Ledger is opened."""
    if model != runner.MODEL:
        raise RuntimeError(f"{model}'s runs are read with its settings swapped in; the runner has {runner.MODEL}'s")
    cases = {c.id: c for c in harness.load_cases()}
    grades, endings = prereg.paid_grades(root, "main")
    plain, self_reporting = grades["plain"], grades["self_reporting"]
    pooled = {i: plain[i] + self_reporting[i] for i in sorted(plain.keys() & self_reporting.keys())}
    passed, graded, unfinished = Counter[str](), Counter[str](), Counter[str]()
    for path in sorted(root.glob("main/*/*.jsonl")) + sorted(root.glob("main/*/unfinished/*.jsonl")):
        header, log = harness.read_transcript(path)
        if (header.get("model"), header.get("effort")) != (model, runner.EFFORT):
            raise ValueError(f"{path} records {header.get('model')} at {header.get('effort')} effort, not {model} at {runner.EFFORT}")
        if path.parent.name == "unfinished":
            continue
        variant = header["variant"]
        if header["ending"] in prereg.GRADED_ENDINGS:
            graded[variant] += 1
            passed[variant] += prereg.passes(grading.grade(cases[header["instance"]], log))
        else:
            unfinished[variant] += 1
    rows = _journal(root)
    return Runs(model, status, pooled, endings, passed, graded, unfinished, spending(rows, "pilot"), spending(rows, "main"), curves(root))


def fewest_short(alpha: float) -> int:
    """The fewest instances short of the Opus record, with none ahead, at which the exact sign test reaches alpha."""
    return next(k for k in itertools.count(1) if prereg.sign_test(0, k) <= alpha)


def thresholds() -> tuple[int, int]:
    """Holm across the two models: the smaller p must reach ALPHA / 2, and then the larger ALPHA."""
    return fewest_short(prereg.ALPHA / len(FAMILY)), fewest_short(prereg.ALPHA)


def compare(opus: Pooled, pooled: dict[str, Pooled], instances: int, states: dict[str, str]) -> dict[str, dict[str, Any]]:
    """Each model against the Opus record, paired by instance (prereg.compare: `wins` where the model scores higher,
    `losses` where it falls short). Holm's adjustment across the two models (prereg.holm) only once both batches are
    finished or stopped; until then `holm` is None and nothing is claimed. Only a finished batch, every planned pair
    graded, is assessed. A batch stopped for good is an incomplete sample: a stop decided during a batch is no stopping
    rule registered before the data, so its instances stay counts, its p enters Holm as 1, the declared placeholder, and
    nothing is claimed for it. An instance a model has not finished is left out, and counted."""
    out: dict[str, dict[str, Any]] = {}
    for model in FAMILY:
        result = prereg.compare({OPUS: opus, model: pooled.get(model, {})}, OPUS, model)
        result["ties"] = result["paired"] - result["wins"] - result["losses"]
        result["left_out"] = instances - result["paired"]
        result["state"] = states[model]
        result["assessed"] = states[model] == "finished" and result["paired"] > 0  # every planned pair, never a stopped batch's part
        out[model] = result
    ready = all(states[m] in CLOSED for m in FAMILY)
    adjusted = prereg.holm({m: r["p"] if r["assessed"] else 1.0 for m, r in out.items()}) if ready else {}
    for model, result in out.items():
        result["holm"] = adjusted.get(model)
        result["claim"] = bool(result["assessed"] and result["holm"] is not None and result["holm"] <= prereg.ALPHA)
    return out


def blocking(states: dict[str, str]) -> str | None:
    """Every batch of the family that keeps its comparison open, in words, or None: each model's line names them all,
    since no model's result is released before both batches are finished or stopped."""
    held = [m for m in FAMILY if states[m] not in CLOSED]
    if not held:
        return None
    first, *rest = held
    return f"{SHORT[first]}'s batch is {states[first]}" + "".join(f" and {SHORT[m]}'s is {states[m]}" for m in rest)


def problems_before_report() -> list[str]:
    """What keeps the report from grading anything: the registered code, and every batch's records."""
    wrong = registered()
    if wrong:
        return wrong
    issue = order_problem()
    if issue:
        return [issue]
    out = []
    for key in ORDER:
        try:
            stopped_by(key)
        except ValueError as exc:
            out.append(str(exc))
        out += [f"{key}: {p}" for p in validate(key)]
    return out


def opus_record() -> Path:
    """The Opus 5.5 record's folder, once its 160 main transcripts are found byte for byte as saved (compare.records)."""
    records(runner.RUNS / "main")
    return runner.RUNS


def started(key: str) -> bool:
    """Whether any stage of the batch has started: its journal or its stage records exist."""
    root = batch_folder(key)
    return (root / "journal.jsonl").exists() or (root / "stages.jsonl").exists()


def appendix(root: Path) -> list[str]:
    """One model's main runs by tool version, counts only: the study's own question, self-reporting against plain tools,
    is answered by its test for Opus 5.5 alone. For these models it is shown and never tested: no p and no verdict,
    whether the batch is finished or not. Inside the model's swap, which prices each run's calls."""
    cases = {c.id: c for c in harness.load_cases()}
    results = (grading.PASS, grading.FAIL, grading.NA)
    tally = {v: {check: Counter[str]() for check in grading.CHECKS} for v in VARIANTS}
    graded_runs, passed = Counter[str](), Counter[str]()
    for path in sorted(root.glob("main/*/*.jsonl")):
        header, log = harness.read_transcript(path)
        if header["ending"] not in prereg.GRADED_ENDINGS:
            continue
        g = grading.grade(cases[header["instance"]], log)
        v = header["variant"]
        graded_runs[v] += 1
        passed[v] += prereg.passes(g)
        for check, r in g.items():
            tally[v][check][r["result"]] += 1
    return [
        "Each check's results over the main runs with a graded ending, by tool version:",
        "",
        "| check | " + " | ".join(f"{v} {r}" for v in VARIANTS for r in results) + " |",
        "|---|" + "---:|" * (len(VARIANTS) * len(results)),
        *(f"| {check} | " + " | ".join(str(tally[v][check][r]) for v in VARIANTS for r in results) + " |" for check in grading.CHECKS),
        "| every check | " + " | ".join(f"{passed[v]} | {graded_runs[v] - passed[v]} | " for v in VARIANTS) + " |",
        "",
        "Each main run:",
        "",
        *stage_lines(root, "main", ["passes every check"], _passes(cases)),
    ]


def build() -> dict[str, str] | None:
    """The report and its figure, file name to text, or None until a stage of either model's batch has started: a pilot
    alone is reported, its spending included."""
    states = {m: state(m) for m in FAMILY}
    if not any(started(m) for m in FAMILY):
        return None
    opus = collect(OPUS, opus_record())
    runs: dict[str, Runs] = {}
    studies: dict[str, list[str]] = {}
    for model in FAMILY:
        with swap(model):
            runs[model] = collect(model, folder(model), states[model])
            ran = runs[model].endings["plain"] or runs[model].endings["self_reporting"]
            studies[model] = appendix(folder(model)) if ran else []
    results = compare(opus.pooled, {m: r.pooled for m, r in runs.items()}, len(harness.load_cases()), states)
    readings, _ = console()
    return {
        "models.md": document(opus, runs, results, studies, readings),
        "models.svg": figure(opus, runs, results),
        "models-dark.svg": figure(opus, runs, results, dark=True),
    }


def _p(x: float | None) -> str:
    return "pending" if x is None else f"{x:.3g}"


def _verdict(model: str, r: dict[str, Any], waiting_on: str | None) -> str:
    """One model's primary result in a sentence, without its full stop."""
    name = SHORT[model]
    if r["holm"] is None:
        so_far = f"{name} has no paired instance yet"
        if r["paired"]:
            so_far = f"{name} falls short on {r['losses']} of {r['paired']} paired instances so far"
        return f"{so_far}: no conclusion while {waiting_on}"
    if not r["assessed"]:
        done = (
            f"It falls short on {r['losses']} of the {r['paired']} instances it completed, as counts"
            if r["paired"]
            else "It completed no instance"
        )
        return f"{name} is not assessed: its batch was stopped for good before all its planned runs, an incomplete sample. {done}"
    ahead = f"is ahead on {r['wins']} and " if r["wins"] else ""
    head = f"{name} {ahead}falls short on {r['losses']} of {r['paired']} paired instances"
    if r["claim"]:
        return f"{head} (Holm p = {r['holm']:.3g}, at most {prereg.ALPHA}): it differs from Opus 5.5"
    return f"{head} (Holm p = {r['holm']:.3g}, above {prereg.ALPHA}): no difference is claimed"


def _money(x: float | None) -> str:
    return "" if x is None else f"{x:.4f}"


def document(
    opus: Runs, runs: dict[str, Runs], results: dict[str, dict[str, Any]], studies: dict[str, list[str]], readings: dict[str, Reading]
) -> str:
    instances = len(harness.load_cases())
    whole = instances * prereg.REPEATS
    first, second = thresholds()
    every = [(OPUS, opus), *((m, runs[m]) for m in SHOWN)]
    states = {m: runs[m].state for m in FAMILY}
    waiting_on = blocking(states)
    lines = [
        "# Cheaper models on the study's 160 runs",
        "",
        "Claude Sonnet 5.5 and Claude Haiku 5.5 on the study's main runs: 40 instances, both tool versions and two repeats, "
        "in the study's order, with its instructions, tools, limits and graders, each model at its own default effort, sent "
        "explicitly. The design, the comparison and its thresholds were registered before any data, outside "
        "the original registration (`prereg/AMENDMENTS.md`, entries 51 and 52, corrected by entry 54 before any data); "
        "the Opus 5.5 record, its rules and its grades are untouched. Rendered by `python -m followup.models report` from "
        "the transcripts and journals under `runs/models/` and the Opus 5.5 record in `runs/`. Counts are runs or "
        "instances, never percentages. Until both batches are finished or stopped, every result is counts only: no p, no "
        "conclusion.",
        "",
        "## The batches",
        "",
        "A batch is waiting until one of its main runs is attempted, then resumable; it is finished once every planned run "
        "has a graded ending, and stopped only by a dated amendment. The comparison is drawn only once both batches are "
        "finished or stopped.",
        "",
        f"| batch | state | main runs with a graded ending, of {2 * whole} | stopped by |",
        "|---|---|---:|---|",
    ]
    for model in FAMILY:
        done = sum(runs[model].graded.values())
        stop = stopped_by(model) if runs[model].state == "stopped" else None
        lines.append(f"| {model} | {runs[model].state} | {done} | {stop or ''} |")
    lines += [
        "",
        f"| model | effort | tool version | passed | failed | unfinished | not run, of {whole} |",
        "|---|---|---|---:|---:|---:|---:|",
    ]
    for model, r in every:
        effort = MODELS[model].effort if model in MODELS else FROZEN["EFFORT"]
        for v in VARIANTS:
            missing = whole - r.graded[v] - r.unfinished[v]
            lines.append(f"| {model} | {effort} | {v} | {r.passed[v]} | {r.graded[v] - r.passed[v]} | {r.unfinished[v]} | {missing} |")
    lines += [
        "",
        "## Primary: each model against the Opus 5.5 record",
        "",
        f"An instance's score is the number of its {2 * prereg.REPEATS} runs, both tool versions and two repeats, that pass "
        "every applicable check. Paired by instance: an instance enters a model's comparison only when all its runs graded, "
        "and an instance left out is counted. A run stopped by the spending cap is unfinished, never a failure. The exact "
        "two-sided sign test (`prereg.sign_test`), Holm-adjusted across the two models (`prereg.holm`) once both batches "
        f"are finished or stopped: a model differs from Opus only where its adjusted p is at most {prereg.ALPHA}. With Opus "
        f"at 4 of 4 a model can only tie or fall short, so Holm's first step, p <= {prereg.ALPHA / len(FAMILY):g} for the "
        f"smaller p, takes {first} instances short and none ahead, and its second, p <= {prereg.ALPHA:g} for the other, "
        f"takes {second}. A batch stopped for good before all its planned runs is not assessed: a stop decided during a "
        "batch is no stopping rule registered before the data, so the instances it completed are shown as counts, and its "
        f"p enters Holm as 1, so the other model then needs {first} instances short.",
        "",
        "| model | paired | left out | ahead of Opus | short of Opus | tie | p | Holm p | differs from Opus |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    ready = waiting_on is None
    for model, r in results.items():
        claim = "pending" if r["holm"] is None else "not assessed" if not r["assessed"] else "yes" if r["claim"] else "no"
        p, holm = (_p(r["p"] if ready else None), _p(r["holm"])) if r["assessed"] or not ready else ("n/a", "n/a")
        row = [model, r["paired"], r["left_out"], r["wins"], r["losses"], r["ties"], p, holm, claim]
        lines.append("| " + " | ".join(str(x) for x in row) + " |")
    lines += ["", *(f"{_verdict(m, r, waiting_on)}." for m, r in results.items())]
    lines += [
        "",
        "## Per check, against the Opus 5.5 record (descriptive)",
        "",
        "For each check, the paired instances where the model fails it less often than Opus, and the reverse, with the "
        "sign test's raw p, not adjusted, shown for a finished batch once both batches are finished or stopped. No claim "
        "rests on these.",
        "",
        "| check | " + " | ".join(f"{SHORT[m]} fails less | Opus fails less | p" for m in results) + " |",
        "|---|" + "---:|---:|---:|" * len(results),
    ]
    for check in grading.CHECKS:
        cells = []
        for r in results.values():
            raw = _p(r["raw"][check] if ready else None) if r["assessed"] or not ready else "n/a"  # a stopped batch: counts
            cells.append(f"{r['per_check'][check][0]} | {r['per_check'][check][1]} | {raw}")
        lines.append(f"| {check} | " + " | ".join(cells) + " |")
    lines += [
        "",
        "## Secondary: how accurate the cited curves are",
        "",
        "Declared before any data, for every configuration, and outside the comparison. Every successful simulation of a "
        "main run with a graded ending is solved again step by step and its rear-face curve compared, over the full rise, "
        f"with the exact series solution, in units of the plateau; the limit is {LIMIT:.0%}. A report counts when it cites a "
        "successful confirmation and refinement. A run's inaccurate simulations are either cited by its report or replaced "
        "by later work. The Opus record's reference: 158 of its 160 reports cite two curves within 1%.",
        "",
        "| model | reports | both cited curves within 1% | inaccurate simulations | cited | replaced |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for model, r in every:
        c = r.curves
        lines.append(f"| {model} | {c['reports']} | {c['within']} | {c['inaccurate']} | {c['cited']} | {c['replaced']} |")
    lines += [
        "",
        "## Endings, in runs",
        "",
        "Every attempt, an unfinished one set aside when its run was tried again included (`prereg.paid_grades`).",
        "",
        "| model | tool version | " + " | ".join(prereg.ENDINGS) + " |",
        "|---|---|" + "---:|" * len(prereg.ENDINGS),
    ]
    for model, r in every:
        for v in VARIANTS:
            lines.append(f"| {model} | {v} | " + " | ".join(str(r.endings[v][e]) for e in prereg.ENDINGS) + " |")
    lines += [
        "",
        "## Spending",
        "",
        "Figures that are never added together, for each stage. Priced from usage: each call whose response reported usage, "
        "at its model's list prices, from the usage its journal keeps (`runner.settled`). Reserved without usage: calls "
        "charged without usage, a hold closed at its whole amount or never closed; these are reservations, not measured "
        "spending. The owner's cap is the most the owner approved for the batch's journal to have committed by the end of "
        "the stage, and the stage ran under it; the credit is what the owner's Console reading before the stage showed, "
        "which had to cover it (the stage's latest admitted start in its `stages.jsonl`). The Console fall is how far the "
        "credit fell from the reading before the stage to the batch's next reading (`runs/models/CONSOLE.md`); it covers "
        "everything billed to the credit in that time. Registered caps: "
        + "; ".join(f"{MODELS[m].name} ${CAPS[m]:.2f}, its pilot at most ${PILOT_CAPS[m]:.2f}" for m in FAMILY)
        + f". Prices checked on {PRICES_CHECKED} at <{PRICES_URL}>: "
        + "; ".join(f"{m.name}, {rates(m)}" for m in MODELS.values())
        + ". Retries count as calls.",
        "",
    ]
    if order_file().exists():
        lines += [
            "The Haiku pilot preceded the switch to the Python comparison. Its Console fall is omitted because later work can intervene.",
            "",
        ]
    lines += [
        "| model | stage | calls | priced from usage $ | calls without usage | reserved without usage $ | owner's cap $ | credit $ "
        "| Console fall $ |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for model, r in every:
        for name, s in (("pilot", r.pilot), ("main", r.main)):
            starts = [x for x in stage_records(model) if x["stage"] == name] if model in CAPS else []
            cap, credit = (f"{starts[-1]['cap']:.2f}", f"{starts[-1]['credit']:.2f}") if starts else ("", "")
            fall = _money(console_fall(model, name, readings)) if model in CAPS else ""
            spent = f"{s.calls} | {s.usage_total:.4f} | {s.unpriced} | {s.reserved_total:.4f}"
            lines.append(f"| {model} | {name} | {spent} | {cap} | {credit} | {fall} |")
    lines += [
        "",
        "Each main run's cost priced from usage, every attempt included:",
        "",
        "| model | main runs | mean $ | median $ | max $ |",
        "|---|---:|---:|---:|---:|",
    ]
    for model, r in every:
        c = r.main.per_run()
        cells = [len(c), f"{statistics.fmean(c):.4f}", f"{statistics.median(c):.4f}", f"{max(c):.4f}"] if c else [0, "", "", ""]
        lines.append("| " + " | ".join(str(x) for x in [model, *cells]) + " |")
    for model in FAMILY:
        if not studies[model]:
            continue
        lines += [
            "",
            f"## {MODELS[model].name} on the study's own question, counts only",
            "",
            "Self-reporting tools against plain tools for this model. The study's test answers this question for Opus 5.5 "
            "alone; here the runs are counted and never tested, so no p and no verdict appear, finished batch or not. Each "
            "run's calls are shown in the two parts the Spending section keeps apart.",
            "",
            *studies[model],
        ]
    return "\n".join(lines) + "\n"


# --- the figure -----------------------------------------------------------------------------------------------

X_LABEL, X_BAR, W_BAR, BAR = 40, 280, 440, 14
WIDTH = 880  # the figure's width in px, which front_page._svg takes as its first argument
HEADINGS = {
    OPUS: "Claude Opus 5.5, the study's record, medium effort",
    SONNET.id: "Claude Sonnet 5.5, high effort",
    HAIKU.id: "Claude Haiku 5.5, medium effort",
}
TOOLS = {"plain": "Plain tools", "self_reporting": "Self-reporting tools"}


def _meter(y: float, count: int, whole: int, c: dict[str, str]) -> list[str]:
    """A count against its whole: the fill on a lighter track of the same hue, the count at the end."""
    out = [f'<rect x="{X_BAR}" y="{y - 8:g}" width="{W_BAR}" height="{BAR}" rx="4" fill="{c["track"]}"/>']
    if count:
        out.append(f'<rect x="{X_BAR}" y="{y - 8:g}" width="{W_BAR * count / whole:.1f}" height="{BAR}" rx="4" fill="{c["accent"]}"/>')
    return [*out, _text(X_BAR + W_BAR + 14, y + 4, f"{count} of {whole}", size=13)]


def _bar(y: float, width: float, c: dict[str, str]) -> str:
    """A bar from the baseline: square there, its data end rounded by 4px."""
    r, top, end = min(4.0, width / 2), y - 8, X_BAR + width
    return (
        f'<path d="M{X_BAR} {top:g} H{end - r:.1f} Q{end:.1f} {top:g} {end:.1f} {top + r:g} V{top + BAR - r:g} '
        f'Q{end:.1f} {top + BAR:g} {end - r:.1f} {top + BAR:g} H{X_BAR} Z" fill="{c["accent"]}"/>'
    )


def _missing(unfinished: int, not_run: int) -> str:
    parts = [f"{unfinished} unfinished"] if unfinished else []
    parts += [f"{not_run} not run yet"] if not_run else []
    return " and ".join(parts) + ": not graded, and never counted as failures"


def figure(opus: Runs, runs: dict[str, Runs], results: dict[str, dict[str, Any]], dark: bool = False) -> str:
    """Runs that passed every applicable check, by model and tool version, out of 80 each, and each model's mean cost per
    main run priced from usage: the Opus 5.5 record first, then Sonnet 5.5 and Haiku 5.5."""
    c = DARK if dark else LIGHT
    whole = len(harness.load_cases()) * prereg.REPEATS
    groups: list[tuple[str, Runs | None]] = [(OPUS, opus), *((m, runs[m] if runs[m].state != "waiting" else None) for m in SHOWN)]
    title = "Sonnet 5.5 and Haiku 5.5 on the study's runs, against the Opus 5.5 record"
    first, second = thresholds()
    waiting_on = blocking({m: runs[m].state for m in FAMILY})
    notes = [
        *(f"{_verdict(m, r, waiting_on)}." for m, r in results.items()),
        f"Paired by instance with the Opus record. Holm across the two models, once both batches are finished or stopped: "
        f"a difference needs {first} instances short of Opus, none ahead, for the smaller p, and {second} for the other.",
    ]
    body = [_text(24, 40, title, size=16, weight="bold")]
    y = 64.0
    for line in (wrapped for note in notes for wrapped in textwrap.wrap(note, 112)):
        body.append(_text(24, y, line, size=13, fill=c["ink2"]))
        y += 18
    y += 22
    body.append(_text(24, y, f"Runs that passed every applicable check, out of {whole} per tool version", size=13, weight="bold"))
    y += 32
    for model, r in groups:
        body.append(_text(24, y, HEADINGS[model], size=13, weight="600"))
        y += 26
        if r is None:
            body.append(_text(X_LABEL, y + 4, "No main runs yet", size=13, fill=c["ink2"]))
            y += 30
        else:
            for v in VARIANTS:
                body.append(_text(X_LABEL, y + 4, TOOLS[v], size=13))
                body += _meter(y, r.passed[v], whole, c)
                if r.graded[v] < whole:
                    missing = _missing(r.unfinished[v], whole - r.graded[v] - r.unfinished[v])
                    body.append(_text(X_BAR, y + 25, missing, size=12, fill=c["ink2"]))
                    y += 18
                y += 30
        y += 6
    y += 16
    means = {m: statistics.fmean(r.main.per_run()) for m, r in groups if r is not None and r.main.per_run()}
    reserved = {m: r.main.reserved_total for m, r in groups if r is not None and r.main.reserved_total > 0}
    body.append(_text(24, y, "Cost per main run, the mean, priced from usage, in dollars", size=13, weight="bold"))
    priced_note = "Each call at its model's list prices, from the usage its response reported; a run's retries included"
    body.append(_text(24, y + 20, priced_note, size=12, fill=c["ink2"]))
    y += 52
    top = y - 14
    longest = max(means.values(), default=0.0) or 1.0
    for model, _ in groups:
        body.append(_text(X_LABEL, y + 4, SHORT[model], size=13))
        if model in means:
            width = W_BAR * means[model] / longest
            body.append(_bar(y, width, c))
            extra = f", and ${reserved[model]:.4f} reserved without usage" if model in reserved else ""
            body.append(_text(X_BAR + width + 10, y + 4, f"${means[model]:.4f}{extra}", size=13))
        else:
            body.append(_text(X_BAR + 10, y + 4, "No main run costed yet", size=13, fill=c["ink2"]))
        y += 30
    body.append(f'<path d="M{X_BAR - 0.5:g} {top:g} V{y - 16:g}" stroke="{c["axis"]}"/>')
    source = "Data: runs/main/ and runs/journal.jsonl for Opus 5.5, runs/models/<model id>/ for the others. Drawn by followup/models.py."
    body.append(_text(24, y + 10, source, size=11.5, fill=c["ink2"]))
    desc = notes[:]
    for model, r in groups:
        if r is None:
            desc.append(f"{SHORT[model]}: no main runs yet.")
            continue
        counts = ", ".join(f"{TOOLS[v].lower()} {r.passed[v]} of {whole}" for v in VARIANTS)
        cost = f"; mean cost per main run, priced from usage, ${means[model]:.4f}" if model in means else ""
        desc.append(f"{SHORT[model]}: runs that passed, {counts}{cost}.")
    return _svg(WIDTH, y + 34, title, " ".join(desc), c, body)


# --- the command line -----------------------------------------------------------------------------------------


def report(check: bool = False, out: Path | None = None) -> int:
    """Write (or, with check, compare) the report and its two figures in followup/, once the registered code and every
    batch's records check; with no stage of either model's batch started, say so and exit 0, writing nothing."""
    out = HERE if out is None else out
    problems = problems_before_report()
    if problems:
        print("Nothing graded: " + "; ".join(problems))
        return 1
    files = build()
    if files is None:
        stale = [name for name in FILES if (out / name).exists()]
        if stale:
            print(f"No stage has started under {MODELS_ROOT}, but {', '.join(stale)} exist in {out}: delete them, or restore the runs")
            return 1
        print(f"No stage has started yet under {MODELS_ROOT} for {' or '.join(MODELS)}: nothing to grade or compare.")
        return 0
    if check:
        changed = [name for name, text in files.items() if not (out / name).is_file() or (out / name).read_text() != text]
        print(f"Changed or missing: {', '.join(changed)}" if changed else f"{len(files)} files match")
        return 1 if changed else 0
    for name, text in files.items():
        harness.write_atomic(out / name, text)
    print(f"wrote {', '.join(str(out / name) for name in files)}")
    return 0


def next_stage(key: str) -> str:
    """The batch's pilot until each pilot run has a graded ending, then its main runs."""
    root = batch_folder(key)
    return "main" if all(graded(root, run) for run, _, _ in plan_of(key, "pilot")) else "pilot"


def status() -> list[str]:
    """Each batch's state, what is wrong with its records, and what its next stage waits for: everything but the cap,
    which the owner gives when the stage is run."""
    lines = []
    readings, bad = console()
    for key in execution_order():
        try:
            s, problems, pending = state(key), validate(key), interrupted(key)
            stage_name = next_stage(key)
            why = gate(key, stage_name)
            done = sum(graded(batch_folder(key), run) for run, _, _ in plan_of(key, "main"))
        except (ValueError, TornRecord) as exc:
            lines.append(f"{key}: {exc}")
            continue
        lines.append(f"{key}: {s}, {done} of {len(plan_of(key, 'main'))} main runs with a graded ending")
        lines += [f"  record: {p}" for p in problems]
        lines += [f"  {p}: its stage, run again, records it as unfinished" for p in pending]
        lines.append(f"  next stage, {stage_name}: {'may start' if why is None else 'waits: ' + why}")
    lines.append(f"Console readings: {', '.join(readings) or 'none'}{'; ' + '; '.join(bad) if bad else ''}")
    return lines


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m followup.models", description="Cheaper models on the study's runs")
    parser.add_argument("command", choices=["replay", "preflight", "pilot", "main", "status", "report", "register", "python-first"])
    parser.add_argument("--model", choices=list(MODELS), help="replay, preflight, pilot and main")
    parser.add_argument(
        "--cap",
        type=float,
        help="pilot and main: the owner's cap, the most, in dollars, the model's journal may have committed by the stage's "
        "end: at most its registered cap, and for a pilot its registered pilot cap. The stage runs under it only if the "
        "owner's Console reading before it covers it, and is refused otherwise",
    )
    parser.add_argument("--check", action="store_true", help="report: compare with the files in followup/, writing nothing")
    parser.add_argument("--select", action="store_true", help="python-first: record the alternative execution order. No model call.")
    args = parser.parse_args(argv)
    if args.select and args.command != "python-first":
        parser.error("--select goes with python-first")
    if args.check and args.command != "report":
        parser.error("--check goes with report")
    if args.cap is not None and args.command not in ("pilot", "main"):
        parser.error("--cap goes with pilot and main")
    if args.model is not None and args.command in ("status", "report", "register", "python-first"):
        parser.error(f"{args.command} takes no --model")
    if args.command == "report":
        return report(args.check)
    if args.command == "status":
        print("\n".join(status()))
        return 0
    if args.command == "python-first":
        try:
            print(choose_python_first(select=args.select))
        except (OSError, ValueError, KeyError, TypeError, AttributeError, RuntimeError) as exc:
            print(f"Cannot select Python first. {exc}")
            return 2
        return 0
    if args.command == "register":
        print(register())
        return 0
    if args.model is None:
        parser.error(f"{args.command} needs --model")
    if args.command == "replay":
        lines, problems = replay(args.model)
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
    if args.command == "preflight":
        ok, line = preflight(args.model, client)
        print(line)
        return 0 if ok else 1
    assert cap is not None  # parser.error above
    try:
        lines = stage(args.command, args.model, cap, client)
    except (runner.Busy, TornRecord, ValueError) as exc:  # a second runner, a torn record, a cap that is not a number
        print(f"{args.command} not run: {exc}")
        return 2
    print("\n".join(lines))
    return 1 if any(line.startswith((f"{args.command} runs not started", f"{args.command} stopped")) for line in lines) else 0


if __name__ == "__main__":
    raise SystemExit(main())
