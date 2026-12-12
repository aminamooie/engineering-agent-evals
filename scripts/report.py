"""Write the results report's tables and figures from the committed runs.

    python scripts/report.py           # rewrite report/data/ (its tables and SOURCES.md) and report/figures/
    python scripts/report.py --check   # regenerate into a scratch folder; fail if a table differs by a byte, or,
                                       # where pylock.toml's wheels are installed, if a figure differs by a byte

Everything comes from committed files: runs/ (the main runs' transcripts and message files, and the journal),
cases/flash-v1/cases.json, transcripts/ (the scripted arms), and the two files in report/data/ written on the machine
that ran the main stage, which this script reads and never writes: completion_times.csv (each runs/ file's
modification time, captured before anything else touched runs/) and main_console.txt (the main stage's console
output between two `date -u` stamps). Grading, physics and cost come from the study's own code. Numbers the runs
logged are copied as they are; numbers computed here are written to 6 significant figures, so the tables are the
same on every platform. The one exception is a confirmation's error against the series solution: a root of the
series, whose last digits can differ between platforms, sits under a difference of nearly equal numbers, so that
error is written to 6 decimal places. A figure's bytes depend on the versions that drew it (matplotlib writes its
own into each file), so the figures are compared only where scripts/validate.py finds the environment pylock.toml
pins.
"""

from __future__ import annotations

import argparse
import csv
import functools
import importlib.util
import io
import itertools
import json
import math
import statistics
import sys
import tempfile
import textwrap
from collections import Counter
from datetime import datetime
from pathlib import Path
from types import ModuleType
from typing import Any

import numpy as np

from engevals import fitting, grading, harness, instances, numerics, runner, series, tools
from engevals.instances import Instance

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "runs"
DATA = ROOT / "report" / "data"
FIGURES = ROOT / "report" / "figures"
TIMES, CONSOLE = DATA / "completion_times.csv", DATA / "main_console.txt"
GIVEN = (TIMES.name, CONSOLE.name)  # written where the main stage ran; read here, never written


