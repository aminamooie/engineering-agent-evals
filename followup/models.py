"""Claude Haiku 5.5 and Claude Sonnet 5.5 on the study's 160 runs, each compared with the Opus 5.5 record.

    python -m followup.models replay --model M          $0: every scripted transcript through the runner with M's
                                                        settings on a fake Messages API, as `runner replay` does
    python -m followup.models preflight --model M       free calls only: models.retrieve, and count_tokens on the
                                                        first request with M's settings
    python -m followup.models pilot --model M --cap D   paid: the four pilot runs, into runs/models/M/
    python -m followup.models main --model M --cap D    paid: the 160 main runs, once runner.fits admits them
    python -m followup.models report [--check]          grade both models' main runs, compare each with the Opus
                                                        record, and write models.md and its figure, light and dark

Written and tested against fake transports only. The design was fixed before any data and sits outside the original
registration: the Opus record, its rules and its grades are untouched.

Each model runs at its own default effort, sent explicitly as the Opus study sent Opus's: medium for Haiku 5.5, high
for Sonnet 5.5. Everything else is the Opus study's: instructions, task and tools, adaptive thinking, max_tokens, the
turn limit, the attempts, the count margin, the geography rule, no fallbacks, the instances, both tool versions, two
repeats and the run order. Each model's runs go to runs/models/<model id>/, with its own journal, lock and cap.

The frozen runner (src/engevals/runner.py) is not edited. For the length of one stage, swap(model) sets runner.MODEL,
runner.EFFORT and runner.PRICE to the model's and, for Haiku, replaces runner.cost and runner.worst_case with versions
that choose each request's price tier; it restores all five on exit, error or not.

What the runner reads, and when, from its source. request, ask, cost, worst_case, save, ScriptedModel, tool_use_stream
and replay_one look these names up when they are called, so the swap reaches them. So do settled, journal_charges,
journal_run_cost, the Ledger's checks, pilot_cost and fits, and prereg.stage_report, whose note names runner.MODEL: a
model's journal is priced, and its pilot report rendered and compared, only inside that model's swap. Three things are
fixed when the runner is imported. INSTRUCTIONS and TOOLS no model setting changes. run_stage's default root is runs/,
the Opus record, bound when the function was defined, so setting runner.RUNS would not move it: every stage here
passes runs/models/<model id>/ explicitly, and nothing here calls runner.main, whose stages use that default.
"""

from __future__ import annotations

import argparse
import contextlib
import itertools
import math
import statistics
import textwrap
import time
from collections import Counter
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import anthropic

from engevals import grading, harness, prereg, runner
from engevals.harness import TornRecord
from engevals.tools import VARIANTS

from .front_page import DARK, LIGHT, _svg, _text

HERE = Path(__file__).resolve().parent
MODELS_ROOT = harness.ROOT / "runs" / "models"  # one folder per model; the study's own record in runs/ is only read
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
MODELS = {m.id: m for m in (HAIKU, SONNET)}  # in run order: Haiku's main runs come first
SHOWN = (SONNET.id, HAIKU.id)  # the order the report and the figure show them in, after the Opus record
SHORT = {OPUS: "Opus 5.5", SONNET.id: "Sonnet 5.5", HAIKU.id: "Haiku 5.5"}
SWAPPED = ("MODEL", "EFFORT", "PRICE", "cost", "worst_case")
FROZEN: dict[str, Any] = {name: getattr(runner, name) for name in SWAPPED}  # the registered Opus settings


def _model(model: str) -> Model:
    if model not in MODELS:
        raise ValueError(f"unknown model {model!r}: the models are {', '.join(MODELS)}")
    return MODELS[model]


def folder(model: str) -> Path:
    """runs/models/<model id>/: the model's journal, its lock, its transcripts and its pilot reports."""
    return MODELS_ROOT / _model(model).id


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


