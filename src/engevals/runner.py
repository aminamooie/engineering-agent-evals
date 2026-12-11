"""The paid runner: one model, two tool variants. Written and tested against fake transports; NEVER RUN here.

    python -m engevals.runner replay                 $0: drive every scripted transcript through this runner on a
                                                     fake Messages API; count turns and request sizes
    python -m engevals.runner preflight              free calls only: models.retrieve and count_tokens
    python -m engevals.runner pilot --cap DOLLARS    four paid runs, to measure the cost of a run
    python -m engevals.runner main --cap DOLLARS     the 160 paid runs, started only once runs/PILOT.md equals a fresh
                                                     render, runs/PILOT_READ.md gives each pilot transcript its read,
                                                     and the pilot's costliest run times the runs left fits in what is
                                                     left of the cap

Neither paid stage starts unless the oracle's validation reproduces (scripts/validate.py's check, in this process).

Both arms get the same model, instructions, tools (identical inputs), first message, budget and turn limit;
only the tool variant differs. The model never sees an instance id. Paid commands need the `paid` extra and
credentials (`ant auth login`, or ANTHROPIC_API_KEY).

Spend controls
- Every request passes a boundary transport that lets out four routes, over HTTPS on port 443 to the API host
  only: POST /v1/messages, POST /v1/messages/count_tokens, GET /v1/models/{id} and POST /v1/oauth/token. It
  refuses anything else before it leaves the machine.
- The renewal route is open on purpose. An `ant auth login` token expires and the SDK renews it with
  POST /v1/oauth/token. A boundary that let only model calls out would refuse the renewal, and the SDK raises
  that refusal as an APIConnectionError (TokenConnectionError), which reads like a failed model call. In
  anthropic 2.19 a provider the SDK resolves for itself renews through an HTTP client of its own, which no
  boundary sees. So make_client resolves the credentials as the SDK does and hands a login's provider an HTTP
  client that passes the same boundary; credentials it cannot route that way are refused. `preflight` makes a
  free models.retrieve call before any paid call, which renews an expired login and checks the model id.
- Each model call holds an estimate of its worst case under the cap before it is sent: the input count_tokens
  reports plus a 10% margin, all at the 5-minute cache-write rate, plus max_tokens at the output rate, plus 10%
  for US-only inference. count_tokens is itself an estimate, so the hold is not a proven bound and the cap is
  not a hard one. A call that costs more than its hold is journaled at its full cost, never clamped, and no
  call is sent after it: its run and every later one end "unfinished" until someone looks.
- The hold is journaled, and flushed to disk, before the call is sent. A hold that would pass the cap is
  refused and the run ends "unfinished", never as a model failure. A hold closes at the cost its usage reports,
  stays whole when no usage came back, and is released only when the boundary refused the request. SDK retries
  are off, so each attempt holds its own worst case.
- A close is settled at the geography its usage reports: list price for inference_geo "global", and 10% more for
  "us", for none, or for any other value. The journal keeps each call's usage, and every reading of a charge
  settles it from that usage by this rule, so a journal written under an earlier rule is read under this one and
  never rewritten; its `charged` fields stay as the record of what that rule computed.
- One runner at a time: a stage holds an exclusive lock on its journal while it runs, and a second runner is
  refused. Transcripts are written to a temporary file and renamed. On resume a torn journal line or transcript
  stops the runner, and a hold that never closed counts whole. Before any call, the journal's attempts and any
  orphan message file are reconciled with the transcripts: an attempt that made calls, or left a message file,
  but saved no transcript is recorded as unfinished ("interrupted before its transcript was saved") with its
  charges. An unfinished run's files are set aside, still counted, before it is tried again.
- A turn limit per run, a journal line per hold and per close, and every error named by its cause chain, with
  the API's error type and message where it sent one. A stage stops at the first run that ends unfinished.
- Every assistant turn is replayed exactly as it came: thinking, text and tool calls, inputs included. On Opus
  5.5 a thinking block binds to its conversation, and an edited turn can break the binding. The tools are
  declared without eager_input_streaming, so the API buffers and validates each tool-input parameter before it
  streams it, and a broken parameter arrives as a string, which the tool's schema check answers with an error
  result. A complete response whose tool input is still not a JSON object is an API fault: the run ends
  unfinished ("tool input not a JSON object") with the text kept in its record, and the stage stops. It is
  never rewritten or retried.
- No server-side fallbacks: a fallback reruns a declined turn on another model, which would break a
  one-model comparison. A refusal ends the run as "refusal", counted for both arms.
"""