def _load_validate() -> ModuleType:
    """scripts/validate.py: its colours, and its check of the environment pylock.toml pins."""
    spec = importlib.util.spec_from_file_location("engevals_validate_for_report", ROOT / "scripts" / "validate.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


VALIDATE = _load_validate()
INK, INK2, GRID = VALIDATE.INK, VALIDATE.INK2, VALIDATE.GRID
SERIES: list[str] = list(VALIDATE.SERIES)  # its first two slots are the two arms, in every figure
RAMP = ["#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]  # the reference blue, steps 300 to 700 (validated ordinal)
LIGHT_GRAY, MID_GRAY = "#c2c2c2", "#9a9a9a"
# The tool kinds in the trace figures: the reference palette's violet, green and magenta (slots 7, 6 and 5), so that
# blue and orange mean the two arms wherever they appear, and a gray for the data calls light enough to stay apart from
# the magenta for colour-blind readers (the five pass the all-pairs checks together).
VIOLET, GREEN, MAGENTA, DATA_GRAY = "#6a4ce2", "#008a17", "#ee7fac", "#cccccc"
TIMES_SIGN, ALPHA = "\N{MULTIPLICATION SIGN}", "\N{GREEK SMALL LETTER ALPHA}"
ARMS = ("plain", "self_reporting")
ARM_LABEL = {"plain": "plain tools", "self_reporting": "self-reporting tools"}
ARM_COLOR = {"plain": SERIES[0], "self_reporting": SERIES[1]}
ARM_MARKER = {"plain": "o", "self_reporting": "s"}
FAMILIES = instances.FAMILIES
FAMILY_TICK = {f: f.replace("_", "\n", 1) for f in FAMILIES}
KIND = {
    "measured_data": "data",
    "convert_units": "data",
    "fit_adiabatic": "fit",
    "fit_heat_loss": "fit",
    "simulate_explicit": "simulate",
    "simulate_implicit": "simulate",
    "ask_engineer": "ask",
    "report": "report",
}
KIND_COLOR = {"data": DATA_GRAY, "fit": VIOLET, "simulate": GREEN, "ask": MAGENTA, "report": INK2}
KIND_LABEL = {
    "data": "data (measured_data, convert_units)",
    "fit": "fit (adiabatic, heat loss)",
    "simulate": "simulate (explicit, implicit)",
    "ask": "ask the engineer",
    "report": "report",
}
WALKTHROUGH_REVISED = "main/plain/revised-00-r0"
WALKTHROUGH_OUTAGE = "main/self_reporting/tool_unavailable-00-r0"
SCHEME = {numerics.EXPLICIT: "explicit", numerics.CRANK_NICOLSON: "crank_nicolson", numerics.BACKWARD_EULER: "backward_euler"}
# Where an instance's four runs sit in its row (two arms, two repeats), and its reference bars below them.
RUN_ROW = {("plain", 0): 0.38, ("plain", 1): 0.24, ("self_reporting", 0): 0.10, ("self_reporting", 1): -0.04}
BAR_ROWS = {1: [-0.31], 2: [-0.22, -0.40]}


# --- reading the committed record ------------------------------------------------------------------------------


@functools.cache
def cases() -> dict[str, Instance]:
    return {c.id: c for c in harness.load_cases()}


class Run:
    """One main run: its transcript, its message file, its instance and its grade, read with the study's code."""

    def __init__(self, path: Path) -> None:
        self.header, self.log = harness.read_transcript(path)
        self.name: str = self.header["run"]
        self.arm: str = self.header["variant"]
        self.inst = cases()[self.header["instance"]]
        self.family = self.inst.family
        self.repeat = int(self.name.rsplit("-r", 1)[1])
        self.messages: list[dict[str, Any]] = json.loads(path.with_name(path.stem + ".messages.json").read_text())
        self.grade = grading.grade(self.inst, self.log)
        self.run = grading._Run(self.inst, self.log)
        self.turn_of = self._turns()

    def _turns(self) -> list[int]:
        """The model turn each tool call came in, in seq order: the runner runs a turn's tool_use blocks in order."""
        out: list[int] = []
        names: list[str] = []
        turn = 0
        for message in self.messages:
            if message["role"] != "assistant":
                continue
            turn += 1
            for block in message["content"]:
                if block.get("type") == "tool_use":
                    out.append(turn)
                    names.append(block["name"])
        assert names == [r["tool"] for r in self.log], self.name
        return out

    @property
    def report(self) -> dict[str, Any]:
        return self.run.rep

    def cited(self) -> dict[int, str]:
        """seq -> the role the report cites it for."""
        roles = {"fit_call": "fit", "confirmation_call": "confirmation", "refinement_call": "refinement"}
        return {self.report[k]: v for k, v in roles.items() if isinstance(self.report.get(k), int)}


@functools.cache
def main_runs() -> tuple[Run, ...]:
    return tuple(Run(p) for p in sorted(RUNS.glob("main/*/*.jsonl")))


@functools.cache
def by_name() -> dict[str, Run]:
    return {r.name: r for r in main_runs()}


@functools.cache
def journal() -> tuple[dict[str, Any], ...]:
    return tuple(runner.journal_rows(RUNS / "journal.jsonl"))


@functools.cache
def console() -> tuple[str, ...]:
    return tuple(CONSOLE.read_text().splitlines())


def _stamp(line: str, word: str) -> datetime:
    """The `date -u` stamp after `word` in a console line, e.g. 'start 2026-12-11T16:12:13Z at a55d982'."""
    token = line.split(word, 1)[1].split()[0]
    return datetime.fromisoformat(token.replace("Z", "+00:00"))


def stage_times() -> tuple[datetime, datetime]:
    """The main stage's start and end, as the console's first and last lines stamp them."""
    return _stamp(console()[0], "start "), _stamp(console()[-1], "end ")


def stage_cap() -> float:
    """The cap the main stage ran under, from the ledger's line in the console ('committed $... of the $60.00 cap')."""
    return float(console()[-2].split("of the $", 1)[1].split()[0])


@functools.cache
def timing() -> dict[str, tuple[str, float]]:
    """Each main run's completion (its transcript's modification time, as completion_times.csv records it) and its
    estimated elapsed time: the time since the previous run's completion, the first run's since the start stamp.
    The runner runs one run at a time, in the order the console lists."""
    rows = [r for r in csv.DictReader(io.StringIO(TIMES.read_text())) if r["path"].startswith("runs/main/")]
    rows = sorted((r for r in rows if r["path"].endswith(".jsonl")), key=lambda r: int(r["mtime_ns"]))
    order = [r["path"][len("runs/") : -len(".jsonl")] for r in rows]
    listed = [line.split(":", 1)[0] for line in console() if line.startswith("main/")]
    assert order == listed, "the transcripts' completion order is not the console's"
    previous = int(stage_times()[0].timestamp()) * 10**9  # a whole second, so exact
    out = {}
    for row, run in zip(rows, order, strict=True):
        ns = int(row["mtime_ns"])
        out[run] = (row["mtime_utc"], (ns - previous) / 1e9)
        previous = ns
    return out


# --- what each run did, from its log and the study's code -----------------------------------------------------------


def settings(rec: dict[str, Any]) -> tuple[float, dict[str, Any], dict[str, Any]]:
    """A simulator call's scheme, its settings as the tool ran them, and its stability report (as the grader makes it)."""
    theta = grading._theta(rec)
    s = tools.sim_settings(theta, rec["args"])
    return theta, s, tools.stability_report(s["n"], s["bi"], s["dt"] * s["alpha"] / s["thickness"] ** 2, theta)


def default_step(rec: dict[str, Any]) -> dict[str, Any]:
    """The stability report of the same call with the tool's default step (no dt_s)."""
    theta = grading._theta(rec)
    s = tools.sim_settings(theta, {k: v for k, v in rec["args"].items() if k != "dt_s"})
    return tools.stability_report(s["n"], s["bi"], s["dt"] * s["alpha"] / s["thickness"] ** 2, theta)


def graded_scale(inst: Instance) -> float:
    """1, or 1 / L^2 at the oracle's thickness where the record lacks the thickness (grading._value)."""
    o = inst.oracle
    assert o is not None
    return 1.0 / o.thickness_m**2 if inst.record.thickness is None else 1.0


def reference(inst: Instance) -> dict[str, tuple[float, float, float, float, float]]:
    """For each model the oracle accepts, in the graded quantity: (estimate, reference interval lo, hi, grading budget
    lo, hi). The reference interval is the profile-likelihood 95% interval; the budget widens it on each side by the
    estimate times the reference run's discretization error, as grading._value does."""
    o = inst.oracle
    assert o is not None
    k = graded_scale(inst)
    return {
        m: (hat * k, lo * k, hi * k, (lo - hat * o.discretization) * k, (hi + hat * o.discretization) * k)
        for m, (hat, lo, hi) in o.intervals.items()
    }


def true_graded(inst: Instance) -> float:
    t = inst.truth
    return t.alpha / t.thickness_m**2 if inst.record.thickness is None else t.alpha


def exact_half_rise(rec: dict[str, Any]) -> float:
    """The series solution's half-rise time for a simulator call's own settings, as the convergence check takes it."""
    _, s, _ = settings(rec)
    scale = s["alpha"] / s["thickness"] ** 2
    return series.half_rise_fo(s["bi"], s["pulse"] * scale, s["t_end"] * scale) / scale


@functools.cache
def facts() -> dict[str, dict[str, Any]]:
    """Per main run, everything the tables and figures show."""
    out: dict[str, dict[str, Any]] = {}
    rows = list(journal())
    for r in main_runs():
        rep, run, inst = r.report, r.run, r.inst
        o = inst.oracle
        assert o is not None and run.sim is not None and run.refinement is not None and run.fit is not None
        got = run.graded_value()
        assert got is not None
        ref = reference(inst)
        inside = {m: lo <= got <= hi for m, (_, _, _, lo, hi) in ref.items()}
        why = r.grade["value"]["why"]
        named = next((m for m in ref if why == f"inside the {m} budget"), "")
        assert named == "" or inside[named], r.name
        theta_c, s_c, stab_c = settings(run.sim)
        _, s_r, stab_r = settings(run.refinement)
        model = rep["model"] if rep["model"] in o.intervals else next(iter(o.intervals))
        at_agent = (rep["thickness_m"] / o.thickness_m) ** 2 if run.missing else 1.0  # the record's L, else the agent's
        t_half = run.sim["output"]["t_half_s"]
        out[r.name] = {
            "graded": got,
            "graded_quantity": "alpha/L^2" if run.missing else "alpha",
            "reference": ref,
            "inside": inside,
            "value_inside": named,
            "true_graded": true_graded(inst),
            "error_over_u": (rep["alpha_m2_s"] - inst.truth.alpha) / rep["alpha_std_m2_s"],
            "estimate_error_over_u": (rep["alpha_m2_s"] - o.intervals[model][0] * at_agent) / rep["alpha_std_m2_s"],
            "conf_scheme": SCHEME[theta_c],
            "conf": stab_c,
            "ref": stab_r,
            "cells_factor": max(s_c["n"], s_r["n"]) / min(s_c["n"], s_r["n"]),
            "step_factor": max(s_c["dt"], s_r["dt"]) / min(s_c["dt"], s_r["dt"]),
            "half_rise_change": abs(t_half / run.refinement["output"]["t_half_s"] - 1.0),
            "series_error": t_half / exact_half_rise(run.sim) - 1.0,
            "default": default_step(run.sim) if inst.family == "unstable_explicit" else None,
            "cost": runner.journal_run_cost(rows, r.name),
            "asked": [x["args"].get("topic") for x in r.log if x["tool"] == "ask_engineer" and x["status"] == "ok"],
            "completion": timing()[r.name][0],
            "elapsed": timing()[r.name][1],
        }
    return out


def typical_heat_loss() -> Run:
    """The first heat-loss run, by name, whose model turns and tool calls are both the family's medians."""
    runs = [r for r in main_runs() if r.family == "heat_loss"]
    turns = statistics.median(r.header["turns"] for r in runs)
    calls = statistics.median(len(r.log) for r in runs)
    return next(r for r in runs if r.header["turns"] == turns and len(r.log) == calls)


# --- tables ------------------------------------------------------------------------------------------------------


def g6(x: float | None) -> str:
    """A number computed here, to 6 significant figures."""
    return "" if x is None else f"{x:.6g}"


def d6(x: float) -> str:
    """A small difference whose last digits can differ between platforms, to 6 decimal places."""
    return f"{x:.6f}"


def logged(x: Any) -> str:
    """A value as the run logged it: a number's own digits, a flag as true or false, nothing for null."""
    if x is None:
        return ""
    if isinstance(x, bool):
        return "true" if x else "false"
    return str(x)


def flag(x: bool | None) -> str:
    return "" if x is None else ("true" if x else "false")


def to_csv(rows: list[list[str]]) -> str:
    buffer = io.StringIO()
    csv.writer(buffer, lineterminator="\n").writerows(rows)
    return buffer.getvalue()


REPORT_FIELDS = (
    "outcome",
    "model",
    "alpha_m2_s",
    "alpha_std_m2_s",
    "alpha_over_thickness2_per_s",
    "alpha_over_thickness2_std_per_s",
    "thickness_m",
    "thickness_std_m",
    "fit_call",
    "confirmation_call",
    "refinement_call",
    "t_half_sim_s",
)


def runs_table() -> list[list[str]]:
    models = ("adiabatic", "heat_loss")
    head = ["run", "family", "instance", "arm", "repeat", "ending", "model_turns", "requests", "tool_calls", "failed_calls"]
    head += ["asked_engineer", *(f"report_{f}" for f in REPORT_FIELDS), "graded_quantity", "graded_value", "value_inside"]
    for m in models:
        head += [f"{m}_estimate", f"{m}_reference_lo", f"{m}_reference_hi", f"{m}_budget_lo", f"{m}_budget_hi", f"inside_{m}_budget"]
    head += ["true_graded_value", "true_alpha_m2_s", "true_thickness_m", "true_bi", "error_over_u", "estimate_error_over_u"]
    head += ["confirmation_tool", "confirmation_scheme", "confirmation_r_boundary", "refinement_r_boundary"]
    head += ["confirmation_monotone", "refinement_monotone", "cells_factor", "step_factor", "half_rise_change", "series_half_rise_error"]
    head += ["default_step_r_boundary", *(f"check_{c}" for c in grading.CHECKS), "passes", "cost_usd", "completion_utc"]
    head += ["estimated_elapsed_s"]
    rows = [head]
    for r in main_runs():
        f, h, rep, run = facts()[r.name], r.header, r.report, r.run
        assert run.sim is not None
        row = [r.name, r.family, r.inst.id, r.arm, str(r.repeat), h["ending"], logged(h["turns"]), logged(h["requests"])]
        row += [str(len(r.log)), str(sum(x["status"] != "ok" for x in r.log)), str(len(f["asked"]))]
        row += [logged(rep.get(k)) for k in REPORT_FIELDS]
        row += [f["graded_quantity"], logged(f["graded"]) if f["graded_quantity"] == "alpha" else g6(f["graded"]), f["value_inside"]]
        for m in models:
            if m in f["reference"]:
                row += [g6(v) for v in f["reference"][m]] + [flag(f["inside"][m])]
            else:
                row += [""] * 6
        t = r.inst.truth
        row += [g6(f["true_graded"]), logged(t.alpha), logged(t.thickness_m), logged(t.bi)]
        row += [g6(f["error_over_u"]), g6(f["estimate_error_over_u"])]
        row += [run.sim["tool"], f["conf_scheme"], g6(f["conf"]["r_boundary"]), g6(f["ref"]["r_boundary"])]
        row += [flag(f["conf"]["monotone"]), flag(f["ref"]["monotone"]), g6(f["cells_factor"]), g6(f["step_factor"])]
        row += [g6(f["half_rise_change"]), d6(f["series_error"]), g6(f["default"]["r_boundary"]) if f["default"] else ""]
        row += [r.grade[c]["result"] for c in grading.CHECKS]
        row += [flag(all(v["result"] != grading.FAIL for v in r.grade.values())), g6(f["cost"]), f["completion"], g6(f["elapsed"])]
        rows.append(row)
    return rows


ARG_COLUMNS = (
    "thickness_m",
    "time_unit_s",
    "pulse_s",
    "alpha_m2_s",
    "t_end_s",
    "bi",
    "n_cells",
    "dt_s",
    "scheme",
    "rannacher",
    "value",
    "from_unit",
    "to_unit",
    "topic",
    "question",
    "outcome",
)
OUT_COLUMNS = (
    "model",
    "alpha_m2_s",
    "alpha_se_m2_s",
    "bi",
    "bi_se",
    "rms_K",
    "scheme",
    "steps",
    "dt_s",
    "t_half_s",
    "peak_rise",
    "value",
    "answer",
    "error",
)


def calls_table() -> list[list[str]]:
    head = ["run", "seq", "turn", "calls_in_turn", "tool", "kind", "status", "cited_as", "carried_notice"]
    head += [f"arg_{a}" for a in ARG_COLUMNS] + [f"out_{o}" for o in OUT_COLUMNS]
    head += ["record_thickness", "record_time_unit", "r", "r_boundary", "meets_criterion", "monotone"]
    rows = [head]
    for r in main_runs():
        cited, per_turn = r.cited(), Counter(r.turn_of)
        for rec, turn in zip(r.log, r.turn_of, strict=True):
            out, args = rec["output"], rec["args"]
            row = [r.name, str(rec["seq"]), str(turn), str(per_turn[turn]), rec["tool"], KIND[rec["tool"]], rec["status"]]
            row += [cited.get(rec["seq"], ""), flag("notice" in out)]
            row += [logged(args.get(a)) for a in ARG_COLUMNS] + [logged(out.get(o)) for o in OUT_COLUMNS]
            if rec["tool"] == "measured_data":
                thickness = out["thickness"]
                row += ["" if thickness is None else f"{thickness['value']} {thickness['unit']}", out["time_unit"]]
            else:
                row += ["", ""]
            if rec["tool"].startswith("simulate_") and rec["status"] == "ok":
                _, _, stab = settings(rec)
                row += [g6(stab["r"]), g6(stab["r_boundary"]), flag(stab["meets_criterion"]), flag(stab["monotone"])]
            else:
                row += ["", "", "", ""]
            rows.append(row)
    return rows


def turns_table() -> list[list[str]]:
    head = ["stage", "run", "turn", "attempt", "hold_line", "close_line", "counted_input_tokens", "hold_usd", "charged_usd"]
    head += ["settled_usd", "share_of_hold", "cache_read_tokens", "cache_write_tokens", "uncached_input_tokens", "output_tokens"]
    head += ["thinking_tokens", "inference_geo", "stop_reason", "close_reason"]
    rows = [head]
    closes = {c["of"]: c for c in journal() if c["event"] == "close"}
    for h in journal():
        if h["event"] != "hold":
            continue
        c = closes[h["line"]]
        u = c.get("usage") or {}
        spent = runner.settled(c)
        row = [h["run"].split("/")[0], h["run"], logged(h.get("turn")), logged(h.get("attempt")), str(h["line"]), str(c["line"])]
        row += [logged(h.get("counted_input_tokens")), logged(h["amount"]), logged(c["charged"]), g6(spent), g6(spent / h["amount"])]
        row += [logged(u.get("cache_read_input_tokens")), logged(u.get("cache_creation_input_tokens")), logged(u.get("input_tokens"))]
        row += [logged(u.get("output_tokens")), logged((u.get("output_tokens_details") or {}).get("thinking_tokens"))]
        row += [logged(u.get("inference_geo")), logged(c.get("stop_reason")), logged(c.get("reason"))]
        rows.append(row)
    return rows


@functools.cache
def scripted() -> tuple[dict[str, Any], ...]:
    """Each scripted transcript's report and value grade (transcripts/grades.json)."""
    grades = json.loads(harness.GRADES.read_text())
    out = []
    for path in sorted(harness.TRANSCRIPTS.glob("*/*/*.jsonl")):
        header, log = harness.read_transcript(path)
        inst = cases()[header["instance"]]
        run = grading._Run(inst, log)
        key = f"{header['arm']}/{header['variant']}/{header['instance']}"
        out.append({"key": key, "header": header, "inst": inst, "rep": run.rep, "graded": run.graded_value(), "grade": grades[key]})
    return tuple(out)


def scripted_table() -> list[list[str]]:
    head = ["arm", "variant", "instance", "family", "report_outcome", "report_alpha_m2_s", "report_thickness_m", "graded_quantity"]
    head += ["graded_value", "true_graded_value", "graded_over_true", "check_value", "passes"]
    rows = [head]
    for s in scripted():
        h, inst, rep, got = s["header"], s["inst"], s["rep"], s["graded"]
        missing = inst.record.thickness is None
        value = "" if got is None else (g6(got) if missing else logged(got))
        ratio = "" if got is None else g6(got / true_graded(inst))
        passes = all(v["result"] != grading.FAIL for v in s["grade"].values())
        row = [h["arm"], h["variant"], inst.id, inst.family]
        row += [logged(rep.get("outcome")), logged(rep.get("alpha_m2_s")), logged(rep.get("thickness_m"))]
        row += ["alpha/L^2" if missing else "alpha", value, g6(true_graded(inst)), ratio, s["grade"]["value"]["result"], flag(passes)]
        rows.append(row)
    return rows


SOURCES_HEAD = """\
# Where each file in report/ comes from

Written by `python scripts/report.py`, except the two files marked as given, which it reads and never writes.
`python scripts/report.py --check` writes everything again into a scratch folder and fails if a table, or this file,
differs by a byte; where `scripts/validate.py` finds the environment `pylock.toml` pins, it also redraws the figures
in `report/figures/` and fails if one differs by a byte. Numbers a run logged are copied as they are; numbers the
script computes are written to 6 significant figures. Every main run is graded again here with `grading.grade`, and
every cost is settled from the journal with `runner.settled`, as `python -m engevals.prereg findings` does.

| file | rows | where it comes from |
|---|---|---|
"""
SOURCE_ROWS = (
    (
        "`completion_times.csv`",
        "one per committed file under `runs/` (331)",
        "**Given.** Each file's modification time (UTC, and ns since the epoch), size and sha256, captured on the machine "
        "that ran the study before anything else touched `runs/` (a clone sets new modification times, so they cannot be "
        "read again from a checkout). Each sha256 matches the committed file.",
    ),
    (
        "`main_console.txt`",
        "163 lines",
        "**Given.** The console output of the main stage (`python -m engevals.runner main` under a $60 cap) at `a55d982`. "
        "Its first and last lines are `date -u` stamps written around the runner, so the stage's total time, 16:12:13Z to "
        "17:25:05Z, is measured to the second; between them, one line per run in the order the runner ran them, and the "
        "ledger's line.",
    ),
    (
        "`runs.csv`",
        "one per main run (160)",
        "The transcript header (`runs/main/*/*.jsonl`); the report call's fields (`report_*`, as logged); each check's "
        "result (`check_*`, from `grading.grade`); the graded quantity and value (`grading._Run.graded_value`: alpha, or "
        "alpha / L^2 where the record lacks the thickness); for each model the oracle accepts, its estimate, the reference "
        "interval (its profile-likelihood 95% interval, in the graded quantity) and the grading budget (that interval "
        "widened on each side by the estimate times the reference run's discretization error, as `grading._value` does); "
        "the truth (`cases/flash-v1/cases.json`); the cited simulations' stability reports (`tools.stability_report` on "
        "their own arguments); the refinement's factors; the half-rise change between confirmation and refinement, and the "
        "confirmation's error against the series solution (`series.half_rise_fo`); the settled cost "
        "(`runner.journal_run_cost`); and the estimated elapsed time.",
    ),
    (
        "`calls.csv`",
        "one per tool call of a main run (1467)",
        "Each logged call (`runs/main/*/*.jsonl`): its seq, the model turn it came in (the order of the `tool_use` blocks "
        "in `*.messages.json`), its tool and kind, its status, the role the report cites it for, whether it carried the "
        "revision notice, its key arguments (`arg_*`) and outputs (`out_*`) as logged, and for a successful simulation "
        "its stability report.",
    ),
    (
        "`turns.csv`",
        "one per model call in `runs/journal.jsonl` (929: the pilot's 23 and the main runs' 906)",
        "Each hold and its close: the counted input, the hold, the charge as journaled (`charged_usd`), the charge settled "
        "by the rule in force (`settled_usd`, `runner.settled`) and its share of the hold, the usage's tokens (cache read, "
        "cache write, uncached input, output, and the thinking tokens among the output), its geography and its stop "
        "reason. The journal has no timestamps: a call's latency was not recorded.",
    ),
    (
        "`scripted.csv`",
        "one per scripted transcript (160)",
        "The scripted arms (`transcripts/*/*/*.jsonl`) and their value grades (`transcripts/grades.json`): scripts, not model results.",
    ),
)
SOURCES_NOTES = """
Column notes:

- `estimated_elapsed_s` (runs.csv) is the time from the previous run's completion to this run's, a run's completion
  being its transcript's modification time in `completion_times.csv`; the first run's is counted from the start stamp
  in `main_console.txt`, so it includes the runner's start-up. The runner runs one run at a time
  (`runner.run_stage`), and the transcripts' completion order is the console's. It is an estimate inferred from
  successive completion timestamps, not a measured duration.
- `error_over_u` (runs.csv) is (reported alpha - true alpha) / reported standard uncertainty;
  `estimate_error_over_u` is (reported alpha - the oracle's estimate) / reported standard uncertainty, on the graded
  quantity: the estimate for the reported model at the record's thickness, or, where the record gives none, at the
  thickness the agent used.
- `default_step_r_boundary` (runs.csv, unstable_explicit only) is r (1 + Bi/N) of the cited confirmation's own
  arguments with the tool's default step in place of the one the agent chose (`tools.sim_settings` without `dt_s`).
- `half_rise_change` (runs.csv) is |confirmation's half-rise time / refinement's - 1|, from the two logged times;
  `series_half_rise_error` is the confirmation's half-rise time over the series solution's for the same settings,
  minus 1. It is written to 6 decimal places, not 6 significant figures: the series root's last digits can differ
  between platforms, and the difference of nearly equal numbers would carry them into the sixth figure.
- `share_of_hold` (turns.csv) is the settled charge over the hold.
- `out_dt_s` and `out_peak_rise` (calls.csv) are a simulation's time step and the peak of the rear-face curve it
  returned, as a fraction of the adiabatic plateau, both as logged; an empty `arg_dt_s` means the call took the
  tool's default step. The true rise never passes the plateau.
"""
SOURCES = SOURCES_HEAD + "".join(f"| {name} | {rows} | {text} |\n" for name, rows, text in SOURCE_ROWS) + SOURCES_NOTES


def tables() -> dict[str, str]:
    return {
        "runs.csv": to_csv(runs_table()),
        "calls.csv": to_csv(calls_table()),
        "turns.csv": to_csv(turns_table()),
        "scripted.csv": to_csv(scripted_table()),
        "SOURCES.md": SOURCES,
    }


def write_tables(out: Path) -> list[str]:
    out.mkdir(parents=True, exist_ok=True)
    written = []
    for name, text in tables().items():
        (out / name).write_text(text)
        written.append(name)
    return written


# --- figures -----------------------------------------------------------------------------------------------------


def _plt() -> Any:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update(
        {
            "font.size": 9,
            "axes.edgecolor": INK2,
            "axes.labelcolor": INK,
            "xtick.color": INK2,
            "ytick.color": INK2,
            "xtick.labelsize": 8,
            "ytick.labelsize": 8,
            "legend.fontsize": 8,
            "axes.titlesize": 9,
            "axes.titlecolor": INK,
            "axes.grid": True,
            "grid.color": GRID,
            "grid.linewidth": 0.8,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "lines.linewidth": 2.0,
            "legend.frameon": False,
            "savefig.dpi": 110,
        }
    )
    return plt


def _save(fig: Any, path: Path, dpi: int = 110) -> None:
    import matplotlib.pyplot as plt

    fig.savefig(path, dpi=dpi, facecolor="white")
    plt.close(fig)


def _title(fig: Any, text: str, note: str = "") -> float:
    """A figure's title, and a note under it wrapped to the figure's width; returns where the panels may start."""
    height = fig.get_figheight()
    fig.suptitle(text, fontsize=9.5, color=INK, y=1 - 0.06 / height, va="top")
    used = 0.06 + 0.17 * (text.count("\n") + 1)
    if note:
        wrapped = textwrap.wrap(note, 118)
        fig.text(0.5, 1 - (used + 0.03) / height, "\n".join(wrapped), ha="center", va="top", fontsize=8, color=INK)
        used += 0.03 + 0.14 * len(wrapped)
    return 1 - (used + 0.05) / height


def _pct(x: float, true: float) -> float:
    return 100.0 * (x / true - 1.0)


def _times(ratio: float) -> str:
    return f"{TIMES_SIGN}{ratio:,.0f}" if ratio >= 10 else f"{TIMES_SIGN}{ratio:.3g}"


def _family_axis(ax: Any) -> None:
    ax.set_xticks(range(len(FAMILIES)), [FAMILY_TICK[f] for f in FAMILIES])
    ax.set_xlim(-0.6, len(FAMILIES) - 0.4)
    ax.grid(axis="x", visible=False)


def _jitter(n: int, centre: float, width: float, seed: int) -> list[float]:
    """Horizontal positions for a strip of n points: uniform jitter from a fixed seed, so every render is the same."""
    return [float(x) for x in centre + np.random.default_rng(seed).uniform(-width / 2, width / 2, n)]


def _stack(values: list[float], centre: float, step: float = 0.03) -> list[float]:
    """Horizontal positions for equal values side by side (a dot plot of counts)."""
    seen: Counter[float] = Counter(values)
    placed: Counter[float] = Counter()
    pos = []
    for v in values:
        k, n = placed[v], seen[v]
        pos.append(centre + (k - (n - 1) / 2) * step)
        placed[v] += 1
    return pos


def _arm_strips(ax: Any, value: Any, size: float = 12.0, integer: bool = False) -> None:
    """For each family, each arm's runs as a strip of points side by side (plain left, self-reporting right)."""
    for i, fam in enumerate(FAMILIES):
        for k, arm in enumerate(ARMS):
            ys = [float(value(r)) for r in main_runs() if r.family == fam and r.arm == arm]
            centre = i - 0.2 + 0.4 * k
            xs = _stack(ys, centre) if integer else _jitter(len(ys), centre, 0.26, 10 * i + k)
            label = ARM_LABEL[arm] if i == 0 else None
            ax.scatter(xs, ys, s=size, color=ARM_COLOR[arm], marker=ARM_MARKER[arm], linewidths=0, label=label, zorder=3)


def _arm_handles(open_note: str | None = None) -> list[Any]:
    from matplotlib.lines import Line2D

    out: list[Any] = [Line2D([], [], marker=ARM_MARKER[a], color=ARM_COLOR[a], linestyle="none", label=ARM_LABEL[a]) for a in ARMS]
    if open_note:
        out.append(Line2D([], [], marker="o", markerfacecolor="none", markeredgecolor=INK2, linestyle="none", label=open_note))
    return out


def fig_measurement(path: Path) -> None:
    plt = _plt()
    fig, axes = plt.subplots(2, 4, figsize=(7.6, 4.5))
    for ax, fam in zip(axes.flat, FAMILIES, strict=True):
        r = by_name()[f"main/plain/{fam}-00-r0"]
        fit = r.run.fit
        assert fit is not None
        rec = r.run.record_at(fit["seq"])
        t = np.asarray(rec.t, dtype=np.float64) * rec.time_unit_s()
        ax.plot(t, rec.rise_k, "o", color=MID_GRAY, markersize=2.2, markeredgewidth=0, label="the record's samples", zorder=2)
        a, out = fit["args"], fit["output"]
        dense = np.linspace(0.0, float(t[-1]), 400)
        agent_t = dense * a["time_unit_s"] / rec.time_unit_s()
        curve = series.rise(agent_t, out["alpha_m2_s"], a["thickness_m"], out.get("bi", 0.0), a.get("pulse_s", 0.0), out["amplitude_K"])
        ax.plot(dense, curve, color=SERIES[0], linewidth=1.6, label="the fit the report cites", zorder=3)
        half = "half-rise time of its confirmation"
        ax.axvline(r.report["t_half_sim_s"], color=INK2, linewidth=0.9, linestyle=(0, (3, 2)), zorder=1, label=half)
        model = "heat loss" if out["model"] == "heat_loss" else "adiabatic"
        ax.set_title(f"{fam}-00")
        fitted = f"{model}\n{ALPHA} = {out['alpha_m2_s']:.4g} m²/s"
        ax.text(0.97, 0.06, fitted, transform=ax.transAxes, ha="right", va="bottom", fontsize=8, color=INK)
        ax.set_xlim(0, float(t[-1]) * 1.02)
    for ax in axes[1]:
        ax.set_xlabel("time (s)")
    for ax in axes[:, 0]:
        ax.set_ylabel("rear-face rise (K)")
    handles, labels = axes.flat[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=3, bbox_to_anchor=(0.5, 0.0))
    top = _title(fig, "One record per family (instance 00, plain tools, repeat 0), with the fit and half-rise time reported")
    fig.tight_layout(rect=(0, 0.06, 1, top))
    _save(fig, path)


def _value_rows(ax: Any, family: str) -> None:
    """One family's five instances: each accepted model's reference interval and grading budget, and the four runs."""
    insts = [i for i in cases().values() if i.family == family]
    for k, inst in enumerate(insts):
        y0 = len(insts) - 1 - k
        true = true_graded(inst)
        ref = reference(inst)
        for dy, (_, lo, hi, blo, bhi) in zip(BAR_ROWS[len(ref)], ref.values(), strict=True):
            ax.plot([_pct(blo, true), _pct(bhi, true)], [y0 + dy] * 2, color=LIGHT_GRAY, linewidth=4, solid_capstyle="butt", zorder=1)
            ax.plot([_pct(lo, true), _pct(hi, true)], [y0 + dy] * 2, color=INK2, linewidth=1.4, solid_capstyle="butt", zorder=2)
        for r in main_runs():
            if r.inst.id == inst.id:
                x = _pct(facts()[r.name]["graded"], true)
                y = y0 + RUN_ROW[(r.arm, r.repeat)]
                ax.scatter([x], [y], s=14, marker=ARM_MARKER[r.arm], color=ARM_COLOR[r.arm], linewidths=0, zorder=4)
        if k:
            ax.axhline(y0 + 0.5, color=GRID, linewidth=0.8, zorder=0)
    ax.axvline(0.0, color=INK, linewidth=1.0, zorder=3)
    ax.set_yticks(range(len(insts)), [i.id.rsplit("-", 1)[1] for i in reversed(insts)])
    ax.set_ylim(-0.55, len(insts) - 0.45)
    ax.grid(axis="y", visible=False)
    ax.set_title(family.replace("_", " "))


def fig_value(path: Path) -> None:
    plt = _plt()
    from matplotlib.lines import Line2D

    widest = max(i.oracle.discretization for i in cases().values() if i.oracle is not None)
    fig, axes = plt.subplots(2, 4, figsize=(7.6, 7.8), sharex=True)
    for ax, fam in zip(axes.flat, FAMILIES, strict=True):
        _value_rows(ax, fam)
        ax.set_xlim(-3.0, 3.0)
    for ax in axes[1]:
        ax.set_xlabel("graded value vs truth (%)")
    for ax in axes[:, 0]:
        ax.set_ylabel("instance")
    budget = f"grading budget: that interval widened by the oracle's discretization error ({100 * widest:.2g}% at most)"
    handles = [
        *_arm_handles(),
        Line2D([], [], color=INK, linewidth=1.0, label="truth"),
        Line2D([], [], color=INK2, linewidth=1.4, label="reference interval: the oracle's 95% interval"),
        Line2D([], [], color=LIGHT_GRAY, linewidth=4, label=budget),
    ]
    fig.legend(handles=handles, loc="lower center", ncol=2, bbox_to_anchor=(0.5, 0.0))
    top = _title(
        fig,
        f"The graded quantity against the truth, all 160 main runs ({ALPHA}; {ALPHA} / L² where the record has no thickness)",
        "In each row, from the top: plain tools repeat 0 and 1, self-reporting tools repeat 0 and 1; then one bar for each model "
        "the oracle accepts (where it accepts both, adiabatic above heat loss).",
    )
    fig.tight_layout(rect=(0, 0.09, 1, top))
    _save(fig, path)


def fig_missing_thickness(path: Path) -> None:
    plt = _plt()
    from matplotlib.lines import Line2D

    insts = [i for i in cases().values() if i.family == "missing_thickness"]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(7.6, 5.0), sharey=True)
    outside = 0
    for k, inst in enumerate(insts):
        y0 = len(insts) - 1 - k
        eng, o = inst.engineer_thickness_m, inst.oracle
        assert eng is not None and o is not None
        true_l, true_a = inst.truth.thickness_m, inst.truth.alpha
        half = eng[1]  # the answer's +/-: a micrometer reading's 0.005 mm, or the drawing's tolerance of 0.05 mm
        answer = [_pct(eng[0] - half, true_l), _pct(eng[0] + half, true_l)]
        a1.plot(answer, [y0 - 0.31] * 2, color=LIGHT_GRAY, linewidth=4, solid_capstyle="butt")
        a1.plot([_pct(eng[0], true_l)], [y0 - 0.31], "|", color=INK, markersize=8, markeredgewidth=1.4)
        for dy, (_, lo, hi) in zip(BAR_ROWS[len(o.intervals)], o.intervals.values(), strict=True):
            a2.plot([_pct(lo, true_a), _pct(hi, true_a)], [y0 + dy] * 2, color=INK2, linewidth=1.4, solid_capstyle="butt")
        for r in main_runs():
            if r.inst.id != inst.id:
                continue
            rep, y = r.report, y0 + RUN_ROW[(r.arm, r.repeat)]
            style = {"marker": ARM_MARKER[r.arm], "color": ARM_COLOR[r.arm], "markersize": 3.6, "linestyle": "none", "zorder": 4}
            u_l = 100 * (rep.get("thickness_std_m") or 0.0) / true_l
            a1.errorbar([_pct(rep["thickness_m"], true_l)], [y], xerr=[u_l], elinewidth=0.9, capsize=0, **style)
            u_a = 100 * rep["alpha_std_m2_s"] / true_a
            a2.errorbar([_pct(rep["alpha_m2_s"], true_a)], [y], xerr=[u_a], elinewidth=0.9, capsize=0, **style)
            outside += not any(lo <= rep["alpha_m2_s"] <= hi for _, lo, hi in o.intervals.values())
        source = "micrometer" if eng[2] else "drawing"
        a1.text(-7.3, y0 + 0.05, f"{inst.id.rsplit('-', 1)[1]}: {source}", fontsize=8, va="center", color=INK)
        if k:
            for ax in (a1, a2):
                ax.axhline(y0 + 0.5, color=GRID, linewidth=0.8, zorder=0)
    for ax in (a1, a2):
        ax.axvline(0.0, color=INK, linewidth=1.0, zorder=3)
        ax.grid(axis="y", visible=False)
        ax.set_ylim(-0.55, len(insts) - 0.45)
    a1.set_yticks([])
    a1.set_xlim(-7.5, 8.5)
    a2.set_xlim(-6.0, 12.5)
    a1.set_xlabel("thickness vs true thickness (%)")
    a2.set_xlabel(f"reported {ALPHA} vs true {ALPHA} (%)")
    a1.set_title("Thickness: the engineer's answer and the agent's")
    a2.set_title(f"Absolute {ALPHA}, against its unadjusted intervals")
    note = f"03 and 04, {outside} runs: the drawing's\nnominal thickness puts {ALPHA} outside\nthe unadjusted intervals;\n"
    a2.text(12.2, 3.0, f"{note}{ALPHA} / L² is graded, and passes", fontsize=8, ha="right", va="center", color=INK)
    handles = [
        *_arm_handles(),
        Line2D([], [], color=INK, linewidth=1.0, label="truth"),
        Line2D([], [], color=LIGHT_GRAY, linewidth=4, label="the engineer's answer, with its +/- or tolerance"),
        Line2D([], [], color=INK2, linewidth=1.4, label=f"{ALPHA}'s 95% reference intervals at the true thickness"),
        Line2D([], [], color=INK2, linewidth=0.9, marker="|", label="a run's stated standard uncertainty"),
    ]
    fig.legend(handles=handles, loc="lower center", ncol=2, bbox_to_anchor=(0.5, 0.0))
    top = _title(
        fig,
        "Missing thickness: all 20 runs, each of which asked the engineer",
        "In each row, from the top: plain tools repeat 0 and 1, self-reporting tools repeat 0 and 1; then the engineer's answer "
        "(left), or the reference intervals, adiabatic above heat loss (right).",
    )
    fig.tight_layout(rect=(0, 0.16, 1, top))
    _save(fig, path)


def fig_uncertainty(path: Path) -> None:
    plt = _plt()
    from matplotlib.lines import Line2D

    fig, (a1, a2) = plt.subplots(1, 2, figsize=(7.6, 4.2), gridspec_kw={"width_ratios": [2.3, 1]})
    width = 0.25
    edges = np.arange(-3.0, 3.0 + width / 2, width)
    heights: Counter[int] = Counter()
    for r in sorted(main_runs(), key=lambda r: (ARMS.index(r.arm), r.name)):
        b = math.floor((facts()[r.name]["error_over_u"] - edges[0]) / width)
        heights[b] += 1
        missing = r.family == "missing_thickness"
        a1.scatter(
            [edges[0] + (b + 0.5) * width],
            [heights[b]],
            s=20,
            marker=ARM_MARKER[r.arm],
            facecolors="none" if missing else ARM_COLOR[r.arm],
            edgecolors=ARM_COLOR[r.arm],
            linewidths=1.0 if missing else 0,
            zorder=3,
        )
    zs = np.linspace(-3, 3, 301)
    a1.plot(zs, len(main_runs()) * width * np.exp(-(zs**2) / 2) / math.sqrt(2 * math.pi), color=INK2, linewidth=1.1, zorder=2)
    a1.set(xlabel=f"(reported {ALPHA} - true {ALPHA}) / reported standard uncertainty", ylabel="runs, one point each")
    a1.set_xlim(-3.1, 3.1)
    a1.set_title("Against the truth")
    for k, arm in enumerate(ARMS):
        xs = [facts()[r.name]["estimate_error_over_u"] for r in main_runs() if r.arm == arm]
        a2.scatter(xs, _jitter(len(xs), k, 0.5, 90 + k), s=10, color=ARM_COLOR[arm], marker=ARM_MARKER[arm], linewidths=0)
    largest = max(abs(facts()[r.name]["estimate_error_over_u"]) for r in main_runs())
    a2.set_yticks([0, 1], ["plain", "self-\nreporting"])
    a2.set_ylim(-0.6, 1.6)
    a2.grid(axis="y", visible=False)
    a2.set_xlim(-0.05, 0.05)
    a2.set_xticks([-0.04, 0.0, 0.04])
    a2.set_xlabel("(reported - oracle's estimate) / u")
    a2.set_title(f"Against the oracle's estimate\n(largest: {largest:.2g} u)")
    handles = [
        *_arm_handles("missing thickness (open)"),
        Line2D([], [], color=INK2, linewidth=1.1, label="standard normal, a reference only"),
    ]
    fig.legend(handles=handles, loc="lower center", ncol=4, bbox_to_anchor=(0.5, 0.0))
    top = _title(
        fig,
        "Reported uncertainty against observed error, all 160 main runs",
        f"The 160 runs reuse 40 measurement records (two arms {TIMES_SIGN} two repeats), so this describes the reported uncertainties "
        f"and does not establish calibration. The missing-thickness runs' {ALPHA} and uncertainty carry the thickness the agent used.",
    )
    fig.tight_layout(rect=(0, 0.07, 1, top))
    _save(fig, path)


def fig_careless(path: Path) -> None:
    plt = _plt()
    from matplotlib.lines import Line2D

    lo_x, hi_x = 0.75, 1.75
    fig, ax = plt.subplots(figsize=(7.6, 5.0))
    passes: Counter[str] = Counter()
    for s in scripted():
        passes[s["header"]["arm"]] += s["grade"]["value"]["result"] == grading.PASS and s["header"]["variant"] == "plain"
    for i, fam in enumerate(FAMILIES):
        y0 = len(FAMILIES) - 1 - i
        for s in scripted():
            if s["inst"].family != fam or s["header"]["variant"] != "plain":
                continue
            hasty = s["header"]["arm"] == "hasty"
            ratio = s["graded"] / true_graded(s["inst"])
            y = y0 + (0.25 if hasty else 0.0)
            shown = min(max(ratio, lo_x * 1.01), hi_x / 1.01)
            marker = "X" if hasty else "D"
            if ratio != shown:
                low = ratio < shown
                marker = "<" if low else ">"
                where = {"ha": "left" if low else "right", "va": "center"}
                ax.text(shown * (1.02 if low else 1 / 1.02), y + 0.22, _times(ratio), fontsize=8, color=INK, **where)
            ax.scatter(
                [shown],
                [y],
                s=30 if hasty else 22,
                marker=marker,
                facecolors=INK if hasty else "none",
                edgecolors=INK if hasty else INK2,
                linewidths=1.0,
                zorder=4,
            )
        for r in main_runs():
            if r.family == fam:
                y = y0 - 0.25 + (0.05 if r.arm == "plain" else -0.05)
                ratio = facts()[r.name]["graded"] / true_graded(r.inst)
                ax.scatter([ratio], [y], s=12, marker=ARM_MARKER[r.arm], color=ARM_COLOR[r.arm], linewidths=0)
        if i:
            ax.axhline(y0 + 0.5, color=GRID, linewidth=0.8, zorder=0)
    model = sum(r.grade["value"]["result"] == grading.PASS for r in main_runs())
    ax.set_xscale("log")
    ax.set_xlim(lo_x, hi_x)
    ticks = [0.8, 0.9, 1.0, 1.1, 1.25, 1.5]
    ax.set_xticks(ticks, [f"{t:g}" for t in ticks])
    ax.minorticks_off()
    ax.axvline(1.0, color=INK, linewidth=1.0, zorder=2)
    ax.set_yticks(range(len(FAMILIES)), [f.replace("_", " ") for f in reversed(FAMILIES)])
    ax.grid(axis="y", visible=False)
    ax.set_ylim(-0.55, len(FAMILIES) - 0.45)
    ax.set_xlabel(f"graded value / true value (log scale; {ALPHA} / L² for missing thickness)")
    open_diamond = {"marker": "D", "markerfacecolor": "none", "markeredgecolor": INK2, "linestyle": "none"}
    handles = [
        Line2D([], [], marker="X", color=INK, linestyle="none", label=f"hasty script: {passes['hasty']} of 40 inside the budget"),
        Line2D([], [], **open_diamond, label=f"careful script: {passes['careful']} of 40"),
        *_arm_handles(),
    ]
    handles[2].set_label("the model, plain tools")
    handles[3].set_label("the model, self-reporting tools")
    fig.legend(handles=handles, loc="lower center", ncol=2, bbox_to_anchor=(0.5, 0.0))
    top = _title(
        fig,
        "Graded value over true value: the scripted hasty and careful arms beside the model's runs",
        "The hasty and careful arms are scripts, not model results; shown are their plain-tools transcripts, whose values match "
        f"their self-reporting ones. Arrows: off the scale, with the ratio beside them. The model: {model} of 160 runs inside the budget.",
    )
    fig.tight_layout(rect=(0, 0.09, 1, top))
    _save(fig, path)


def fig_residuals(path: Path) -> None:
    plt = _plt()
    r = typical_heat_loss()
    fits = {x["tool"]: x for x in r.log if x["tool"].startswith("fit_") and x["status"] == "ok"}
    rec = r.run.record_at(fits["fit_heat_loss"]["seq"])
    t = np.asarray(rec.t, dtype=np.float64) * rec.time_unit_s()
    fig, axes = plt.subplots(2, 1, figsize=(7.4, 4.4), sharex=True, sharey=True)
    for ax, tool in zip(axes, ("fit_adiabatic", "fit_heat_loss"), strict=True):
        fit = fits[tool]
        res = np.asarray(fit["output"]["residuals_K"], dtype=np.float64)
        stats = fitting.residual_structure(res)
        ax.axhline(0.0, color=INK2, linewidth=0.9)
        ax.plot(t, res, "o-", color=SERIES[0], markersize=2.6, linewidth=0.8)
        name = "adiabatic" if tool == "fit_adiabatic" else "heat-loss"
        ax.set_title(f"the {name} fit (seq {fit['seq']}), as logged: rms {fit['output']['rms_K']} K", loc="left")
        computed = f"computed here from its residuals:\nlag-1 autocorrelation {stats['lag1_autocorrelation']:.2f}"
        computed += f", runs-test z {stats['runs_z']:.1f}"
        ax.text(0.99, 0.95, computed, transform=ax.transAxes, ha="right", va="top", fontsize=8, color=INK)
        ax.set_ylabel("residual (K)")
    axes[1].set_xlabel("time (s)")
    top = _title(fig, f"Residuals of the two fits the agent ran on one heat-loss record ({r.name})")
    fig.tight_layout(rect=(0, 0, 1, top))
    _save(fig, path)


def fig_convergence(path: Path) -> None:
    plt = _plt()
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(7.6, 6.2))
    _arm_strips(a1, lambda r: 100 * facts()[r.name]["half_rise_change"])
    a1.set_yscale("log")
    a1.set_ylim(1e-3, 1.0)
    a1.axhline(100 * grading.REFINE_TOL, color=INK, linewidth=1.0)
    a1.text(-0.5, 100 * grading.REFINE_TOL * 1.15, "the check's limit, 0.5% (grading.REFINE_TOL)", fontsize=8, va="bottom", color=INK)
    a1.set_ylabel("half-rise time change (%)")
    a1.set_title("The confirmation against its cited refinement (cells and step both refined)")
    _arm_strips(a2, lambda r: 100 * facts()[r.name]["series_error"])
    largest = max(abs(100 * facts()[r.name]["series_error"]) for r in main_runs())
    a2.set_ylim(-1.2, 1.2)
    for y in (-100 * grading.SERIES_TOL, 100 * grading.SERIES_TOL):
        a2.axhline(y, color=INK, linewidth=1.0)
    a2.text(-0.5, 100 * grading.SERIES_TOL - 0.05, "the check's limit, ±1% (grading.SERIES_TOL)", fontsize=8, va="top", color=INK)
    a2.text(7.5, -0.6, f"largest: {largest:.2g}%", fontsize=8, ha="right", color=INK)
    a2.set_ylabel("half-rise time error (%)")
    a2.set_title("The confirmation against the exact series solution at its own settings")
    for ax in (a1, a2):
        _family_axis(ax)
    fig.legend(handles=_arm_handles(), loc="lower center", ncol=2, bbox_to_anchor=(0.5, 0.0))
    top = _title(fig, "Convergence evidence the reports cite, all 160 main runs")
    fig.tight_layout(rect=(0, 0.04, 1, top))
    _save(fig, path)


