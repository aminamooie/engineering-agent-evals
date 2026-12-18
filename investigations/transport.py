"""Replay the exact registered prompts, or reserve once before asking a live or fixture participant."""

from __future__ import annotations

import json
from collections import Counter
from typing import Any

from recovery.paired import MODEL, hashed
from study1b import policies
from study1b.engine import Pending

from engrecovery.contracts import Row
from engrecovery.policies import routine
from engrecovery.session import canonical, decode

from .ledger import UNIT, Journal, price, reserve
from .wire import encode, parse, request


def receipt(hold: Row, msg: Row) -> Row:
    if msg["model"] != MODEL:
        raise ValueError("unexpected model, keep the reservation")
    text = [x["text"] for x in msg["content"] if x.get("type") == "text"]
    return dict(
        kind="answer",
        stage=hold["stage"],
        binding=hashed(hold),
        id=msg["id"],
        model=msg["model"],
        text="".join(text),
        text_blocks=len(text),
        stop=msg["stop_reason"],
        usage=msg["usage"],
        cost=price(msg["usage"]),
    )


class Tape:
    """Bookkeeping keys stay local. The provider receives just the observation and output contract."""

    def __init__(self, j: Journal, stage: str, client: Any = None, executor: Any = None):
        self.j = j
        self.stage = stage
        self.client = client
        self.executor = executor
        if client and (j.book.stage != stage or j.book.active or j.book.events[-1]["kind"] != "admit"):
            raise ValueError("a fresh admission is required")
        self.history = [x for x in j.book.scope(stage) if x["kind"] != "admit"]
        self.i = 0
        self.formats: Counter[str] = Counter()
        self.by_arm: dict[str, Counter[str]] = {}
        self.calls: list[Row] = []

    def _advance(self) -> Row:
        event = self.history[self.i]
        self.i += 1
        return event

    def ask(self, key: str, obs: Row) -> Row:
        req = request(obs)
        while self.i < len(self.history):
            h = self._advance()
            if h["kind"] != "hold" or h["turn"] != key or canonical(h["request"]) != canonical(req):
                raise ValueError("historical request differs from the replayed observation")
            if self.i < len(self.history) and self.history[self.i]["kind"] == "answer":
                response = self._advance()
                break
            # A pending hold without a later approved void cannot have a client at this point.
        else:
            if self.client is None:
                raise Pending
            n = self.client.messages.count_tokens(**{k: v for k, v in req.items() if k != "max_tokens"}).input_tokens
            h = dict(kind="hold", stage=self.stage, turn=key, request=req, count=n, reserved=reserve(n, req["max_tokens"]))
            self.j.append(h)
            response = receipt(h, self.client.messages.create(**req).to_dict())
            self.j.append(response)
        answer, classification = parse(req, response)
        arm = key.split("/")[1]
        self.formats[classification] += 1
        counts = self.by_arm.setdefault(arm, Counter())
        counts[classification] += 1
        counts["cost_nano"] += response["cost"]
        self.calls.append(
            dict(
                turn=key,
                format=classification,
                usd=response["cost"] / UNIT,
                input_tokens=response["usage"]["input_tokens"],
                output_tokens=response["usage"]["output_tokens"],
                raw=response["text"],
                stop=response["stop"],
                observed=obs,
                answer=answer,
                request_sha256=hashed(req),
            )
        )
        return answer

    def calculate(self, key: str, code: str, record: Row) -> Row:
        """One new disposable job for each submitted program. Reports replay the captured result only."""
        if self.j.book.study != "2":
            raise ValueError("Python is disabled here")
        binding = hashed([key, code, record])
        if self.i < len(self.history):
            e = self._advance()
            if e["kind"] != "calculation" or e["binding"] != binding:
                raise ValueError("program or input record changed")
            return e["result"]
        if self.executor is None:
            raise Pending
        result = self.executor(code, record)
        self.j.append(dict(kind="calculation", stage=self.stage, binding=binding, result=result))
        return result

    def exhaust(self) -> None:
        if self.i != len(self.history):
            raise ValueError("extra recorded event")


class Fixture:
    """No credentials or network. Check serialization of both endpoints with the real SDK."""

    def __init__(self, study: str, offset: int = 0, rule: str = "measure"):
        self.study = study
        self.offset = offset
        self.rule = rule
        self.calls = 0
        self.counts = 0

    def __call__(self, req: Any) -> Any:
        import httpx2

        body = json.loads(req.content)
        obs = decode(body["messages"][0]["content"])
        if self.study == "1a":
            # Restore only the old introductory sentence for a round trip through the request builder.
            obs["task"] = obs["task"].replace(
                "Return one object with a single field called decision. Its value must be one of these action objects.",
                "Return ONLY one JSON object in one of these forms.",
            )
        expected = request(obs)
        if req.url.path == "/v1/messages/count_tokens":
            del expected["max_tokens"]
            if canonical(body) != canonical(expected):
                raise ValueError("count prompt drift")
            self.counts += 1
            return httpx2.Response(200, json=dict(input_tokens=1000))
        if req.url.path != "/v1/messages" or canonical(body) != canonical(expected) or self.counts != self.calls + 1:
            raise ValueError("unregistered message or missing count")
        self.calls += 1
        if self.study == "1a":
            choice = routine(obs)
        elif self.study == "1b":
            choice = policies.CONTROLS[self.rule](obs)
        else:
            from environments.scripted import choose

            choice = choose(obs)
        return httpx2.Response(
            200,
            json=dict(
                id=f"mock-{self.study}-{self.offset + self.calls}",
                type="message",
                role="assistant",
                model=MODEL,
                stop_reason="end_turn",
                stop_sequence=None,
                content=[dict(type="text", text=encode(obs, choice))],
                usage=dict(input_tokens=1000, output_tokens=100, inference_geo="global", service_tier="standard"),
            ),
        )