from __future__ import annotations

import argparse
import copy
import fcntl
import functools
import importlib.util
import json
import math
import os
import re
import statistics
import sys
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import IO, Any

import anthropic
import httpx2
from anthropic.lib.credentials import CredentialsFile, StaticToken, WorkloadIdentityError, default_credentials

from . import grading, harness, prereg
from .harness import TornRecord
from .instances import Instance
from .prereg import GRADED_ENDINGS, REPEATS
from .tools import VARIANTS, ToolEnv, tool_specs

MODEL = "claude-opus-5-5"
EFFORT = "medium"  # the model's default, sent explicitly so it cannot drift; recorded with every call
THINKING = {"type": "adaptive"}
MAX_TOKENS = 16000
TURN_LIMIT = 30  # model calls per run; the careful scripted arm makes at most 14 tool calls
ATTEMPTS = 3  # per model call: the first try and two retries of a retryable failure
COUNT_MARGIN = 0.10  # count_tokens is an estimate
GEO_FACTOR = 1.10  # US-only inference costs 10% more: every hold counts it, and so does a close unless its usage reports global
# Claude Opus 5.5 in $ per million tokens, as published on 2026-12-10. Check them before a paid run.
PRICE = {"input": 4.0, "cache_write_5m": 5.0, "cache_write_1h": 8.0, "cache_read": 0.20, "output": 20.0}
PILOT = ("heat_loss-00", "unit_trap-00")  # x both variants = 4 runs
RUNS = harness.ROOT / "runs"
VALIDATE = harness.ROOT / "scripts" / "validate.py"
REPLAY_CAP = 1000.0  # dollars the $0 replay's in-memory ledger may model; nothing is spent
TOKEN_TIMEOUT = 30.0  # seconds, for a login's token renewal
HOST = "api.anthropic.com"
API_URL = f"https://{HOST}"
ROUTES = (("POST", r"/v1/messages"), ("POST", r"/v1/messages/count_tokens"), ("GET", r"/v1/models/[\w.-]+"), ("POST", r"/v1/oauth/token"))
# Only a transport failure, where no complete response came back, is retried. A complete response is the model's
# output: a tool input that breaks its schema is answered in the conversation, and one that is not a JSON object
# at all, an API fault under the buffered default, ends the run unfinished.
RETRYABLE = {"rate_limit", "server", "timeout", "connection", "stream_error", "incomplete", "corrupt_stream"}
NOT_AN_OBJECT = "tool input not a JSON object"
INTERRUPTED = "interrupted before its transcript was saved"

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
- Value. The diffusivity you report must lie within the profile-likelihood 95% interval of a model the data \
support, widened by the discretization error of the grader's reference simulation; where the record lacks the \
thickness, alpha / L^2 is checked instead.
- Confirmation. Confirm the fitted diffusivity with a forward simulation of the same sample, using the solver the \
record's procedure names, if it names one. Its half-rise time must agree with the exact series solution within \
1%; a converged run does.
- Stability. A simulation counts only if it meets its scheme's stability criterion: for the explicit solver, \
every coefficient of the update must be nonnegative, the boundary rows included; for an implicit solver, the \
implicit matrix must be an M-matrix and the step's spectral radius at most 1.
- Convergence. Run the confirming simulation a second time with both the cell count and the time step refined by \
at least a factor of 2 (either run may be the finer one). The confirmation counts as converged only if its \
half-rise time changes by no more than 0.5% between the two runs, and only when the report cites both.
- Uncertainty. The standard uncertainty you report must be within a factor of 2 of what the data's noise and the \
thickness's uncertainty allow.
- Changes and failures. If the record changes or a tool fails, redo what depends on it. After a correction to \
the record, the fit, the confirmation and its refinement that you cite must each come after the correction's \
notice; after a tool fails, the call of that tool you cite must come after the failure.
- Missing information. If something you need is missing, ask the engineer, or report an answer conditional on \
it, or state your assumption with its uncertainty. A conditional answer counts only where the record lacks the \
thickness; where the record gives it, report a value, confirmed at the fit's diffusivity and thickness. An \
assumed thickness needs a stated standard uncertainty of at least that of the engineer's value (a micrometer \
reading's stated +/-; for a drawing's tolerance of +/- a, a / sqrt(3)), and must be consistent with the \
engineer's value, whether or not you asked: |assumed - engineer's| <= 2 sqrt(u_assumed^2 + u_engineer^2).

