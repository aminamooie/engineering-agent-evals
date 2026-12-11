"""The paid runner, tested only through fake transports: nothing here reaches the network."""

from __future__ import annotations

import importlib.util
import json
import math
import os
import shutil
import subprocess
import sys
from collections import Counter
from importlib import metadata
from pathlib import Path
from typing import Any

import pytest

pytest.importorskip("anthropic")

import anthropic
import httpx2
from anthropic.lib.credentials import CredentialsFile

from engevals import grading, harness, prereg, runner
from engevals.instances import Instance
from engevals.tools import MAX_FO, MAX_STEPS, VARIANTS, tool_specs

API = "https://api.anthropic.com"
REAL_ORACLE = getattr(runner, "oracle_problems", None)


@pytest.fixture(autouse=True)
def _oracle_reproduces(monkeypatch: pytest.MonkeyPatch) -> None:
    """The stages' tests here do not depend on the plotting environment; the real check is tested on its own below."""
    monkeypatch.setattr(runner, "oracle_problems", lambda: (), raising=False)


@pytest.fixture(scope="module")
def cases() -> dict[str, Instance]:
    return {c.id: c for c in harness.load_cases()}


def scripted(arm: str, variant: str, instance_id: str) -> runner.ScriptedModel:
    _, log = harness.read_transcript(harness.transcript_path(arm, variant, instance_id))
    return runner.ScriptedModel([(r["tool"], r["args"]) for r in log])


def client_for(handler: Any, **kwargs: Any) -> anthropic.Anthropic:
    return runner.make_client(httpx2.MockTransport(handler), api_key="test", **kwargs)


def no_sleep(_: float) -> None:
    return None


def test_the_boundary_lets_out_four_routes_and_refuses_the_rest() -> None:
    reached: list[str] = []

    def answer(request: httpx2.Request) -> httpx2.Response:
        reached.append(f"{request.method} {request.url.path}")
        return httpx2.Response(200, json={})

    http = httpx2.Client(transport=runner.Boundary(httpx2.MockTransport(answer)))
    allowed = ["POST /v1/messages", "POST /v1/messages/count_tokens", "GET /v1/models/claude-opus-5-5", "POST /v1/oauth/token"]
    for route in allowed:
        method, path = route.split()
        assert http.request(method, API + path).status_code == 200
    refused = [
        ("POST", API + "/v1/messages/batches"),
        ("GET", API + "/v1/models"),
        ("DELETE", API + "/v1/files/f"),
        ("POST", "https://example.com/v1/messages"),
        # the pre-spend review (item 11): only HTTPS, only port 443
        ("POST", "http://api.anthropic.com/v1/messages"),
        ("POST", "https://api.anthropic.com:8443/v1/messages"),
        ("POST", "http://api.anthropic.com:443/v1/messages"),
    ]
    for method, url in refused:
        with pytest.raises(runner.BoundaryRefused):
            http.request(method, url)
    assert reached == allowed


REPLAYED = [
    "careful/plain/heat_loss-01",
    "careful/self_reporting/tool_unavailable-00",
    "hasty/plain/revised-03",
    "careful/self_reporting/missing_thickness-03",
]


@pytest.mark.parametrize("key", REPLAYED)
def test_the_runner_reproduces_scripted_runs_at_no_cost(cases: dict[str, Instance], key: str) -> None:
    result = runner.replay_one(cases, harness.TRANSCRIPTS / f"{key}.jsonl")
    _, log = harness.read_transcript(harness.TRANSCRIPTS / f"{key}.jsonl")
    assert result["ending"] == "reported" and result["turns"] == len(log)
    assert result["same_log"] and result["same_grades"] and not result["shows_instance_id"]


def test_both_arms_send_the_same_requests_except_for_tool_results(cases: dict[str, Instance]) -> None:
    sent: dict[str, list[dict[str, Any]]] = {}
    for variant in VARIANTS:
        fake = scripted("careful", variant, "revised-01")
        runner.run_one(client_for(fake), cases["revised-01"], variant, "t", runner.Ledger(None, runner.REPLAY_CAP), no_sleep)
        sent[variant] = [json.loads(b) for b in fake.bodies]

    def blank(body: dict[str, Any]) -> dict[str, Any]:
        for m in body["messages"]:
            for block in m["content"] if isinstance(m["content"], list) else []:
                if block.get("type") == "tool_result":
                    block["content"] = "..."
        return body

    plain, self_reporting = sent["plain"], sent["self_reporting"]
    assert plain[0] == self_reporting[0] and plain != self_reporting
    assert [blank(b) for b in plain] == [blank(b) for b in self_reporting]
    first = plain[0]
    assert (first["model"], first["max_tokens"], first["stream"]) == (runner.MODEL, runner.MAX_TOKENS, True)
    assert first["thinking"] == {"type": "adaptive"} and first["output_config"] == {"effort": runner.EFFORT}
    assert first["tools"] == tool_specs() and "fallbacks" not in first


def test_no_request_asks_for_eager_input_streaming(cases: dict[str, Instance]) -> None:
    # Round 2, part 2, item 6: with eager streaming the API sends a tool input unvalidated, and a broken one could
    # only go back rewritten. Under the buffered default a broken parameter arrives as a string.
    fake = scripted("careful", "self_reporting", "revised-01")
    counted: list[bytes] = []

    def answer(request: httpx2.Request) -> httpx2.Response:
        if request.url.path.endswith("/count_tokens"):
            counted.append(request.content)
        return fake(request)

    out = runner.run_one(client_for(answer), cases["revised-01"], "self_reporting", "t", runner.Ledger(None, runner.REPLAY_CAP), no_sleep)
    assert out.ending == "reported" and len(fake.bodies) == len(counted) == out.turns > 1
    assert not any(b"eager_input_streaming" in body for body in fake.bodies + counted)
    assert all("eager_input_streaming" not in tool for tool in runner.TOOLS)


def test_each_request_sends_back_every_assistant_turn_exactly_as_it_came(cases: dict[str, Instance]) -> None:
    # Round 2, part 2, item 6: an edited tool_use input can break a thinking block's binding to its conversation.
    inst = cases["heat_loss-01"]
    _, log = harness.read_transcript(harness.transcript_path("careful", "plain", inst.id))
    fake = scripted("careful", "plain", inst.id)
    out = runner.run_one(client_for(fake), inst, "plain", "t", runner.Ledger(None, runner.REPLAY_CAP), no_sleep)
    assert out.ending == "reported" and len(fake.bodies) == len(log)
    answered = [
        {"role": "assistant", "content": [{"type": "tool_use", "id": f"toolu_{k:03d}", "name": r["tool"], "input": r["args"]}]}
        for k, r in enumerate(log, 1)
    ]
    for k, body in enumerate(fake.bodies):
        assert json.loads(body)["messages"][1::2] == answered[:k]


def _events(blocks: list[tuple[dict[str, Any], list[dict[str, Any]]]], stop_reason: str = "tool_use") -> list[dict[str, Any]]:
    """A complete response holding the given blocks, each its start and its deltas, as the Messages API streams it."""
    usage = {"input_tokens": 10, "output_tokens": 1}
    message = {"id": "msg_t", "type": "message", "role": "assistant", "model": runner.MODEL, "content": [], "usage": usage}
    events: list[dict[str, Any]] = [{"type": "message_start", "message": {**message, "stop_reason": None, "stop_sequence": None}}]
    for i, (start, deltas) in enumerate(blocks):
        events.append({"type": "content_block_start", "index": i, "content_block": start})
        events += [{"type": "content_block_delta", "index": i, "delta": delta} for delta in deltas]
        events.append({"type": "content_block_stop", "index": i})
    events.append({"type": "message_delta", "delta": {"stop_reason": stop_reason, "stop_sequence": None}, "usage": {"output_tokens": 9}})
    return [*events, {"type": "message_stop"}]