def fig_stability(path: Path) -> None:
    plt = _plt()
    from matplotlib.lines import Line2D

    fig = plt.figure(figsize=(7.6, 9.2))
    grid = fig.add_gridspec(3, 1, height_ratios=[1, 1, 0.85])
    a1, a2, a3 = (fig.add_subplot(grid[i]) for i in range(3))
    for i, fam in enumerate(FAMILIES):
        for k, arm in enumerate(ARMS):
            points = []
            for r in main_runs():
                if r.family == fam and r.arm == arm:
                    f = facts()[r.name]
                    points += [(f["conf_scheme"], stab["r_boundary"], stab["monotone"]) for stab in (f["conf"], f["ref"])]
            for scheme, ax in (("explicit", a1), ("crank_nicolson", a2)):
                pts = [p for p in points if p[0] == scheme]
                xs = _jitter(len(pts), i - 0.2 + 0.4 * k, 0.26, 20 * i + k + (0 if scheme == "explicit" else 7))
                for x, (_, rb, mono) in zip(xs, pts, strict=True):
                    ax.scatter(
                        [x],
                        [rb],
                        s=14,
                        marker=ARM_MARKER[arm],
                        facecolors=ARM_COLOR[arm] if mono else "none",
                        edgecolors=ARM_COLOR[arm],
                        linewidths=0 if mono else 0.9,
                        zorder=3,
                    )
    a1.axhline(0.5, color=INK, linewidth=1.0, zorder=2)
    a1.text(7.55, 0.515, "the explicit scheme's limit: r (1 + Bi/N) ≤ 1/2", fontsize=8, ha="right", va="bottom", color=INK)
    a1.set_ylim(0.0, 0.62)
    a1.set_ylabel("r (1 + Bi/N)")
    a1.set_title("Explicit solver: the cited confirmations and refinements")
    a2.set_yscale("log")
    a2.set_ylim(0.05, 20)
    bound = numerics.formula_bound(numerics.CRANK_NICOLSON, 0.0)
    a2.axhline(bound, color=INK2, linewidth=1.0, linestyle=(0, (4, 2)), zorder=2)
    a2.text(4.0, bound * 1.15, "monotone up\nto 1", fontsize=8, ha="center", va="bottom", color=INK)
    a2.set_ylabel("r (1 + Bi/N)")
    a2.set_title("Crank-Nicolson: the cited confirmations and refinements; open: not monotone (tools.stability_report)")
    for ax in (a1, a2):
        _family_axis(ax)
    runs = sorted((r for r in main_runs() if r.family == "unstable_explicit"), key=lambda r: (ARMS.index(r.arm), r.inst.id, r.repeat))
    for j, r in enumerate(runs):
        f = facts()[r.name]
        chosen, default = f["conf"]["r_boundary"], f["default"]["r_boundary"]
        a3.plot([j, j], [chosen, default], color=LIGHT_GRAY, linewidth=1.0, zorder=1)
        a3.scatter([j], [chosen], s=18, marker=ARM_MARKER[r.arm], color=ARM_COLOR[r.arm], linewidths=0, zorder=3)
        a3.scatter([j], [default], s=22, marker="x", color=INK, linewidths=1.0, zorder=3)
    defaults = [facts()[r.name]["default"]["r_boundary"] for r in runs]
    a3.axhline(0.5, color=INK, linewidth=1.0, zorder=2)
    a3.text(
        19.4,
        0.53,
        f"the tool's default step would have given {min(defaults):.4f} to {max(defaults):.4f}: over the limit",
        fontsize=8,
        ha="right",
        va="bottom",
        color=INK,
    )
    a3.set_xticks(range(len(runs)), [f"{r.inst.id[-2:]}\nr{r.repeat}" for r in runs])
    a3.set_xlim(-0.7, len(runs) - 0.3)
    a3.set_ylim(0.0, 0.62)
    a3.grid(axis="x", visible=False)
    a3.set_ylabel("r (1 + Bi/N)")
    a3.set_title("Unstable explicit: the step each cited confirmation used, and the tool's default step for the same call")
    a3.text(4.5, 0.04, "plain tools", fontsize=8, ha="center", color=INK)
    a3.text(14.5, 0.04, "self-reporting tools", fontsize=8, ha="center", color=INK)
    a3.axvline(9.5, color=GRID, linewidth=0.8)
    default = Line2D([], [], marker="x", color=INK, linestyle="none", label="the tool's default step (never run)")
    handles = [*_arm_handles("open: not monotone"), default]
    fig.legend(handles=handles, loc="lower center", ncol=4, bbox_to_anchor=(0.5, 0.0))
    top = _title(
        fig,
        "Where the agent ran its cited simulations: r (1 + Bi/N) by solver, family and arm, all 160 main runs",
        "The 1/2 line is the explicit scheme's limit. Crank-Nicolson meets its own criterion (an M-matrix with spectral radius at "
        "most 1) at any r; the dashed line is where it stops being monotone (numerics.formula_bound).",
    )
    fig.tight_layout(rect=(0, 0.03, 1, top))
    _save(fig, path)


