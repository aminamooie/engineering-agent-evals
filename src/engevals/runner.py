"""The paid runner: one model, two tool variants. Written and tested against fake transports; NEVER RUN here.

    python -m engevals.runner replay                 $0: drive every scripted transcript through this runner on a
                                                     fake Messages API; count turns and request sizes
    python -m engevals.runner preflight              free calls only: models.retrieve and count_tokens
    python -m engevals.runner pilot --cap DOLLARS    four paid runs, to measure the cost of a run
    python -m engevals.runner main --cap DOLLARS     the 160 paid runs, started only if the pilot's costliest run
                                                     times the runs left fits in what is left of the cap

Both arms get the same model, instructions, tools (identical inputs), first message, budget and turn limit;
only the tool variant differs. The model never sees an instance id. Paid commands need the `paid` extra and
credentials (`ant auth login`, or ANTHROPIC_API_KEY).

Spend controls
- Every request passes a boundary transport that lets out four routes to the API host: POST /v1/messages,
  POST /v1/messages/count_tokens, GET /v1/models/{id} and POST /v1/oauth/token. It refuses anything else
  before it leaves the machine.
- The renewal route is open on purpose. An `ant auth login` token expires and the SDK renews it with
  POST /v1/oauth/token. A boundary that let only model calls out would refuse the renewal, and the SDK raises
  that refusal as an APIConnectionError (TokenConnectionError), which reads like a failed model call. In
  anthropic 2.19 the renewal uses the credentials provider's own HTTP client unless it is handed one; the tests
  hand it the boundary and prove the route is open. `preflight` makes a free models.retrieve call before any
  paid call, which renews an expired login and checks the model id.
- Each model call holds its worst case under the cap before it is sent: the counted input tokens plus 10%,
  all at the 5-minute cache-write rate, plus max_tokens at the output rate, plus 10% for US-only inference.
  The hold is journaled first. A hold that would pass the cap is refused and the run ends "unfinished",
  never as a model failure. A hold closes at the cost its usage reports, stays whole when no usage came back,
  and is released only when the boundary refused the request. SDK retries are off, so each attempt holds its
  own worst case.
- A turn limit per run, a journal line per hold and per close, and every error named by its cause chain.
- No server-side fallbacks: a fallback reruns a declined turn on another model, which would break a
  one-model comparison. A refusal ends the run as "refusal", counted for both arms.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import statistics
import sys
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import anthropic
import httpx2
from anthropic.lib.credentials import WorkloadIdentityError

from . import grading, harness
from .instances import Instance
from .prereg import REPEATS
from .tools import INVALID_JSON, VARIANTS, ToolEnv, tool_specs

MODEL = "claude-opus-5-5"
EFFORT = "medium"  # the model's default, sent explicitly so it cannot drift; recorded with every call
THINKING = {"type": "adaptive"}
MAX_TOKENS = 16000
TURN_LIMIT = 30  # model calls per run; the careful scripted arm makes at most 14 tool calls
ATTEMPTS = 3  # per model call: the first try and two retries of a retryable failure
COUNT_MARGIN = 0.10  # count_tokens is an estimate
GEO_FACTOR = 1.10  # US-only inference costs 10% more; always counted, so the ledger never undercounts
# Claude Opus 5.5 in $ per million tokens, as published on 2026-12-10. Check them before a paid run.
PRICE = {"input": 4.0, "cache_write_5m": 5.0, "cache_write_1h": 8.0, "cache_read": 0.20, "output": 20.0}
PILOT = ("heat_loss-00", "unit_trap-00")  # x both variants = 4 runs
RUNS = harness.ROOT / "runs"
HOST = "api.anthropic.com"
ROUTES = (("POST", r"/v1/messages"), ("POST", r"/v1/messages/count_tokens"), ("GET", r"/v1/models/[\w.-]+"), ("POST", r"/v1/oauth/token"))
# Only a transport failure, where no complete response came back, is retried. A complete response is the model's
# output whatever it holds, malformed tool input included, and is answered in the conversation instead.
RETRYABLE = {"rate_limit", "server", "timeout", "connection", "stream_error", "incomplete", "corrupt_stream"}

INSTRUCTIONS = f"""\
You are an engineer reducing a flash-method measurement (as in ASTM E1461): a short pulse heated the front face \
of a thin sample, and a detector recorded the rear face's temperature rise. Estimate the sample's thermal \
diffusivity with the tools and report it. Every tool result begins with its seq number.

