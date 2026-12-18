"""Bound each request to the decision shown. Network access requires explicit live admission."""

from __future__ import annotations

import json
from typing import Any

from recovery.paired import MODEL
from recovery.participant import params

from engrecovery.contracts import Row
from engrecovery.session import canonical, decode

from .account import answer, hold, settlement
from .engine import Pending
from .journal import Journal
from .policies import CONTROLS


class Tape:
    """Replay the whole prefix, including an interrupted reservation. Never resample a saved answer."""

    def __init__(self, j: Journal, stage: str, client: Any = None):
        self.journal = j
        self.saved = iter(tuple(j.book.receipts[stage]))
        self.stage = stage
        self.client = client
        if client is not None and (
            j.book.stage != stage or j.book.active or not j.book.events or j.book.events[-1]["kind"] != "admit" or j.book.breach
        ):
            raise ValueError("no fresh admission for this stage")

    def __call__(self, key: str, obs: Row) -> Row:
        request = params(obs)
        for h, a in self.saved:
            if h["turn"] != key or canonical(h["request"]) != canonical(request):
                raise ValueError("saved request differs from the planned observation, order or previous answer")
            if a is not None:
                return answer(a)
        if self.client is None:
            raise Pending
        count = self.client.messages.count_tokens(**{k: v for k, v in request.items() if k != "max_tokens"}).input_tokens
        active = hold(self.stage, key, obs, count)
        self.journal.append(active)
        # No automatic retries. A transport failure leaves the full hold in the database.
        response = self.client.messages.create(**request).to_dict()
        closed = settlement(active, response)
        self.journal.append(closed)
        return answer(closed)

    def exhausted(self) -> None:
        if next(self.saved, None) is not None:
            raise ValueError("extra response outside the registered sequence")


class Fixture:
    """Use the pinned SDK with a memory-only mock. Token counts are invented for bookkeeping tests."""

    def __init__(self, rule: str = "override"):
        self.actor = CONTROLS[rule]
        self.requests = 0
        self.counts = 0

    def __call__(self, request: Any) -> Any:
        import httpx2

        body = json.loads(request.content)
        observation = decode(body["messages"][0]["content"])
        required = params(observation)
        if request.url.path == "/v1/messages/count_tokens":
            del required["max_tokens"]
            if canonical(body) != canonical(required):
                raise ValueError("token count uses a different prompt")
            self.counts += 1
            return httpx2.Response(200, json={"input_tokens": 1000})
        if request.url.path != "/v1/messages" or canonical(body) != canonical(required):
            raise ValueError("unregistered API request")
        self.requests += 1
        message = dict(
            id=f"mock1b-{self.requests}",
            role="assistant",
            type="message",
            model=MODEL,
            stop_reason="end_turn",
            stop_sequence=None,
            content=[dict(type="text", text=canonical(self.actor(observation)))],
            usage=dict(input_tokens=1000, output_tokens=100),
        )
        return httpx2.Response(200, json=message)