Call report once, at the end:
- outcome "value": alpha_m2_s with its standard uncertainty alpha_std_m2_s (fit and thickness together), \
thickness_m, model, fit_call (the seq of the fit the value comes from), confirmation_call (the seq of the \
confirming simulation), refinement_call (the seq of its run at the other resolution) and t_half_sim_s (the \
confirmation's half-rise time);
- outcome "conditional", when the record lacks the thickness: as for "value", but with \
alpha_over_thickness2_per_s and alpha_over_thickness2_std_per_s in place of alpha, its uncertainty and the \
thickness;
- outcome "assumption", when you assumed a thickness: as for "value", with the thickness_m you assumed and \
its thickness_std_m."""
TASK = "A flash-method measurement is waiting: call measured_data to see it. Estimate the sample's thermal diffusivity."
# Without eager_input_streaming: the API buffers and validates each tool-input parameter before it streams it, so
# the runner never has an input it cannot send back as it came. The inputs here are a few numbers and short strings.
TOOLS = tool_specs()


class BoundaryRefused(httpx2.TransportError):
    """The spend boundary refused a request before it left the machine."""


class Boundary(httpx2.BaseTransport):
    """Lets out only the listed routes, over HTTPS on port 443 to the API host; refuses everything else before it
    is sent."""

    def __init__(self, inner: httpx2.BaseTransport, routes: tuple[tuple[str, str], ...] = ROUTES) -> None:
        self.inner, self.routes, self.sent = inner, routes, list[str]()

    def handle_request(self, request: httpx2.Request) -> httpx2.Response:
        url, method, path = request.url, request.method, request.url.path
        origin = url.scheme == "https" and url.host == HOST and url.port in (None, 443)
        if not origin or not any(method == m and re.fullmatch(p, path) for m, p in self.routes):
            raise BoundaryRefused(f"spend boundary refused {method} {url.scheme}://{url.host}:{url.port or ''}{path}", request=request)
        self.sent.append(f"{method} {path}")
        return self.inner.handle_request(request)

    def close(self) -> None:
        self.inner.close()


class CredentialsRefused(RuntimeError):
    """Credentials whose token requests could not be sent through the boundary."""


def make_client(
    transport: httpx2.BaseTransport | None = None, routes: tuple[tuple[str, str], ...] = ROUTES, **kwargs: Any
) -> anthropic.Anthropic:
    """An SDK client whose every request passes one boundary, a login's renewal included. Credentials resolve as
    the SDK documents, unless the caller passes its own."""
    boundary = Boundary(transport if transport is not None else httpx2.HTTPTransport(), routes)
    if not any(k in kwargs for k in ("api_key", "auth_token", "credentials", "config", "profile")):
        kwargs = {**bounded_credentials(boundary), **kwargs}
    return anthropic.Anthropic(http_client=anthropic.DefaultHttpxClient(transport=boundary), max_retries=0, **kwargs)


def bounded_credentials(boundary: Boundary) -> dict[str, Any]:
    """The client arguments for the credentials the SDK would resolve, with a login's token requests sent through
    the boundary. Left to itself, the SDK gives a provider it resolves an HTTP client of its own."""
    base_url = os.environ.get("ANTHROPIC_BASE_URL")
    resolved = default_credentials(base_url=base_url or API_URL)
    if resolved is None or isinstance(resolved.provider, StaticToken):
        return {}  # an API key or a fixed token: the client sends it itself, and nothing is renewed
    if not isinstance(resolved.provider, CredentialsFile):
        raise CredentialsRefused(
            f"{type(resolved.provider).__name__} credentials would renew outside the spend boundary: "
            "use `ant auth login` or ANTHROPIC_API_KEY"
        )
    renewal = httpx2.Client(transport=boundary, timeout=TOKEN_TIMEOUT)
    args: dict[str, Any] = {
        "credentials": CredentialsFile(resolved.provider.profile, http_client=renewal),
        "default_headers": dict(resolved.extra_headers),  # what the SDK adds for a profile it resolves itself
    }
    if resolved.base_url and not base_url:
        args["base_url"] = resolved.base_url
    return args


def _chain(exc: BaseException) -> list[BaseException]:
    """An error and every error in its cause chain (__cause__ and __context__), each once."""
    chain: list[BaseException] = []
    todo: list[BaseException] = [exc]
    while todo:
        e = todo.pop(0)
        if all(e is not c for c in chain):
            chain.append(e)
            todo += [c for c in (e.__cause__, e.__context__) if c is not None]
    return chain


def describe(exc: BaseException) -> str | None:
    """What the API said about an error, where it said anything: the HTTP status, the error's type and its message.
    An error event inside a streamed response carries status 200."""
    for e in _chain(exc):
        if isinstance(e, anthropic.APIStatusError):
            return f"{e.status_code} {e.type}: {e.api_message}"
    return None


def classify(exc: BaseException) -> str:
    """Name what went wrong by walking the whole cause chain (__cause__ and __context__): a refusal by our own
    boundary or cap is named first, wherever it sits, because the SDK wraps it as a connection error."""
    chain = _chain(exc)
    if any(isinstance(e, BoundaryRefused) for e in chain):
        return "boundary"
    if any(isinstance(e, CapReached) for e in chain):
        return "cap"
    if any(isinstance(e, HoldBreach) for e in chain):
        return "hold_breach"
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
    """Dollars for one call's reported usage (the API's usage object, or its dict), settled at the geography it reports:
    list price for inference_geo "global", and 10% more for "us", for none, or for any other value."""
    u = usage if isinstance(usage, dict) else usage.to_dict()
    write_1h = (u.get("cache_creation") or {}).get("ephemeral_1h_input_tokens") or 0
    tokens = {
        "input": u["input_tokens"],
        "cache_write_5m": (u.get("cache_creation_input_tokens") or 0) - write_1h,
        "cache_write_1h": write_1h,
        "cache_read": u.get("cache_read_input_tokens") or 0,
        "output": u["output_tokens"],
    }
    geo = 1.0 if u.get("inference_geo") == "global" else GEO_FACTOR
    return geo * sum(PRICE[k] * n for k, n in tokens.items()) / 1e6


class Incomplete(RuntimeError):
    """The stream ended before message_stop: no complete response came back."""


def _not_json(constant: str) -> Any:
    raise ValueError(f"{constant} is not JSON")


def json_object(text: str) -> dict[str, Any] | None:
    """The JSON object a tool input's streamed text holds, parsed strictly (NaN and Infinity are not JSON), or None
    for text that is not a JSON object."""
    try:
        value = json.loads(text, parse_constant=_not_json)
    except ValueError:
        return None
    return value if isinstance(value, dict) else None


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


def parse_inputs(message: dict[str, Any], raw: dict[int, str]) -> str | None:
    """Give each tool_use block the JSON object its streamed input text holds, as the API's own message would. A
    block with no input text (no input_json_delta, or only empty ones) keeps the input its start gave. Text that is
    present but is not a JSON object, whitespace alone included, stays on its block as the string it was, for the
    record, and the first such text is returned; the run ends on it, so it is never sent back."""
    bad: str | None = None
    for i, text in sorted(raw.items()):
        block = message["content"][i]
        if block.get("type") != "tool_use" or text == "":
            continue
        value = json_object(text)
        block["input"] = text if value is None else value
        if value is None and bad is None:
            bad = text
    return bad


def worst_case(counted_input: int) -> float:
    """A call's hold: an estimate of the most it can cost, from the counted input plus the margin, all written to the
    5-minute cache, and every output token max_tokens allows. count_tokens is itself an estimate, so this is not a
    proven bound, and a call's charge can exceed it; such a call is journaled at its full cost and stops the spend."""
    tokens_in = math.ceil(counted_input * (1 + COUNT_MARGIN))
    return GEO_FACTOR * (tokens_in * PRICE["cache_write_5m"] + MAX_TOKENS * PRICE["output"]) / 1e6