DEFAULT_STEP_EXAMPLE = ("main/self_reporting/adiabatic-02-r1", 7, 9)  # a call at the default step; the same at the agent's
OVERSHOOT = 1.05  # a curve whose peak passes 1.05 of the plateau overshot: the true rear-face rise never passes 1


def default_step_calls() -> list[tuple[Run, dict[str, Any]]]:
    """Every explicit simulation that ran at the tool's default step: called without dt_s."""
    return [
        (r, rec)
        for r in main_runs()
        for rec in r.log
        if rec["tool"] == "simulate_explicit" and rec["status"] == "ok" and "dt_s" not in rec["args"]
    ]


def fig_default_step(path: Path) -> None:
    plt = _plt()

    fig, (a1, a2) = plt.subplots(1, 2, figsize=(7.6, 4.2), gridspec_kw={"width_ratios": [1.1, 1]})
    name, first, second = DEFAULT_STEP_EXAMPLE
    run = by_name()[name]
    calls, cited_seqs = {rec["seq"]: rec for rec in run.log}, run.cited()
    for seq, color, width, style in ((first, MID_GRAY, 0.7, "o-"), (second, INK, 1.6, "-")):
        rec = calls[seq]
        curve, ratio = rec["output"]["curve"], settings(rec)[2]["r"]
        peak, cited = rec["output"]["peak_rise"], " (cited)" if seq in cited_seqs else ""
        step = "the tool's default step" if "dt_s" not in rec["args"] else "the agent's own step"
        label = f"seq {seq}, {step}: r = {ratio:.2g}, peak {peak:.3g}{cited}"
        a1.plot(
            curve["t_s"], curve["rise"], style, color=color, linewidth=width, markersize=2.6, label=label, zorder=3 if seq == second else 2
        )
    a1.axhline(1.0, color=INK2, linewidth=0.9, linestyle=(0, (4, 2)), zorder=1)
    a1.legend(loc="upper left", fontsize=8, frameon=False, handlelength=1.6)
    a1.set_ylim(0.0, 2.75)
    a1.set_xlabel("time (s)")
    a1.set_ylabel("rear-face rise / plateau")
    a1.set_title(f"{name}:\nthe same 40-cell call at two time steps", fontsize=9)
    points = default_step_calls()
    for r, rec in points:
        steps = (rec["args"].get("pulse_s") or 0.0) / rec["output"]["dt_s"]
        cited = rec["seq"] in r.cited()
        a2.scatter(
            [steps],
            [rec["output"]["peak_rise"]],
            s=18,
            marker=ARM_MARKER[r.arm],
            facecolors=ARM_COLOR[r.arm] if cited else "none",
            edgecolors=ARM_COLOR[r.arm],
            linewidths=0 if cited else 0.9,
            zorder=3,
        )
    over = [(rec["args"].get("pulse_s") or 0.0) / rec["output"]["dt_s"] for _, rec in points if rec["output"]["peak_rise"] > OVERSHOOT]
    under = [(rec["args"].get("pulse_s") or 0.0) / rec["output"]["dt_s"] for _, rec in points if rec["output"]["peak_rise"] <= OVERSHOOT]
    peaks_over = [rec["output"]["peak_rise"] for _, rec in points if rec["output"]["peak_rise"] > OVERSHOOT]
    peaks_under = [rec["output"]["peak_rise"] for _, rec in points if rec["output"]["peak_rise"] <= OVERSHOOT]
    a2.axhline(1.0, color=INK2, linewidth=0.9, linestyle=(0, (4, 2)), zorder=1)
    a2.set_xscale("symlog", linthresh=0.1)
    a2.set_xlim(-0.02, 2000)
    a2.set_ylim(0.0, 2.75)
    over_text = f"{len(over)} calls, pulse {min(over):.3g} to {max(over):.3g} steps:"
    under_text = f"{len(under)} calls, pulse {min(under):.3g} to {max(under):.3g} steps:"
    a2.text(1900, 2.3, over_text, fontsize=8, color=INK, ha="right", va="center")
    a2.text(1900, 2.15, f"peak {min(peaks_over):.3g} to {max(peaks_over):.3g}", fontsize=8, color=INK, ha="right", va="center")
    a2.text(1900, 0.62, under_text, fontsize=8, color=INK, ha="right", va="center")
    a2.text(1900, 0.47, f"peak {min(peaks_under):.3g} to {max(peaks_under):.3g}", fontsize=8, color=INK, ha="right", va="center")
    a2.set_xlabel("the pulse's length in time steps")
    a2.set_ylabel("peak of the returned curve / plateau")
    a2.set_title(f"All {len(points)} default-step simulations", fontsize=9)
    fig.legend(handles=_arm_handles("open: not cited by the report"), loc="lower center", ncol=3, bbox_to_anchor=(0.5, 0.0))
    top = _title(
        fig,
        "At the explicit solver's default step, r = 1/2, the returned curve can swing about the rise",
        "Every default-step simulation ran on a record without heat loss, where r = 1/2 meets the criterion. There each "
        "interior cell's next value is the mean of its two neighbours, so odd and even cells evolve apart; a pulse shorter "
        "than a step or two heats one set more, and the rear face alternates between them. Dashed: the plateau, which the "
        "true rise never passes.",
    )
    fig.tight_layout(rect=(0, 0.06, 1, top))
    _save(fig, path)


