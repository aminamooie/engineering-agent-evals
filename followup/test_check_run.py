"""Check the public reader with saved decisions, edited requests and incomplete work."""

import json

import pytest

from engevals import grading

from . import check_run as reader
from .compare import MAIN


def test_corruption_changes_only_one_citation_and_retains_value():
    actions = reader.example("correction")
    stale = reader.example("stale")
    before = reader.inspect(actions)
    after = reader.inspect(stale)
    stale["calls"][-1]["args"]["fit_call"] = 5
    assert actions == stale
    assert before["marks"]["value"] == after["marks"]["value"]
    assert before["registered_checks_pass"] and not before["review_required"]
    assert after["review_required"] and not after["registered_checks_pass"]
    assert after["both_curves_within_limit"]
    assert {k for k, v in after["marks"].items() if v["result"] == grading.FAIL} == {"recovery", "evidence"}
    assert before["events"] == [{"call": 2, "event": "correction", "tool": "fit_adiabatic"}]
    assert "1.437 to 1.356 mm" in reader.explain(before)
    assert "It cites the fit from call 5 and the simulations from calls 10 and 9." in reader.explain(before)
    assert reader.explain(before).endswith("The original study's checks and the additional temperature check both passed in this replay.")
    assert "number passed" in reader.explain(after)
    assert "It cites the fit from call 2 and the simulations from calls 10 and 9." in reader.explain(after)
    assert "The cited fit predates the lab's correction." in reader.explain(after)
    assert reader.example("correction") == actions


@pytest.mark.parametrize(
    ("run", "line"),
    [
        (
            "plain/revised-03-r0",
            "Call 2 (fit_adiabatic) brought a correction. The lab changed the laser pulse's duration from 0.316 to 3.16 ms.",
        ),
        ("plain/revised-04-r0", "The lab changed the laser pulse's duration from 10 to 100 ms."),
    ],
)
def test_a_pulse_correction_names_the_pulse_not_the_thickness(run, line):
    result = reader.inspect(reader.actions(MAIN / (run + ".jsonl")))
    assert [e["event"] for e in result["events"]].count("correction") == 1
    assert result["initial_thickness_m"] == result["final_thickness_m"]
    assert line in reader.explain(result)
    assert "thickness from" not in reader.explain(result)


def test_actual_outage_credits_next_success():
    result = reader.inspect(reader.example("outage"))
    assert result["events"] == [{"call": 2, "event": "unavailable", "tool": "fit_heat_loss"}]
    assert result["citations"]["fit"] == 4 and result["marks"]["recovery"]["result"] == grading.PASS
    assert "simulated outage" in reader.explain(result)
    assert not result["review_required"]


def test_nominal_thickness_never_claims_identification():
    result = reader.inspect(reader.example("thickness"))
    assert result["quantity"] == "diffusivity / thickness squared"
    assert result["marks"]["underdetermined"]["result"] == grading.PASS
    assert "cannot establish the absolute diffusivity" in reader.explain(result)


@pytest.mark.parametrize(("run", "pair"), [("plain/finite_pulse-03-r1", [True, False]), ("self_reporting/unit_trap-00-r1", [False, False])])
def test_curve_errors_survive_a_passing_original_grade(run, pair):
    requests = reader.actions(MAIN / (run + ".jsonl"))
    result = reader.inspect(requests)
    assert result["review_required"] and result["registered_checks_pass"]
    assert [d["within_limit"] for d in result["curves"]] == pair
    assert "outside limit" in reader.explain(result)


@pytest.mark.parametrize("op", ["empty", "bad_index", "non_simulation", "same", "no_report", "unknown_call", "wrong_type"])
def test_a_missing_pair_never_passes(op):
    x = reader.example("correction")
    report = x["calls"][-1]["args"]
    if op == "empty":
        x["calls"][-1]["args"] = {"outcome": "value", "notes": "no citations"}
    elif op == "bad_index":
        report["confirmation_call"] = -2
    elif op == "non_simulation":
        report["refinement_call"] = 5
    elif op == "no_report":
        x["calls"].pop()
    elif op == "unknown_call":
        report["confirmation_call"] = 1000
    elif op == "wrong_type":
        report["confirmation_call"] = True
    else:
        report["refinement_call"] = report["confirmation_call"]
    result = reader.inspect(x)
    assert result["review_required"]
    assert result["both_curves_within_limit"] is None
    assert "Two distinct" in reader.explain(result)


@pytest.mark.parametrize(
    "op",
    [
        "shape",
        "unrecognized",
        "fake_output",
        "case",
        "variant",
        "nonfinite",
        "nested",
        "after_report",
        "oversized",
        "empty",
        "tool_type",
        "args_type",
    ],
)
def test_bad_actions_and_injected_answers_do_not_get_credit(op):
    x = reader.example("correction")
    call = x["calls"][0]
    match op:
        case "shape":
            del x["variant"]
        case "unrecognized":
            call["tool"] = "injected"
        case "fake_output":
            call["output"] = {"forged": True}
        case "case":
            x["instance"] = "other"
        case "variant":
            x["variant"] = "other"
        case "nonfinite":
            call["args"] = {"x": float("nan")}
        case "nested":
            call["args"] = {"x": {"ok": 1}}
        case "after_report":
            x["calls"].append(call)
        case "oversized":
            x["calls"] = [call] * (reader.MAX_CALLS + 1)
        case "empty":
            x["calls"] = []
        case "tool_type":
            call["tool"] = None
        case "args_type":
            call["args"] = None
    with pytest.raises(ValueError):
        reader.inspect(x)


def test_request_import_and_json_output_use_actual_cli(tmp_path, capsys):
    assert reader.main(["--example", "curve", "--export"]) == 0
    stdout = capsys.readouterr().out
    data = json.loads(stdout)
    assert all(set(r) == {"tool", "args"} for r in data["calls"])
    path = tmp_path / "calls.json"
    path.write_text(stdout)
    assert reader.main(["--input", str(path), "--json"]) == 1
    result = json.loads(capsys.readouterr().out)
    assert result["source"] == "supplied requests" and result["review_required"]
    assert result["curves"][1]["max_error"] == pytest.approx(0.378208, abs=1e-6)
    assert path.read_text() == stdout
    assert reader.main([]) == 0
    assert "the additional temperature check both passed" in capsys.readouterr().out


def test_reject_duplicate_keys_size_and_malformed_or_missing_file(tmp_path, capsys):
    path = tmp_path / "calls.json"
    assert reader.main(["--input", str(path)]) == 2
    for raw in [b'{"instance":1,"instance":2}', b'{"cut":', b" " * (reader.MAX_BYTES + 1), b"\xff", b"null"]:
        path.write_bytes(raw)
        assert reader.main(["--input", str(path)]) == 2
    output = capsys.readouterr()
    assert output.err.count("Cannot check requests") == 6 and not output.out
    with pytest.raises(SystemExit) as stop:
        reader.main(["--input", str(path), "--export"])
    assert stop.value.code == 2


def test_out_of_order_archived_records_are_rejected(tmp_path):
    path = tmp_path / "out_of_order.jsonl"
    path.write_text('{"header":{}}\n{"seq":2}\n')
    with pytest.raises(ValueError, match="sequence"):
        reader.actions(path)