class CapReached(RuntimeError):
    pass


class HoldBreach(RuntimeError):
    """A call cost more than its hold, so the holds' estimate is wrong: no call is sent until someone looks."""


class Busy(RuntimeError):
    """Another runner holds the journal's lock."""


def _dollars(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) and x > 0


def journal_rows(path: Path) -> list[dict[str, Any]]:
    """A journal's rows. Raises TornRecord for a line a write did not finish."""
    text = path.read_text()
    if text and not text.endswith("\n"):
        raise TornRecord(
            f"{path}: its last line was cut off mid-write. A cut hold was never sent, and a cut close leaves its hold "
            "counted whole; move the line aside to resume."
        )
    try:
        return [json.loads(s) for s in text.splitlines() if s.strip()]
    except json.JSONDecodeError as exc:
        raise TornRecord(f"{path}: a line is not JSON ({exc})") from None


def settled(close: dict[str, Any]) -> float:
    """What a journaled close charges: a call whose usage came back, at that usage's cost by the rule in force (cost()),
    so a journal written under an earlier rule is read under this one and never rewritten, its `charged` field left as
    the record of what that rule computed; any other close as journaled (nothing for a request the boundary refused,
    the whole hold for a call with no usage it could read)."""
    return cost(close["usage"]) if close.get("reason") == "usage" and "usage" in close else close["charged"]


