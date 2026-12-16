"""followup/models.py, tested only through fake transports: no test reaches the network, and none makes a paid call."""

from __future__ import annotations

import ast
import contextlib
import hashlib
import json
import math
import re
import shutil
import socket
import xml.etree.ElementTree as ET
from collections import Counter
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

pytest.importorskip("anthropic")

import anthropic
import httpx2

from engevals import grading, harness, prereg, runner

from . import models
from .models import HAIKU, MODELS, OPUS, SONNET

RECORD = runner.RUNS  # the Opus study's record: read here, never written
FINISHED = {HAIKU.id: "finished", SONNET.id: "finished"}
DEFAULT_ROOT = models.MODELS_ROOT
MAKE_CLIENT = runner.make_client  # kept before any test replaces it
REPORT = {"outcome": "value", "notes": ""}  # a run that reports at once: one model call
INSTANCES = [f"i{k:02d}" for k in range(40)]
# A prompt of exactly 100,000 tokens: 2,000 uncached, 58,000 written to the cache (8,000 of them for an hour), 40,000 read.
USAGE = {
    "input_tokens": 2_000,
    "cache_creation_input_tokens": 58_000,
    "cache_creation": {"ephemeral_1h_input_tokens": 8_000, "ephemeral_5m_input_tokens": 50_000},
    "cache_read_input_tokens": 40_000,
    "output_tokens": 1_000,
    "inference_geo": "global",
}