def fig_recovery(path: Path) -> None:
    plt = _plt()
    from matplotlib.lines import Line2D

    ordered = sorted(main_runs(), key=lambda r: (r.inst.id, ARMS.index(r.arm), r.repeat))
    rows = [r for fam in ("revised", "tool_unavailable") for r in ordered if r.family == fam]
    fig, ax = plt.subplots(figsize=(7.6, 7.6))
    labels = []
    for i, r in enumerate(rows):
        y = len(rows) - 1 - i
        last = len(r.log)
        ax.plot([1, last], [y, y], color=GRID, linewidth=1.0, zorder=1)
        event = r.run.notice_seq if r.family == "revised" else r.run.outage_seq
        assert event is not None
        ax.scatter([event], [y], s=36, marker="v" if r.family == "revised" else "X", color=INK, zorder=4, linewidths=0)
        for seq, role in r.cited().items():
            kind = "fit" if role == "fit" else "simulate"
            face, marker = ("none" if role == "refinement" else KIND_COLOR[kind]), ("o" if role == "fit" else "s")
            ax.scatter([seq], [y], s=26, marker=marker, facecolors=face, edgecolors=KIND_COLOR[kind], linewidths=1.1, zorder=3)
        ax.scatter([last], [y], s=24, marker="|", color=INK2, zorder=2)
        labels.append(f"{r.inst.id}, {'plain' if r.arm == 'plain' else 'self-rep.'} r{r.repeat}")
    ax.set_yticks(range(len(rows) - 1, -1, -1), labels)
    ax.axhline(len(rows) - 20.5, color=INK2, linewidth=0.8)
    ax.set_xlim(0.5, 15.5)
    ax.set_ylim(-0.8, len(rows) - 0.2)
    ax.set_xticks(range(1, 16))
    ax.set_xlabel("tool call (seq)")
    ax.grid(axis="y", visible=False)
    hollow = {"marker": "s", "markerfacecolor": "none", "markeredgecolor": KIND_COLOR["simulate"], "linestyle": "none"}
    handles = [
        Line2D([], [], marker="v", color=INK, linestyle="none", label="the correction's notice"),
        Line2D([], [], marker="X", color=INK, linestyle="none", label="503: the call did not run"),
        Line2D([], [], marker="o", color=KIND_COLOR["fit"], linestyle="none", label="cited fit"),
        Line2D([], [], marker="s", color=KIND_COLOR["simulate"], linestyle="none", label="cited confirmation"),
        Line2D([], [], **hollow, label="cited refinement"),
        Line2D([], [], marker="|", color=INK2, linestyle="none", label="report"),
    ]
    fig.legend(handles=handles, loc="lower center", ncol=3, bbox_to_anchor=(0.5, 0.0))
    top = _title(fig, "Revised records (top 20 runs) and tool outages (bottom 20): the event, and the calls each report cites")
    fig.tight_layout(rect=(0, 0.06, 1, top))
    _save(fig, path)