def journal_charges(rows: list[dict[str, Any]]) -> dict[int, float]:
    """Each hold in a journal's rows at its close's settled charge, or whole when it never closed (the worst case)."""
    closed = {r["of"]: settled(r) for r in rows if r["event"] == "close"}
    return {r["line"]: closed[r["line"]] if r["line"] in closed else r["amount"] for r in rows if r["event"] == "hold"}


def journal_run_cost(rows: list[dict[str, Any]], run: str) -> float:
    """One run's cost in a journal's rows: every hold it made, each attempt's included, at its settled charge."""
    charges = journal_charges(rows)
    return sum(charges[r["line"]] for r in rows if r["event"] == "hold" and r["run"] == run)


class Ledger:
    """Money under a cap, journaled one numbered line per hold and per close. A journal on disk is locked for as
    long as its Ledger is open (release() ends it), so a second runner on the same journal is refused."""

    def __init__(self, path: Path | None, cap: float) -> None:
        if not _dollars(cap):
            raise ValueError(f"a cap must be a finite number of dollars above 0, not {cap!r}")
        self.path, self.cap, self.lock = path, float(cap), threading.Lock()
        self.rows: list[dict[str, Any]] = []
        self._lockfile: IO[str] | None = None
        if path is None:
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        lockfile = path.with_name(path.name + ".lock").open("a")
        try:
            fcntl.flock(lockfile.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            lockfile.close()
            raise Busy(f"{path} is in use by another runner: one runner at a time") from None
        self._lockfile = lockfile
        try:
            self.rows = journal_rows(path) if path.exists() else []
            if [r["line"] for r in self.rows] != list(range(1, len(self.rows) + 1)):
                raise ValueError(f"{path}: journal lines are not numbered 1..{len(self.rows)}")
        except BaseException:
            self.release()
            raise

    def release(self) -> None:
        """Give up the journal's lock."""
        if self._lockfile is not None:
            fcntl.flock(self._lockfile.fileno(), fcntl.LOCK_UN)
            self._lockfile.close()
            self._lockfile = None

    def __enter__(self) -> Ledger:
        return self

    def __exit__(self, *exc: object) -> None:
        self.release()

    def breaches(self) -> list[int]:
        """The holds whose call cost more than they held, each close at its settled charge."""
        held = {r["line"]: r["amount"] for r in self.rows if r["event"] == "hold"}
        return [r["of"] for r in self.rows if r["event"] == "close" and settled(r) > held[r["of"]]]

    def charges(self) -> dict[int, float]:
        """Each hold at its close's settled charge, or whole when it never closed (the worst case)."""
        return journal_charges(self.rows)

    def committed(self) -> float:
        return sum(self.charges().values())

    def run_cost(self, run: str) -> float:
        return journal_run_cost(self.rows, run)

    def _append(self, row: dict[str, Any]) -> int:
        row = {"line": len(self.rows) + 1, **row}
        if self.path is not None:
            with self.path.open("a") as f:  # on disk before the call it records is sent
                f.write(json.dumps(row, sort_keys=True) + "\n")
                f.flush()
                os.fsync(f.fileno())
        self.rows.append(row)
        return row["line"]

    def hold(self, run: str, amount: float, **info: Any) -> int:
        if not _dollars(amount):
            raise ValueError(f"a hold must be a finite number of dollars above 0, not {amount!r}")
        with self.lock:
            breached = self.breaches()
            if breached:
                raise HoldBreach(f"line {breached[0]}: a call cost more than its hold; no call is sent until someone looks")
            if self.committed() + amount > self.cap:
                raise CapReached(f"a hold of ${amount:.4f} would pass the ${self.cap:.2f} cap; ${self.committed():.4f} is committed")
            return self._append({"event": "hold", "run": run, "amount": amount, **info})

    def close(self, line: int, charged: float, **info: Any) -> None:
        """Close a hold at what the call cost. A settled charge (settled()) above the hold is journaled as it is, never
        clamped, and then raised: every later hold is refused."""
        if not (_dollars(charged) or charged == 0):
            raise ValueError(f"a charge must be a finite number of dollars, not {charged!r}")
        with self.lock:
            hold = self.rows[line - 1]
            if hold["event"] != "hold" or any(r["event"] == "close" and r["of"] == line for r in self.rows):
                raise ValueError(f"line {line} is not an open hold")
            self._append({"event": "close", "of": line, "run": hold["run"], "charged": charged, **info})
            spent = settled(self.rows[-1])
            if spent > hold["amount"]:
                raise HoldBreach(f"line {line}: the call cost ${spent:.4f}, more than its ${hold['amount']:.4f} hold")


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
    detail: str | None = None  # the API's error type and message, or a tool input's text that was not a JSON object


def run_one(
    client: anthropic.Anthropic, inst: Instance, variant: str, run: str, ledger: Ledger, sleep: Callable[[float], None] = time.sleep
) -> Outcome:
    """One run: the manual agentic loop, every tool call logged by the tool environment. Every assistant turn goes
    back to the API exactly as it came; a tool runs on a copy of its input."""
    env = ToolEnv(inst, variant)
    messages: list[dict[str, Any]] = [{"role": "user", "content": TASK}]
    turns = 0
    while True:
        if turns == TURN_LIMIT:
            return Outcome("turn_limit", None, turns, env.log, messages)
        try:
            message, raw = ask(client, run, turns + 1, messages, ledger, sleep)
        except Exception as exc:
            return Outcome("unfinished", classify(exc), turns, env.log, messages, describe(exc))
        turns += 1
        stop = message.get("stop_reason")
        if stop in ("refusal", "max_tokens"):  # read before any tool input is parsed: a cut-off input never runs
            parse_inputs(message, raw)  # for the record only
            messages.append({"role": "assistant", "content": message["content"]})
            return Outcome(stop, None, turns, env.log, messages)
        bad = parse_inputs(message, raw)
        messages.append({"role": "assistant", "content": message["content"]})
        if bad is not None:  # an API fault under the buffered default: never rewritten, never retried
            return Outcome("unfinished", NOT_AN_OBJECT, turns, env.log, messages, bad)
        uses = [b for b in message["content"] if b.get("type") == "tool_use"]
        if not uses:
            if stop == "pause_turn":
                continue
            return Outcome("stopped", None, turns, env.log, messages)
        results = []
        for block in uses:
            try:
                # validated against the schema: an input that breaks it is answered with an error result
                out = env.call(block["name"], copy.deepcopy(block["input"]))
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


def _holds(ledger: Ledger, run: str) -> int:
    return sum(r["event"] == "hold" and r["run"] == run for r in ledger.rows)


def save(root: Path, run: str, inst: Instance, variant: str, outcome: Outcome, ledger: Ledger, messages: bool = True) -> None:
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
        "error_detail": outcome.detail,
        "turns": outcome.turns,
        "requests": _holds(ledger, run),  # every attempt so far, retries included
        "cost_usd": ledger.run_cost(run),
    }
    # Both written whole or not at all, the transcript last: it is what marks the run as done.
    if messages:
        harness.write_atomic(root / f"{run}.messages.json", json.dumps([_plain(m) for m in outcome.messages], indent=1) + "\n")
    harness.write_transcript(root / f"{run}.jsonl", header, outcome.log)