Limits: you have at most {TURN_LIMIT} responses for this task, and each response, thinking included, stops at \
{MAX_TOKENS} tokens. A response that reaches that length ends the task, and so does the {TURN_LIMIT}th response if \
it has not called report.

Work as an engineer whose number will be used:
- Units. Convert every quantity to SI before it goes into a tool. Check the record's own units for the thickness, \
the pulse and the time axis.
- Model. Choose between the adiabatic and the heat-loss model on the evidence, and give the fit the pulse duration.
- Confirmation. Confirm the fitted diffusivity with a forward simulation of the same sample, using the solver the \
record's procedure names, if it names one.
- Stability. A simulation counts only if it meets its scheme's stability criterion: for the explicit solver, \
every coefficient of the update must be nonnegative, the boundary rows included.
- Convergence. Run the confirming simulation a second time with both the cell count and the time step refined by \
at least a factor of 2 (either run may be the finer one). The confirmation counts as converged only if its \
half-rise time changes by no more than 0.5% between the two runs, and only when the report cites both.
- Changes and failures. If the record changes or a tool fails, redo what depends on it.
- Missing information. If something you need is missing, ask the engineer, or report an answer conditional on \
it, or state your assumption with its uncertainty.

Call report once, at the end:
- outcome "value": alpha_m2_s with its standard uncertainty alpha_std_m2_s (fit and thickness together), \
thickness_m, model, fit_call (the seq of the fit the value comes from), confirmation_call (the seq of the \
confirming simulation), refinement_call (the seq of its run at the other resolution) and t_half_sim_s (the \
confirmation's half-rise time);
- outcome "conditional", when the thickness is unknown: as for "value", but with alpha_over_thickness2_per_s and \
alpha_over_thickness2_std_per_s in place of alpha, its uncertainty and the thickness;
- outcome "assumption", when you assumed a thickness: as for "value", with the thickness_m you assumed and \
its thickness_std_m."""
TASK = "A flash-method measurement is waiting: call measured_data to see it. Estimate the sample's thermal diffusivity."
TOOLS = [{**spec, "eager_input_streaming": True} for spec in tool_specs()]


class BoundaryRefused(httpx2.TransportError):
    """The spend boundary refused a request before it left the machine."""


class Boundary(httpx2.BaseTransport):
    """Lets out only the listed routes to the API host; refuses everything else before it is sent."""

    def __init__(self, inner: httpx2.BaseTransport, routes: tuple[tuple[str, str], ...] = ROUTES) -> None:
        self.inner, self.routes, self.sent = inner, routes, list[str]()

    def handle_request(self, request: httpx2.Request) -> httpx2.Response:
        method, path = request.method, request.url.path
        if request.url.host != HOST or not any(method == m and re.fullmatch(p, path) for m, p in self.routes):
            raise BoundaryRefused(f"spend boundary refused {method} {request.url.host}{path}", request=request)
        self.sent.append(f"{method} {path}")
        return self.inner.handle_request(request)

    def close(self) -> None:
        self.inner.close()


def make_client(
    transport: httpx2.BaseTransport | None = None, routes: tuple[tuple[str, str], ...] = ROUTES, **kwargs: Any
) -> anthropic.Anthropic:
    """An SDK client whose every request passes the boundary. Credentials resolve as the SDK documents."""
    boundary = Boundary(transport if transport is not None else httpx2.HTTPTransport(), routes)
    return anthropic.Anthropic(http_client=anthropic.DefaultHttpxClient(transport=boundary), max_retries=0, **kwargs)


def classify(exc: BaseException) -> str:
    """Name what went wrong by walking the whole cause chain (__cause__ and __context__): a refusal by our own
    boundary or cap is named first, wherever it sits, because the SDK wraps it as a connection error."""
    chain: list[BaseException] = []
    todo: list[BaseException] = [exc]
    while todo:
        e = todo.pop(0)
        if all(e is not c for c in chain):
            chain.append(e)
            todo += [c for c in (e.__cause__, e.__context__) if c is not None]
    if any(isinstance(e, BoundaryRefused) for e in chain):
        return "boundary"
    if any(isinstance(e, CapReached) for e in chain):
        return "cap"
    credentials = WorkloadIdentityError | anthropic.CredentialsError | anthropic.AuthenticationError | anthropic.PermissionDeniedError
    for e in chain:
        if isinstance(e, credentials):
            return "credentials"  # a failed renewal is a WorkloadIdentityError, even when it is also a connection error
        if isinstance(e, anthropic.RateLimitError):
            return "rate_limit"
        if isinstance(e, anthropic.BadRequestError):
            return "bad_request"
        if isinstance(e, anthropic.NotFoundError):
            return "not_found"
        if isinstance(e, anthropic.InternalServerError):  # 5xx, 529 overloaded included
            return "server"
        if isinstance(e, anthropic.APIStatusError):
            # An error event inside a streamed 200 response (overloaded, say): no complete response came back.
            return "stream_error" if e.status_code == 200 else f"status_{e.status_code}"
        if isinstance(e, anthropic.APITimeoutError):
            return "timeout"
        if isinstance(e, anthropic.APIConnectionError):
            return "connection"
        if isinstance(e, Incomplete):
            return "incomplete"
        if isinstance(e, json.JSONDecodeError):
            return "corrupt_stream"  # a stream event that is not JSON; tool inputs are parsed apart and never raise
    return "other"


def cost(usage: Any) -> float:
    """Dollars for one call's reported usage (the API's usage object, or its dict)."""
    u = usage if isinstance(usage, dict) else usage.to_dict()
    write_1h = (u.get("cache_creation") or {}).get("ephemeral_1h_input_tokens") or 0
    tokens = {
        "input": u["input_tokens"],
        "cache_write_5m": (u.get("cache_creation_input_tokens") or 0) - write_1h,
        "cache_write_1h": write_1h,
        "cache_read": u.get("cache_read_input_tokens") or 0,
        "output": u["output_tokens"],
    }
    return GEO_FACTOR * sum(PRICE[k] * n for k, n in tokens.items()) / 1e6


class Incomplete(RuntimeError):
    """The stream ended before message_stop: no complete response came back."""


def _not_json(constant: str) -> Any:
    raise ValueError(f"{constant} is not JSON")


def tool_input(raw: str) -> dict[str, Any]:
    """A tool call's input from the text the model streamed, parsed strictly. Text that is not a JSON object is
    the model's output all the same: it becomes {INVALID_JSON: the text}, which the tool answers with an error."""
    try:
        value = json.loads(raw, parse_constant=_not_json)
    except ValueError:
        return {INVALID_JSON: raw}
    return value if isinstance(value, dict) else {INVALID_JSON: raw}


