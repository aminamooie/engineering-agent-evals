"""The original score and new, separately denominated numerical evidence diagnostics."""

from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Any

from followup import models as m
from recovery import history

from engevals import grading, harness, prereg, runner
from engrecovery.contracts import Row

from .authority import H, S, ledger_problems, original, review_id, verify_admissions


def cited_pair(log: list[Row]) -> tuple[Row, Row, Row] | None:
    if not log or log[-1]["tool"] != "report" or log[-1]["status"] != "ok":
        return None
    report = log[-1]["args"]
    pair = []
    for k in ("confirmation_call", "refinement_call"):
        i = report.get(k)
        if type(i) is not int or not 1 <= i < len(log):
            return None
        c = log[i - 1]
        if c["seq"] != i or c["status"] != "ok" or not c["tool"].startswith("simulate_"):
            return None
        pair.append(c)
    if pair[0]["seq"] == pair[1]["seq"] or type(report.get("t_half_sim_s")) not in (int, float):
        return None
    return report, pair[0], pair[1]


def read_one(path: Path, cases: dict[str, Any]) -> Row:
    header, log = harness.read_transcript(path)
    reviewed = header["ending"] in prereg.GRADED_ENDINGS
    grades = grading.grade(cases[header["instance"]], log) if reviewed else {}
    r = dict(
        run=header["run"],
        model=header["model"],
        case=header["instance"],
        arm=header["variant"],
        sha256=harness.sha256(path),
        ending=header["ending"],
        turns=header["turns"],
        tool_calls=len(log),
        graded=reviewed,
        passed=bool(reviewed and prereg.passes(grades)),
        failed_checks=[k for k, g in grades.items() if g["result"] == grading.FAIL],
        reported=header["ending"] == "reported",
        source=None,
        unassessed="no distinct cited successful pair",
        evidence=None,
        receipt=None,
    )
    pair = cited_pair(log)
    if not pair or not r["reported"]:
        return r
    report, a, b = pair
    submitted = report["t_half_sim_s"]
    first = a["output"]["t_half_s"]
    second = b["output"]["t_half_s"]
    r["source"] = history.source(submitted, first, second)
    r["receipt"] = dict(confirmation=a["seq"], refinement=b["seq"], first=first, second=second, submitted=submitted)
    if history.physics(a) != history.physics(b) or a["args"]["t_end_s"] != b["args"]["t_end_s"]:
        r["unassessed"] = "nonmatching physical inputs or durations"
        return r
    # The original auditor requires matching measurement windows and physical inputs.
    # Missing citations and different experiments keep a separate denominator.
    try:
        diagnostics = history.describe(path, cases)
    except ValueError as exc:
        if str(exc) != "outside the checked range for the image sum":
            raise
        r["unassessed"] = "outside the independently checked range"
        return r
    r["unassessed"] = None
    if diagnostics["registered_pass"] != r["passed"] or diagnostics["source_match"] != r["source"]:
        raise ValueError("supplement and stored scoring disagree")
    r["evidence"] = {
        k: diagnostics[k]
        for k in (
            "insulated",
            "worst_curve_pct",
            "curve_flag",
            "window_shift_pct",
            "window_flag",
            "longer_replacement",
            "earlier_short_calls",
            "timing_error_pct",
            "other_time_control_pass",
            "plus_1pct_control_pass",
        )
    }
    return r


def aggregate(rows: list[Row]) -> Row:
    comparable = [r for r in rows if r["evidence"] is not None]
    source = Counter(r["source"] for r in rows if r["source"] is not None)
    return dict(
        runs=len(rows),
        graded=sum(r["graded"] for r in rows),
        passes=sum(r["passed"] for r in rows),
        reported=sum(r["reported"] for r in rows),
        failures=dict(Counter(f for r in rows for f in r["failed_checks"])),
        tool_calls=sum(r["tool_calls"] for r in rows),
        citation_assessable=sum(source.values()),
        exact_confirmation=source["confirmation"] + source["both"],
        refinement_only=source["refinement"],
        exact_both=source["both"],
        neither=source["neither"],
        physics_assessable=len(comparable),
        unassessed=dict(Counter(r["unassessed"] for r in rows if r["unassessed"])),
        exactly_cited_pass=sum(r["passed"] and r["source"] in ("confirmation", "both") for r in rows),
        bad_curve=sum(r["evidence"]["curve_flag"] for r in comparable),
        short_window=sum(r["evidence"]["window_flag"] for r in comparable),
        longer_replacements=sum(r["evidence"]["longer_replacement"] for r in comparable),
        exact_and_physical=sum(
            r["source"] in ("confirmation", "both") and not r["evidence"]["curve_flag"] and not r["evidence"]["window_flag"]
            for r in comparable
        ),
        stricter_pass=sum(
            r["passed"] and r["source"] in ("confirmation", "both") and not r["evidence"]["curve_flag"] and not r["evidence"]["window_flag"]
            for r in comparable
        ),
    )