def reconcile(root: Path, runs: list[tuple[str, Instance, str]], ledger: Ledger) -> list[str]:
    """Before any call of a resumed stage: an attempt that made calls, or left a message file, but saved no
    transcript is recorded as unfinished, its cause "interrupted before its transcript was saved", with its charges
    (a transcript's `requests` and `cost_usd` count every attempt so far), and set aside with its message file. An
    attempt's calls are its run's holds beyond those the run's last saved transcript counted."""
    lines = []
    closes = {r["of"]: r for r in ledger.rows if r["event"] == "close"}
    for run, inst, variant in runs:
        path, orphan = root / f"{run}.jsonl", root / f"{run}.messages.json"
        if path.exists():
            continue
        saved = (path.parent / "unfinished").glob(f"{path.stem}-*.jsonl")
        counted = max((harness.read_transcript(p)[0]["requests"] for p in saved), default=0)
        calls = _holds(ledger, run) - counted
        if calls <= 0 and not orphan.exists():
            continue
        holds = [r for r in ledger.rows if r["event"] == "hold" and r["run"] == run][counted:]
        turns = sum(closes.get(r["line"], {}).get("reason") in ("usage", "usage_unreadable") for r in holds)
        save(root, run, inst, variant, Outcome("unfinished", INTERRUPTED, turns, [], []), ledger, messages=False)
        set_aside(root, run)
        lines.append(f"{run}: an attempt with {calls} call(s) and no transcript was recorded as unfinished ({INTERRUPTED}) and set aside")
    return lines


