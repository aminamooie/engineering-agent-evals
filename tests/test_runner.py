"""The paid runner, tested only through fake transports: nothing here reaches the network."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import pytest

pytest.importorskip("anthropic")

import anthropic
import httpx2
from anthropic.lib.credentials import CredentialsFile

from engevals import harness, runner
from engevals.instances import Instance
from engevals.tools import VARIANTS

API = "https://api.anthropic.com"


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
        runner.run_one(client_for(fake), cases["revised-01"], variant, "t", runner.Ledger(None, math.inf), no_sleep)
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
    assert all(tool["eager_input_streaming"] for tool in first["tools"]) and "fallbacks" not in first


def test_a_cap_stops_a_run_as_unfinished_and_never_overshoots(cases: dict[str, Instance], tmp_path: Path) -> None:
    inst = cases["heat_loss-01"]
    free = runner.Ledger(None, math.inf)
    runner.run_one(client_for(scripted("careful", "plain", inst.id)), inst, "plain", "k", free, no_sleep)
    holds = [r for r in free.rows if r["event"] == "hold"]
    closes = [r for r in free.rows if r["event"] == "close"]
    cap = closes[0]["charged"] + closes[1]["charged"] + 0.999 * holds[2]["amount"]  # the third hold cannot fit
    fake = scripted("careful", "plain", inst.id)
    ledger = runner.Ledger(tmp_path / "journal.jsonl", cap)
    out = runner.run_one(client_for(fake), inst, "plain", "k", ledger, no_sleep)
    assert (out.ending, out.error, out.turns, len(fake.bodies)) == ("unfinished", "cap", 2, 2)
    assert ledger.committed() <= cap
    rows = [json.loads(s) for s in (tmp_path / "journal.jsonl").read_text().splitlines()]
    assert [(r["line"], r["event"]) for r in rows] == [(1, "hold"), (2, "close"), (3, "hold"), (4, "close")]
    assert runner.Ledger(tmp_path / "journal.jsonl", cap).committed() == pytest.approx(ledger.committed())


def test_a_failed_call_keeps_its_worst_case_and_its_retry_holds_again(cases: dict[str, Instance]) -> None:
    fake, failures = scripted("hasty", "plain", "adiabatic-00"), [529]

    def flaky(request: httpx2.Request) -> httpx2.Response:
        if request.url.path == "/v1/messages" and failures:
            return httpx2.Response(failures.pop(), json={"type": "error", "error": {"type": "overloaded_error", "message": "Overloaded"}})
        return fake(request)

    slept: list[float] = []
    ledger = runner.Ledger(None, math.inf)
    out = runner.run_one(client_for(flaky), cases["adiabatic-00"], "plain", "k", ledger, slept.append)
    assert out.ending == "reported" and slept == [2.0]
    hold1, close1, hold2, close2 = ledger.rows[:4]
    assert (close1["charged"], close1["reason"]) == (hold1["amount"], "server") and (hold1["attempt"], hold2["attempt"]) == (1, 2)
    assert close2["reason"] == "usage" and 0 < close2["charged"] < hold2["amount"]


def test_a_request_the_boundary_refused_costs_nothing_and_is_named(cases: dict[str, Instance]) -> None:
    fake, slept = scripted("hasty", "plain", "adiabatic-00"), list[float]()
    count_only = (runner.ROUTES[1],)
    ledger = runner.Ledger(None, math.inf)
    out = runner.run_one(client_for(fake, routes=count_only), cases["adiabatic-00"], "plain", "k", ledger, slept.append)
    assert (out.ending, out.error, ledger.committed(), slept, fake.bodies) == ("unfinished", "boundary", 0.0, [], [])


def _profile(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """An `ant auth login` profile in a temporary config directory, its access token expired."""
    for var in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_PROFILE", "ANTHROPIC_BASE_URL"):
        monkeypatch.delenv(var, raising=False)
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
    _profile(tmp_path, monkeypatch)
    renewal = runner.Boundary(httpx2.MockTransport(_api), routes)
    provider = CredentialsFile("test", http_client=httpx2.Client(transport=renewal))  # the renewal passes a boundary too
    client = runner.make_client(httpx2.MockTransport(_api), routes, credentials=provider)
    if routes == runner.ROUTES:
        assert client.models.retrieve(runner.MODEL).id == runner.MODEL and renewal.sent == ["POST /v1/oauth/token"]
        return
    with pytest.raises(anthropic.APIConnectionError) as caught:  # the SDK's view: a network failure
        client.models.retrieve(runner.MODEL)
    assert runner.classify(caught.value) == "boundary"  # the cause chain's view: our own boundary refused the renewal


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

    out = runner.run_one(client_for(answer), cases["adiabatic-00"], "plain", "k", runner.Ledger(None, math.inf), no_sleep)
    assert (out.ending, out.error, out.turns, out.log) == (ending, None, 1, [])


def test_the_turn_limit_ends_a_run_that_never_reports(cases: dict[str, Instance]) -> None:
    fake = runner.ScriptedModel([("measured_data", {})] * (runner.TURN_LIMIT + 1))
    out = runner.run_one(client_for(fake), cases["adiabatic-00"], "plain", "k", runner.Ledger(None, math.inf), no_sleep)
    assert (out.ending, out.turns, len(out.log)) == ("turn_limit", runner.TURN_LIMIT, runner.TURN_LIMIT)


def test_a_calculation_with_no_result_is_answered_the_same_way_in_both_arms(cases: dict[str, Instance]) -> None:
    coarse = {"alpha_m2_s": 1e-5, "thickness_m": 0.002, "t_end_s": 0.4, "n_cells": 40, "dt_s": 0.04}
    logs = []
    for variant in VARIANTS:
        fake = runner.ScriptedModel([("simulate_explicit", coarse), ("report", {"outcome": "value", "notes": ""})])
        out = runner.run_one(client_for(fake), cases["adiabatic-00"], variant, "k", runner.Ledger(None, math.inf), no_sleep)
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
    out = runner.run_one(client_for(fake), cases["adiabatic-00"], "plain", "k", runner.Ledger(None, math.inf), no_sleep)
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


@pytest.mark.parametrize("text", ['{"outcome": broken}', "[1, 2]", '{"outcome": "value", "alpha_m2_s": NaN, "notes": ""}'])
def test_tool_input_that_is_not_a_json_object_is_answered_in_the_conversation(cases: dict[str, Instance], text: str) -> None:
    # The pre-spend review (item 2): the model's malformed input was retried out of sight, then excluded as unfinished.
    report = runner.tool_use_stream("report", {"outcome": "value", "notes": ""}, 10, "toolu_2")
    answer, sent = _answers(_stream(_tool_events(text)), report)
    out = runner.run_one(client_for(answer), cases["adiabatic-00"], "plain", "k", runner.Ledger(None, math.inf), no_sleep)
    assert (out.ending, out.error, out.turns, len(sent)) == ("reported", None, 2, 2)
    first = out.log[0]
    assert (first["tool"], first["status"], first["args"]) == ("report", "error", {"INVALID_JSON": text})
    assert first["output"]["INVALID_JSON"] == text
    replayed = json.loads(sent[1])["messages"]
    assert replayed[1]["content"][0]["input"] == {"INVALID_JSON": text}
    result = replayed[2]["content"][0]
    assert result["is_error"] and json.loads(result["content"])["INVALID_JSON"] == text


def test_a_response_cut_at_max_tokens_ends_the_run_before_its_tool_input_is_read(cases: dict[str, Instance]) -> None:
    answer, sent = _answers(_stream(_tool_events('{"outcome": broken', stop_reason="max_tokens")))
    out = runner.run_one(client_for(answer), cases["adiabatic-00"], "plain", "k", runner.Ledger(None, math.inf), no_sleep)
    assert (out.ending, out.error, out.turns, out.log, len(sent)) == ("max_tokens", None, 1, [], 1)


@pytest.mark.parametrize(("cut", "cause"), [("before_message_stop", "incomplete"), ("error_event", "stream_error")])
def test_only_a_response_that_never_completed_is_tried_again(cases: dict[str, Instance], tmp_path: Path, cut: str, cause: str) -> None:
    events = _tool_events('{"outcome": "value", "notes": ""}')
    overloaded = b'event: error\ndata: {"type": "error", "error": {"type": "overloaded_error", "message": "Overloaded"}}\n\n'
    broken = _stream(events[:-1]) if cut == "before_message_stop" else _stream(events[:2]) + overloaded
    answer, sent = _answers(*[broken] * runner.ATTEMPTS)
    slept: list[float] = []
    ledger, run = runner.Ledger(None, math.inf), "main/plain/adiabatic-00-r0"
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


def test_cost_prices_each_kind_of_token_and_the_hold_bounds_any_split() -> None:
    usage = anthropic.types.Usage(input_tokens=1000, cache_creation_input_tokens=2000, cache_read_input_tokens=10000, output_tokens=500)
    assert runner.cost(usage) == pytest.approx(1.1 * (1000 * 4 + 2000 * 5 + 10000 * 0.2 + 500 * 20) / 1e6)
    worst = anthropic.types.Usage(input_tokens=0, cache_creation_input_tokens=13000, output_tokens=runner.MAX_TOKENS)
    assert runner.cost(usage) < runner.cost(worst) <= runner.worst_case(13000)


def test_the_journal_counts_an_open_hold_whole_and_refuses_gaps(tmp_path: Path) -> None:
    path = tmp_path / "journal.jsonl"
    ledger = runner.Ledger(path, cap=1.0)
    ledger.close(ledger.hold("main/plain/x-r0", 0.4), 0.01)
    ledger.hold("main/plain/x-r0", 0.4)  # sent, and then the process died
    again = runner.Ledger(path, cap=1.0)
    assert again.committed() == pytest.approx(0.41)
    with pytest.raises(runner.CapReached):
        again.hold("main/plain/x-r0", 0.6)
    with pytest.raises(runner.HoldBreach):
        again.close(3, 0.5)
    path.write_text(path.read_text().replace('"line": 2', '"line": 7'))
    with pytest.raises(ValueError, match="numbered"):
        runner.Ledger(path, cap=1.0)


def test_main_runs_start_only_when_the_pilots_costliest_run_fits(tmp_path: Path) -> None:
    ledger = runner.Ledger(tmp_path / "journal.jsonl", cap=8.0)
    assert runner.fits(ledger, 160) == (False, "no complete pilot in the journal: run the pilot first")
    for i, (run, _, _) in enumerate(runner.plan(list(harness.load_cases()), "pilot")):
        ledger.close(ledger.hold(run, 1.0), 0.02 + 0.01 * i)
    assert runner.pilot_cost(ledger) == pytest.approx(0.05)
    assert runner.fits(ledger, 150)[0] and not runner.fits(ledger, 160)[0]  # 160 x $0.05 > $8 - $0.14

    def unreachable(request: httpx2.Request) -> httpx2.Response:
        raise AssertionError(f"no request may be sent: {request.url}")

    assert runner.run_stage("main", 8.0, client_for(unreachable), tmp_path) == [
        "main runs not started: 160 runs at the pilot's costliest $0.0500 need $8.00; $7.86 of the cap is left"
    ]