def audit(root: Path, key: str, stage: str, *, replay: bool = True) -> Row:
    paths = [root / (run + ".jsonl") for run, _, _ in m.plan_of(H if key == m.OPUS else key, stage)]
    available = [p for p in paths if p.is_file()]
    cases = harness.load_cases()
    if replay and (errors := harness.replay(cases, available)):
        raise ValueError(errors[0])
    idx = {c.id: c for c in cases}
    rows = [read_one(p, idx) for p in available]
    if any(r["model"] != key for r in rows):
        raise ValueError("model does not match comparison arm")
    return dict(
        model=key,
        stage=stage,
        planned=len(paths),
        replayed=len(available) if replay else 0,
        totals=aggregate(rows),
        by_tool={k: aggregate([r for r in rows if r["arm"] == k]) for k in ("plain", "self_reporting")},
        rows=rows,
    )


def bill(key: str, stage: str) -> Row:
    root = m.folder(key) if key != m.OPUS else m.opus_record()
    ledger = m.ledger_of(root, m.CAPS.get(key, 100))
    value = m.spending(ledger.rows, stage)
    return dict(
        usage_usd=value.usage_total,
        reserved_usd=value.reserved_total,
        calls=value.calls,
        unpriced=value.unpriced,
        max_run_usd=max(value.per_run(), default=0.0),
    )


def stage_report(key: str, stage: str) -> Row:
    if key == m.OPUS:
        packet = audit(m.opus_record(), key, stage)
        packet["spending"] = bill(key, stage)
        return packet
    ledger_problems(key)
    root = m.folder(key)
    with m.swap(key):
        packet = audit(root, key, stage)
        packet["spending"] = bill(key, stage)
        if stage == "pilot" and packet["totals"]["graded"] == 4:
            ledger = m.ledger_of(root, m.CAPS[key])
            cost, why = runner.pilot_cost(ledger, root)
            if cost is None:
                raise ValueError("no settled pilot: " + why)
            packet["forecast"] = dict(
                mean_mix_usd=packet["spending"]["usage_usd"] * 40, registered_max_per_run_usd=cost * 160, remaining_runs=160
            )
    if stage == "pilot" and (root / "PILOT_READ.md").is_file() and packet["totals"]["graded"] == 4:
        packet["review_sha256"] = review_id(key)
    return packet


def report(reg: str) -> Row:
    original()
    verify_admissions(reg)
    rows = {}
    pooled = {}
    states = {}
    for key in (m.OPUS, H, S):
        if key != m.OPUS:
            ledger_problems(key)
            states[key] = m.state(key)
            if m.interrupted(key):
                raise ValueError("incomplete calls need reconciliation")
        root = m.opus_record() if key == m.OPUS else m.folder(key)
        if not root.exists():
            continue
        packet = stage_report(key, "main")
        if key == m.OPUS:
            runs = m.collect(key, root)
        else:
            with m.swap(key):
                runs = m.collect(key, root, states[key])
        if packet["totals"]["passes"] != sum(runs.passed.values()) or packet["totals"]["graded"] != sum(runs.graded.values()):
            raise ValueError("independent counts differ")
        if (key == m.OPUS or states[key] == "finished") and (len(runs.pooled) != 40 or packet["totals"]["graded"] != 160):
            raise ValueError("incomplete paired sample")
        pooled[key] = runs.pooled
        rows[key] = dict(aggregate=packet["totals"], by_tool=packet["by_tool"], paid=packet["spending"], curves=dict(runs.curves))
    outcomes = m.compare(pooled[m.OPUS], pooled, 40, states) if all(s in m.CLOSED for s in states.values()) else None
    return dict(registration=reg, states=states, models=rows, inference=outcomes)