@contextlib.contextmanager
def swap(model: str) -> Iterator[Model]:
    """For the length of the block, the frozen runner runs with the model's settings: runner.MODEL, runner.EFFORT and
    runner.PRICE, and for Haiku its tier-aware cost and worst_case. All five are restored on exit, error or not. One
    model at a time: a swap starts only from the registered Opus settings."""
    m = _model(model)
    if FROZEN["MODEL"] != OPUS or any(getattr(runner, name) != FROZEN[name] for name in SWAPPED):
        raise RuntimeError("the runner is not at its registered Opus settings: one model's settings at a time")
    settings: dict[str, Any] = {"MODEL": m.id, "EFFORT": m.effort, "PRICE": dict(m.price)}
    if m.over is not None:
        settings |= {"cost": haiku_cost, "worst_case": haiku_worst_case}
    try:
        for name, value in settings.items():
            setattr(runner, name, value)
        yield m
    finally:
        for name in SWAPPED:
            setattr(runner, name, FROZEN[name])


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


def _waiting(m: Model) -> str | None:
    """Why m's main runs must wait for an earlier model's (Haiku's come first), or None."""
    runs = runner.plan(harness.load_cases(), "main")
    for earlier in itertools.takewhile(lambda e: e != m.id, MODELS):
        done = sum(runner.finished(folder(earlier), run) for run, _, _ in runs)
        if done < len(runs):
            return (
                f"{earlier}'s main runs come first, and {done} of its {len(runs)} have finished: finish them, or decide by a "
                "dated amendment"
            )
    return None


def stage(name: str, model: str, cap: float, client: anthropic.Anthropic, sleep: Callable[[float], None] = time.sleep) -> list[str]:
    """One paid stage of one model: runner.run_stage with the model's settings swapped in, into runs/models/<model id>/.
    A cap above the model's registered one is refused, and Sonnet's main runs wait until all of Haiku's have finished."""
    m = _model(model)
    if name not in ("pilot", "main"):
        raise ValueError(f"a stage is pilot or main, not {name!r}")
    if not (math.isfinite(cap) and 0 < cap <= m.cap):
        return [f"{name} runs not started: {m.id}'s cap must be above $0 and at most its registered ${m.cap:.2f}, not {cap!r}"]
    if name == "main" and (why := _waiting(m)):
        return [f"main runs not started: {why}"]
    root = folder(m.id)
    with swap(m.id):
        lines = runner.run_stage(name, cap, client, root, sleep)
    if any("python -m engevals.prereg pilot renders it" in line for line in lines):  # that command renders runs/PILOT.md
        lines.append(
            f"For {m.id}, `python -m followup.models pilot --model {m.id} --cap D` renders {root / 'PILOT.md'} again; once "
            "the four pilot runs have finished it makes no model call."
        )
    return lines


# --- the report -----------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Runs:
    """One model's main runs, as its transcripts and its journal record them."""

    model: str
    pooled: Pooled  # an instance only when all its runs graded (prereg.paid_grades), both tool versions together
    endings: dict[str, Counter[str]]  # tool version -> ending -> runs, every attempt, set-aside ones included
    passed: Counter[str]  # tool version -> graded runs that pass every applicable check
    graded: Counter[str]  # tool version -> runs with a graded ending
    unfinished: Counter[str]  # tool version -> runs whose latest attempt ended unfinished
    costs: tuple[float, ...]  # each main run's cost, every attempt included
    pilot: float  # the pilot's cost


def collect(model: str, root: Path) -> Runs:
    """A model's main runs: grades by prereg.paid_grades, costs by runner.journal_run_cost. Runs inside the model's swap
    (the Opus record outside any), so each call is settled at its own model's prices. Reads only: no Ledger is opened."""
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
    journal = root / "journal.jsonl"
    rows = runner.journal_rows(journal) if journal.exists() else []
    held = sorted({r["run"] for r in rows if r["event"] == "hold"})
    costs = tuple(runner.journal_run_cost(rows, run) for run in held if run.startswith("main/"))
    pilot = sum(runner.journal_run_cost(rows, run) for run in held if run.startswith("pilot/"))
    return Runs(model, pooled, endings, passed, graded, unfinished, costs, pilot)