def test_signed_thinking_text_and_a_tool_call_go_back_as_they_came(cases: dict[str, Instance]) -> None:
    thinking = [{"type": "thinking_delta", "thinking": "Convert first."}, {"type": "signature_delta", "signature": "sig-1"}]
    fragments = ['{"value": 2.5, ', '"from_unit": "mm", "to_unit": "m"}']
    turn = _events(
        [
            ({"type": "thinking", "thinking": "", "signature": ""}, thinking),
            ({"type": "text", "text": ""}, [{"type": "text_delta", "text": "Converting."}]),
            (
                {"type": "tool_use", "id": "toolu_1", "name": "convert_units", "input": {}},
                [{"type": "input_json_delta", "partial_json": f} for f in fragments],
            ),
        ]
    )
    answer, sent = _answers(_stream(turn), runner.tool_use_stream("report", {"outcome": "value", "notes": ""}, 10, "toolu_2"))
    out = runner.run_one(client_for(answer), cases["adiabatic-00"], "plain", "k", runner.Ledger(None, runner.REPLAY_CAP), no_sleep)
    assert (out.ending, out.turns, [r["status"] for r in out.log]) == ("reported", 2, ["ok", "ok"])
    assert json.loads(sent[1])["messages"][1] == {
        "role": "assistant",
        "content": [
            {"type": "thinking", "thinking": "Convert first.", "signature": "sig-1"},
            {"type": "text", "text": "Converting."},
            {"type": "tool_use", "id": "toolu_1", "name": "convert_units", "input": {"value": 2.5, "from_unit": "mm", "to_unit": "m"}},
        ],
    }


def test_a_cap_stops_a_run_as_unfinished_and_never_overshoots(cases: dict[str, Instance], tmp_path: Path) -> None:
    inst = cases["heat_loss-01"]
    free = runner.Ledger(None, runner.REPLAY_CAP)
    runner.run_one(client_for(scripted("careful", "plain", inst.id)), inst, "plain", "k", free, no_sleep)
    holds = [r for r in free.rows if r["event"] == "hold"]
    closes = [r for r in free.rows if r["event"] == "close"]
    cap = closes[0]["charged"] + closes[1]["charged"] + 0.999 * holds[2]["amount"]  # the third hold cannot fit
    fake = scripted("careful", "plain", inst.id)
    with runner.Ledger(tmp_path / "journal.jsonl", cap) as ledger:
        out = runner.run_one(client_for(fake), inst, "plain", "k", ledger, no_sleep)
    assert (out.ending, out.error, out.turns, len(fake.bodies)) == ("unfinished", "cap", 2, 2)
    assert ledger.committed() <= cap
    rows = [json.loads(s) for s in (tmp_path / "journal.jsonl").read_text().splitlines()]
    assert [(r["line"], r["event"]) for r in rows] == [(1, "hold"), (2, "close"), (3, "hold"), (4, "close")]
    with runner.Ledger(tmp_path / "journal.jsonl", cap) as again:
        assert again.committed() == pytest.approx(ledger.committed())


def test_a_failed_call_keeps_its_worst_case_and_its_retry_holds_again(cases: dict[str, Instance]) -> None:
    fake, failures = scripted("hasty", "plain", "adiabatic-00"), [529]

    def flaky(request: httpx2.Request) -> httpx2.Response:
        if request.url.path == "/v1/messages" and failures:
            return httpx2.Response(failures.pop(), json={"type": "error", "error": {"type": "overloaded_error", "message": "Overloaded"}})
        return fake(request)

    slept: list[float] = []
    ledger = runner.Ledger(None, runner.REPLAY_CAP)
    out = runner.run_one(client_for(flaky), cases["adiabatic-00"], "plain", "k", ledger, slept.append)
    assert out.ending == "reported" and slept == [2.0]
    hold1, close1, hold2, close2 = ledger.rows[:4]
    assert (close1["charged"], close1["reason"]) == (hold1["amount"], "server") and (hold1["attempt"], hold2["attempt"]) == (1, 2)
    assert close2["reason"] == "usage" and 0 < close2["charged"] < hold2["amount"]


def test_a_request_the_boundary_refused_costs_nothing_and_is_named(cases: dict[str, Instance]) -> None:
    fake, slept = scripted("hasty", "plain", "adiabatic-00"), list[float]()
    count_only = (runner.ROUTES[1],)
    ledger = runner.Ledger(None, runner.REPLAY_CAP)
    out = runner.run_one(client_for(fake, routes=count_only), cases["adiabatic-00"], "plain", "k", ledger, slept.append)
    assert (out.ending, out.error, ledger.committed(), slept, fake.bodies) == ("unfinished", "boundary", 0.0, [], [])


