"""One-turn requests for a fixed lab protocol. The default rehearsal has no network path."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

from engevals import harness, runner
from engrecovery.contracts import Row
from engrecovery.session import canonical, decode

from .paired import EFFORT, MODEL, OUTPUT, NoMoreRecords, hashed, parse_answer


def params(observation: Row) -> Row:
    # No other session, task ID, grader, answers or decision rules are in the request.
    return dict(
        model=MODEL,
        max_tokens=OUTPUT,
        thinking={"type": "adaptive"},
        output_config={"effort": EFFORT},
        messages=[{"role": "user", "content": canonical(observation)}],
    )


def reserve(count: int) -> float:
    if type(count) is not int or not 0 < count <= 100000:
        raise ValueError("unusable input count")
    # Deliberately charge the more expensive 5-minute write for the input reservation,
    # even though the request does not ask for caching.
    return (
        runner.GEO_FACTOR
        * (math.ceil(count * (1 + runner.COUNT_MARGIN)) * runner.PRICE["cache_write_5m"] + OUTPUT * runner.PRICE["output"])
        / 1e6
    )


def charge(usage: Row) -> float:
    for k in ("input_tokens", "output_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"):
        value = usage[k] if k in ("input_tokens", "output_tokens") else usage.get(k) or 0
        if type(value) is not int or value < 0:
            raise ValueError("invalid usage")
    if (
        not usage["input_tokens"]
        or usage["output_tokens"] > OUTPUT
        or usage.get("cache_creation_input_tokens")
        or usage.get("cache_read_input_tokens")
    ):
        raise ValueError("unanticipated usage, reconcile the reservation")
    return runner.cost(usage)


def verify_rows(rows: list[Row]) -> None:
    held = None
    ids: set[str] = set()
    for i, item in enumerate(rows, 1):
        if item.get("line") != i:
            raise ValueError("nonsequential ledger")
        if not item.get("run", "").startswith(("pilot-", "main-")):
            raise ValueError("unexpected study stage")
        if item.get("event") == "hold":
            if item["model"] != MODEL or item["effort"] != EFFORT or item["amount"] != reserve(item["counted_input_tokens"]):
                raise ValueError("inconsistent reservation or model")
            held = item
        elif item.get("event") == "close":
            if not held or item["of"] != held["line"] or item["run"] != held["run"] or item["reason"] != "usage":
                raise ValueError("unmatched settlement")
            if item["charged"] != charge(item["usage"]) or item["charged"] > held["amount"] or item["response_model"] != MODEL:
                raise ValueError("unreconciled charge or unexpected model")
            mid = item["message_id"]
            if not isinstance(mid, str) or not mid or mid in ids:
                raise ValueError("missing or duplicated provider response")
            ids.add(mid)
            held = None
        else:
            raise ValueError("unknown spending event")


def seal(root: Path, ledger: runner.Ledger, registration: str) -> None:
    harness.write_atomic(root / "checkpoint.json", canonical(dict(registration=registration, log=hashed(ledger.rows))))


def inspect(root: Path, ledger: runner.Ledger, registration: str, *, create: bool = False) -> None:
    marker = root / "checkpoint.json"
    journal = root / "journal.jsonl"
    if not marker.exists() and create and not ledger.rows and not (root / "admissions.jsonl").exists():
        journal.touch(exist_ok=True)
        seal(root, ledger, registration)
    if not journal.is_file() or not marker.is_file():
        raise ValueError("missing journal or checkpoint, do not reset this batch")
    if decode(marker.read_text()) != {"registration": registration, "log": hashed(ledger.rows)}:
        raise ValueError("ledger or registration changed, reconcile before resuming")
    verify_rows(ledger.rows)


def entries(rows: list[Row], stage: str) -> list[tuple[Row, Row | None]]:
    return [
        (r, rows[i + 1] if i + 1 < len(rows) and rows[i + 1]["event"] == "close" else None)
        for i, r in enumerate(rows)
        if r["event"] == "hold" and r["run"].startswith(stage + "-")
    ]


class Participant:
    """Resolve each request from the journal first. Only an admitted stage supplies a client."""

    def __init__(self, root: Path, ledger: runner.Ledger, registration: str, stage: str, client: Any = None):
        self.root = root
        self.ledger = ledger
        self.registration = registration
        self.stage = stage
        self.client = client
        self.saved = iter(entries(ledger.rows, stage))

    def __call__(self, key: str, turn: int, observation: Row) -> Row:
        request = params(observation)
        digest = hashed(request)
        for hold, close in self.saved:
            if (hold["run"], hold["turn"], hold["request_sha256"]) != (key, turn, digest) or canonical(hold["observed"]) != canonical(
                observation
            ):
                raise ValueError("the replayed request differs from the saved call")
            if close is not None:
                return parse_answer(close["text"], close["stop_reason"])
            # An uncertain prior request remains charged in full. A fresh admission can retry.
        if self.client is None:
            raise NoMoreRecords
        count = self.client.messages.count_tokens(**{k: v for k, v in request.items() if k != "max_tokens"}).input_tokens
        held = self.ledger.hold(
            key,
            reserve(count),
            model=MODEL,
            effort=EFFORT,
            turn=turn,
            request_sha256=digest,
            observed=observation,
            counted_input_tokens=count,
        )
        seal(self.root, self.ledger, self.registration)
        # If the transport fails, no second request is sent here. The durable hold covers this turn.
        reply = self.client.messages.create(**request).to_dict()
        if any(r.get("message_id") == reply.get("id") for r in self.ledger.rows if r["event"] == "close"):
            raise ValueError("duplicate response, review the outstanding hold")
        if reply["model"] != MODEL:
            raise ValueError("unexpected response model, review the outstanding hold")
        text = "".join(part["text"] for part in reply["content"] if part.get("type") == "text")
        usage = reply["usage"]
        self.ledger.close(
            held,
            charge(usage),
            reason="usage",
            usage=usage,
            response_model=reply["model"],
            text=text,
            stop_reason=reply["stop_reason"],
            message_id=reply["id"],
        )
        seal(self.root, self.ledger, self.registration)
        return parse_answer(text, reply["stop_reason"])

    def exhausted(self) -> None:
        if next(self.saved, None) is not None:
            raise ValueError("unmatched response beyond the planned sequence")


class Fixture:
    """A local fake Messages endpoint. Model decisions here are a transparent script."""

    def __init__(self):
        self.requests = 0

    def __call__(self, request: Any) -> Any:
        import httpx2

        from engrecovery.policies import routine

        body = json.loads(request.content)
        obs = decode(body["messages"][0]["content"])
        if request.url.path.endswith("/count_tokens"):
            return httpx2.Response(200, json={"input_tokens": len(request.content)})
        if request.url.path != "/v1/messages" or body != params(obs):
            raise ValueError("unexpected request")
        self.requests += 1
        message = dict(
            id=f"fixture_{self.requests}",
            role="assistant",
            type="message",
            model=MODEL,
            stop_reason="end_turn",
            stop_sequence=None,
            content=[dict(type="text", text=canonical(routine(obs)))],
            usage={"input_tokens": 1, "output_tokens": 1},
        )
        return httpx2.Response(200, json=message)