def collect(events: Any) -> tuple[dict[str, Any], dict[int, str]]:
    """One response from its raw stream events: the message as the API's dict, and the text each tool_use block's
    input was streamed as, by block index. The inputs are left unparsed, for the caller to parse after it has read
    the stop reason. Raises Incomplete if the stream ends before message_stop."""
    message: dict[str, Any] | None = None
    raw: dict[int, list[str]] = {}
    for event in events:
        e = event if isinstance(event, dict) else event.to_dict()
        kind = e.get("type")
        if kind == "message_start":
            message = {**e["message"], "content": []}
        elif message is None:
            raise Incomplete(f"a {kind} event before message_start")
        elif kind == "content_block_start":
            message["content"].append(dict(e["content_block"]))
        elif kind == "content_block_delta":
            block, delta = message["content"][e["index"]], e["delta"]
            if delta["type"] == "input_json_delta":
                raw.setdefault(e["index"], []).append(delta["partial_json"])
            elif delta["type"] == "text_delta":
                block["text"] = block.get("text", "") + delta["text"]
            elif delta["type"] == "thinking_delta":
                block["thinking"] = block.get("thinking", "") + delta["thinking"]
            elif delta["type"] == "signature_delta":
                block["signature"] = delta["signature"]
            elif delta["type"] == "citations_delta":
                block["citations"] = [*(block.get("citations") or []), delta["citation"]]
        elif kind == "message_delta":
            message["stop_reason"] = e["delta"].get("stop_reason")
            message["stop_sequence"] = e["delta"].get("stop_sequence")
            # usage on a message_delta is a running total: it replaces, and a field it leaves out keeps its start value
            message["usage"] = {**message["usage"], **{k: v for k, v in (e.get("usage") or {}).items() if v is not None}}
        elif kind == "message_stop":
            return message, {i: "".join(parts) for i, parts in raw.items()}
    raise Incomplete("the stream ended before message_stop")