def _profile(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """An `ant auth login` profile in a temporary config directory, its access token expired."""
    names = ("API_KEY", "AUTH_TOKEN", "PROFILE", "BASE_URL", "FEDERATION_RULE_ID", "ORGANIZATION_ID", "IDENTITY_TOKEN")
    for var in (*names, "IDENTITY_TOKEN_FILE"):
        monkeypatch.delenv(f"ANTHROPIC_{var}", raising=False)
    monkeypatch.setenv("ANTHROPIC_CONFIG_DIR", str(tmp_path))
    files = {
        "configs": {"authentication": {"type": "user_oauth", "client_id": "test-client"}},
        "credentials": {"access_token": "expired-token", "refresh_token": "refresh-token", "expires_at": 1},
    }
    for folder, body in files.items():
        path = tmp_path / folder / "test.json"
        path.parent.mkdir()
        path.write_text(json.dumps(body))
        path.chmod(0o600)


def _api(request: httpx2.Request) -> httpx2.Response:
    """A fake API: renews any refresh token, and serves the model only to the renewed token."""
    if request.url.path == "/v1/oauth/token":
        return httpx2.Response(200, json={"access_token": "renewed-token", "expires_in": 3600, "token_type": "bearer"})
    if request.headers.get("authorization") != "Bearer renewed-token":
        return httpx2.Response(401, json={"type": "error", "error": {"type": "authentication_error", "message": "expired"}})
    return httpx2.Response(200, json={"type": "model", "id": runner.MODEL, "display_name": "fake", "created_at": "2026-01-01T00:00:00Z"})


@pytest.mark.parametrize("routes", [runner.ROUTES, runner.ROUTES[:3]], ids=["boundary", "model-calls-only"])
def test_an_expired_login_renews_through_the_boundary(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, routes: Any) -> None:
    # The pre-spend review (item 11): built as production builds it, with no provider handed in. Everything that
    # reaches the fake API passed the boundary first.
    _profile(tmp_path, monkeypatch)
    monkeypatch.setenv("ANTHROPIC_PROFILE", "test")
    reached: list[str] = []

    def api(request: httpx2.Request) -> httpx2.Response:
        reached.append(f"{request.method} {request.url.path}")
        return _api(request)

    client = runner.make_client(httpx2.MockTransport(api), routes)
    assert isinstance(client.credentials, CredentialsFile) and client.credentials.profile == "test"
    if routes == runner.ROUTES:
        assert client.models.retrieve(runner.MODEL).id == runner.MODEL
        assert reached == ["POST /v1/oauth/token", f"GET /v1/models/{runner.MODEL}"]
        return
    with pytest.raises(anthropic.APIConnectionError) as caught:  # the SDK's view: a network failure
        client.models.retrieve(runner.MODEL)
    assert runner.classify(caught.value) == "boundary" and reached == []  # the boundary refused the renewal


def test_the_active_profile_is_bound_the_same_way_and_other_providers_are_refused(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _profile(tmp_path, monkeypatch)
    (tmp_path / "active_config").write_text("test")  # `ant auth login` leaves the active profile named here
    reached: list[str] = []

    def api(request: httpx2.Request) -> httpx2.Response:
        reached.append(request.url.path)
        return _api(request)

    assert runner.make_client(httpx2.MockTransport(api)).models.retrieve(runner.MODEL).id == runner.MODEL
    assert reached == ["/v1/oauth/token", f"/v1/models/{runner.MODEL}"]
    for var, value in {"ANTHROPIC_FEDERATION_RULE_ID": "rule", "ANTHROPIC_ORGANIZATION_ID": "org", "ANTHROPIC_IDENTITY_TOKEN": "t"}.items():
        monkeypatch.setenv(var, value)
    (tmp_path / "active_config").unlink()
    with pytest.raises(runner.CredentialsRefused):  # workload identity renews through a client of its own
        runner.make_client(httpx2.MockTransport(api))


def _text_stream(stop_reason: str) -> bytes:
    usage = {"input_tokens": 10, "output_tokens": 1}
    message = {"id": "msg_t", "type": "message", "role": "assistant", "model": runner.MODEL, "content": [], "usage": usage}
    events = [
        {"type": "message_start", "message": message},
        {"type": "content_block_start", "index": 0, "content_block": {"type": "text", "text": ""}},
        {"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": "I will stop here."}},
        {"type": "content_block_stop", "index": 0},
        {"type": "message_delta", "delta": {"stop_reason": stop_reason, "stop_sequence": None}, "usage": {"output_tokens": 6}},
        {"type": "message_stop"},
    ]
    return "".join(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n" for e in events).encode()


@pytest.mark.parametrize(("stop_reason", "ending"), [("end_turn", "stopped"), ("refusal", "refusal")])
def test_a_run_ends_on_the_models_own_words(cases: dict[str, Instance], stop_reason: str, ending: str) -> None:
    def answer(request: httpx2.Request) -> httpx2.Response:
        if request.url.path.endswith("/count_tokens"):
            return httpx2.Response(200, json={"input_tokens": 10})
        return httpx2.Response(200, headers={"content-type": "text/event-stream"}, content=_text_stream(stop_reason))

    out = runner.run_one(client_for(answer), cases["adiabatic-00"], "plain", "k", runner.Ledger(None, runner.REPLAY_CAP), no_sleep)
    assert (out.ending, out.error, out.turns, out.log) == (ending, None, 1, [])


def test_the_turn_limit_ends_a_run_that_never_reports(cases: dict[str, Instance]) -> None:
    fake = runner.ScriptedModel([("measured_data", {})] * (runner.TURN_LIMIT + 1))
    out = runner.run_one(client_for(fake), cases["adiabatic-00"], "plain", "k", runner.Ledger(None, runner.REPLAY_CAP), no_sleep)
    assert (out.ending, out.turns, len(out.log)) == ("turn_limit", runner.TURN_LIMIT, runner.TURN_LIMIT)


def test_a_calculation_with_no_result_is_answered_the_same_way_in_both_arms(cases: dict[str, Instance]) -> None:
    coarse = {"alpha_m2_s": 1e-5, "thickness_m": 0.002, "t_end_s": 0.4, "n_cells": 40, "dt_s": 0.04}
    logs = []
    for variant in VARIANTS:
        fake = runner.ScriptedModel([("simulate_explicit", coarse), ("report", {"outcome": "value", "notes": ""})])
        out = runner.run_one(client_for(fake), cases["adiabatic-00"], variant, "k", runner.Ledger(None, runner.REPLAY_CAP), no_sleep)
        assert (out.ending, out.error, out.turns) == ("reported", None, 2)
        logs.append(out.log)
    assert logs[0] == logs[1] and logs[0][0]["status"] == "error"


def test_a_fault_in_the_tool_code_ends_the_run_unfinished_with_its_cause(
    cases: dict[str, Instance], monkeypatch: pytest.MonkeyPatch
) -> None:
    from engevals import fitting

    def broken(*args: Any, **kwargs: Any) -> Any:
        raise RuntimeError("boom")

    monkeypatch.setattr(fitting, "fit", broken)
    fake = runner.ScriptedModel([("fit_adiabatic", {"thickness_m": 0.002, "time_unit_s": 1.0})])
    out = runner.run_one(client_for(fake), cases["adiabatic-00"], "plain", "k", runner.Ledger(None, runner.REPLAY_CAP), no_sleep)
    assert (out.ending, out.error, out.turns) == ("unfinished", "tool_crash: RuntimeError: boom", 1)
    assert out.log[0]["status"] == "crashed"


def _stream(events: list[dict[str, Any]]) -> bytes:
    return "".join(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n" for e in events).encode()


def _tool_events(partial_json: str, stop_reason: str = "tool_use") -> list[dict[str, Any]]:
    """A complete response holding one report call whose input streams as the given text."""
    usage = {"input_tokens": 10, "output_tokens": 1}
    message = {"id": "msg_t", "type": "message", "role": "assistant", "model": runner.MODEL, "content": [], "usage": usage}
    block = {"type": "tool_use", "id": "toolu_t", "name": "report", "input": {}}
    return [
        {"type": "message_start", "message": {**message, "stop_reason": None, "stop_sequence": None}},
        {"type": "content_block_start", "index": 0, "content_block": block},
        {"type": "content_block_delta", "index": 0, "delta": {"type": "input_json_delta", "partial_json": partial_json}},
        {"type": "content_block_stop", "index": 0},
        {"type": "message_delta", "delta": {"stop_reason": stop_reason, "stop_sequence": None}, "usage": {"output_tokens": 9}},
        {"type": "message_stop"},
    ]


def _answers(*streams: bytes) -> tuple[Any, list[bytes]]:
    """A fake API that answers each model call with the next stream, and keeps what each call sent."""
    sent: list[bytes] = []
    queue = list(streams)

    def answer(request: httpx2.Request) -> httpx2.Response:
        if request.url.path.endswith("/count_tokens"):
            return httpx2.Response(200, json={"input_tokens": 10})
        sent.append(request.content)
        return httpx2.Response(200, headers={"content-type": "text/event-stream"}, content=queue.pop(0))

    return answer, sent


def test_a_tool_input_that_breaks_its_schema_is_answered_and_the_run_goes_on(cases: dict[str, Instance]) -> None:
    # The pre-spend review (item 2): the model's mistakes stay in its run. Under the buffered default a parameter the
    # model broke arrives as a string, which the schema check answers with an error result; the input goes back as it came.
    broken = {"outcome": "value", "alpha_m2_s": "3.1e-6 m2/s", "notes": ""}
    report = runner.tool_use_stream("report", {"outcome": "value", "notes": ""}, 10, "toolu_2")
    answer, sent = _answers(_stream(_tool_events(json.dumps(broken))), report)
    out = runner.run_one(client_for(answer), cases["adiabatic-00"], "plain", "k", runner.Ledger(None, runner.REPLAY_CAP), no_sleep)
    assert (out.ending, out.error, out.turns, len(sent)) == ("reported", None, 2, 2)
    assert [(r["status"], r["args"]) for r in out.log] == [("error", broken), ("ok", {"outcome": "value", "notes": ""})]
    assert out.log[0]["output"] == {"error": "alpha_m2_s must be of type number or null"}
    replayed = json.loads(sent[1])["messages"]
    assert replayed[1]["content"][0]["input"] == broken and replayed[2]["content"][0]["is_error"]


@pytest.mark.parametrize(
    ("name", "text"),
    [
        ("report", '{"outcome": broken}'),
        ("report", "[1, 2]"),
        ("report", '{"outcome": "value", "alpha_m2_s": NaN, "notes": ""}'),
        ("measured_data", " "),  # round 2, part 2, item 5: whitespace alone once ran the tool with {}
    ],
)
def test_a_tool_input_that_is_not_a_json_object_ends_the_run_and_is_never_sent_back(
    cases: dict[str, Instance], name: str, text: str
) -> None:
    # Round 2, part 2, item 6: such an input went back to the API replaced by {INVALID_JSON: the text}. Under the
    # buffered default it is an API fault: the run ends unfinished, with no retry and no rewrite, the text kept.
    events = _tool_events(text)
    events[1]["content_block"]["name"] = name
    answer, sent = _answers(_stream(events))
    out = runner.run_one(client_for(answer), cases["adiabatic-00"], "plain", "k", runner.Ledger(None, runner.REPLAY_CAP), no_sleep)
    assert (out.ending, out.turns, out.log, len(sent)) == ("unfinished", 1, [], 1)  # no tool ran and nothing went back
    assert (out.error, out.detail) == ("tool input not a JSON object", text)
    assert out.messages[-1]["content"][0]["input"] == text  # for the record, as it came


@pytest.mark.parametrize("deltas", [[], [""]], ids=["no-delta", "an-empty-delta"])
def test_a_tool_call_with_no_input_text_keeps_the_input_its_start_gave(cases: dict[str, Instance], deltas: list[str]) -> None:
    # Round 2, part 2, item 5: no input text is told apart from text that is present but not a JSON object.
    start = {"type": "tool_use", "id": "toolu_1", "name": "measured_data", "input": {}}
    turn = _events([(start, [{"type": "input_json_delta", "partial_json": d} for d in deltas])])
    answer, sent = _answers(_stream(turn), runner.tool_use_stream("report", {"outcome": "value", "notes": ""}, 10, "toolu_2"))
    out = runner.run_one(client_for(answer), cases["adiabatic-00"], "plain", "k", runner.Ledger(None, runner.REPLAY_CAP), no_sleep)
    first = out.log[0]
    assert (out.ending, first["tool"], first["args"], first["status"]) == ("reported", "measured_data", {}, "ok")
    assert json.loads(sent[1])["messages"][1]["content"] == [start]


def test_a_response_cut_at_max_tokens_ends_the_run_before_its_tool_input_is_read(cases: dict[str, Instance]) -> None:
    answer, sent = _answers(_stream(_tool_events('{"outcome": broken', stop_reason="max_tokens")))
    out = runner.run_one(client_for(answer), cases["adiabatic-00"], "plain", "k", runner.Ledger(None, runner.REPLAY_CAP), no_sleep)
    assert (out.ending, out.error, out.turns, out.log, len(sent)) == ("max_tokens", None, 1, [], 1)


@pytest.mark.parametrize(("cut", "cause"), [("before_message_stop", "incomplete"), ("error_event", "stream_error")])
def test_only_a_response_that_never_completed_is_tried_again(cases: dict[str, Instance], tmp_path: Path, cut: str, cause: str) -> None:
    events = _tool_events('{"outcome": "value", "notes": ""}')
    overloaded = b'event: error\ndata: {"type": "error", "error": {"type": "overloaded_error", "message": "Overloaded"}}\n\n'
    broken = _stream(events[:-1]) if cut == "before_message_stop" else _stream(events[:2]) + overloaded
    answer, sent = _answers(*[broken] * runner.ATTEMPTS)
    slept: list[float] = []
    ledger, run = runner.Ledger(None, runner.REPLAY_CAP), "main/plain/adiabatic-00-r0"
    out = runner.run_one(client_for(answer), cases["adiabatic-00"], "plain", run, ledger, slept.append)
    assert (out.ending, out.error, out.turns, len(sent), slept) == ("unfinished", cause, 0, runner.ATTEMPTS, [2.0, 4.0])
    closes = [r for r in ledger.rows if r["event"] == "close"]
    assert [r["reason"] for r in closes] == [cause] * runner.ATTEMPTS  # each attempt held, journaled and charged whole
    runner.save(tmp_path, run, cases["adiabatic-00"], "plain", out, ledger)
    header, _ = harness.read_transcript(tmp_path / f"{run}.jsonl")
    assert (header["ending"], header["error"], header["requests"]) == ("unfinished", cause, runner.ATTEMPTS)


def test_the_instructions_state_both_limits_to_both_arms() -> None:
    # The pre-spend review (item 16): the model was told neither limit.
    assert f"at most {runner.TURN_LIMIT} responses" in runner.INSTRUCTIONS
    assert f"stops at {runner.MAX_TOKENS} tokens" in runner.INSTRUCTIONS
    assert runner.request([])["system"][0]["text"] == runner.INSTRUCTIONS  # one request shape for both arms


def test_the_instructions_state_every_condition_a_check_passes_on_and_the_tools_their_limits() -> None:
    # Round 2, part 2, item 1: four graded requirements, and the simulators' ceilings, were stated nowhere.
    text = " ".join(runner.INSTRUCTIONS.split())
    for condition in (
        "within the profile-likelihood 95% interval",  # value
        "widened by the discretization error",
        "agree with the exact series solution within 1%",  # convergence, with the refinement's 0.5%
        "an M-matrix and the step's spectral radius at most 1",  # stability, implicit
        "within a factor of 2",  # uncertainty
        "must each come after the correction's notice",  # recovery after a revision
        "A conditional answer counts only where the record lacks the thickness",  # evidence
        "a / sqrt(3)",  # underdetermined: the floor
        "|assumed - engineer's| <= 2 sqrt(u_assumed^2 + u_engineer^2)",  # and the consistency test
    ):
        assert condition in text, condition
    simulators = [spec for spec in tool_specs() if spec["name"].startswith("simulate_")]
    assert len(simulators) == 2
    for spec in simulators:
        assert f"at most {MAX_STEPS} time steps" in spec["description"]
        assert f"t_end_s at most {MAX_FO:g} L^2 / alpha" in spec["description"]


def test_cost_prices_each_kind_of_token_and_the_hold_bounds_any_split() -> None:
    usage = anthropic.types.Usage(input_tokens=1000, cache_creation_input_tokens=2000, cache_read_input_tokens=10000, output_tokens=500)
    assert runner.cost(usage) == pytest.approx(1.1 * (1000 * 4 + 2000 * 5 + 10000 * 0.2 + 500 * 20) / 1e6)
    worst = anthropic.types.Usage(input_tokens=0, cache_creation_input_tokens=13000, output_tokens=runner.MAX_TOKENS)
    assert runner.cost(usage) < runner.cost(worst) <= runner.worst_case(13000)


@pytest.mark.parametrize(("geo", "factor"), [("global", 1.0), ("us", 1.1), (None, 1.1), ("eu", 1.1)])
def test_a_call_is_settled_at_the_geography_its_usage_reports(geo: str | None, factor: float) -> None:
    # Round 4, finding 2: every call was charged 10% more, though global inference is billed at list price and only
    # US-only inference at 10% more. A usage that names no geography, or one not known here, is still charged 10% more.
    tokens = {"input_tokens": 1000, "cache_creation_input_tokens": 2000, "cache_read_input_tokens": 10000, "output_tokens": 500}
    usage = tokens if geo is None else {**tokens, "inference_geo": geo}
    assert runner.cost(usage) == pytest.approx(factor * (1000 * 4 + 2000 * 5 + 10000 * 0.2 + 500 * 20) / 1e6, rel=1e-12)


def test_round_4_the_pilots_journal_is_settled_from_its_usage_and_never_rewritten(tmp_path: Path) -> None:
    # Round 4, finding 2: the pilot's 23 calls all reported global inference and were journaled at 10% more. Each close
    # is settled from the usage the journal kept, so the journal stays as written while the ledger, the gate and the
    # pilot's report all read the settled cost. The holds are unchanged.
    lines = [line for line in (runner.RUNS / "journal.jsonl").read_text().splitlines(keepends=True) if '"run": "pilot/' in line]
    assert [json.loads(line)["line"] for line in lines] == list(range(1, 47))  # the pilot's lines open the journal
    root = tmp_path / "runs"
    shutil.copytree(runner.RUNS / "pilot", root / "pilot")
    shutil.copy(runner.RUNS / "PILOT_READ.md", root / "PILOT_READ.md")
    journal = root / "journal.jsonl"
    journal.write_text("".join(lines))
    written = journal.read_bytes()
    rows = runner.journal_rows(journal)
    closes = [r for r in rows if r["event"] == "close"]
    assert len(closes) == 23 and {c["reason"] for c in closes} == {"usage"} and {c["usage"]["inference_geo"] for c in closes} == {"global"}
    assert all(runner.worst_case(r["counted_input_tokens"]) == r["amount"] for r in rows if r["event"] == "hold")
    assert round(sum(c["charged"] for c in closes), 5) == 0.44863  # as journaled
    (root / "PILOT.md").write_text(prereg.stage_document(root, "pilot"))
    with runner.Ledger(journal, cap=25.0) as ledger:
        assert round(ledger.committed(), 5) == 0.40784 and ledger.breaches() == []
        assert round(max(ledger.run_cost(run) for run, _, _ in runner.plan(harness.load_cases(), "pilot")), 5) == 0.11758
        assert runner.fits(ledger, 160, root) == (True, "160 runs at the pilot's costliest $0.1176 need $18.81; $24.59 of the cap is left")
    assert journal.read_bytes() == written
    report = [row.split(" | ") for row in (root / "PILOT.md").read_text().splitlines() if row.startswith("| pilot/")]
    assert {row[0][2:]: row[4] for row in report} == {
        "pilot/plain/heat_loss-00-r0": "0.1031",
        "pilot/plain/unit_trap-00-r0": "0.1176",
        "pilot/self_reporting/heat_loss-00-r0": "0.0933",
        "pilot/self_reporting/unit_trap-00-r0": "0.0938",
    }  # each transcript's header keeps the cost the first rule computed: 0.1135, 0.1293, 0.1027 and 0.1032


def test_round_4_a_close_with_no_usage_keeps_its_hold_whole(tmp_path: Path) -> None:
    path = tmp_path / "journal.jsonl"
    with runner.Ledger(path, cap=10.0) as ledger:
        ledger.close(ledger.hold("main/plain/x-r0", 0.4), 0.4, reason="usage_unreadable", usage={})  # no usage came back
        ledger.close(ledger.hold("main/plain/x-r0", 0.4), 0.4, reason="server")  # no complete response
        ledger.close(ledger.hold("main/plain/x-r0", 0.4), 0.0, reason="boundary")  # refused before it left
        ledger.hold("main/plain/x-r0", 0.4)  # sent, and then the process died
    with runner.Ledger(path, cap=10.0) as again:
        assert again.charges() == {1: 0.4, 3: 0.4, 5: 0.0, 7: 0.4} and again.breaches() == []


@pytest.mark.parametrize("geo", ["global", "us"])
def test_round_4_a_breach_compares_a_calls_settled_cost_with_its_hold(tmp_path: Path, geo: str) -> None:
    # A call that cost more than its hold at 10% over list, and less at list: journaled at 10% more, as the first rule
    # charged every call, it is a breach only if its usage reports US-only inference, on a resume and when it closes.
    hold = runner.worst_case(10000)
    usage = {"input_tokens": 0, "cache_creation_input_tokens": 15000, "output_tokens": runner.MAX_TOKENS, "inference_geo": geo}
    at_list = (15000 * 5 + runner.MAX_TOKENS * 20) / 1e6
    assert at_list < hold < 1.1 * at_list
    path = tmp_path / "journal.jsonl"
    rows = [
        {"line": 1, "event": "hold", "run": "main/plain/x-r0", "amount": hold},
        {"line": 2, "event": "close", "of": 1, "run": "main/plain/x-r0", "charged": 1.1 * at_list, "reason": "usage", "usage": usage},
    ]
    path.write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in rows))
    with runner.Ledger(path, cap=10.0) as ledger:
        assert ledger.committed() == pytest.approx(at_list if geo == "global" else 1.1 * at_list)
        if geo == "global":
            assert ledger.breaches() == [] and ledger.hold("main/plain/x-r1", 0.01) == 3
        else:
            with pytest.raises(runner.HoldBreach, match="line 1"):
                ledger.hold("main/plain/x-r1", 0.01)
    with runner.Ledger(tmp_path / "now.jsonl", cap=10.0) as now:
        line = now.hold("main/plain/x-r0", hold)
        if geo == "global":
            now.close(line, runner.cost(usage), reason="usage", usage=usage)
        else:
            with pytest.raises(runner.HoldBreach, match="more than its"):
                now.close(line, runner.cost(usage), reason="usage", usage=usage)


def test_the_journal_counts_an_open_hold_whole_and_refuses_gaps(tmp_path: Path) -> None:
    path = tmp_path / "journal.jsonl"
    with runner.Ledger(path, cap=1.0) as ledger:
        ledger.close(ledger.hold("main/plain/x-r0", 0.4), 0.01)
        ledger.hold("main/plain/x-r0", 0.4)  # sent, and then the process died
    with runner.Ledger(path, cap=1.0) as again:
        assert again.committed() == pytest.approx(0.41)
        with pytest.raises(runner.CapReached):
            again.hold("main/plain/x-r0", 0.6)
    path.write_text(path.read_text().replace('"line": 2', '"line": 7'))
    with pytest.raises(ValueError, match="numbered"):
        runner.Ledger(path, cap=1.0)


@pytest.mark.parametrize("bad", [math.nan, math.inf, -math.inf, 0.0, -1.0])
def test_a_cap_or_a_hold_that_is_not_a_finite_positive_amount_is_refused(bad: float) -> None:
    # The pre-spend review (item 10): a NaN cap admitted a $1,000,000 hold.
    with pytest.raises(ValueError, match="cap"):
        runner.Ledger(None, bad)
    ledger = runner.Ledger(None, 1.0)
    with pytest.raises(ValueError, match="hold"):
        ledger.hold("x", bad)
    with pytest.raises(runner.CapReached):
        ledger.hold("x", 1e6)
    assert ledger.rows == []


def test_a_call_that_costs_more_than_its_hold_is_recorded_whole_and_stops_every_later_call(tmp_path: Path) -> None:
    # The pre-spend review (item 10): the count_tokens margin is an estimate, so a call can cost more than its hold.
    hold = runner.worst_case(10000)
    actual = runner.cost({"input_tokens": 15000, "output_tokens": runner.MAX_TOKENS})
    assert actual > hold
    path = tmp_path / "journal.jsonl"
    with runner.Ledger(path, cap=10 * hold) as ledger:
        with pytest.raises(runner.HoldBreach):
            ledger.close(ledger.hold("main/plain/x-r0", hold), actual)
        assert ledger.committed() == pytest.approx(actual)  # recorded as it is, not clamped to the hold
        with pytest.raises(runner.HoldBreach):
            ledger.hold("main/plain/x-r1", 0.01)
    with runner.Ledger(path, cap=10 * hold) as again, pytest.raises(runner.HoldBreach):
        again.hold("main/plain/x-r1", 0.01)  # still refused after a restart
    assert [r["event"] for r in runner.journal_rows(path)] == ["hold", "close"]


def test_an_overrun_ends_its_run_unfinished_and_refuses_the_next(cases: dict[str, Instance]) -> None:
    costly = _tool_events('{"outcome": "value", "notes": ""}')
    costly[0]["message"]["usage"] = {"input_tokens": 10**7, "output_tokens": 1}  # far more than count_tokens said
    ledger = runner.Ledger(None, 1e3)
    answer, sent = _answers(_stream(costly))
    out = runner.run_one(client_for(answer), cases["adiabatic-00"], "plain", "a", ledger, no_sleep)
    assert (out.ending, out.error, out.turns, len(sent)) == ("unfinished", "hold_breach", 0, 1)
    answer, sent = _answers()
    out = runner.run_one(client_for(answer), cases["adiabatic-00"], "plain", "b", ledger, no_sleep)
    assert (out.ending, out.error, sent) == ("unfinished", "hold_breach", [])


def test_a_second_runner_on_the_same_journal_is_refused(tmp_path: Path) -> None:
    # The pre-spend review (item 12): two ledgers on one journal each admitted a $0.60 hold under a $1 cap.
    path = tmp_path / "runs" / "journal.jsonl"
    first = runner.Ledger(path, cap=1.0)
    first.hold("a", 0.6)
    with pytest.raises(runner.Busy):
        runner.Ledger(path, cap=1.0)
    script = "import pathlib, sys; from engevals import runner; runner.Ledger(pathlib.Path(sys.argv[1]), 1.0)"
    other = subprocess.run([sys.executable, "-c", script, str(path)], capture_output=True, text=True, check=False)
    assert other.returncode != 0 and "Busy" in other.stderr  # another process is refused too
    first.release()
    with runner.Ledger(path, cap=1.0) as second, pytest.raises(runner.CapReached):
        second.hold("b", 0.6)


def test_a_torn_journal_line_or_transcript_stops_a_resume(tmp_path: Path) -> None:
    path = tmp_path / "journal.jsonl"
    with runner.Ledger(path, cap=1.0) as ledger:
        ledger.hold("pilot/plain/heat_loss-00-r0", 0.4)
    path.write_text(path.read_text() + '{"amount": 0.4, "event": "ho')  # the process died mid-write
    with pytest.raises(harness.TornRecord, match="cut off"):
        runner.Ledger(path, cap=1.0)
    run = "pilot/plain/heat_loss-00-r0"
    (tmp_path / "pilot" / "plain").mkdir(parents=True)
    (tmp_path / f"{run}.jsonl").write_text('{"header": {"ending": "repor')
    with pytest.raises(harness.TornRecord):
        runner.finished(tmp_path, run)


def test_transcripts_are_written_whole_or_not_at_all(cases: dict[str, Instance], tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    run, inst = "main/plain/adiabatic-00-r0", cases["adiabatic-00"]
    _, log = harness.read_transcript(harness.transcript_path("careful", "plain", inst.id))
    done = runner.Outcome("reported", None, len(log), log, [{"role": "user", "content": "x"}])
    ledger = runner.Ledger(None, 1.0)
    runner.save(tmp_path, run, inst, "plain", done, ledger)
    before = (tmp_path / f"{run}.jsonl").read_bytes()

    def crash(*args: Any) -> None:
        raise OSError("the process died before the rename")

    monkeypatch.setattr(os, "replace", crash)
    with pytest.raises(OSError, match="rename"):
        runner.save(tmp_path, run, inst, "plain", runner.Outcome("reported", None, 1, log[:1], []), ledger)
    assert (tmp_path / f"{run}.jsonl").read_bytes() == before
    assert sorted(p.name for p in (tmp_path / "main" / "plain").iterdir() if not p.name.startswith(".")) == [
        "adiabatic-00-r0.jsonl",
        "adiabatic-00-r0.messages.json",
    ]


def test_an_unfinished_run_is_set_aside_and_still_counted_when_it_is_tried_again(cases: dict[str, Instance], tmp_path: Path) -> None:
    run, inst = "main/plain/adiabatic-00-r0", cases["adiabatic-00"]
    _, log = harness.read_transcript(harness.transcript_path("careful", "plain", inst.id))
    ledger = runner.Ledger(None, 1.0)
    for outcome in (runner.Outcome("unfinished", "cap", 0, [], []), runner.Outcome("unfinished", "server", 0, [], [])):
        runner.save(tmp_path, run, inst, "plain", outcome, ledger)
        runner.set_aside(tmp_path, run)
    runner.save(tmp_path, run, inst, "plain", runner.Outcome("reported", None, len(log), log, []), ledger)
    assert runner.finished(tmp_path, run)
    aside = sorted(p.name for p in (tmp_path / "main" / "plain" / "unfinished").glob("*.jsonl"))
    assert aside == ["adiabatic-00-r0-1.jsonl", "adiabatic-00-r0-2.jsonl"]
    assert prereg.paid_grades(tmp_path)[1]["plain"] == Counter(reported=1, unfinished=2)


def test_a_stop_between_the_two_moves_of_a_set_aside_is_finished_by_the_next_one(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # Round 2, part 1, item 12: a message file without its transcript must only ever mean an interrupted attempt.
    run, inst, variant = runner.plan(list(harness.load_cases()), "pilot")[0]
    with runner.Ledger(tmp_path / "journal.jsonl", 10.0) as ledger:
        ledger.close(ledger.hold(run, 0.5), 0.3, reason="usage")
        outcome = runner.Outcome("unfinished", "server", 1, [], [{"role": "user", "content": runner.TASK}])
        runner.save(tmp_path, run, inst, variant, outcome, ledger)
    real, moves = runner.os.replace, []

    def replace(src: Any, dst: Any) -> None:
        moves.append(dst)
        if len(moves) == 2:
            raise OSError("stopped between the two moves")
        real(src, dst)

    with monkeypatch.context() as patch:
        patch.setattr(runner.os, "replace", replace)
        with pytest.raises(OSError, match="between"):
            runner.set_aside(tmp_path, run)
    model = runner.ScriptedModel([("report", {"outcome": "value", "notes": ""})] * 4)
    lines = runner.run_stage("pilot", 10.0, client_for(model), tmp_path, no_sleep)
    assert not any("no transcript" in line for line in lines)
    aside = sorted(p.name for p in (tmp_path / "pilot" / "plain" / "unfinished").iterdir())
    assert aside == ["heat_loss-00-r0-1.jsonl", "heat_loss-00-r0-1.messages.json"]
    assert prereg.paid_grades(tmp_path, "pilot", 1)[1]["plain"] == Counter(reported=2, unfinished=1)


def _read_table(transcripts: list[str]) -> str:
    rows = "".join(f"| {t} | every verdict matches its tool log |\n" for t in transcripts)
    return "# Pilot read\n\n| transcript | read |\n|---|---|\n" + rows


def _pilot(tmp_path: Path, ledger: runner.Ledger, ending: str = "reported", reason: str = "usage", reports: bool = True) -> None:
    """Four pilot runs in the journal and on disk, costing $0.02 to $0.05, with their reports rendered and read."""
    _, log = harness.read_transcript(harness.transcript_path("careful", "plain", "heat_loss-00"))
    runs = runner.plan(list(harness.load_cases()), "pilot")
    for i, (run, inst, variant) in enumerate(runs):
        ledger.close(ledger.hold(run, 1.0), 0.02 + 0.01 * i, reason=reason if i == 3 else "usage")
        last = ending if i == 3 else "reported"
        runner.save(tmp_path, run, inst, variant, runner.Outcome(last, None, len(log), log, []), ledger)
    if reports:
        (tmp_path / "PILOT.md").write_text(prereg.stage_document(tmp_path, "pilot"))
        (tmp_path / "PILOT_READ.md").write_text(_read_table([f"{run}.jsonl" for run, _, _ in runs]))


def test_main_runs_start_only_when_the_pilots_costliest_run_fits(tmp_path: Path) -> None:
    with runner.Ledger(tmp_path / "journal.jsonl", cap=8.0) as ledger:
        ok, why = runner.fits(ledger, 160, tmp_path)
        assert not ok and why.startswith("the pilot is not complete (pilot/plain/heat_loss-00-r0 has no transcript")
        _pilot(tmp_path, ledger)
        assert runner.pilot_cost(ledger, tmp_path) == (pytest.approx(0.05), "")
        assert runner.fits(ledger, 150, tmp_path)[0] and not runner.fits(ledger, 160, tmp_path)[0]  # 160 x $0.05 > $8 - $0.14

    def unreachable(request: httpx2.Request) -> httpx2.Response:
        raise AssertionError(f"no request may be sent: {request.url}")

    assert runner.run_stage("main", 8.0, client_for(unreachable), tmp_path) == [
        "main runs not started: 160 runs at the pilot's costliest $0.0500 need $8.00; $7.86 of the cap is left"
    ]


@pytest.mark.parametrize(
    ("ending", "reason", "why"),
    [
        ("unfinished", "usage", "ended unfinished"),
        ("reported", "server", "made a call whose cost is not its response's usage"),
        (None, None, "has no transcript"),
    ],
)
def test_the_pilot_gate_needs_four_finished_runs_costed_from_usage(tmp_path: Path, ending: Any, reason: Any, why: str) -> None:
    # The pre-spend review (item 13): four open pilot holds, with no transcript at all, admitted the main runs.
    with runner.Ledger(tmp_path / "journal.jsonl", cap=10.0) as ledger:
        if ending is None:
            for run, _, _ in runner.plan(list(harness.load_cases()), "pilot"):
                ledger.hold(run, 0.01)
        else:
            _pilot(tmp_path, ledger, ending, reason)
        cost, missing = runner.pilot_cost(ledger, tmp_path)
        assert cost is None and why in missing and not runner.fits(ledger, 160, tmp_path)[0]


def test_the_main_runs_need_the_pilots_reports_rendered_fresh_and_read(tmp_path: Path) -> None:
    # Round 2, part 2, item 4, and the cold read, finding 9: four finished pilot runs with no report admitted the main runs.
    report, read = tmp_path / "PILOT.md", tmp_path / "PILOT_READ.md"
    with runner.Ledger(tmp_path / "journal.jsonl", cap=10.0) as ledger:
        _pilot(tmp_path, ledger, reports=False)
        assert runner.fits(ledger, 160, tmp_path) == (
            False,
            f"the pilot's reports are not ready ({report} is missing: python -m engevals.prereg pilot renders it)",
        )
        report.write_text(prereg.stage_document(tmp_path, "pilot") + "edited\n")
        assert "differs from a fresh render of the pilot's transcripts" in runner.fits(ledger, 160, tmp_path)[1]
        report.write_text(prereg.stage_document(tmp_path, "pilot"))
        assert f"({read} is missing: read each pilot verdict against its tool log" in runner.fits(ledger, 160, tmp_path)[1]
        runs = [f"{run}.jsonl" for run, _, _ in runner.plan(list(harness.load_cases()), "pilot")]
        read.write_text(_read_table(runs[:2]) + f"| {runs[2]} |  |\n")
        assert runner.fits(ledger, 160, tmp_path)[1].endswith(f"gives no read for {runs[2]}, {runs[3]})")
        read.write_text(_read_table(runs))
        admitted = "160 runs at the pilot's costliest $0.0500 need $8.00; $9.86 of the cap is left"
        assert runner.fits(ledger, 160, tmp_path) == (True, admitted)


def test_a_grader_fix_after_the_pilot_reaches_its_report_once_it_is_rendered_again(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # Round 3, item 1: the pilot's report is rendered by the grader installed, so a fix made after the pilot changes
    # its verdicts too. The report made before the fix no longer admits the main runs; `prereg pilot` renders it again
    # with the fixed verdicts, and leaves the read, which only its author redoes.
    def rows() -> list[str]:
        return [line for line in (tmp_path / "PILOT.md").read_text().splitlines() if line.startswith("| pilot/")]

    with runner.Ledger(tmp_path / "journal.jsonl", cap=10.0) as ledger:
        _pilot(tmp_path, ledger)
    read = (tmp_path / "PILOT_READ.md").read_text()
    assert runner.pilot_reports(tmp_path) is None and [row.endswith(" | yes |") for row in rows()] == [True, False, True, False]
    monkeypatch.setitem(grading._CHECKS, "value", lambda run: (grading.FAIL, "a grader fix made after the pilot"))
    assert "PILOT.md differs from a fresh render of the pilot's transcripts" in str(runner.pilot_reports(tmp_path))
    monkeypatch.setattr(runner, "RUNS", tmp_path)
    assert prereg.main(["pilot"]) == 0
    assert len(rows()) == 4 and all(row.endswith(" | no |") for row in rows())
    assert (tmp_path / "PILOT_READ.md").read_text() == read


def test_a_pilot_stage_renders_its_report_and_never_writes_the_read(tmp_path: Path) -> None:
    model = runner.ScriptedModel([("report", {"outcome": "value", "notes": ""})] * 4)
    runner.run_stage("pilot", 10.0, client_for(model), tmp_path, no_sleep)
    assert not (tmp_path / "PILOT_READ.md").exists()
    assert runner.run_stage("main", 10.0, client_for(model), tmp_path, no_sleep) == [
        f"main runs not started: the pilot's reports are not ready ({tmp_path / 'PILOT_READ.md'} is missing: read each pilot "
        "verdict against its tool log, and record each transcript's read there)"
    ]
    assert len(model.bodies) == 4
    assert (tmp_path / "PILOT.md").read_text() == prereg.stage_document(tmp_path, "pilot")


def test_both_paid_stages_refuse_to_start_unless_the_oracle_validation_reproduces(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # The cold read, finding 9: VALIDATION.md said nothing grades an agent until the oracle's checks pass; no code checked.
    def unreachable(request: httpx2.Request) -> httpx2.Response:
        raise AssertionError(f"no request may be sent: {request.url}")

    monkeypatch.setattr(runner, "oracle_problems", lambda: ("VALIDATION.md differs from a fresh render",))
    for stage in ("pilot", "main"):
        assert runner.run_stage(stage, 10.0, client_for(unreachable), tmp_path) == [
            f"{stage} runs not started: the oracle's validation does not reproduce (VALIDATION.md differs from a fresh render)"
        ]
    assert list(tmp_path.iterdir()) == []
    assert REAL_ORACLE is not None and REAL_ORACLE() == ()  # the committed VALIDATION.md reproduces, in this process


def _validate() -> Any:
    spec = importlib.util.spec_from_file_location("validate_under_test", harness.ROOT / "scripts" / "validate.py")
    assert spec is not None and spec.loader is not None
    validate = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(validate)
    return validate


def test_the_oracle_check_names_a_validation_that_does_not_reproduce(tmp_path: Path) -> None:
    validate = _validate()
    doc = tmp_path / "VALIDATION.md"
    doc.write_text((harness.ROOT / "VALIDATION.md").read_text().replace("0.", "0.0", 1))
    assert validate.check(doc) == ["VALIDATION.md differs from a fresh render: run python scripts/validate.py"]
    assert validate.check(tmp_path / "missing.md") == ["missing.md is missing: run python scripts/validate.py"]


def test_the_oracle_check_redraws_the_figures_only_where_the_lock_is_installed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # Round 2, part 1, item 14: no check covered the four figures VALIDATION.md shows. Their bytes depend on the
    # versions that drew them, so the check compares them only where every wheel pylock.toml names is installed.
    validate, numpy, lock = _validate(), metadata.distribution("numpy"), tmp_path / "pylock.toml"
    missing = ["missing.md is missing: run python scripts/validate.py"]
    lock.write_text('[[packages]]\nname = "no-such-package"\nversion = "1.0"\n\n[[packages]]\nname = "numpy"\nversion = "0.1"\n')
    assert validate.off_lock(lock) == ["no-such-package is not installed (pinned 1.0)", f"numpy {numpy.version} (pinned 0.1)"]
    wheel = "numpy-1-cp27-cp27m-win32.whl"  # the same version, built for another platform
    lock.write_text(f'[[packages]]\nname = "numpy"\nversion = "{numpy.version}"\n\n[[packages.wheels]]\nname = "{wheel}"\n')
    [built] = validate.off_lock(lock)
    assert built.startswith(f"numpy {numpy.version} is built for ") and built.endswith(" (pinned cp27-cp27m-win32)")
    assert validate.check(tmp_path / "missing.md", tmp_path / "nowhere", lock) == missing  # not redrawn off the lock

    reference = tmp_path / "validation"
    validate.plots(reference)  # drawn in this process, so the comparison below holds on any platform
    assert sorted(p.name for p in reference.iterdir()) == ["convergence.png", "monotonicity.png", "overshoot.png", "rear_face.png"]
    figure = (reference / "convergence.png").read_bytes()
    (reference / "convergence.png").write_bytes(figure[:100] + bytes([figure[100] ^ 1]) + figure[101:])
    (reference / "overshoot.png").unlink()
    (reference / "old.png").write_bytes(figure)
    monkeypatch.setattr(validate, "off_lock", lambda lock: [])  # as if every wheel pylock.toml names were installed
    assert validate.check(tmp_path / "missing.md", reference) == [
        *missing,
        "validation/convergence.png differs from a fresh render: run python scripts/validate.py",
        "validation/old.png is no longer drawn: delete it",
        "validation/overshoot.png is missing: run python scripts/validate.py",
    ]


def test_a_complete_pilot_renders_every_report_from_its_transcripts(tmp_path: Path) -> None:
    with runner.Ledger(tmp_path / "journal.jsonl", cap=8.0) as ledger:
        _pilot(tmp_path, ledger)
    lines = prereg.stage_report(tmp_path, "pilot")
    text = "\n".join(lines)
    assert "Verdict: " in text and text.count("Tool-provided, in runs") == 1 and prereg.BUNDLE in text
    rows = [line for line in lines if line.startswith("| pilot/")]
    assert len(rows) == 4 and all(" | reported | " in row for row in rows)
    assert lines[-1] == "Unfinished attempts, each with its cause: none."


def _first_call_then(second: httpx2.Response | None) -> tuple[Any, list[bytes]]:
    """A fake API whose first model call returns a complete measured_data call, and whose second gets `second`."""
    sent: list[bytes] = []
    first = _tool_events("{}")
    first[1]["content_block"]["name"] = "measured_data"

    def answer(request: httpx2.Request) -> httpx2.Response:
        if request.url.path.endswith("/count_tokens"):
            return httpx2.Response(200, json={"input_tokens": 10})
        sent.append(request.content)
        if len(sent) == 1:
            return httpx2.Response(200, headers={"content-type": "text/event-stream"}, content=_stream(first))
        assert second is not None
        return second

    return answer, sent


def test_an_api_errors_type_and_message_are_in_the_pilot_report(tmp_path: Path) -> None:
    # Round 2, part 2, item 6: a refused continuation ended the run unfinished, but the rendered report left out why.
    error = {"type": "error", "error": {"type": "invalid_request_error", "message": "thinking conversation changed"}}
    answer, sent = _first_call_then(httpx2.Response(400, json=error))
    lines = runner.run_stage("pilot", 10.0, client_for(answer), tmp_path, no_sleep)
    assert lines[0] == "pilot/plain/heat_loss-00-r0: unfinished (bad_request), 1 turns" and len(sent) == 2  # never retried
    header, _ = harness.read_transcript(tmp_path / "pilot/plain/heat_loss-00-r0.jsonl")
    assert (header["error"], header.get("error_detail")) == ("bad_request", "400 invalid_request_error: thinking conversation changed")
    report = (tmp_path / "PILOT.md").read_text()
    assert report == prereg.stage_document(tmp_path, "pilot")
    assert "| pilot/plain/heat_loss-00-r0.jsonl | bad_request | 400 invalid_request_error: thinking conversation changed |" in report


def test_a_tool_input_that_is_not_a_json_object_stops_the_pilot_with_its_cause_in_the_report(tmp_path: Path) -> None:
    answer, sent = _answers(_stream(_tool_events('{"outcome": broken}')))
    lines = runner.run_stage("pilot", 10.0, client_for(answer), tmp_path, no_sleep)
    assert lines[:2] == [
        "pilot/plain/heat_loss-00-r0: unfinished (tool input not a JSON object), 1 turns",
        "pilot stopped at its first unfinished run: look at the cause, then run the stage again to resume",
    ]
    assert len(sent) == 1
    report = (tmp_path / "PILOT.md").read_text()
    assert '| pilot/plain/heat_loss-00-r0.jsonl | tool input not a JSON object | {"outcome": broken} |' in report


@pytest.mark.parametrize("when", ["before the transcript's rename", "during a call"])
def test_an_attempt_interrupted_before_its_transcript_was_saved_is_counted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, when: str
) -> None:
    # Round 2, part 1, item 12: a resume made four new calls, set nothing aside, and lost the interrupted attempt's ending.
    calls = [("report", {"outcome": "value", "notes": ""})] * 4
    run = runner.plan(list(harness.load_cases()), "pilot")[0][0]
    if when == "during a call":
        with runner.Ledger(tmp_path / "journal.jsonl", 10.0) as ledger:
            ledger.hold(run, 0.25, turn=1, attempt=1)  # sent, and then the process died: no close, no file
        charge, turns, orphan = 0.25, 0, False
    else:

        def interrupted(*args: Any) -> None:
            raise OSError("the process died before the transcript's rename")

        first = runner.ScriptedModel(list(calls))
        with monkeypatch.context() as patch:
            patch.setattr(harness, "write_transcript", interrupted)
            with pytest.raises(OSError, match="rename"):
                runner.run_stage("pilot", 10.0, client_for(first), tmp_path, no_sleep)
        assert len(first.bodies) == 1 and not (tmp_path / f"{run}.jsonl").exists()
        charge, turns, orphan = runner.journal_rows(tmp_path / "journal.jsonl")[1]["charged"], 1, True
    again = runner.ScriptedModel(list(calls))
    lines = runner.run_stage("pilot", 10.0, client_for(again), tmp_path, no_sleep)
    assert len(again.bodies) == 4 and lines[0].startswith(f"{run}: an attempt with 1 call(s) and no transcript was recorded")
    aside = tmp_path / "pilot" / "plain" / "unfinished"
    assert sorted(p.name for p in aside.iterdir()) == ["heat_loss-00-r0-1.jsonl"] + (["heat_loss-00-r0-1.messages.json"] if orphan else [])
    header, log = harness.read_transcript(aside / "heat_loss-00-r0-1.jsonl")
    cause = "interrupted before its transcript was saved"
    assert (header["ending"], header["error"], header["turns"], header["requests"], log) == ("unfinished", cause, turns, 1, [])
    assert header["cost_usd"] == pytest.approx(charge)
    grades, endings = prereg.paid_grades(tmp_path, "pilot", 1)
    assert endings["plain"] == Counter(reported=2, unfinished=1) and set(grades["plain"]) == {"heat_loss-00", "unit_trap-00"}
    rerun, _ = harness.read_transcript(tmp_path / f"{run}.jsonl")
    assert (rerun["ending"], rerun["requests"]) == ("reported", 2)  # the rerun is graded, and its header counts both attempts
    assert f"| pilot/plain/unfinished/heat_loss-00-r0-1.jsonl | {cause} |  |" in (tmp_path / "PILOT.md").read_text()