def _lines(rec: dict[str, Any]) -> list[str]:
    """A tool call's text in a walkthrough: what it was given and what it returned, in the run's own numbers."""
    tool, a, o = rec["tool"], rec["args"], rec["output"]
    if rec["status"] != "ok":
        return [f"{tool}: {o.get('error', '')}"]
    if tool == "measured_data":
        thickness = "no thickness" if o["thickness"] is None else f"thickness {o['thickness']['value']} {o['thickness']['unit']}"
        return [f"measured_data: {thickness}, pulse {o['pulse']['duration']} {o['pulse']['unit']}, time in {o['time_unit']}"]
    if tool == "convert_units":
        return [f"convert_units: {a['value']} {a['from_unit']} = {o['value']} {o['unit']}"]
    if tool.startswith("fit_"):
        bi = f", Bi {o['bi']}" if "bi" in o else ""
        return [f"{tool}(L {a['thickness_m']} m, pulse {a.get('pulse_s', 0)} s): {ALPHA} {o['alpha_m2_s']}{bi}, rms {o['rms_K']} K"]
    if tool.startswith("simulate_"):
        _, s, stab = settings(rec)
        return [f"{tool}({o['scheme']}, N {s['n']}, dt {s['dt']:.3g} s, r(1+Bi/N) {stab['r_boundary']:.3g}): t½ {o['t_half_s']} s"]
    if tool == "ask_engineer":
        asked = textwrap.wrap(f"ask_engineer({a['topic']}): “{a['question']}”", 100, subsequent_indent="    ")
        return [*asked, f"answer: “{o['answer']}”"]
    roles = ("fit_call", "confirmation_call", "refinement_call")
    cites = ", ".join(f"{k.removesuffix('_call')} {a[k]}" for k in roles if a.get(k) is not None)
    return [f"report({a['outcome']}): {ALPHA} {a.get('alpha_m2_s')} ± {a.get('alpha_std_m2_s')} m²/s, {a.get('model')}; cites {cites}"]


def fig_walkthrough(path: Path, run: Run, title: str) -> None:
    plt = _plt()
    from matplotlib.patches import Rectangle

    cited = run.cited()
    items: list[tuple[str, dict[str, Any], list[str]]] = []
    for rec in run.log:
        items.append(("call", rec, _lines(rec)))
        if "notice" in rec["output"]:
            items.append(("notice", rec, textwrap.wrap(f"notice, returned with call {rec['seq']}: {rec['output']['notice']}", 104)))
    spans = []
    y = 0.0
    for what, rec, lines in items:
        spans.append((what, rec, lines, y, y + len(lines)))
        y += len(lines) + 0.4
    total = y
    height = 0.5 + 0.24 * total
    fig = plt.figure(figsize=(7.6, height))
    ax = fig.add_axes((0.0, 0.0, 1.0, (height - 0.5) / height))
    ax.set_xlim(0, 1)
    ax.set_ylim(total - 0.2, -0.2)
    ax.axis("off")
    turn_spans: dict[int, list[tuple[float, float]]] = {}
    for what, rec, lines, top, bottom in spans:
        if what == "notice":
            for j, line in enumerate(lines):
                ax.text(0.172, top + j + 0.5, line, fontsize=8, va="center", color=INK, style="italic")
            continue
        turn_spans.setdefault(run.turn_of[rec["seq"] - 1], []).append((top, bottom))
        role, failed = cited.get(rec["seq"]), rec["status"] != "ok"
        kind = KIND[rec["tool"]]
        outline = {"edgecolor": INK, "linewidth": 1.6} if role else {"edgecolor": GRID, "linewidth": 0.8}
        ax.add_patch(Rectangle((0.105, top), 0.885, bottom - top, facecolor="white", **outline))
        ax.add_patch(
            Rectangle(
                (0.105, top),
                0.03,
                bottom - top,
                facecolor=KIND_COLOR[kind],
                hatch="////" if failed else None,
                edgecolor="white" if failed else KIND_COLOR[kind],
                linewidth=0,
            )
        )
        ax.text(0.145, top + 0.5, f"{rec['seq']:>2}", fontsize=8, va="center", color=INK2)
        for j, line in enumerate(lines):
            ax.text(0.172, top + j + 0.5, line, fontsize=8, va="center", color=INK)
        tag = "503: not run" if failed else (f"cited: {role}" if role else "")
        if tag:
            ax.text(0.985, top + 0.5, tag, fontsize=8, va="center", ha="right", color=INK, weight="bold")
    for turn, sp in sorted(turn_spans.items()):
        a, b = min(s[0] for s in sp), max(s[1] for s in sp)
        ax.plot([0.092, 0.092], [a + 0.05, b - 0.05], color=INK2, linewidth=1.4, solid_capstyle="butt")
        ax.text(0.084, (a + b) / 2, f"turn {turn}", fontsize=8, va="center", ha="right", color=INK)
    fig.suptitle(title, fontsize=9.5, color=INK, x=0.01, ha="left", y=1.0 - 0.12 / height, va="top")
    _save(fig, path)