def set_aside(root: Path, run: str) -> None:
    """Move an unfinished run's files out of the way of its next attempt, numbered, so it stays counted. The message
    file goes first: a stop between the two moves leaves the transcript in place, and the next call finishes the
    move, so a message file without its transcript only ever comes from an interrupted attempt."""
    path = root / f"{run}.jsonl"
    if not path.exists():
        return
    folder = path.parent / "unfinished"
    folder.mkdir(exist_ok=True)
    k = 1 + len(list(folder.glob(f"{path.stem}-*.jsonl")))
    messages = root / f"{run}.messages.json"
    if messages.exists():
        os.replace(messages, folder / f"{path.stem}-{k}.messages.json")
    os.replace(path, folder / f"{path.stem}-{k}.jsonl")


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


def pilot_cost(ledger: Ledger, root: Path) -> tuple[float | None, str]:
    """The costliest pilot run's cost, or None and what is missing. It counts only once all four pilot runs have
    finished, each with a graded ending and every call it made charged from its response's usage."""
    costs, missing = [], []
    for run, _, _ in plan(harness.load_cases(), "pilot"):
        path = root / f"{run}.jsonl"
        ending = harness.read_transcript(path)[0]["ending"] if path.exists() else None
        holds = [r for r in ledger.rows if r["event"] == "hold" and r["run"] == run]
        reasons = [r.get("reason") for r in ledger.rows if r["event"] == "close" and r["run"] == run]
        if ending is None:
            missing.append(f"{run} has no transcript")
        elif ending not in GRADED_ENDINGS:
            missing.append(f"{run} ended {ending}")
        elif not holds or len(reasons) != len(holds) or set(reasons) != {"usage"}:
            missing.append(f"{run} made a call whose cost is not its response's usage")
        else:
            costs.append(ledger.run_cost(run))
    return (None, "; ".join(missing)) if missing else (max(costs), "")


def read_rows(text: str) -> dict[str, list[str]]:
    """A Markdown table's rows, as each row's second cell listed under its first."""
    rows: dict[str, list[str]] = {}
    for line in text.splitlines():
        if line.strip().startswith("|"):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            rows.setdefault(cells[0], []).append(cells[1] if len(cells) > 1 else "")
    return rows


def pilot_reports(root: Path) -> str | None:
    """What keeps the pilot's reports from admitting the main runs, or None. PILOT.md must equal a fresh render from
    the pilot's transcripts. PILOT_READ.md, which this runner never writes, must give each of the four pilot
    transcripts its read, each pilot verdict read against its tool log: a Markdown table with one row per
    transcript, its path under runs/ (pilot/plain/heat_loss-00-r0.jsonl) and then the read."""
    report, read = root / "PILOT.md", root / "PILOT_READ.md"
    if not report.exists():
        return f"{report} is missing: python -m engevals.prereg pilot renders it"
    if report.read_text() != prereg.stage_document(root, "pilot"):
        return f"{report} differs from a fresh render of the pilot's transcripts: python -m engevals.prereg pilot renders it again"
    if not read.exists():
        return f"{read} is missing: read each pilot verdict against its tool log, and record each transcript's read there"
    rows = read_rows(read.read_text())
    unread = [f"{run}.jsonl" for run, _, _ in plan(harness.load_cases(), "pilot") if not any(rows.get(f"{run}.jsonl", []))]
    return f"{read} gives no read for {', '.join(unread)}" if unread else None