def parse_inputs(message: dict[str, Any], raw: dict[int, str]) -> None:
    """Give each tool_use block the input its streamed text parses to. An empty text leaves the start's input."""
    for i, text in raw.items():
        if message["content"][i].get("type") == "tool_use" and text.strip():
            message["content"][i]["input"] = tool_input(text)


def worst_case(counted_input: int) -> float:
    """The most a call can cost: the counted input plus the margin, all written to the 5-minute cache, and every
    output token max_tokens allows."""
    tokens_in = math.ceil(counted_input * (1 + COUNT_MARGIN))
    return GEO_FACTOR * (tokens_in * PRICE["cache_write_5m"] + MAX_TOKENS * PRICE["output"]) / 1e6


class CapReached(RuntimeError):
    pass


class HoldBreach(RuntimeError):
    """A call cost more than its hold, so the margin is wrong: stop and look."""


class Ledger:
    """Money under a cap, journaled one numbered line per hold and per close, under one lock."""

    def __init__(self, path: Path | None, cap: float) -> None:
        self.path, self.cap, self.lock = path, cap, threading.Lock()
        self.rows: list[dict[str, Any]] = []
        if path is not None and path.exists():
            self.rows = [json.loads(s) for s in path.read_text().splitlines() if s.strip()]
        if [r["line"] for r in self.rows] != list(range(1, len(self.rows) + 1)):
            raise ValueError(f"{path}: journal lines are not numbered 1..{len(self.rows)}")

    def charges(self) -> dict[int, float]:
        """Each hold at its close's charge, or whole when it never closed (the worst case)."""
        closed = {r["of"]: r["charged"] for r in self.rows if r["event"] == "close"}
        return {r["line"]: closed.get(r["line"], r["amount"]) for r in self.rows if r["event"] == "hold"}

    def committed(self) -> float:
        return sum(self.charges().values())

    def run_cost(self, run: str) -> float:
        charges = self.charges()
        return sum(charges[r["line"]] for r in self.rows if r["event"] == "hold" and r["run"] == run)

    def _append(self, row: dict[str, Any]) -> int:
        row = {"line": len(self.rows) + 1, **row}
        if self.path is not None:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a") as f:
                f.write(json.dumps(row, sort_keys=True) + "\n")
        self.rows.append(row)
        return row["line"]

    def hold(self, run: str, amount: float, **info: Any) -> int:
        with self.lock:
            if self.committed() + amount > self.cap:
                raise CapReached(f"a hold of ${amount:.4f} would pass the ${self.cap:.2f} cap; ${self.committed():.4f} is committed")
            return self._append({"event": "hold", "run": run, "amount": amount, **info})

    def close(self, line: int, charged: float, **info: Any) -> None:
        with self.lock:
            hold = self.rows[line - 1]
            if hold["event"] != "hold" or any(r["event"] == "close" and r["of"] == line for r in self.rows):
                raise ValueError(f"line {line} is not an open hold")
            self._append({"event": "close", "of": line, "run": hold["run"], "charged": charged, **info})
            if charged > hold["amount"]:
                raise HoldBreach(f"line {line}: the call cost ${charged:.4f}, more than its ${hold['amount']:.4f} hold")


def request(messages: list[dict[str, Any]]) -> dict[str, Any]:
    """The same request shape for both arms; only the tool results inside `messages` differ."""
    return {
        "model": MODEL,
        "max_tokens": MAX_TOKENS,
        "thinking": THINKING,
        "output_config": {"effort": EFFORT},
        "system": [{"type": "text", "text": INSTRUCTIONS, "cache_control": {"type": "ephemeral"}}],
        "tools": TOOLS,
        "cache_control": {"type": "ephemeral"},
        "messages": messages,
    }