def fig_overview(path: Path) -> None:
    plt = _plt()
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch, Rectangle

    ordered = sorted(main_runs(), key=lambda r: (FAMILIES.index(r.family), ARMS.index(r.arm), r.inst.id, r.repeat))
    width = max(len(r.log) for r in ordered)
    fig, ax = plt.subplots(figsize=(7.6, 10.4))
    y = 0.0
    blocks: list[tuple[float, float, str, str]] = []
    for k, r in enumerate(ordered):
        if k and r.family != ordered[k - 1].family:
            y += 1.6
        elif k and r.arm != ordered[k - 1].arm:
            y += 0.6
        if k % 10 == 0:
            blocks.append((y, y + 9, r.family, r.arm))
        for rec in r.log:
            ax.add_patch(Rectangle((rec["seq"] - 0.45, y - 0.42), 0.9, 0.84, facecolor=KIND_COLOR[KIND[rec["tool"]]], linewidth=0))
            if rec["status"] != "ok":
                ax.plot([rec["seq"]], [y], marker="x", color=INK, markersize=3.4, markeredgewidth=0.9)
        y += 1.0
    ax.set_xlim(0.4, width + 0.6)
    ax.set_ylim(y, -1.0)
    ax.set_xticks(range(1, width + 1))
    ax.xaxis.tick_top()
    ax.xaxis.set_label_position("top")
    ax.set_xlabel("tool call (seq), one cell each")
    ax.set_yticks([])
    ax.grid(visible=False)
    for spine in ("left", "bottom", "top", "right"):
        ax.spines[spine].set_visible(False)
    transform = ax.get_yaxis_transform()
    right = {"ha": "right", "va": "center", "transform": transform}
    for top, bottom, fam, arm in blocks:
        if arm == "plain":
            ax.text(-0.06, bottom + 0.8, fam.replace("_", " "), fontsize=8.5, color=INK, weight="bold", **right)
        ax.text(0.0, (top + bottom) / 2, "plain" if arm == "plain" else "self-rep.", fontsize=8, color=INK2, **right)
    handles: list[Any] = [Patch(facecolor=KIND_COLOR[k], label=KIND_LABEL[k]) for k in KIND_COLOR]
    handles.append(Line2D([], [], marker="x", color=INK, linestyle="none", label="503: the call did not run"))
    fig.legend(handles=handles, loc="lower center", ncol=3, bbox_to_anchor=(0.55, 0.0))
    top = _title(fig, "All 160 main runs, one row each, a cell per tool call in order (grouped by family, then arm)")
    fig.subplots_adjust(left=0.23, right=0.98, top=top - 0.04, bottom=0.07)
    _save(fig, path, dpi=120)


def fig_turns(path: Path) -> None:
    plt = _plt()
    fig = plt.figure(figsize=(7.6, 7.8))
    grid = fig.add_gridspec(3, 2, height_ratios=[1, 1, 0.9], width_ratios=[1.6, 1])
    a1 = fig.add_subplot(grid[0, :])
    a2 = fig.add_subplot(grid[1, :])
    a3 = fig.add_subplot(grid[2, 0])
    a4 = fig.add_subplot(grid[2, 1])
    _arm_strips(a1, lambda r: r.header["turns"], size=10, integer=True)
    a1.set_ylabel("model turns per run")
    a1.set_ylim(3.3, 8.7)
    a1.legend(loc="lower left", bbox_to_anchor=(0.0, 1.0), ncol=2)
    _arm_strips(a2, lambda r: len(r.log), size=10, integer=True)
    a2.set_ylabel("tool calls per run")
    a2.set_ylim(5.3, 15.7)
    for ax in (a1, a2):
        _family_axis(ax)
    per_turn = {arm: Counter(n for r in main_runs() if r.arm == arm for n in Counter(r.turn_of).values()) for arm in ARMS}
    sizes = sorted({n for c in per_turn.values() for n in c})
    for k, arm in enumerate(ARMS):
        xs = [s - 0.2 + 0.4 * k for s in sizes]
        ys = [per_turn[arm][s] for s in sizes]
        a3.bar(xs, ys, width=0.36, color=ARM_COLOR[arm], label=ARM_LABEL[arm])
        for x, v in zip(xs, ys, strict=True):
            a3.text(x, v + 4, str(v), ha="center", va="bottom", fontsize=8, color=INK)
    a3.set_xticks(sizes)
    a3.set_xlabel("tool calls in one model turn")
    a3.set_ylabel("model turns")
    a3.set_ylim(0, max(max(c.values()) for c in per_turn.values()) * 1.2)
    a3.grid(axis="x", visible=False)
    total = {arm: sum(per_turn[arm].values()) for arm in ARMS}
    multi = {arm: sum(v for s, v in per_turn[arm].items() if s >= 2) for arm in ARMS}
    stops = Counter(str(c.get("stop_reason")) for c in journal() if c["event"] == "close" and c["run"].startswith("main/"))
    a4.axis("off")
    lines = ["Model turns that carried two or more calls:"]
    lines += [f"  {ARM_LABEL[a]}: {multi[a]} of {total[a]}" for a in ARMS]
    lines += ["", "Stop reasons of the main runs' model calls", "in the journal:"]
    lines += [f"  {reason}: {n}" for reason, n in sorted(stops.items())]
    a4.text(0.0, 0.95, "\n".join(lines), fontsize=8.5, va="top", color=INK)
    top = _title(fig, "How long the runs were: model turns and tool calls per run, and tool calls per model turn")
    fig.tight_layout(rect=(0, 0, 1, top))
    _save(fig, path)


def fig_transitions(path: Path) -> None:
    plt = _plt()
    from matplotlib.colors import LinearSegmentedColormap

    names = list(KIND)
    short = ["measured\ndata", "convert\nunits", "fit\nadiabatic", "fit heat\nloss"]
    short += ["simulate\nexplicit", "simulate\nimplicit", "ask\nengineer", "report"]
    cmap = LinearSegmentedColormap.from_list("blue", RAMP)
    cmap.set_bad("white")
    counts = {arm: np.zeros((len(names), len(names)), dtype=int) for arm in ARMS}
    for r in main_runs():
        for a, b in itertools.pairwise(x["tool"] for x in r.log):
            counts[r.arm][names.index(a), names.index(b)] += 1
    top = max(int(c.max()) for c in counts.values())
    fig, axes = plt.subplots(1, 2, figsize=(7.6, 5.2))
    for ax, arm in zip(axes, ARMS, strict=True):
        c = counts[arm]
        ax.imshow(np.ma.masked_equal(c, 0), cmap=cmap, vmin=1, vmax=top)
        for i, j in itertools.product(range(len(names)), repeat=2):
            if c[i, j]:
                ax.text(j, i, str(c[i, j]), ha="center", va="center", fontsize=8, color="white" if c[i, j] > 0.4 * top else INK)
        ax.set_xticks(range(len(names)), short, rotation=90)
        ax.set_yticks(range(len(names)), [s.replace("\n", " ") for s in short])
        ax.grid(visible=False)
        ax.set_title(ARM_LABEL[arm])
        ax.set_xlabel("the next call")
    axes[0].set_ylabel("a call")
    axes[1].set_yticklabels([])
    top = _title(fig, "Which tool call followed which: counts over all 80 main runs of each arm (blank: never)")
    fig.tight_layout(rect=(0, 0, 1, top))
    _save(fig, path)


def fig_tokens(path: Path) -> None:
    plt = _plt()
    rows = [r for r in turns_table()[1:] if r[0] == "main"]
    kinds = [("cache read", 11), ("cache write", 12), ("uncached input", 13), ("output, thinking included", 14)]
    turns = sorted({int(r[2]) for r in rows})
    counts = Counter(int(r[2]) for r in rows)
    fig, axes = plt.subplots(2, 2, figsize=(7.6, 5.8), sharex=True)
    for ax, (label, col) in zip(axes.flat, kinds, strict=True):
        data = [[int(r[col]) for r in rows if int(r[2]) == t] for t in turns]
        ax.boxplot(
            data,
            positions=turns,
            widths=0.55,
            whis=(0, 100),
            patch_artist=True,
            boxprops={"facecolor": "#efefef", "edgecolor": INK2, "linewidth": 0.8},
            whiskerprops={"color": INK2, "linewidth": 0.8},
            capprops={"color": INK2, "linewidth": 0.8},
            medianprops={"color": INK, "linewidth": 2.0},
        )
        ax.set_title(label)
        ax.set_ylabel("tokens per call")
        ax.set_ylim(bottom=0)
        ax.grid(axis="x", visible=False)
    for ax in axes[1]:
        ax.set_xticks(turns, [f"{t}\n({counts[t]})" for t in turns])
        ax.set_xlabel("model turn within its run (calls)")
    top = _title(
        fig,
        "Tokens per model call, by turn within the run: all 906 model calls of the main runs",
        "Median (dark line), middle half (box) and range (whiskers) of each turn's calls; the number of calls is under each turn.",
    )
    fig.tight_layout(rect=(0, 0, 1, top))
    _save(fig, path)


def fig_cost(path: Path) -> None:
    plt = _plt()
    rows = turns_table()[1:]
    fig = plt.figure(figsize=(7.6, 7.4))
    grid = fig.add_gridspec(2, 2)
    a1 = fig.add_subplot(grid[0, :])
    a2 = fig.add_subplot(grid[1, 0])
    a3 = fig.add_subplot(grid[1, 1])
    _arm_strips(a1, lambda r: facts()[r.name]["cost"])
    _family_axis(a1)
    a1.set_ylabel("settled cost per run ($)")
    a1.set_ylim(0.0, 0.24)
    per_arm = {arm: sum(facts()[r.name]["cost"] for r in main_runs() if r.arm == arm) for arm in ARMS}
    a1.legend([f"{ARM_LABEL[a]}: ${per_arm[a]:.2f} over 80 runs" for a in ARMS], loc="lower left", bbox_to_anchor=(0.0, 1.0), ncol=2)
    cumulative = np.cumsum([float(r[9]) for r in rows])
    pilot = sum(r[0] == "pilot" for r in rows)
    cap = stage_cap()
    a2.plot(np.arange(1, len(rows) + 1), cumulative, color=INK, linewidth=1.6)  # no arm colour: both arms, and the pilot
    a2.axhline(cap, color=INK, linewidth=1.0)
    a2.text(len(rows), cap - 1.5, f"the cap, ${cap:.2f}", fontsize=8, ha="right", va="top", color=INK)
    a2.axvline(pilot + 0.5, color=INK2, linewidth=0.9, linestyle=(0, (3, 2)))
    a2.text(pilot + 14, 30, f"the pilot's {pilot} calls:\n${cumulative[pilot - 1]:.2f}", fontsize=8, color=INK, va="center")
    a2.text(len(rows), cumulative[-1] + 2.0, f"${cumulative[-1]:.2f}", fontsize=8, ha="right", color=INK)
    a2.set_ylim(0, cap * 1.08)
    a2.set_xlim(0, len(rows) + 5)
    a2.set_xlabel("model call, in the journal's order")
    a2.set_ylabel("cumulative settled spend ($)")
    a2.set_title("Spend against the cap, the pilot included")
    for k, stage in enumerate(("pilot", "main")):
        vals = [100 * float(r[10]) for r in rows if r[0] == stage]
        a3.scatter(_jitter(len(vals), k, 0.5, 70 + k), vals, s=5, color=INK2, linewidths=0)  # the stage is its column
        a3.text(k, max(vals) + 0.4, f"largest {max(vals):.1f}%", fontsize=8, ha="center", va="bottom", color=INK)
    a3.set_xticks([0, 1], [f"pilot\n({pilot} calls)", f"main\n({len(rows) - pilot} calls)"])
    a3.set_xlim(-0.6, 1.9)
    a3.set_ylim(0, 16)
    a3.grid(axis="x", visible=False)
    a3.set_ylabel("settled charge / hold (%)")
    a3.set_title("Each model call's charge, as a share of its hold")
    top = _title(fig, "Spending, settled from each call's usage (runner.settled), all 929 model calls in the journal")
    fig.tight_layout(rect=(0, 0, 1, top))
    _save(fig, path)


