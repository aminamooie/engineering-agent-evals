"""followup/models.py, tested only through fake transports: no test reaches the network, and none makes a paid call."""

from __future__ import annotations

import contextlib
import hashlib
import json
import math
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
    real check is scripts/validate.py's. Every test leaves the runner at the registered Opus settings."""
    monkeypatch.setattr(runner, "oracle_problems", lambda: ())
    monkeypatch.setattr(models, "MODELS_ROOT", tmp_path / "runs" / "models")
    yield
    assert opus_settings()


def opus_settings() -> bool:
    restored = all(getattr(runner, name) is models.FROZEN[name] for name in models.SWAPPED)
    return restored and (OPUS, "medium") == (runner.MODEL, runner.EFFORT)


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
    with pytest.raises(RuntimeError, match="one model's settings at a time"), models.swap(HAIKU.id), models.swap(SONNET.id):
        pass
    assert opus_settings()
    with pytest.raises(ValueError, match="unknown model"), models.swap(OPUS):
        pass


@pytest.mark.parametrize("model", list(MODELS))
def test_a_stage_that_raises_leaves_the_runner_at_the_opus_settings(model: str, monkeypatch: pytest.MonkeyPatch) -> None:
    fake = FakeAPI(counted=1_000, input_tokens=1_000)
    with runner.Ledger(models.folder(model) / "journal.jsonl", 1.0), pytest.raises(runner.Busy):  # a second runner
        models.stage("pilot", model, 1.0, client_for(fake), no_sleep)
    assert opus_settings() and fake.routes == []

    def broken(root: Path, stage: str) -> str:  # the pilot's report, written after its four runs
        assert (model, MODELS[model].effort) == (runner.MODEL, runner.EFFORT)
        raise OSError("disk full")

    monkeypatch.setattr(prereg, "stage_document", broken)
    with pytest.raises(OSError, match="disk full"):
        models.stage("pilot", model, 1.0, client_for(fake), no_sleep)
    assert opus_settings()
    assert fake.named == [(model, MODELS[model].effort)] * 8  # four runs, a count and a model call each


@pytest.mark.parametrize("model", list(MODELS))
def test_a_stage_writes_only_under_runs_models_m_and_never_touches_the_record(model: str, tmp_path: Path) -> None:
    before = snapshot(RECORD)
    fake = FakeAPI(counted=1_000, input_tokens=1_000)
    lines = models.stage("pilot", model, 1.0, client_for(fake), no_sleep)
    assert lines[-2] == f"pilot complete: every report rendered from its transcripts in {models.folder(model) / 'PILOT.md'}"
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
    out = models.compare(pooled(0), {HAIKU.id: pooled(haiku), SONNET.id: pooled(sonnet)}, 40)
    for model, short, pm, hm, claim in zip((HAIKU.id, SONNET.id), (haiku, sonnet), p, holm, claims, strict=True):
        r = out[model]
        assert (r["paired"], r["left_out"], r["wins"], r["losses"], r["ties"]) == (40, 0, 0, short, 40 - short)
        assert (r["p"], r["holm"], r["claim"]) == (pm, hm, claim)
        assert r["per_check"]["units"] == (0, short) and r["raw"]["units"] == pm
        assert all(r["per_check"][c] == (0, 0) and r["raw"][c] == 1.0 for c in grading.CHECKS if c != "units")


def test_an_instance_left_out_is_counted_and_holm_waits_for_both_models() -> None:
    haiku = pooled(7)
    for i in INSTANCES[-3:]:  # an unfinished run takes its instance out, as prereg.paid_grades does
        del haiku[i]
    r = models.compare(pooled(0), {HAIKU.id: haiku}, 40)[HAIKU.id]
    assert (r["paired"], r["left_out"], r["losses"], r["p"]) == (37, 3, 7, 0.015625)
    assert r["holm"] is None and r["claim"] is False
    assert models._verdict(HAIKU.id, r) == (
        "Haiku 5.5 falls short on 7 of 37 paired instances (p = 0.0156): Holm across both models waits for the other model's runs"
    )


# --- the paid stages end to end, on a fake API --------------------------------------------------------------------


def test_a_run_stopped_by_the_cap_is_unfinished_and_the_report_leaves_its_instance_out(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    before = snapshot(RECORD)
    cases = harness.load_cases()
    folder = models.folder(HAIKU.id)
    fake = FakeAPI(counted=20_000, input_tokens=1_000)
    monkeypatch.setattr(runner, "make_client", lambda: client_for(fake))

    assert models.main(["pilot", "--model", HAIKU.id, "--cap", "5"]) == 0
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

    with models.swap(HAIKU.id):
        runs = models.collect(HAIKU.id, folder)
    assert (runs.graded, runs.unfinished) == (Counter(plain=43, self_reporting=43), Counter(plain=1))
    assert (runs.endings["plain"], runs.endings["self_reporting"]) == (Counter(reported=43, unfinished=1), Counter(reported=43))
    assert sorted(runs.pooled) == sorted(c.id for c in cases[:3])  # the stopped run's instance is left out, as are 36 unrun
    assert len(runs.costs) == 86 and math.isclose(sum(runs.costs), 86 * call, rel_tol=1e-9)

    # The report, against a copy of the Opus record's first three instances, the ones Haiku finished.
    opus = tmp_path / "opus"
    for path in sorted(RECORD.glob("main/*/*.jsonl")):
        if path.stem.rsplit("-r", 1)[0] in {c.id for c in cases[:3]}:
            (opus / path.relative_to(RECORD)).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(path, opus / path.relative_to(RECORD))
    monkeypatch.setattr(runner, "RUNS", opus)
    out = tmp_path / "report"
    out.mkdir()
    assert models.report(out=out) == 0
    text = (out / "models.md").read_text()
    short = sum(sum(map(prereg.passes, grades)) < 4 for grades in runs.pooled.values())
    assert f"| claude-haiku-5-5 | 3 | 37 | 0 | {short} | {3 - short} |" in text
    assert f"| claude-haiku-5-5 | medium | plain | {runs.passed['plain']} | {43 - runs.passed['plain']} | 1 | 36 |" in text
    assert "A run stopped by the spending cap is unfinished, never a failure." in text and "No main runs yet: claude-sonnet-5-5." in text
    assert "| claude-haiku-5-5 | plain | 43 | 0 | 0 | 0 | 0 | 1 |" in text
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


def test_sonnets_main_runs_wait_until_all_of_haikus_have_finished() -> None:
    assert models.stage("main", SONNET.id, 25.0, client_for(unreachable), no_sleep) == [
        "main runs not started: claude-haiku-5-5's main runs come first, and 0 of its 160 have finished: finish them, or decide "
        "by a dated amendment"
    ]
    assert not models.MODELS_ROOT.exists()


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