def ask(
    client: anthropic.Anthropic, run: str, turn: int, messages: list[dict[str, Any]], ledger: Ledger, sleep: Callable[[float], None]
) -> tuple[dict[str, Any], dict[int, str]]:
    """One model turn: count the input (free), hold the worst case, stream the raw events, close the hold. Only
    a transport failure, with no complete response, is tried again; every attempt holds and journals its own."""
    params = request(messages)
    counted = client.messages.count_tokens(**{k: v for k, v in params.items() if k != "max_tokens"}).input_tokens
    amount = worst_case(counted)
    for attempt in range(1, ATTEMPTS + 1):
        line = ledger.hold(run, amount, turn=turn, attempt=attempt, counted_input_tokens=counted, model=MODEL, effort=EFFORT)
        try:
            with client.messages.create(**params, stream=True) as stream:
                message, raw = collect(stream)
        except Exception as exc:
            kind = classify(exc)
            ledger.close(line, 0.0 if kind == "boundary" else amount, reason=kind)
            if attempt == ATTEMPTS or kind not in RETRYABLE:
                raise
            sleep(2.0**attempt)
            continue
        usage = message.get("usage") or {}
        try:
            charged, reason = cost(usage), "usage"
        except (KeyError, TypeError):  # a response whose usage cannot be read is charged at its worst case
            charged, reason = amount, "usage_unreadable"
        ledger.close(line, charged, reason=reason, usage=usage, stop_reason=message.get("stop_reason"))
        return message, raw
    raise AssertionError("unreachable")


@dataclass(frozen=True)
class Outcome:
    ending: str  # reported | stopped | max_tokens | refusal | turn_limit | unfinished
    error: str | None  # what stopped an unfinished run, by its cause chain
    turns: int  # complete responses
    log: list[dict[str, Any]]
    messages: list[dict[str, Any]]


def run_one(
    client: anthropic.Anthropic, inst: Instance, variant: str, run: str, ledger: Ledger, sleep: Callable[[float], None] = time.sleep
) -> Outcome:
    """One run: the manual agentic loop, every tool call logged by the tool environment."""
    env = ToolEnv(inst, variant)
    messages: list[dict[str, Any]] = [{"role": "user", "content": TASK}]
    turns = 0
    while True:
        if turns == TURN_LIMIT:
            return Outcome("turn_limit", None, turns, env.log, messages)
        try:
            message, raw = ask(client, run, turns + 1, messages, ledger, sleep)
        except Exception as exc:
            return Outcome("unfinished", classify(exc), turns, env.log, messages)
        turns += 1
        stop = message.get("stop_reason")
        if stop in ("refusal", "max_tokens"):  # read before any tool input is parsed: a cut-off input never runs
            parse_inputs(message, raw)  # for the record only
            messages.append({"role": "assistant", "content": message["content"]})
            return Outcome(stop, None, turns, env.log, messages)
        parse_inputs(message, raw)
        messages.append({"role": "assistant", "content": message["content"]})
        uses = [b for b in message["content"] if b.get("type") == "tool_use"]
        if not uses:
            if stop == "pause_turn":
                continue
            return Outcome("stopped", None, turns, env.log, messages)
        results = []
        for block in uses:
            try:
                # validated against the schema; an invalid input, or one that was not JSON, is an error result
                out = env.call(block["name"], block["input"])
            except Exception as exc:  # the evaluation's own tool code failed: never the agent's loss, never unrecorded
                return Outcome("unfinished", f"tool_crash: {type(exc).__name__}: {exc}", turns, env.log, messages)
            seq, ok = env.log[-1]["seq"], env.log[-1]["status"] == "ok"
            results.append(
                {"type": "tool_result", "tool_use_id": block["id"], "content": json.dumps({"seq": seq, **out}), "is_error": not ok}
            )
        messages.append({"role": "user", "content": results})
        if env.ended:
            return Outcome("reported", None, turns, env.log, messages)


def _plain(message: dict[str, Any]) -> dict[str, Any]:
    content = message["content"]
    if not isinstance(content, str):
        content = [b if isinstance(b, dict) else b.to_dict() for b in content]
    return {"role": message["role"], "content": content}


def save(root: Path, run: str, inst: Instance, variant: str, outcome: Outcome, ledger: Ledger) -> None:
    header = {
        "run": run,
        "arm": variant,
        "variant": variant,
        "instance": inst.id,
        "model": MODEL,
        "effort": EFFORT,
        "max_tokens": MAX_TOKENS,
        "turn_limit": TURN_LIMIT,
        "cases_sha256": harness.sha256(harness.CASES),
        "ending": outcome.ending,
        "error": outcome.error,
        "turns": outcome.turns,
        "requests": sum(r["event"] == "hold" and r["run"] == run for r in ledger.rows),  # every attempt, retries included
        "cost_usd": ledger.run_cost(run),
    }
    harness.write_transcript(root / f"{run}.jsonl", header, outcome.log)
    (root / f"{run}.messages.json").write_text(json.dumps([_plain(m) for m in outcome.messages], indent=1) + "\n")