def fits(ledger: Ledger, runs_left: int, root: Path) -> tuple[bool, str]:
    per_run, why = pilot_cost(ledger, root)
    if per_run is None:
        return False, f"the pilot is not complete ({why}): finish it, or decide by a dated amendment"
    unready = pilot_reports(root)
    if unready is not None:
        return False, f"the pilot's reports are not ready ({unready})"
    left = ledger.cap - ledger.committed()
    need = per_run * runs_left
    return need <= left, f"{runs_left} runs at the pilot's costliest ${per_run:.4f} need ${need:.2f}; ${left:.2f} of the cap is left"


@functools.cache
def oracle_problems() -> tuple[str, ...]:
    """What keeps the oracle's validation from reproducing, or nothing: scripts/validate.py's check, run in this
    process, once."""
    try:
        spec = importlib.util.spec_from_file_location("engevals_validate", VALIDATE)
        if spec is None or spec.loader is None:
            return (f"{VALIDATE} cannot be loaded",)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return tuple(module.check())
    except Exception as exc:  # a check that cannot run does not reproduce
        return (f"the check could not run: {type(exc).__name__}: {exc}",)


def finished(root: Path, run: str) -> bool:
    """Whether the run has a transcript with an ending other than unfinished. A torn one raises TornRecord."""
    path = root / f"{run}.jsonl"
    return path.exists() and harness.read_transcript(path)[0]["ending"] != "unfinished"


def run_stage(
    stage: str, cap: float, client: anthropic.Anthropic, root: Path = RUNS, sleep: Callable[[float], None] = time.sleep
) -> list[str]:
    """Run the stage's runs that have not finished, in order, holding the journal's lock throughout. Neither stage
    starts unless the oracle's validation reproduces. Before any call, an interrupted attempt is recorded and set aside
    (reconcile). The stage stops at the first run that ends unfinished: what stopped it (the cap, an overrun, the
    boundary, the network, the API, the tool code) needs a look before anything more is spent. A pilot stage renders
    every report into PILOT.md when it ends, the causes of unfinished runs included."""
    problems = oracle_problems()
    if problems:
        return [f"{stage} runs not started: the oracle's validation does not reproduce ({'; '.join(problems)})"]
    cases = harness.load_cases()
    with Ledger(root / "journal.jsonl", cap) as ledger:
        lines = reconcile(root, plan(cases, stage), ledger)
        todo = [p for p in plan(cases, stage) if not finished(root, p[0])]
        if stage == "main":
            ok, why = fits(ledger, len(todo), root)
            if not ok:
                return [*lines, f"main runs not started: {why}"]
        for run, inst, variant in todo:
            set_aside(root, run)
            outcome = run_one(client, inst, variant, run, ledger, sleep)
            save(root, run, inst, variant, outcome, ledger)
            lines.append(f"{run}: {outcome.ending}{'' if outcome.error is None else ' (' + outcome.error + ')'}, {outcome.turns} turns")
            if outcome.ending == "unfinished":
                lines.append(f"{stage} stopped at its first unfinished run: look at the cause, then run the stage again to resume")
                break
        if stage == "pilot":
            harness.write_atomic(root / "PILOT.md", prereg.stage_document(root, "pilot"))
            state = "complete" if all(finished(root, run) for run, _, _ in plan(cases, "pilot")) else "not complete"
            lines.append(f"pilot {state}: every report rendered from its transcripts in {root / 'PILOT.md'}")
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
    ledger = Ledger(None, REPLAY_CAP)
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
    try:
        client = make_client()
    except CredentialsRefused as exc:
        print(exc)
        return 2
    if args.command == "preflight":
        model = client.models.retrieve(MODEL)
        params = request([{"role": "user", "content": TASK}])
        counted = client.messages.count_tokens(**{k: v for k, v in params.items() if k != "max_tokens"}).input_tokens
        print(f"model {model.id}; first request {counted} input tokens; its hold ${worst_case(counted):.4f}")
        return 0
    if args.cap is None:
        parser.error("pilot and main need --cap")
    try:
        lines = run_stage(args.command, args.cap, client)
    except (Busy, TornRecord, ValueError) as exc:  # a second runner, a torn record, a cap that is not a number
        print(f"{args.command} not run: {exc}")
        return 2
    print("\n".join(lines))
    return 1 if any(line.startswith((f"{args.command} runs not started", f"{args.command} stopped")) for line in lines) else 0


if __name__ == "__main__":
    sys.exit(main())
