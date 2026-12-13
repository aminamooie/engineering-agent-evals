"""Exercise the returned value, including refusal and the numerical work it costs."""

import csv
import io
import json
import sys
from dataclasses import replace

import numpy as np
import pytest

from engevals.tools import SCHEMAS

from . import tool
from .compare import EXAMPLE, HERE, error, records
from .guard import solve
from .score_tool import boundary_cases, summarize_tool
from .tool import checked_flash, definition, evaluate, inspect, main

SAMPLE = {"alpha_m2_s": 1e-6, "thickness_m": 0.001, "t_end_s": 0.45, "n_cells": 16}


def test_descriptor_does_not_change_the_original_tool():
    schema = definition()["input_schema"]
    assert "bi" not in schema["properties"]
    assert "bi" in SCHEMAS["simulate_explicit"]["properties"]
    assert "insulated" in definition()["description"]


def test_a_stable_shape_costs_one_solve_only():
    request = {**SAMPLE, "dt_s": 0.25 / 16**2}
    r = checked_flash(request)
    assert r["status"] == "unchanged" and r["retry_steps"] == 0
    assert r["result"] == solve(request).output


@pytest.mark.parametrize(
    "override",
    [
        {"n_cells": True},
        {"t_end_s": 1e-20},
        {"bi": 0.2},
        {"thickness_m": 0},
        {"dt_s": 1e-20},
        {"dt_s": 0.02},
        {"pulse_s": float("nan")},
        {"mystery": 1},
    ],
)
def test_invalid_or_cooling_requests_have_no_number(override):
    r = checked_flash(SAMPLE | override)
    assert r["status"] == "invalid" and "result" not in r and r["reason"]


def test_decline_between_samples_is_observable():
    base = solve(SAMPLE)
    flat = np.ones_like(base.run.rear)
    flat[37] = 0.99
    fake = replace(base, run=replace(base.run, rear=flat))
    assert inspect(fake) == ("fall",)
    flat[37] = np.nan
    assert inspect(fake) == ("invalid",)


def test_both_citations_from_the_saved_warning_get_new_evidence():
    cases = [c for c in records()[0] if c.name == EXAMPLE and c.cited]
    assert [c.seq for c in cases] == [9, 10]
    for c, method in zip(cases, ("split", "half"), strict=True):
        d = evaluate(c.args)
        reply = d.reply()
        assert reply["method"] == method and reply["status"] == "recovered"
        assert d.retry is not None and d.selected is d.retry
        assert reply["result"] == d.retry.output != d.first.output
        assert reply["total_steps"] == d.first.steps + d.retry.steps
        assert error(d.first) == pytest.approx(0.0337131 if c.seq == 9 else 0.378208, abs=1e-6)
        assert error(d.retry) < 0.01
        assert max(d.first.steps, d.retry.steps) <= 60000


def test_another_failed_check_withholds_both_results(monkeypatch):
    called = []

    def broken(a):
        called.append(a)
        return solve(SAMPLE)

    monkeypatch.setattr(tool, "solve", broken)
    r = checked_flash(SAMPLE)
    assert len(called) == 2 and called[1]["dt_s"] < 0.5 / 16**2
    assert r["status"] == "withheld" and "retry failed" in r["reason"]
    assert "result" not in r and "t_half_s" not in str(r)
    assert r["total_steps"] == 2 * r["original_steps"]


def test_budget_boundary_returns_no_number_and_cli_signals_refusal(monkeypatch, capsys):
    cases = list(boundary_cases())
    assert len(cases) == 87
    request = next(c.args for c in cases if c.name == "steps60000-w0")
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(request)))
    assert main() == 3
    out = json.loads(capsys.readouterr().out)
    assert out["status"] == "withheld" and out["total_steps"] == 60000
    assert "result" not in out and "no room" in out["reason"]


def test_cli_invalid_request_is_a_json_error(monkeypatch, capsys):
    for invalid in ("not json", "[]", "null", "{}"):
        monkeypatch.setattr(sys, "stdin", io.StringIO(invalid))
        assert main() == 2
        assert json.loads(capsys.readouterr().out)["status"] == "invalid"


def test_all_stored_output_summaries_include_refusals():
    with (HERE / "tool.csv").open() as f:
        rows = list(csv.DictReader(f))
    expected = json.loads((HERE / "tool-results.json").read_text())
    for row in rows:
        for k in ("before", "after", "original_steps", "total_steps"):
            row[k] = int(row[k])
        if row["status"] == "withheld":
            assert row["after"] == 0 and row["returned_error"] == ""
    assert len(rows) == 129 + 128 + 96 + 87
    for label, metrics in expected.items():
        selected = [r for r in rows if r["set"] == label or (label == "cited" and r["cited_as"])]
        assert metrics == summarize_tool(selected)
        assert metrics["tool_usable"] == metrics["inputs"] - metrics["withheld"] - metrics["out_of_tolerance_returned"]