def fewest_short(alpha: float) -> int:
    """The fewest instances short of the Opus record, with none ahead, at which the exact sign test reaches alpha."""
    return next(k for k in itertools.count(1) if prereg.sign_test(0, k) <= alpha)


def thresholds() -> tuple[int, int]:
    """Holm across the two models: the smaller p must reach ALPHA / 2, and then the larger ALPHA."""
    return fewest_short(prereg.ALPHA / len(MODELS)), fewest_short(prereg.ALPHA)


def compare(opus: Pooled, pooled: dict[str, Pooled], instances: int) -> dict[str, dict[str, Any]]:
    """Each model against the Opus record, paired by instance (prereg.compare: `wins` where the model scores higher,
    `losses` where it falls short), with Holm's adjustment across the two models (prereg.holm) once both have been
    compared; until then `holm` is None and nothing is claimed. An instance a model has not finished is left out."""
    out = {}
    for model, grades in pooled.items():
        result = prereg.compare({OPUS: opus, model: grades}, OPUS, model)
        result["ties"] = result["paired"] - result["wins"] - result["losses"]
        result["left_out"] = instances - result["paired"]
        out[model] = result
    adjusted = prereg.holm({m: r["p"] for m, r in out.items()}) if set(out) == set(MODELS) else {}
    for model, result in out.items():
        result["holm"] = adjusted.get(model)
        result["claim"] = result["holm"] is not None and result["holm"] <= prereg.ALPHA
    return out


def build(opus_root: Path | None = None) -> dict[str, str] | None:
    """The report and its figure, file name to text, or None while no model has a main run."""
    present = [m for m in SHOWN if any((folder(m) / "main").glob("*/*.jsonl")) or any((folder(m) / "main").glob("*/unfinished/*.jsonl"))]
    if not present:
        return None
    opus = collect(OPUS, runner.RUNS if opus_root is None else opus_root)
    runs, studies = {}, {}
    for model in present:
        with swap(model):
            runs[model] = collect(model, folder(model))
            studies[model] = prereg.stage_report(folder(model), "main")
    results = compare(opus.pooled, {m: r.pooled for m, r in runs.items()}, len(harness.load_cases()))
    return {
        "models.md": document(opus, runs, results, studies),
        "models.svg": figure(opus, runs, results),
        "models-dark.svg": figure(opus, runs, results, dark=True),
    }


def _p(x: float | None) -> str:
    return "pending" if x is None else f"{x:.3g}"


def _verdict(model: str, r: dict[str, Any]) -> str:
    """One model's primary result in a sentence, without its full stop."""
    ahead = f"is ahead on {r['wins']} and " if r["wins"] else ""
    head = f"{SHORT[model]} {ahead}falls short on {r['losses']} of {r['paired']} paired instances"
    if r["holm"] is None:
        return f"{head} (p = {r['p']:.3g}): Holm across both models waits for the other model's runs"
    if r["claim"]:
        return f"{head} (Holm p = {r['holm']:.3g}, at most {prereg.ALPHA}): it differs from Opus 5.5"
    return f"{head} (Holm p = {r['holm']:.3g}, above {prereg.ALPHA}): no difference is claimed"