@pytest.fixture(autouse=True)
def no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    """No test may reach the network: a name lookup or an internet connection fails the test (as tests/conftest.py)."""

    def refuse(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError(f"a test tried to reach the network: {args[:2]}")

    real_connect = socket.socket.connect

    def connect(self: socket.socket, address: Any) -> Any:
        if self.family in (socket.AF_INET, socket.AF_INET6):
            refuse(address)
        return real_connect(self, address)

    monkeypatch.setattr(socket, "getaddrinfo", refuse)
    monkeypatch.setattr(socket.socket, "connect", connect)


@pytest.fixture(autouse=True)
def model_folders(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[None]:
    """Each test's runs/models/ under its tmp_path. The oracle's validation passes here, as in tests/test_runner.py; the
    real check is scripts/validate.py's. So does the registration, whose own tests are below and whose real check is
    test_the_code_that_runs_the_batches_is_the_registered_code. Every test leaves the runner at the registered Opus
    settings."""
    monkeypatch.setattr(runner, "oracle_problems", lambda: ())
    monkeypatch.setattr(models, "MODELS_ROOT", tmp_path / "runs" / "models")
    monkeypatch.setattr(models, "registered", lambda: [])
    yield
    assert opus_settings()


@pytest.fixture
def gate_open(monkeypatch: pytest.MonkeyPatch) -> None:
    """For tests of what a stage does once admitted: the gate's own tests are below."""
    monkeypatch.setattr(models, "gate", lambda key: None)


REAL_REGISTERED = models.registered  # kept before the fixture replaces it


def record_console(*points: str, credit: str = "$150.00", purchased: str = "$0", reload: str = "off") -> Path:
    """runs/models/CONSOLE.md with the owner's readings at these points."""
    path = models.console_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = "".join(f"| {p} | 2026-12-16 | {credit} | {purchased} | {reload} |\n" for p in points)
    head = "# Console readings\n\n| point | read on | credit left | purchased balance | auto-reload |\n|---|---|---|---|---|\n"
    path.write_text(head + rows)
    return path


def opus_settings() -> bool:
    restored = all(getattr(runner, name) is models.FROZEN[name] for name in models.SWAPPED)
    return restored and models.registered_runner() and (OPUS, "medium") == (runner.MODEL, runner.EFFORT)


def client_for(handler: Any) -> anthropic.Anthropic:
    return MAKE_CLIENT(httpx2.MockTransport(handler), api_key="test")


def no_sleep(_: float) -> None:
    return None


def unreachable(request: httpx2.Request) -> httpx2.Response:
    raise AssertionError(f"no request may be sent: {request.method} {request.url}")


def snapshot(root: Path) -> dict[str, str]:
    """Every file under root, by its digest."""
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(root.rglob("*")) if p.is_file()}


class FakeAPI:
    """A fake Messages API: count_tokens answers `counted`; every model call is one report call whose usage gives
    `input_tokens` uncached. Records each route, each body, and the model and effort each body names."""

    def __init__(self, counted: int, input_tokens: int, model_id: str | None = None) -> None:
        self.counted, self.input_tokens, self.model_id = counted, input_tokens, model_id
        self.routes: list[str] = []
        self.bodies: list[dict[str, Any]] = []

    @property
    def named(self) -> list[tuple[str, str]]:
        return [(b["model"], b["output_config"]["effort"]) for b in self.bodies]

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        self.routes.append(f"{request.method} {request.url.path}")
        if request.method == "GET":
            found = self.model_id or request.url.path.rsplit("/", 1)[1]
            return httpx2.Response(200, json={"type": "model", "id": found, "display_name": "fake", "created_at": "2026-01-01T00:00:00Z"})
        self.bodies.append(json.loads(request.content))
        if request.url.path.endswith("/count_tokens"):
            return httpx2.Response(200, json={"input_tokens": self.counted})
        stream = runner.tool_use_stream("report", REPORT, self.input_tokens, f"toolu_{len(self.routes):04d}")
        return httpx2.Response(200, headers={"content-type": "text/event-stream"}, content=stream)


def read_table() -> str:
    """PILOT_READ.md as a reader records it: each pilot transcript with its read (the runner never writes it)."""
    rows = "".join(f"| {run}.jsonl | every verdict matches its tool log |\n" for run, _, _ in runner.plan(harness.load_cases(), "pilot"))
    return "# Pilot read\n\n| transcript | read |\n|---|---|\n" + rows


def grade(ok: bool, check: str = "units") -> dict[str, dict[str, str]]:
    return {c: {"result": grading.FAIL if c == check and not ok else grading.PASS} for c in grading.CHECKS}


def pooled(short: int, instances: list[str] = INSTANCES) -> models.Pooled:
    """Four runs per instance, every one passing, except one run failing `units` on each of the first `short` instances."""
    return {i: [grade(True)] * 3 + [grade(k >= short)] for k, i in enumerate(instances)}


# --- the settings and the swap ----------------------------------------------------------------------------------


def test_the_registered_settings_are_kept_and_each_model_has_its_own_folder_under_runs_models() -> None:
    assert (models.FROZEN["MODEL"], models.FROZEN["EFFORT"]) == (OPUS, "medium")
    assert models.FROZEN["PRICE"] == {"input": 4.0, "cache_write_5m": 5.0, "cache_write_1h": 8.0, "cache_read": 0.20, "output": 20.0}
    assert DEFAULT_ROOT == RECORD / "models"
    assert [models.folder(m) for m in MODELS] == [models.MODELS_ROOT / "claude-haiku-5-5", models.MODELS_ROOT / "claude-sonnet-5-5"]
    assert [(m.effort, m.cap) for m in MODELS.values()] == [("medium", 5.0), ("high", 25.0)]
    with pytest.raises(ValueError, match="unknown model"):
        models.folder(OPUS)


@pytest.mark.parametrize("model", list(MODELS))
def test_the_swap_sets_the_models_settings_and_restores_all_five(model: str) -> None:
    m = MODELS[model]
    with models.swap(model) as swapped:
        assert swapped is m
        assert (m.id, m.effort, m.price) == (runner.MODEL, runner.EFFORT, runner.PRICE)
        assert runner.cost is (models.haiku_cost if m is HAIKU else models.FROZEN["cost"])
        assert runner.worst_case is (models.haiku_worst_case if m is HAIKU else models.FROZEN["worst_case"])
        assert (runner.request([])["model"], runner.request([])["output_config"]) == (m.id, {"effort": m.effort})
    assert opus_settings()


def test_the_swap_restores_after_an_error_and_takes_one_model_at_a_time() -> None:
    with pytest.raises(KeyError), models.swap(HAIKU.id):
        raise KeyError("a stage that fails")
    assert opus_settings()
    with pytest.raises(RuntimeError, match="one batch's settings at a time"), models.swap(HAIKU.id), models.swap(SONNET.id):
        pass
    assert opus_settings()
    with pytest.raises(ValueError, match="unknown model"), models.swap(OPUS):
        pass


@pytest.mark.usefixtures("gate_open")
@pytest.mark.parametrize("model", list(MODELS))
def test_a_stage_that_raises_leaves_the_runner_at_the_opus_settings(model: str, monkeypatch: pytest.MonkeyPatch) -> None:
    fake = FakeAPI(counted=1_000, input_tokens=1_000)
    with runner.Ledger(models.folder(model) / "journal.jsonl", 1.0), pytest.raises(runner.Busy):  # a second runner
        models.stage("pilot", model, 1.0, client_for(fake), no_sleep)
    assert opus_settings() and fake.routes == []

    real = harness.write_atomic

    def broken(path: Path, text: str) -> None:  # the pilot's report, written after its four runs
        if path.name != "PILOT.md":
            return real(path, text)
        assert (model, MODELS[model].effort) == (runner.MODEL, runner.EFFORT)
        raise OSError("disk full")

    monkeypatch.setattr(harness, "write_atomic", broken)
    with pytest.raises(OSError, match="disk full"):
        models.stage("pilot", model, 1.0, client_for(fake), no_sleep)
    assert opus_settings()
    assert fake.named == [(model, MODELS[model].effort)] * 8  # four runs, a count and a model call each


@pytest.mark.usefixtures("gate_open")
@pytest.mark.parametrize("model", list(MODELS))
def test_a_stage_writes_only_under_runs_models_m_and_never_touches_the_record(model: str, tmp_path: Path) -> None:
    before = snapshot(RECORD)
    fake = FakeAPI(counted=1_000, input_tokens=1_000)
    lines = models.stage("pilot", model, 1.0, client_for(fake), no_sleep)
    assert lines[-3] == f"pilot complete: every report rendered from its transcripts in {models.folder(model) / 'PILOT.md'}"
    assert lines[-1] == models.after_pilot(models.folder(model)) and "PILOT_READ.md" in lines[-1]
    written = [p.relative_to(tmp_path).parts for p in tmp_path.rglob("*") if p.is_file()]
    assert written and {parts[:3] for parts in written} == {("runs", "models", model)}
    folder = models.folder(model)
    assert {"PILOT.md", "journal.jsonl", "journal.jsonl.lock"} <= {p.name for p in folder.iterdir()}
    assert f"Paid pilot runs of {model}, graded" in (folder / "PILOT.md").read_text()
    for run, _, _ in runner.plan(harness.load_cases(), "pilot"):
        header = harness.read_transcript(folder / f"{run}.jsonl")[0]
        assert (header["model"], header["effort"], header["ending"]) == (model, MODELS[model].effort, "reported")
    holds = [r for r in runner.journal_rows(folder / "journal.jsonl") if r["event"] == "hold"]
    assert len(holds) == 4 and {(r["model"], r["effort"]) for r in holds} == {(model, MODELS[model].effort)}
    assert snapshot(RECORD) == before


# --- the request ------------------------------------------------------------------------------------------------


def requests_of(model: str | None, arm: str, variant: str, instance: str) -> list[tuple[str, bytes]]:
    """Every request one scripted run sends through the runner, with a model's settings swapped in (None: the Opus study's)."""
    _, log = harness.read_transcript(harness.transcript_path(arm, variant, instance))
    scripted = runner.ScriptedModel([(r["tool"], r["args"]) for r in log])
    sent: list[tuple[str, bytes]] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        sent.append((f"{request.method} {request.url.path}", request.content))
        return scripted(request)

    inst = {c.id: c for c in harness.load_cases()}[instance]
    with models.swap(model) if model else contextlib.nullcontext():
        outcome = runner.run_one(client_for(handler), inst, variant, "replay", runner.Ledger(None, runner.REPLAY_CAP), no_sleep)
    assert outcome.ending == "reported"
    return sent


@pytest.mark.parametrize("model", list(MODELS))
def test_each_request_names_the_model_and_its_effort_and_is_otherwise_the_opus_request_byte_for_byte(model: str) -> None:
    m = MODELS[model]
    opus, sent = (requests_of(x, "careful", "self_reporting", "revised-01") for x in (None, model))
    assert [route for route, _ in sent] == [route for route, _ in opus]
    assert len(opus) >= 8 and {route for route, _ in opus} == {"POST /v1/messages/count_tokens", "POST /v1/messages"}
    for (route, a), (_, b) in zip(opus, sent, strict=True):
        for old, new in ((f'"model":"{OPUS}"', f'"model":"{m.id}"'), ('"effort":"medium"', f'"effort":"{m.effort}"')):
            assert a.count(old.encode()) == 1 and b.count(new.encode()) == 1
            a = a.replace(old.encode(), new.encode())
        assert a == b
        body = json.loads(b)
        assert not {"tool_choice", "temperature", "top_p", "top_k", "fallbacks"} & body.keys()  # tool_choice: the API's default
        assert body["thinking"] == {"type": "adaptive"} and ("max_tokens" in body) == (route == "POST /v1/messages")


# --- Haiku's two rate cards -------------------------------------------------------------------------------------


def test_haiku_prices_a_prompt_of_100000_tokens_at_the_lower_rates_and_100001_at_the_higher() -> None:
    over = {**USAGE, "input_tokens": 2_001}
    assert (models.prompt_tokens(USAGE), models.prompt_tokens(over)) == (100_000, 100_001)
    assert models.prompt_tokens(anthropic.types.Usage.model_validate(USAGE)) == 100_000  # the SDK's usage object too
    assert models.tier(100_000) is HAIKU.price and models.tier(100_001) is HAIKU.over
    with models.swap(HAIKU.id):
        # 2,000 x 0.10 + 50,000 x 0.125 + 8,000 x 0.20 + 40,000 x 0.01 + 1,000 x 0.50 = 8,950 millionths of a dollar
        assert math.isclose(runner.cost(USAGE), 0.00895, rel_tol=1e-12)
        # 2,001 x 0.50 + 50,000 x 0.625 + 8,000 x 1.00 + 40,000 x 0.05 + 1,000 x 2.50 = 44,750.5
        assert math.isclose(runner.cost(over), 0.0447505, rel_tol=1e-12)
        assert math.isclose(runner.cost({**USAGE, "inference_geo": "us"}), 1.1 * 0.00895, rel_tol=1e-12)  # the geography rule
        for unreadable, error in (({}, KeyError), ({**USAGE, "input_tokens": None}, TypeError)):  # ask() charges the hold
            with pytest.raises(error):
                runner.cost(unreadable)
        assert HAIKU.price == runner.PRICE


def test_haikus_hold_takes_the_higher_rates_once_the_counted_input_with_its_margin_passes_100000() -> None:
    assert (models.padded(90_909), models.padded(90_910)) == (100_000, 100_002)  # ceil(counted x 1.1) skips 100,001
    with models.swap(HAIKU.id):
        # 1.1 x (100,000 x 0.125 + 16,000 x 0.50) and 1.1 x (100,002 x 0.625 + 16,000 x 2.50), in millionths of a dollar
        assert math.isclose(runner.worst_case(90_909), 0.02255, rel_tol=1e-12)
        assert math.isclose(runner.worst_case(90_910), 0.112751375, rel_tol=1e-12)
        for counted in (100_000, 100_001):  # prompts counted at exactly these lengths: with the margin, over the edge
            assert math.isclose(runner.worst_case(counted), 1.1 * (models.padded(counted) * 0.625 + 16_000 * 2.50) / 1e6, rel_tol=1e-12)
        over = {**USAGE, "input_tokens": 2_001}
        with runner.Ledger(None, 5.0) as ledger:  # held below the edge, billed above it: the overrun stops the spend
            line = ledger.hold("main/plain/x-r0", runner.worst_case(90_909))
            with pytest.raises(runner.HoldBreach):
                ledger.close(line, runner.cost(over), reason="usage", usage=over)
        assert HAIKU.price == runner.PRICE


def test_sonnet_has_one_rate_card_at_every_prompt_length() -> None:
    with models.swap(SONNET.id):
        # 2,000 x 2.00 + 50,000 x 2.50 + 8,000 x 4.00 + 40,000 x 0.10 + 1,000 x 10.00 = 175,000 millionths of a dollar
        assert math.isclose(runner.cost(USAGE), 0.175, rel_tol=1e-12)
        assert math.isclose(runner.cost({**USAGE, "input_tokens": 2_001}), 0.175002, rel_tol=1e-12)
        assert math.isclose(runner.worst_case(90_910), 1.1 * (100_002 * 2.50 + 16_000 * 10.00) / 1e6, rel_tol=1e-12)


# --- the preflight and the replay -------------------------------------------------------------------------------


@pytest.mark.parametrize("model", list(MODELS))
def test_the_preflight_makes_only_a_models_retrieve_and_a_count_tokens_call(
    model: str, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    fake = FakeAPI(counted=4_321, input_tokens=0)
    monkeypatch.setattr(runner, "make_client", lambda: client_for(fake))
    assert models.main(["preflight", "--model", model]) == 0
    assert fake.routes == [f"GET /v1/models/{model}", "POST /v1/messages/count_tokens"]
    assert fake.named == [(model, MODELS[model].effort)] and "max_tokens" not in fake.bodies[0]
    with models.swap(model):
        hold = runner.worst_case(4_321)
    out = capsys.readouterr().out
    assert out.startswith(f"model {model}; effort {MODELS[model].effort}; first request 4321 input tokens; its hold ${hold:.4f}")


def test_the_preflight_stops_when_the_api_names_another_model(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    fake = FakeAPI(counted=10, input_tokens=0, model_id="claude-haiku-4-5")
    monkeypatch.setattr(runner, "make_client", lambda: client_for(fake))
    assert models.main(["preflight", "--model", HAIKU.id]) == 1
    assert capsys.readouterr().out.rstrip().endswith("The API names claude-haiku-4-5, not claude-haiku-5-5: nothing may run")


@pytest.mark.parametrize("model", list(MODELS))
def test_the_replay_reproduces_every_scripted_run_with_each_models_settings(model: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert models.main(["replay", "--model", model]) == 0
    out = capsys.readouterr().out.splitlines()
    assert len(list(harness.TRANSCRIPTS.glob("*/*/*.jsonl"))) == 160
    assert out[0].startswith(f"$0 replay of the scripted arms through the runner with {model}'s settings: effort {MODELS[model].effort};")
    assert out[-1] == f"all 160 runs reproduced; the turn limit is {runner.TURN_LIMIT}"


# --- the comparison ---------------------------------------------------------------------------------------------


def test_the_fewest_instances_short_that_reach_each_holm_threshold() -> None:
    assert models.thresholds() == (7, 6)
    assert prereg.sign_test(0, 7) <= 0.025 < prereg.sign_test(0, 6)  # 0.015625, then 0.03125
    assert prereg.sign_test(0, 6) <= 0.05 < prereg.sign_test(0, 5)  # 0.03125, then 0.0625
    assert (prereg.allowance(7, 0.025), prereg.allowance(6, 0.025), prereg.allowance(6), prereg.allowance(5)) == (7, None, 6, None)


@pytest.mark.parametrize(
    ("haiku", "sonnet", "p", "holm", "claims"),
    [
        (7, 6, (0.015625, 0.03125), (0.03125, 0.03125), (True, True)),
        (6, 6, (0.03125, 0.03125), (0.0625, 0.0625), (False, False)),
        (7, 5, (0.015625, 0.0625), (0.03125, 0.0625), (True, False)),
        (0, 0, (1.0, 1.0), (1.0, 1.0), (False, False)),  # every instance ties
    ],
)
def test_the_comparison_on_synthetic_grades(
    haiku: int, sonnet: int, p: tuple[float, float], holm: tuple[float, float], claims: tuple[bool, bool]
) -> None:
    out = models.compare(pooled(0), {HAIKU.id: pooled(haiku), SONNET.id: pooled(sonnet)}, 40, FINISHED)
    for model, short, pm, hm, claim in zip((HAIKU.id, SONNET.id), (haiku, sonnet), p, holm, claims, strict=True):
        r = out[model]
        assert (r["paired"], r["left_out"], r["wins"], r["losses"], r["ties"]) == (40, 0, 0, short, 40 - short)
        assert (r["p"], r["holm"], r["claim"]) == (pm, hm, claim)
        assert r["per_check"]["units"] == (0, short) and r["raw"]["units"] == pm
        assert all(r["per_check"][c] == (0, 0) and r["raw"][c] == 1.0 for c in grading.CHECKS if c != "units")


@pytest.mark.parametrize("sonnet", ["waiting", "resumable"])
def test_an_instance_left_out_is_counted_and_nothing_is_concluded_while_a_batch_is_open(sonnet: str) -> None:
    haiku = pooled(7)
    for i in INSTANCES[-3:]:  # an unfinished run takes its instance out, as prereg.paid_grades does
        del haiku[i]
    states = {HAIKU.id: "resumable", SONNET.id: sonnet}
    out = models.compare(pooled(0), {HAIKU.id: haiku, SONNET.id: pooled(40)}, 40, states)
    r = out[HAIKU.id]
    assert (r["paired"], r["left_out"], r["losses"], r["p"]) == (37, 3, 7, 0.015625)
    assert all(x["holm"] is None and x["claim"] is False for x in out.values())  # Sonnet's 40 short claim nothing either
    waiting_on = models.blocking(states)
    assert waiting_on == "Haiku 5.5's batch is resumable"
    assert models._verdict(HAIKU.id, r, waiting_on) == (
        "Haiku 5.5 falls short on 7 of 37 paired instances so far: no conclusion while Haiku 5.5's batch is resumable"
    )
    # Haiku finished, Sonnet still open: Haiku's own result is not released either.
    states = {HAIKU.id: "finished", SONNET.id: sonnet}
    out = models.compare(pooled(0), {HAIKU.id: pooled(7), SONNET.id: {}}, 40, states)
    assert out[HAIKU.id]["holm"] is None and not out[HAIKU.id]["claim"]
    assert models.blocking(states) == f"Sonnet 5.5's batch is {sonnet}"
    assert models._verdict(SONNET.id, out[SONNET.id], models.blocking(states)) == (
        f"Sonnet 5.5 has no paired instance yet: no conclusion while Sonnet 5.5's batch is {sonnet}"
    )


@pytest.mark.parametrize(("short", "holm", "claim"), [(7, 0.03125, True), (6, 0.0625, False)])
def test_a_batch_stopped_for_good_with_nothing_paired_is_not_assessed_and_enters_holm_at_p_1(short: int, holm: float, claim: bool) -> None:
    """The rule amendment 52 declares: with Sonnet stopped before any instance had all its runs graded, Haiku needs 7
    instances short, as Holm's first step asks of the smaller of two p values."""
    states = {HAIKU.id: "finished", SONNET.id: "stopped"}
    out = models.compare(pooled(0), {HAIKU.id: pooled(short), SONNET.id: {}}, 40, states)
    h, s = out[HAIKU.id], out[SONNET.id]
    assert (h["holm"], h["claim"]) == (holm, claim)
    assert (s["assessed"], s["paired"], s["p"], s["holm"], s["claim"]) == (False, 0, 1.0, 1.0, False)
    assert models._verdict(SONNET.id, s, None) == (
        "Sonnet 5.5 is not assessed: its batch was stopped for good before any instance had all its runs graded"
    )
    verdict = "it differs from Opus 5.5" if claim else "no difference is claimed"
    assert models._verdict(HAIKU.id, h, None).endswith(verdict)


def test_a_stopped_batch_with_paired_instances_is_compared_on_them() -> None:
    finished = pooled(7, INSTANCES[:20])  # twenty instances had all four runs graded before the stop
    out = models.compare(pooled(0), {HAIKU.id: pooled(0), SONNET.id: finished}, 40, {HAIKU.id: "finished", SONNET.id: "stopped"})
    s = out[SONNET.id]
    assert (s["assessed"], s["paired"], s["left_out"], s["losses"], s["claim"]) == (True, 20, 20, 7, True)


# --- the paid stages end to end, on a fake API --------------------------------------------------------------------


def test_a_run_stopped_by_the_cap_is_unfinished_and_the_report_leaves_its_instance_out(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    before = snapshot(RECORD)
    cases = harness.load_cases()
    folder = models.folder(HAIKU.id)
    fake = FakeAPI(counted=20_000, input_tokens=1_000)
    monkeypatch.setattr(runner, "make_client", lambda: client_for(fake))

    assert models.main(["pilot", "--model", HAIKU.id, "--cap", "5"]) == 1  # the gate: no Console reading yet
    assert capsys.readouterr().out.startswith(f"pilot runs not started: the owner's Console reading before {HAIKU.id} is not in")
    assert fake.routes == [] and not folder.exists()
    record_console(f"before {HAIKU.id}")
    assert models.main(["pilot", "--model", HAIKU.id, "--cap", "5"]) == 0
    assert models.validate(HAIKU.id) == [] and models.state(HAIKU.id) == "waiting"
    pilot_calls = len(fake.routes)
    (folder / "PILOT.md").unlink()  # the runner's own hint names the command that writes runs/PILOT.md; ours is added
    lines = models.stage("main", HAIKU.id, 5.0, client_for(fake), no_sleep)
    assert lines[0].startswith(f"main runs not started: the pilot's reports are not ready ({folder / 'PILOT.md'} is missing")
    assert lines[-1].startswith(f"For {HAIKU.id}, `python -m followup.models pilot --model {HAIKU.id} --cap D` renders")
    assert models.main(["pilot", "--model", HAIKU.id, "--cap", "5"]) == 0
    assert len(fake.routes) == pilot_calls and (folder / "PILOT.md").exists()  # rendered again with no model call
    (folder / "PILOT_READ.md").write_text(read_table())

    # A main call costs more than a pilot call; the cap admits 86 main runs and refuses the 87th run's hold.
    fake.input_tokens = 60_000
    with models.swap(HAIKU.id):
        pilot = sum(runner.journal_charges(runner.journal_rows(folder / "journal.jsonl")).values())
        call = runner.cost({"input_tokens": 60_000, "output_tokens": len(json.dumps(REPORT)) + 40})
        cap = pilot + 85.5 * call + runner.worst_case(20_000)
    capsys.readouterr()
    assert models.main(["main", "--model", HAIKU.id, "--cap", repr(cap)]) == 1
    stopped, _, _ = runner.plan(cases, "main")[86]
    assert capsys.readouterr().out.splitlines()[-3:-1] == [
        f"{stopped}: unfinished (cap), 0 turns",
        "main stopped at its first unfinished run: look at the cause, then run the stage again to resume",
    ]
    header = harness.read_transcript(folder / f"{stopped}.jsonl")[0]
    assert (header["ending"], header["error"], header["requests"], header["model"]) == ("unfinished", "cap", 0, HAIKU.id)
    assert models.validate(HAIKU.id) == [] and models.state(HAIKU.id) == "resumable" and models.interrupted(HAIKU.id) == []

    with models.swap(HAIKU.id):
        runs = models.collect(HAIKU.id, folder, models.state(HAIKU.id))
    assert (runs.graded, runs.unfinished) == (Counter(plain=43, self_reporting=43), Counter(plain=1))
    assert (runs.endings["plain"], runs.endings["self_reporting"]) == (Counter(reported=43, unfinished=1), Counter(reported=43))
    assert sorted(runs.pooled) == sorted(c.id for c in cases[:3])  # the stopped run's instance is left out, as are 36 unrun
    assert len(runs.main.per_run()) == 86 and math.isclose(runs.main.usage_total, 86 * call, rel_tol=1e-9)
    assert (runs.main.calls, runs.main.unpriced, runs.main.reserved_total) == (86, 0, 0.0)  # the refused hold was never made
    assert (runs.pilot.calls, runs.pilot.unpriced) == (4, 0) and math.isclose(runs.pilot.usage_total, pilot, rel_tol=1e-12)
    assert runs.curves == Counter(reports=0, within=0, inaccurate=0, cited=0, replaced=0)  # the fake runs simulate nothing

    # The report, against a copy of the Opus record's first three instances, the ones Haiku finished.
    opus = tmp_path / "opus"
    for path in sorted(RECORD.glob("main/*/*.jsonl")):
        if path.stem.rsplit("-r", 1)[0] in {c.id for c in cases[:3]}:
            (opus / path.relative_to(RECORD)).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(path, opus / path.relative_to(RECORD))
    shutil.copy(RECORD / "journal.jsonl", opus / "journal.jsonl")
    monkeypatch.setattr(models, "opus_record", lambda: opus)
    out = tmp_path / "report"
    out.mkdir()
    assert models.report(out=out) == 0
    text = (out / "models.md").read_text()
    short = sum(sum(map(prereg.passes, grades)) < 4 for grades in runs.pooled.values())
    p = prereg.sign_test(0, short)
    assert f"| claude-haiku-5-5 | 3 | 37 | 0 | {short} | {3 - short} | {p:.3g} | pending | pending |" in text
    assert f"| claude-haiku-5-5 | medium | plain | {runs.passed['plain']} | {43 - runs.passed['plain']} | 1 | 36 |" in text
    assert "A run stopped by the spending cap is unfinished, never a failure." in text
    assert "| claude-haiku-5-5 | resumable | 86 |  |" in text and "| claude-sonnet-5-5 | waiting | 0 |  |" in text
    assert "no conclusion while Haiku 5.5's batch is resumable." in text
    assert "| claude-haiku-5-5 | plain | 43 | 0 | 0 | 0 | 0 | 1 |" in text
    assert f"| claude-haiku-5-5 | main | 86 | {86 * call:.4f} | 0 | 0.0000 | 5.00 |  |" in text  # no reading after Haiku yet
    assert f"| claude-haiku-5-5 | pilot | 4 | {pilot:.4f} | 0 | 0.0000 |  |  |" in text
    # The record's first three instances: every cited curve within 1%; four inaccurate simulations, all replaced later.
    assert "| claude-opus-5-5 | 12 | 12 | 4 | 0 | 4 |" in text
    for name, surface in (("models.svg", models.LIGHT["surface"]), ("models-dark.svg", models.DARK["surface"])):
        svg = (out / name).read_text()
        title = ET.fromstring(svg).findtext("{http://www.w3.org/2000/svg}title")
        assert title == "Sonnet 5.5 and Haiku 5.5 on the study's runs, against the Opus 5.5 record"
        assert f'fill="{surface}"' in svg and "1 unfinished and 36 not run yet" in svg
    assert models.report(check=True, out=out) == 0
    assert snapshot(RECORD) == before


# --- refusals ---------------------------------------------------------------------------------------------------


def test_report_with_no_runs_says_so_plainly_writes_nothing_and_exits_0(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    here = tmp_path / "followup"
    here.mkdir()
    monkeypatch.setattr(models, "HERE", here)
    plain = f"No main runs yet under {models.MODELS_ROOT} for claude-haiku-5-5 or claude-sonnet-5-5: nothing to grade or compare.\n"
    assert models.main(["report"]) == 0 and capsys.readouterr().out == plain
    assert models.main(["report", "--check"]) == 0 and capsys.readouterr().out == plain
    assert list(tmp_path.rglob("*")) == [here]
    (here / "models.md").write_text("from runs since deleted\n")
    assert models.main(["report", "--check"]) == 1


def test_a_cap_above_the_registered_one_is_refused_before_any_request(monkeypatch: pytest.MonkeyPatch) -> None:
    for model, cap in ((HAIKU.id, 5.01), (SONNET.id, 25.5), (HAIKU.id, 0.0), (SONNET.id, math.nan)):
        assert models.stage("pilot", model, cap, client_for(unreachable), no_sleep) == [
            f"pilot runs not started: {model}'s cap must be above $0 and at most its registered ${MODELS[model].cap:.2f}, not {cap!r}"
        ]
    monkeypatch.setattr(runner, "make_client", lambda: client_for(unreachable))
    assert models.main(["main", "--model", HAIKU.id, "--cap", "6"]) == 1
    assert not models.MODELS_ROOT.exists()


# --- the batches: their order, states, Console readings, records and registration ----------------------------------


@pytest.mark.parametrize("name", ["pilot", "main"])
def test_no_stage_of_sonnet_starts_before_haikus_batch_closes_and_the_console_is_read_after_it(
    name: str, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    record_console(f"before {HAIKU.id}")
    why = "claude-haiku-5-5's batch comes first and is waiting: finish it, or stop it for good by a dated amendment"
    refused = f"{name} runs not started: {why}"
    assert models.stage(name, SONNET.id, 25.0, client_for(unreachable), no_sleep) == [refused]
    stop_for_good(HAIKU.id, monkeypatch, tmp_path)
    assert models.state(HAIKU.id) == "stopped"
    assert models.stage(name, SONNET.id, 25.0, client_for(unreachable), no_sleep) == [
        f"{name} runs not started: the owner's Console reading after {HAIKU.id} is not in {models.console_file()}"
    ]
    assert not models.folder(SONNET.id).exists()
    record_console(f"before {HAIKU.id}", f"after {HAIKU.id}")
    assert models.gate(SONNET.id) is None
    assert models.gate(models.GENERAL) == (
        "claude-sonnet-5-5's batch comes first and is waiting: finish it, or stop it for good by a dated amendment"
    )
    monkeypatch.setattr(runner, "finished", lambda root, run: True)  # every planned run graded
    assert [models.state(k) for k in models.ORDER] == ["finished"] * 3


def stop_for_good(key: str, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, number: int = 60) -> None:
    """A dated amendment stopping the batch, in a copy of prereg/AMENDMENTS.md, and the batch's STOPPED.md naming it."""
    amendments = tmp_path / "AMENDMENTS.md"
    if not amendments.exists():
        amendments.write_text(prereg.AMENDMENTS.read_text())
        monkeypatch.setattr(prereg, "AMENDMENTS", amendments)
    with amendments.open("a") as f:
        f.write(f"\n## {number}. 2026-12-20 UTC, {key} stopped\n\nThe batch {key} is stopped for good.\n")
    models.batch_folder(key).mkdir(parents=True, exist_ok=True)
    (models.batch_folder(key) / "STOPPED.md").write_text(f"Stopped for good by amendment {number} (2026-12-20).\n")


def test_the_first_batch_needs_the_console_reading_before_it_and_a_stopped_batch_takes_no_stage(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    assert models.gate(HAIKU.id) == f"the owner's Console reading before {HAIKU.id} is not in {models.console_file()}"
    record_console(f"before {HAIKU.id}")
    assert models.gate(HAIKU.id) is None
    stop_for_good(HAIKU.id, monkeypatch, tmp_path)
    assert models.gate(HAIKU.id) == f"{HAIKU.id}'s batch was stopped for good by amendment 60 (2026-12-20)"
    monkeypatch.setattr(models, "registered", lambda: ["followup/models.py changed since its registration"])
    assert models.gate(HAIKU.id) == "the code is not the registered code (followup/models.py changed since its registration)"
    assert models.stage("pilot", HAIKU.id, 5.0, client_for(unreachable), no_sleep) == [
        "pilot runs not started: the code is not the registered code (followup/models.py changed since its registration)"
    ]


@pytest.mark.parametrize(
    ("text", "why"),
    [
        ("Stopped by the owner.\n", "must begin 'Stopped for good by amendment N (YYYY-MM-DD).'"),
        ("Stopped for good by amendment 99 (2026-12-20).\n", "names amendment 99 of 2026-12-20, but AMENDMENTS.md has no such entry"),
        ("Stopped for good by amendment 60 (2026-12-21).\n", "names amendment 60 of 2026-12-21, but AMENDMENTS.md has no such entry"),
    ],
)
def test_stopped_md_must_name_a_dated_amendment_that_names_the_batch(
    text: str, why: str, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    stop_for_good(HAIKU.id, monkeypatch, tmp_path)
    (models.batch_folder(HAIKU.id) / "STOPPED.md").write_text(text)
    with pytest.raises(ValueError, match=re.escape(why)):
        models.state(HAIKU.id)
    record_console(f"before {HAIKU.id}")
    assert why in str(models.gate(HAIKU.id))
    stop_for_good(SONNET.id, monkeypatch, tmp_path, number=61)  # an amendment that names another batch only
    (models.batch_folder(HAIKU.id) / "STOPPED.md").write_text("Stopped for good by amendment 61 (2026-12-20).\n")
    with pytest.raises(ValueError, match="no such entry naming claude-haiku-5-5"):
        models.stopped_by(HAIKU.id)


@pytest.mark.parametrize(
    ("row", "why"),
    [
        ("| before claude-haiku-5-5 | 2026-12-16 | $150.00 | $12.50 | off |", "the purchased balance must be $0, not '$12.50'"),
        ("| before claude-haiku-5-5 | 2026-12-16 | $150.00 | $0 | on |", "auto-reload must be off, not 'on'"),
        ("| before claude-haiku-5-5 | 16/12/2026 | $150.00 | $0 | off |", "'16/12/2026' is not a date (YYYY-MM-DD)"),
        ("| before claude-haiku-5-5 | 2026-12-16 | about 150 | $0 | off |", "the credit left, 'about 150', is not a dollar amount"),
        ("| before claude-haiku-5-5 | 2026-12-16 | $150.00 | $0 |", "a reading has five cells, not 4"),
        ("| before general | 2026-12-16 | $150.00 | $0 | off |", "'before general' is not a reading point"),
    ],
)
def test_a_console_row_that_does_not_read_keeps_every_stage_shut(row: str, why: str) -> None:
    path = record_console()
    path.write_text(path.read_text() + row + "\n")
    readings, problems = models.console()
    assert readings == {} and len(problems) == 1 and why in problems[0]
    assert why in str(models.gate(HAIKU.id))


def test_console_readings_and_the_fall_between_them() -> None:
    path = record_console(f"before {HAIKU.id}", credit="$1,187.25")
    path.write_text(path.read_text() + f"| after {HAIKU.id} | 2026-12-17 | $1,183.00 | $0.00 | Off |\n")
    readings, problems = models.console()
    assert problems == [] and [r.credit for r in readings.values()] == [1187.25, 1183.0]
    assert models.console_spend(HAIKU.id, readings) == pytest.approx(4.25)
    assert models.console_spend(SONNET.id, readings) is None  # no reading after Sonnet yet
    path.write_text(path.read_text() + f"| after {HAIKU.id} | 2026-12-18 | $1,180.00 | $0 | off |\n")
    assert models.console()[1] == [f"after {HAIKU.id} is recorded twice"]


@pytest.mark.usefixtures("gate_open")
def test_validate_refuses_records_that_are_not_the_batchs_own(tmp_path: Path) -> None:
    folder = models.folder(HAIKU.id)
    assert models.stage("pilot", HAIKU.id, 5.0, client_for(FakeAPI(counted=1_000, input_tokens=1_000)), no_sleep)[-1].startswith("Next:")
    assert models.validate(HAIKU.id) == []
    run = "pilot/plain/heat_loss-00-r0"
    copy = folder / "pilot/plain/heat_loss-00-r1.jsonl"  # a copy under another repeat's name: not a planned pilot run
    shutil.copy(folder / f"{run}.jsonl", copy)
    assert models.validate(HAIKU.id) == ["pilot/plain/heat_loss-00-r1.jsonl is not a file of this batch's planned runs"]
    copy.unlink()
    header, log = harness.read_transcript(folder / f"{run}.jsonl")
    harness.write_transcript(folder / f"{run}.jsonl", {**header, "effort": "high"}, log)
    assert models.validate(HAIKU.id) == [f"{run}.jsonl records effort 'high': not this batch's {run}"]
    harness.write_transcript(folder / f"{run}.jsonl", {**header, "requests": 2}, log)
    assert models.validate(HAIKU.id) == [f"{run}'s transcript counts 2 calls; the journal holds 1"]
    harness.write_transcript(folder / f"{run}.jsonl", header, log)
    aside = folder / "pilot/plain/unfinished"
    aside.mkdir()
    harness.write_transcript(aside / "heat_loss-00-r0-2.jsonl", {**header, "ending": "unfinished", "requests": 0}, [])
    assert models.validate(HAIKU.id) == [f"{run}'s set-aside attempts are not numbered 1..1"]
    shutil.rmtree(aside)
    journal = folder / "journal.jsonl"
    rows = runner.journal_rows(journal)
    journal.write_text("".join(json.dumps({**r, "model": OPUS} if r["line"] == 1 else r, sort_keys=True) + "\n" for r in rows))
    assert models.validate(HAIKU.id) == ["journal line 1 is a call to claude-opus-5-5 at medium effort, not this batch's"]
    journal.unlink()
    assert models.validate(HAIKU.id) == [f"{journal} is missing, but the batch has transcripts"]


def test_an_attempt_with_calls_and_no_transcript_is_listed_and_does_not_shut_the_gate() -> None:
    record_console(f"before {HAIKU.id}")
    with runner.Ledger(models.folder(HAIKU.id) / "journal.jsonl", 5.0) as ledger:
        ledger.hold("main/plain/adiabatic-00-r0", 0.01, turn=1, attempt=1, counted_input_tokens=10, model=HAIKU.id, effort="medium")
    assert models.interrupted(HAIKU.id) == ["an attempt of main/plain/adiabatic-00-r0 made 1 call(s) and saved no transcript"]
    assert models.validate(HAIKU.id) == [] and models.gate(HAIKU.id) is None and models.state(HAIKU.id) == "resumable"
    line = "an attempt of main/plain/adiabatic-00-r0 made 1 call(s) and saved no transcript: its stage, run again, records it as unfinished"
    assert f"  {line}" in models.status()


def test_spending_keeps_calls_priced_from_usage_apart_from_reservations() -> None:
    rows: list[dict[str, Any]] = []

    def hold(run: str, amount: float) -> int:
        rows.append({"line": len(rows) + 1, "event": "hold", "run": run, "amount": amount})
        return len(rows)

    def close(of: int, charged: float, reason: str, **info: Any) -> None:
        row = {"line": len(rows) + 1, "event": "close", "of": of, "run": rows[of - 1]["run"], "charged": charged, "reason": reason}
        rows.append({**row, **info})

    close(hold("main/plain/a-00-r0", 0.05), 0.0, "usage", usage=USAGE)  # priced from its usage, whatever `charged` says
    close(hold("main/plain/a-00-r0", 0.05), 0.05, "server")  # a transport failure: its whole hold, reserved
    hold("main/plain/a-00-r1", 0.07)  # never closed: its whole hold, reserved
    close(hold("main/plain/a-00-r1", 0.02), 0.0, "boundary")  # refused before it left the machine: nothing
    close(hold("pilot/plain/a-00-r0", 0.05), 0.05, "usage_unreadable", usage={})
    with models.swap(HAIKU.id):
        main, pilot = models.spending(rows, "main"), models.spending(rows, "pilot")
    assert (main.calls, main.unpriced) == (4, 2) and main.usage == {"main/plain/a-00-r0": pytest.approx(0.00895)}
    assert main.reserved == {"main/plain/a-00-r0": 0.05, "main/plain/a-00-r1": pytest.approx(0.07)}
    assert main.per_run() == [pytest.approx(0.00895), 0.0] and main.reserved_total == pytest.approx(0.12)
    assert (pilot.calls, pilot.unpriced, pilot.usage_total, pilot.reserved_total) == (1, 1, 0.0, 0.05)


def test_the_cited_curves_on_three_runs_of_the_record(tmp_path: Path) -> None:
    """One report cites a refinement beyond 1%, one cites two curves beyond it and replaced three more, one replaced
    two; the full record gives 158 of 160 reports within, 25 inaccurate simulations, 3 cited and 22 replaced."""
    for name in ("main/plain/finite_pulse-03-r1", "main/self_reporting/unit_trap-00-r1", "main/plain/adiabatic-04-r0"):
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(RECORD / f"{name}.jsonl", tmp_path / f"{name}.jsonl")
    assert models.curves(tmp_path) == Counter(reports=3, within=1, inaccurate=8, cited=3, replaced=5)


def test_registration_names_the_registry_and_every_registered_file(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    root = tmp_path / "repo"
    for name in models.REGISTERED:
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(f"# {name}\n")
    (root / "prereg").mkdir()
    amendments = root / "prereg" / "AMENDMENTS.md"
    amendments.write_text("## 52. 2026-12-15 UTC\n")
    monkeypatch.setattr(harness, "ROOT", root)
    monkeypatch.setattr(models, "REGISTRY", root / "prereg" / "followup-code.json")
    monkeypatch.setattr(prereg, "AMENDMENTS", amendments)
    monkeypatch.setattr(prereg, "check", lambda: [])
    assert REAL_REGISTERED() == ["no amendment in AMENDMENTS.md registers prereg/followup-code.json"]
    sentence = models.register()
    assert REAL_REGISTERED() == ["no amendment in AMENDMENTS.md registers prereg/followup-code.json"]  # written, not yet named
    broken = sentence.replace(" has ", "\nhas ")  # the sentence across a line break
    amendments.write_text(f"## 52. 2026-12-15 UTC\n\nAt registration\n{broken}.\n")
    assert REAL_REGISTERED() == []
    (root / "followup/general.py").write_text("# edited\n")
    assert REAL_REGISTERED() == ["followup/general.py changed since its registration"]
    models.register()  # registered again, but no amendment names the new registry
    assert REAL_REGISTERED() == ["followup-code.json is not the file the latest amendment naming it registers"]
    data = json.loads(models.REGISTRY.read_text())
    del data["sha256"]["followup/general.py"]
    models.REGISTRY.write_text(json.dumps(data))
    named = f"`prereg/followup-code.json` has sha256 `{harness.sha256(models.REGISTRY)}`."
    amendments.write_text(amendments.read_text() + f"\n## 53. 2026-12-16 UTC\n\n{named}\n")
    assert REAL_REGISTERED() == ["followup-code.json lists other files than the ones that run and report the batches"]
    monkeypatch.setattr(prereg, "check", lambda: ["AMENDMENTS.md changed since the freeze"])
    assert REAL_REGISTERED() == ["the study's freeze does not check: AMENDMENTS.md changed since the freeze"]


def local_imports(name: str) -> set[str]:
    """The repository files a module imports from its own package or from checked_flash, by path from the root."""
    package = "followup" if name.startswith("followup/") else "src/checked_flash"
    found = set()
    for node in ast.walk(ast.parse((harness.ROOT / name).read_text())):
        if not isinstance(node, ast.ImportFrom):
            continue
        if node.level == 1:  # from .x import y, or from . import x
            modules = [node.module] if node.module else [a.name for a in node.names]
            found |= {f"{package}/{m.split('.')[0]}.py" for m in modules}
        elif node.module and node.module.split(".")[0] == "checked_flash":
            found.add("src/checked_flash/__init__.py")  # importing a submodule runs the package's own imports
            if "." in node.module:
                found.add(f"src/checked_flash/{node.module.split('.')[1]}.py")
    return found


def test_the_registered_files_are_every_local_module_the_batches_import() -> None:
    todo, seen = ["followup/__init__.py", "followup/models.py", "followup/general.py", "followup/sandbox.py"], set[str]()
    while todo:
        name = todo.pop()
        if name not in seen:
            seen.add(name)
            todo += sorted(local_imports(name) - seen)
    tests = {"followup/test_general.py", "followup/test_models.py", "followup/test_sandbox.py"}
    assert sorted(seen | tests) == sorted(models.REGISTERED)


def test_the_code_that_runs_the_batches_is_the_registered_code() -> None:
    assert REAL_REGISTERED() == []


@pytest.mark.parametrize(
    "argv",
    [
        ["replay"],
        ["pilot", "--model", HAIKU.id],
        ["preflight", "--model", HAIKU.id, "--cap", "1"],
        ["replay", "--model", HAIKU.id, "--check"],
    ],
)
def test_the_command_line_refuses_an_incomplete_or_mixed_command(argv: list[str], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(runner, "make_client", lambda: client_for(unreachable))
    with pytest.raises(SystemExit) as stop:
        models.main(argv)
    assert stop.value.code == 2