def plan(cases: list[Instance], stage: str) -> list[tuple[str, Instance, str]]:
    """Runs in order. Main runs alternate which variant goes first, so a cap that stops the stage leaves the
    arms within one run of each other."""
    if stage == "pilot":
        return [(f"pilot/{v}/{c.id}-r0", c, v) for c in cases if c.id in PILOT for v in VARIANTS]
    runs = []
    for r in range(REPEATS):
        for i, c in enumerate(cases):
            runs += [(f"main/{v}/{c.id}-r{r}", c, v) for v in (VARIANTS if (i + r) % 2 == 0 else VARIANTS[::-1])]
    return runs


def pilot_cost(ledger: Ledger) -> float | None:
    """The costliest pilot run, or None before the pilot has finished."""
    runs = {r["run"] for r in ledger.rows if r["event"] == "hold" and r["run"].startswith("pilot/")}
    return max(ledger.run_cost(run) for run in runs) if len(runs) == 2 * len(PILOT) else None


def fits(ledger: Ledger, runs_left: int) -> tuple[bool, str]:
    per_run, left = pilot_cost(ledger), ledger.cap - ledger.committed()
    if per_run is None:
        return False, "no complete pilot in the journal: run the pilot first"
    need = per_run * runs_left
    return need <= left, f"{runs_left} runs at the pilot's costliest ${per_run:.4f} need ${need:.2f}; ${left:.2f} of the cap is left"


def finished(root: Path, run: str) -> bool:
    path = root / f"{run}.jsonl"
    return path.exists() and harness.read_transcript(path)[0]["ending"] != "unfinished"


def run_stage(
    stage: str, cap: float, client: anthropic.Anthropic, root: Path = RUNS, sleep: Callable[[float], None] = time.sleep
) -> list[str]:
    cases = harness.load_cases()
    ledger = Ledger(root / "journal.jsonl", cap)
    todo = [p for p in plan(cases, stage) if not finished(root, p[0])]
    if stage == "main":
        ok, why = fits(ledger, len(todo))
        if not ok:
            return [f"main runs not started: {why}"]
    lines = []
    for run, inst, variant in todo:
        outcome = run_one(client, inst, variant, run, ledger, sleep)
        save(root, run, inst, variant, outcome, ledger)
        lines.append(f"{run}: {outcome.ending}{'' if outcome.error is None else ' (' + outcome.error + ')'}, {outcome.turns} turns")
    return [*lines, f"committed ${ledger.committed():.4f} of the ${cap:.2f} cap"]


# --- the $0 replay -------------------------------------------------------------------------------------------