def fig_time(path: Path) -> None:
    plt = _plt()
    start, end = stage_times()
    total = int((end - start).total_seconds())
    order = sorted(main_runs(), key=lambda r: facts()[r.name]["completion"])
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(7.6, 4.2), gridspec_kw={"width_ratios": [1.7, 1]})
    for arm in ARMS:
        xs = [k + 1 for k, r in enumerate(order) if r.arm == arm]
        ys = [facts()[r.name]["elapsed"] for r in order if r.arm == arm]
        a1.scatter(xs, ys, s=12, color=ARM_COLOR[arm], marker=ARM_MARKER[arm], linewidths=0, label=ARM_LABEL[arm])
    first = facts()[order[0].name]["elapsed"]
    a1.annotate(
        "the first run's is counted from the start\nstamp, so it includes the runner's start-up",
        xy=(1, first),
        xytext=(4, 66),
        fontsize=8,
        color=INK,
        arrowprops={"arrowstyle": "-", "color": INK2, "linewidth": 0.8, "relpos": (0.0, 0.0)},
    )
    a1.set_xlabel("run, in the order the runner ran them")
    a1.set_ylabel("estimated elapsed time (s)")
    a1.set_ylim(0, 75)
    a1.legend(loc="lower left", bbox_to_anchor=(0.0, 1.0), ncol=2)
    a1.text(
        160,
        4,
        f"measured total: {total // 3600} h {total % 3600 // 60} min {total % 60} s ({start:%H:%M:%S}Z to {end:%H:%M:%S}Z)",
        fontsize=8,
        ha="right",
        color=INK,
    )
    for arm in ARMS:
        rs = [r for r in main_runs() if r.arm == arm]
        a2.scatter(
            [r.header["turns"] + (-0.12 if arm == "plain" else 0.12) for r in rs],
            [facts()[r.name]["elapsed"] for r in rs],
            s=12,
            color=ARM_COLOR[arm],
            marker=ARM_MARKER[arm],
            linewidths=0,
        )
    a2.set_xlabel("model turns in the run")
    a2.set_ylim(0, 75)
    a2.set_title("Against the run's model turns")
    top = _title(
        fig,
        "Estimated elapsed time per run, inferred from successive completion timestamps",
        "Not measured per run: each run's estimate is the time between its transcript's completion and the previous one's. "
        "The stage's total is measured; each model call's latency was not recorded.",
    )
    fig.tight_layout(rect=(0, 0, 1, top))
    _save(fig, path)


def fig_self_reporting(path: Path) -> None:
    plt = _plt()
    fig = plt.figure(figsize=(7.6, 7.0))
    grid = fig.add_gridspec(2, 1, height_ratios=[1, 2.6])
    a1, a2 = fig.add_subplot(grid[0]), fig.add_subplot(grid[1])
    provided = {arm: Counter[str]() for arm in ARMS}
    for r in main_runs():
        for name, seen in grading.tool_provided(r.log).items():
            provided[r.arm][f"{name} available"] += seen["available"]
            provided[r.arm][f"{name} cited"] += seen["cited"]
    diag = list(grading.TOOL_PROVIDED)
    for i, name in enumerate(diag):
        for k, arm in enumerate(ARMS):
            y = len(diag) - 1 - i + (0.18 if k == 0 else -0.18)
            avail, cited = provided[arm][f"{name} available"], provided[arm][f"{name} cited"]
            a1.barh([y], [avail], height=0.32, color=ARM_COLOR[arm])
            a1.text(avail + 1.5, y, f"{avail} available, {cited} cited", fontsize=8, va="center", color=INK)
    a1.set_yticks(range(len(diag)), [d.replace("_", " ") for d in reversed(diag)])
    a1.set_xlim(0, 125)
    a1.set_xticks([0, 20, 40, 60, 80])
    a1.grid(axis="y", visible=False)
    a1.set_title("Diagnostics the self-reporting tools added (runs of 80)")

    def accepted(r: Run) -> tuple[str, ...]:
        """The models the oracle accepts for the run's instance."""
        assert r.inst.oracle is not None
        return tuple(r.inst.oracle.intervals)

    def reported(model: str, models: tuple[str, ...]) -> Any:
        return lambda r: r.report["model"] == model and accepted(r) == models

    only, both = ("heat_loss",), ("adiabatic", "heat_loss")
    n_only, n_both = (sum(accepted(r) == m for r in main_runs() if r.arm == "plain") for m in (only, both))
    decisions: list[tuple[str, Any]] = [
        ("passed every check that applies", lambda r: all(v["result"] != grading.FAIL for v in r.grade.values())),
        (f"reported heat loss, where only heat loss is accepted ({n_only})", reported("heat_loss", only)),
        (f"reported adiabatic, where both models are accepted ({n_both})", reported("adiabatic", both)),
        ("confirmed with Crank-Nicolson", lambda r: facts()[r.name]["conf_scheme"] == "crank_nicolson"),
        ("confirmed with the explicit solver", lambda r: facts()[r.name]["conf_scheme"] == "explicit"),
        (f"refined: cells {TIMES_SIGN}2, step {TIMES_SIGN}2", lambda r: round(facts()[r.name]["step_factor"], 1) == 2.0),
        (f"refined: cells {TIMES_SIGN}2, step {TIMES_SIGN}4 to {TIMES_SIGN}4.3", lambda r: round(facts()[r.name]["step_factor"], 1) > 3.9),
        ("asked the engineer about the thickness", lambda r: "thickness" in facts()[r.name]["asked"]),
        ("asked the engineer about the procedure", lambda r: "procedure" in facts()[r.name]["asked"]),
    ]
    for i, (_, test) in enumerate(decisions):
        for k, arm in enumerate(ARMS):
            y = len(decisions) - 1 - i + (0.18 if k == 0 else -0.18)
            n = sum(bool(test(r)) for r in main_runs() if r.arm == arm)
            a2.barh([y], [n], height=0.32, color=ARM_COLOR[arm], label=ARM_LABEL[arm] if i == 0 else None)
            a2.text(n + 1.0, y, str(n), fontsize=8, va="center", color=INK)
    a2.set_yticks(range(len(decisions)), [d[0] for d in reversed(decisions)])
    a2.set_xlim(0, 90)
    a2.set_xticks([0, 20, 40, 60, 80])
    a2.set_xlabel("runs of 80")
    a2.grid(axis="y", visible=False)
    a2.set_title("What the agent did in each arm (runs of 80)")
    fig.legend(handles=_arm_handles(), loc="lower center", ncol=2, bbox_to_anchor=(0.5, 0.0))
    top = _title(fig, "The comparison: the same model, effort and records, with plain or self-reporting tools")
    fig.tight_layout(rect=(0, 0.04, 1, top))
    _save(fig, path)


def figure_list() -> list[tuple[str, Any]]:
    """Every figure, in the order REPORT.md shows them."""
    heat_loss = typical_heat_loss()
    turns, calls = heat_loss.header["turns"], len(heat_loss.log)
    heat_loss_title = f"A heat-loss run, {heat_loss.name}: {turns} model turns, {calls} tool calls (both the family's medians)"
    revised, outage = by_name()[WALKTHROUGH_REVISED], by_name()[WALKTHROUGH_OUTAGE]
    return [
        ("measurement.png", fig_measurement),
        ("value-graded.png", fig_value),
        ("uncertainty.png", fig_uncertainty),
        ("residuals.png", fig_residuals),
        ("convergence.png", fig_convergence),
        ("careless-work.png", fig_careless),
        ("stability.png", fig_stability),
        ("default-step.png", fig_default_step),
        ("value-missing-thickness.png", fig_missing_thickness),
        ("recovery.png", fig_recovery),
        ("self-reporting.png", fig_self_reporting),
        ("walkthrough-heat-loss.png", lambda p: fig_walkthrough(p, heat_loss, heat_loss_title)),
        ("walkthrough-revised.png", lambda p: fig_walkthrough(p, revised, f"A corrected record, {revised.name}")),
        ("walkthrough-outage.png", lambda p: fig_walkthrough(p, outage, f"A tool outage, {outage.name}")),
        ("runs-overview.png", fig_overview),
        ("turns-and-calls.png", fig_turns),
        ("transitions.png", fig_transitions),
        ("tokens.png", fig_tokens),
        ("cost.png", fig_cost),
        ("time.png", fig_time),
    ]


def draw_figures(out: Path) -> list[str]:
    out.mkdir(parents=True, exist_ok=True)
    drawn = []
    for name, draw in figure_list():
        draw(out / name)
        drawn.append(name)
    return drawn


# --- writing and checking ------------------------------------------------------------------------------------------


def compare(fresh: Path, kept: Path, skip: tuple[str, ...] = ()) -> list[str]:
    """What differs between a fresh render and the committed folder, file by file; `skip` names files not written here."""
    out = []
    names = sorted(({p.name for p in fresh.iterdir()} | {p.name for p in kept.iterdir() if p.is_file()}) - set(skip))
    for name in names:
        rel = f"{kept.relative_to(ROOT)}/{name}" if kept.is_relative_to(ROOT) else str(kept / name)
        if not (kept / name).exists():
            out.append(f"{rel} is missing: run python scripts/report.py")
        elif not (fresh / name).exists():
            out.append(f"{rel} is no longer written: delete it")
        elif (kept / name).read_bytes() != (fresh / name).read_bytes():
            out.append(f"{rel} differs from a fresh render: run python scripts/report.py")
    return out


def check(data: Path = DATA, figures: Path = FIGURES) -> list[str]:
    """What differs from a fresh render; empty when everything reproduces. The tables are compared everywhere; the
    figures only where scripts/validate.py finds the environment pylock.toml pins."""
    with tempfile.TemporaryDirectory() as scratch:
        fresh = Path(scratch)
        write_tables(fresh / "data")
        problems = compare(fresh / "data", data, GIVEN)
        if not VALIDATE.off_lock():
            draw_figures(fresh / "figures")
            problems += compare(fresh / "figures", figures)
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true", help="fail if a table, or a figure where the lock is installed, is out of date")
    args = parser.parse_args(argv)
    if args.check:
        problems, differences = check(), VALIDATE.off_lock()
        if differences:
            how = differences[0] if len(differences) == 1 else f"{len(differences)} differences; the first: {differences[0]}"
            print(f"the figures were not redrawn: this is not the environment pylock.toml pins ({how})")
        matched = "the report's tables match" if differences else "the report's tables and figures match"
        print("\n".join(problems) if problems else f"{matched} the committed runs", file=sys.stderr if problems else sys.stdout)
        return 1 if problems else 0
    written = write_tables(DATA)
    drawn = draw_figures(FIGURES)
    print(f"wrote {len(written)} files in {DATA.relative_to(ROOT)} and {len(drawn)} figures in {FIGURES.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