def document(opus: Runs, runs: dict[str, Runs], results: dict[str, dict[str, Any]], studies: dict[str, list[str]]) -> str:
    instances = len(harness.load_cases())
    whole = instances * prereg.REPEATS
    first, second = thresholds()
    every = [(OPUS, opus), *((m, runs[m]) for m in SHOWN if m in runs)]
    lines = [
        "# Cheaper models on the study's 160 runs",
        "",
        "Claude Sonnet 5.5 and Claude Haiku 5.5 on the study's main runs: 40 instances, both tool versions and two repeats, "
        "in the study's order, with its instructions, tools, limits and graders, each model at its own default effort, sent "
        "explicitly. The design, the comparison and its thresholds were registered before any data, outside "
        "the original registration (`prereg/AMENDMENTS.md`); the Opus 5.5 record, its rules and its grades are untouched. "
        "Rendered by `python -m followup.models report` from the transcripts and journals under `runs/models/` and the Opus "
        "5.5 record in `runs/`. Counts are runs or instances, never percentages.",
        "",
        f"| model | effort | tool version | passed | failed | unfinished | not run, of {whole} |",
        "|---|---|---|---:|---:|---:|---:|",
    ]
    for model, r in every:
        effort = MODELS[model].effort if model in MODELS else FROZEN["EFFORT"]
        for v in VARIANTS:
            missing = whole - r.graded[v] - r.unfinished[v]
            lines.append(f"| {model} | {effort} | {v} | {r.passed[v]} | {r.graded[v] - r.passed[v]} | {r.unfinished[v]} | {missing} |")
    absent = [m for m in SHOWN if m not in runs]
    if absent:
        lines += ["", f"No main runs yet: {', '.join(absent)}."]
    lines += [
        "",
        "## Primary: each model against the Opus 5.5 record",
        "",
        f"An instance's score is the number of its {2 * prereg.REPEATS} runs, both tool versions and two repeats, that pass "
        "every applicable check. Paired by instance: an instance enters a model's comparison only when all its runs graded, "
        "and an instance left out is counted. A run stopped by the spending cap is unfinished, never a failure. The exact "
        "two-sided sign test (`prereg.sign_test`), Holm-adjusted across the two models (`prereg.holm`): a model differs "
        f"from Opus only where its adjusted p is at most {prereg.ALPHA}. With Opus at 4 of 4 a model can only tie or fall "
        f"short, so Holm's first step, p <= {prereg.ALPHA / len(MODELS):g} for the smaller p, takes {first} instances short "
        f"and none ahead, and its second, p <= {prereg.ALPHA:g} for the other, takes {second}.",
        "",
        "| model | paired | left out | ahead of Opus | short of Opus | tie | p | Holm p | differs from Opus |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for model, r in results.items():
        claim = "pending" if r["holm"] is None else "yes" if r["claim"] else "no"
        row = [model, r["paired"], r["left_out"], r["wins"], r["losses"], r["ties"], _p(r["p"]), _p(r["holm"]), claim]
        lines.append("| " + " | ".join(str(x) for x in row) + " |")
    lines += ["", *(f"{_verdict(m, r)}." for m, r in results.items())]
    lines += [
        "",
        "## Per check, against the Opus 5.5 record (descriptive)",
        "",
        "For each check, the paired instances where the model fails it less often than Opus, and the reverse, with the "
        "sign test's raw p, not adjusted. No claim rests on these.",
        "",
        "| check | " + " | ".join(f"{SHORT[m]} fails less | Opus fails less | p" for m in results) + " |",
        "|---|" + "---:|---:|---:|" * len(results),
    ]
    for check in grading.CHECKS:
        cells = [f"{r['per_check'][check][0]} | {r['per_check'][check][1]} | {r['raw'][check]:.3g}" for r in results.values()]
        lines.append(f"| {check} | " + " | ".join(cells) + " |")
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
        "## Cost per main run",
        "",
        "A run's cost is every call it made, each attempt included, settled from the usage its model's journal keeps, at "
        f"that model's list prices (`runner.journal_run_cost`). Prices checked on {PRICES_CHECKED} at <{PRICES_URL}>: "
        + "; ".join(f"{m.name}, {rates(m)}" for m in MODELS.values())
        + ". The pilot stays out of the comparison.",
        "",
        "| model | main runs costed | total $ | mean $ | median $ | max $ | pilot $ |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for model, r in every:
        c = r.costs
        if c:
            cells = [len(c), f"{sum(c):.4f}", f"{statistics.fmean(c):.4f}", f"{statistics.median(c):.4f}", f"{max(c):.4f}"]
        else:
            cells = [0, "", "", "", ""]
        lines.append("| " + " | ".join(str(x) for x in [model, *cells, f"{r.pilot:.4f}"]) + " |")
    for model in results:
        lines += [
            "",
            f"## {MODELS[model].name} on the study's own question",
            "",
            "Self-reporting tools against plain tools for this model, rendered by `prereg.stage_report` as `FINDINGS.md` "
            "renders it for Opus 5.5; descriptive here, outside the registration. Each run's cost is settled at this model's "
            "prices.",
            "",
            *("#" + line if line.startswith("## ") else line for line in studies[model]),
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
    main run: the Opus 5.5 record first, then Sonnet 5.5 and Haiku 5.5."""
    c = DARK if dark else LIGHT
    whole = len(harness.load_cases()) * prereg.REPEATS
    groups: list[tuple[str, Runs | None]] = [(OPUS, opus), *((m, runs.get(m)) for m in SHOWN)]
    title = "Sonnet 5.5 and Haiku 5.5 on the study's runs, against the Opus 5.5 record"
    first, second = thresholds()
    notes = [
        *(f"{_verdict(m, r)}." for m, r in results.items()),
        f"Paired by instance with the Opus record. Holm across the two models: a difference needs {first} instances short "
        f"of Opus, none ahead, for the smaller p, and {second} for the other.",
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
    means = {m: statistics.fmean(r.costs) for m, r in groups if r is not None and r.costs}
    body.append(_text(24, y, "Cost per main run, the mean, in dollars", size=13, weight="bold"))
    settled = "Every call settled from its model's journal at list prices, a run's retries included"
    body.append(_text(24, y + 20, settled, size=12, fill=c["ink2"]))
    y += 52
    top = y - 14
    longest = max(means.values(), default=0.0) or 1.0
    for model, _ in groups:
        body.append(_text(X_LABEL, y + 4, SHORT[model], size=13))
        if model in means:
            width = W_BAR * means[model] / longest
            body.append(_bar(y, width, c))
            body.append(_text(X_BAR + width + 10, y + 4, f"${means[model]:.4f}", size=13))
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
        cost = f"; mean cost per main run ${means[model]:.4f}" if model in means else ""
        desc.append(f"{SHORT[model]}: runs that passed, {counts}{cost}.")
    return _svg(WIDTH, y + 34, title, " ".join(desc), c, body)


# --- the command line -----------------------------------------------------------------------------------------


def report(check: bool = False, out: Path | None = None) -> int:
    """Write (or, with check, compare) the report and its two figures in followup/; with no main runs yet, say so and
    exit 0, writing nothing."""
    out = HERE if out is None else out
    files = build()
    if files is None:
        stale = [name for name in FILES if (out / name).exists()]
        if stale:
            print(f"No main runs under {MODELS_ROOT}, but {', '.join(stale)} exist in {out}: delete them, or restore the runs")
            return 1
        print(f"No main runs yet under {MODELS_ROOT} for {' or '.join(MODELS)}: nothing to grade or compare.")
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
    parser = argparse.ArgumentParser(prog="python -m followup.models", description="Cheaper models on the study's runs")
    parser.add_argument("command", choices=["replay", "preflight", "pilot", "main", "report"])
    parser.add_argument("--model", choices=list(MODELS), help="every command but report")
    parser.add_argument("--cap", type=float, help="pilot and main: total dollars the model's journal may commit")
    parser.add_argument("--check", action="store_true", help="report: compare with the files in followup/, writing nothing")
    args = parser.parse_args(argv)
    if args.check and args.command != "report":
        parser.error("--check goes with report")
    if args.cap is not None and args.command not in ("pilot", "main"):
        parser.error("--cap goes with pilot and main")
    if args.command == "report":
        return report(args.check)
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