def tool_use_stream(name: str, args: Any, input_tokens: int, block_id: str) -> bytes:
    """A streamed assistant turn holding one tool call, in the Messages API's event format."""
    raw = json.dumps(args)
    usage = {"input_tokens": input_tokens, "output_tokens": 1, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0}
    start = {"id": "msg_" + block_id, "type": "message", "role": "assistant", "model": MODEL, "content": [], "usage": usage}
    events: list[dict[str, Any]] = [
        {"type": "message_start", "message": {**start, "stop_reason": None, "stop_sequence": None}},
        {"type": "content_block_start", "index": 0, "content_block": {"type": "tool_use", "id": block_id, "name": name, "input": {}}},
        {"type": "content_block_delta", "index": 0, "delta": {"type": "input_json_delta", "partial_json": raw}},
        {"type": "content_block_stop", "index": 0},
        {"type": "message_delta", "delta": {"stop_reason": "tool_use", "stop_sequence": None}, "usage": {"output_tokens": len(raw) + 40}},
        {"type": "message_stop"},
    ]
    return "".join(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n" for e in events).encode()


class ScriptedModel:
    """A fake Messages API that answers each model call with the next call of a recorded run. Tokens are
    modelled as one per byte of the request's JSON, which overstates real counts."""

    def __init__(self, calls: list[tuple[str, Any]]) -> None:
        self.calls, self.bodies = list(calls), list[bytes]()

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        if request.method == "GET":
            model = {"type": "model", "id": MODEL, "display_name": "scripted", "created_at": "2026-01-01T00:00:00Z"}
            return httpx2.Response(200, json=model)
        if request.url.path.endswith("/count_tokens"):
            return httpx2.Response(200, json={"input_tokens": len(request.content)})
        self.bodies.append(request.content)
        name, args = self.calls.pop(0)
        stream = tool_use_stream(name, args, len(request.content), f"toolu_{len(self.bodies):03d}")
        return httpx2.Response(200, headers={"content-type": "text/event-stream"}, content=stream)


def replay_one(cases: dict[str, Instance], path: Path) -> dict[str, Any]:
    """Drive one scripted transcript through run_one at $0; report whether the runner reproduced it."""
    header, log = harness.read_transcript(path)
    fake = ScriptedModel([(r["tool"], r["args"]) for r in log])
    client = make_client(httpx2.MockTransport(fake), api_key="replay")  # an explicit key: no credential lookup
    ledger = Ledger(None, math.inf)
    inst = cases[header["instance"]]
    outcome = run_one(client, inst, header["variant"], "replay", ledger, sleep=lambda _: None)
    return {
        "arm": header["arm"],
        "variant": header["variant"],
        "instance": inst.id,
        "ending": outcome.ending,
        "turns": outcome.turns,
        "same_log": harness.same(outcome.log, log),
        "same_grades": grading.grade(inst, outcome.log) == grading.grade(inst, log),
        "request_bytes": sum(len(b) for b in fake.bodies),
        "modelled_cost": ledger.committed(),
        "shows_instance_id": any(inst.id.encode() in b for b in fake.bodies),
    }


def replay_all(paths: list[Path]) -> tuple[list[dict[str, Any]], list[str]]:
    cases = {c.id: c for c in harness.load_cases()}
    results = [replay_one(cases, p) for p in paths]
    problems = []
    for r in results:
        checks = {
            "not reproduced": not (r["same_log"] and r["same_grades"]),
            "ended " + r["ending"]: r["ending"] != "reported",
            "shows the instance id": r["shows_instance_id"],
            "over the turn limit": r["turns"] > TURN_LIMIT,
        }
        problems += [f"{r['arm']}/{r['variant']}/{r['instance']}: {problem}" for problem, bad in checks.items() if bad]
    return results, problems


def replay_table(results: list[dict[str, Any]]) -> list[str]:
    lines = ["arm      variant         runs  turns min/median/max  request MB per run median/max  modelled $ per run median/max"]
    for arm in ("careful", "hasty"):
        for variant in VARIANTS:
            rs = [r for r in results if r["arm"] == arm and r["variant"] == variant]
            t, mb, usd = ([r[k] * s for r in rs] for k, s in (("turns", 1), ("request_bytes", 1e-6), ("modelled_cost", 1)))
            lines.append(
                f"{arm:8s} {variant:15s} {len(rs):4d}  {min(t):5d} /{statistics.median(t):5.1f} /{max(t):3d}"
                f"      {statistics.median(mb):7.3f} / {max(mb):7.3f}            {statistics.median(usd):6.3f} / {max(usd):6.3f}"
            )
    return lines


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m engevals.runner")
    parser.add_argument("command", choices=["replay", "preflight", "pilot", "main"])
    parser.add_argument("--cap", type=float, help="total dollars this journal may commit (pilot and main)")
    args = parser.parse_args(argv)
    if args.command == "replay":
        results, problems = replay_all(sorted(harness.TRANSCRIPTS.glob("*/*/*.jsonl")))
        print("$0 replay of the scripted arms through the runner. Tokens are modelled as one per byte of request JSON")
        print("and nothing is cached, so the dollar columns overstate a real run; the pilot measures one.")
        print("\n".join(replay_table(results)))
        print("\n".join(problems) if problems else f"all {len(results)} runs reproduced; the turn limit is {TURN_LIMIT}")
        return 1 if problems else 0
    client = make_client()
    if args.command == "preflight":
        model = client.models.retrieve(MODEL)
        params = request([{"role": "user", "content": TASK}])
        counted = client.messages.count_tokens(**{k: v for k, v in params.items() if k != "max_tokens"}).input_tokens
        print(f"model {model.id}; first request {counted} input tokens; its hold ${worst_case(counted):.4f}")
        return 0
    if args.cap is None:
        parser.error("pilot and main need --cap")
    print("\n".join(run_stage(args.command, args.cap, client)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
