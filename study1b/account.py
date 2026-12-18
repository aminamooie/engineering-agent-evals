"""Admission and journal accounting for one study, in integer nanodollars.

A funding record is an operator attestation. It cannot read an account or confer consent.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Any

from recovery.paired import MODEL, hashed, parse_answer
from recovery.participant import charge, params, reserve

from engrecovery.contracts import Row
from engrecovery.session import canonical

from .cases import SCHEMA, STAGES, max_requests

PILOT_CAP = 3
TOTAL_CAP = 50
SCALE = 10**9


def money(value: Any) -> int:
    if type(value) not in (int, float) or not 0 <= value <= 100000 or not math.isfinite(value):
        raise ValueError("invalid dollars")
    amount = Decimal(str(value)) * SCALE
    if amount != int(amount):
        raise ValueError("unsupported precision in dollars")
    return int(amount)


def usd(units: int) -> float:
    return units / SCALE


def _priced(units: float) -> int:
    if not 0 < units < 1_000 or not math.isfinite(units):
        raise ValueError("invalid price or unexpected usage")
    # The registered schedule is integral to within one nanodollar.
    nano = round(units * SCALE)
    if abs(nano - units * SCALE) > 1e-4 or nano <= 0:
        raise ValueError("unregistered metering precision")
    return nano


def price(usage: Row) -> int:
    for name in ("cache_read_input_tokens", "cache_creation_input_tokens"):
        if usage.get(name) is not None and (type(usage[name]) is not int or usage[name] != 0):
            raise ValueError("unexpected cache charge")
    if usage.get("cache_creation") and any(v for v in usage["cache_creation"].values()):
        raise ValueError("unexpected cache creation")
    if usage.get("server_tool_use") and any(v for v in usage["server_tool_use"].values()):
        raise ValueError("unexpected server tool usage")
    if usage.get("inference_geo") not in ("global", "us", None) or usage.get("service_tier") not in ("standard", None):
        raise ValueError("unregistered inference or billing tier")
    if type(usage.get("output_tokens")) is not int:
        raise ValueError("missing output usage")
    return _priced(charge(usage))


def funding(
    stage: str,
    approval: Row,
    started: datetime,
    committed: int,
    registration: str,
    pilot_sha: str = "",
    projection: int = 0,
    last: datetime | None = None,
    void: str = "",
    simulated: bool = False,
) -> int:
    keys = {
        "mode",
        "experiment",
        "registration",
        "approve_stage",
        "read_utc",
        "credit_usd",
        "purchased_usd",
        "auto_reload",
        "other_billing",
        "cap_usd",
        "pilot_review_sha256",
    }
    if void:
        keys.add("confirmed_no_completion_or_charge")
    if (
        stage not in STAGES
        or set(approval) != keys
        or approval.get("experiment") != SCHEMA
        or approval.get("mode") != ("rehearsal" if simulated else "live")
        or not registration
        or approval.get("registration") != registration
    ):
        raise ValueError("an explicit 1B approval for the registered experiment is required")
    if (
        approval["approve_stage"] != stage
        or approval["auto_reload"] is not False
        or approval["other_billing"] is not False
        or money(approval["purchased_usd"]) != 0
    ):
        raise ValueError("wrong stage or the account is not exclusive included credit")
    if void and approval.get("confirmed_no_completion_or_charge") != void:
        raise ValueError("a request remains unresolved, check the account before resuming")
    reading = datetime.fromisoformat(approval["read_utc"])
    if (
        started.tzinfo is None
        or reading.tzinfo is None
        or not 0 <= (started - reading).total_seconds() <= 3600
        or (last is not None and reading <= last)
    ):
        raise ValueError("a fresh timezone-aware account reading within the past hour is required")
    cap = money(approval["cap_usd"])
    top = money(PILOT_CAP if stage == "pilot" else TOTAL_CAP)
    if not committed < cap <= top or cap - committed > money(approval["credit_usd"]):
        raise ValueError("cap exceeds remaining credit or stage limit, or is already spent")
    if stage == "pilot":
        if approval["pilot_review_sha256"] != "" or pilot_sha or projection:
            raise ValueError("invalid pilot admission")
    elif not pilot_sha or approval["pilot_review_sha256"] != pilot_sha or projection > cap - committed:
        raise ValueError("main needs the completed pilot digest and room under the cumulative cap")
    return cap


def hold(stage: str, turn: str, obs: Row, count: int) -> Row:
    return dict(kind="hold", stage=stage, turn=turn, request=params(obs), count=count, reserved=_priced(reserve(count)))


def settlement(active: Row, response: Row) -> Row:
    if response.get("model") != MODEL:
        raise ValueError("unexpected model, retain the outstanding hold")
    blocks = response["content"]
    if not isinstance(blocks, list) or any(not isinstance(p, dict) for p in blocks):
        raise ValueError("unexpected provider response")
    text = "".join(p["text"] for p in blocks if p.get("type") == "text")
    # Keep all answer text and the stop reason. No private thinking blocks are stored or forwarded.
    return dict(
        kind="answer",
        stage=active["stage"],
        request=hashed(active),
        message=response["id"],
        model=response["model"],
        usage=response["usage"],
        cost=price(response["usage"]),
        stop=response["stop_reason"],
        text=text,
    )


@dataclass
class Account:
    registration: str
    simulated: bool
    events: list[Row] = field(default_factory=list)
    active: Row | None = None
    last: datetime | None = None
    stage: str = ""
    cap: int = 0
    paid: int = 0
    ids: set[str] = field(default_factory=set)
    receipts: dict[str, list[tuple[Row, Row | None]]] = field(default_factory=lambda: {s: [] for s in STAGES})
    prior_digest: str = ""
    breach: bool = False

    @property
    def committed(self) -> int:
        return self.paid + (self.active["reserved"] if self.active else 0)

    @property
    def pending(self) -> str:
        return hashed([self.registration, len(self.events), self.active]) if self.active else ""

    def projection(self) -> int:
        # Price every possible remaining main request as the most expensive pilot request.
        pilot = [r["cost"] for _, r in self.receipts["pilot"] if r is not None]
        completed = sum(1 for _, r in self.receipts["main"] if r is not None)
        return max(pilot, default=0) * max(0, max_requests("main") - completed)

    def approval_event(self, stage: str, approval: Row, now: datetime, pilot_sha: str) -> Row:
        return dict(
            kind="admit",
            stage=stage,
            approval=approval,
            started=now.isoformat(),
            prior_commitment=self.committed,
            pilot_sha=pilot_sha,
            projected=self.projection() if stage == "main" else 0,
        )

    def apply(self, e: Row) -> None:
        """Check each event before recording it. Replay the same checks on reopening."""
        stage = e["stage"]
        if stage not in STAGES or self.breach:
            raise ValueError("invalid stage or previous price overrun")
        if e["kind"] == "admit":
            now = datetime.fromisoformat(e["started"])
            if canonical(e) != canonical(self.approval_event(stage, e["approval"], now, e["pilot_sha"])):
                raise ValueError("invalid admission record")
            if self.stage == "main" and stage != "main":
                raise ValueError("cannot return to the pilot")
            if self.active and stage != self.stage:
                raise ValueError("unresolved prior request")
            if stage == "main" and (not self.receipts["pilot"] or (self.prior_digest and self.prior_digest != e["pilot_sha"])):
                raise ValueError("main requires a fixed prior review")
            # Only a new attestation of zero billing and no completion may void an unanswered hold.
            self.cap = funding(
                stage,
                e["approval"],
                now,
                self.paid,
                self.registration,
                e["pilot_sha"],
                e["projected"],
                self.last,
                self.pending,
                self.simulated,
            )
            self.prior_digest = e["pilot_sha"]
            self.stage = stage
            self.active = None
            self.last = now
        elif e["kind"] == "hold":
            if self.stage != stage or self.active or set(e) != {"kind", "stage", "turn", "request", "count", "reserved"}:
                raise ValueError("unadmitted request or pending hold")
            if type(e["reserved"]) is not int or e["reserved"] != _priced(reserve(e["count"])):
                raise ValueError("reservation amount differs")
            if self.committed + e["reserved"] > self.cap:
                raise ValueError("next request exceeds the approved cap")
            self.receipts[stage].append((e, None))
            self.active = e
        elif e["kind"] == "answer":
            h = self.active
            if not h or self.stage != stage or e["request"] != hashed(h) or e["model"] != MODEL:
                raise ValueError("answer does not match its reservation")
            if (
                set(e) != {"kind", "stage", "request", "message", "model", "usage", "cost", "stop", "text"}
                or type(e["cost"]) is not int
                or e["cost"] != price(e["usage"])
                or not isinstance(e["text"], str)
                or not isinstance(e["stop"], str)
            ):
                raise ValueError("invalid usage or response fields")
            mid = e["message"]
            if not isinstance(mid, str) or not mid or mid in self.ids or mid.startswith("mock1b-") != self.simulated:
                raise ValueError("missing, duplicate or wrong-source provider response")
            self.ids.add(mid)
            self.receipts[stage][-1] = (h, e)
            self.paid += e["cost"]
            self.breach = e["cost"] > h["reserved"]
            self.active = None
        else:
            raise ValueError("unexpected spending event")
        self.events.append(e)

    def totals(self, stage: str) -> Row:
        rows = self.receipts[stage]
        active = int(bool(self.active and self.stage == stage))
        settled = [(h, a) for h, a in rows if a is not None]
        by_branch: dict[str, int] = {}
        for h, a in settled:
            name = h["turn"].split("/")[1]
            by_branch[name] = by_branch.get(name, 0) + a["cost"]
        return dict(
            reservations=len(rows),
            settled=len(settled),
            confirmed_void=len(rows) - len(settled) - active,
            measured_usd=usd(sum(n for n in by_branch.values())),
            by_branch_usd={k: usd(v) for k, v in by_branch.items()},
            pending_usd=usd(self.active["reserved"]) if active and self.active else 0,
            pending_digest=self.pending if active else "",
            committed_total_usd=usd(self.committed),
            overrun=self.breach,
        )


def answer(event: Row) -> Row:
    try:
        return parse_answer(event["text"], event["stop"])
    except (RecursionError, OverflowError):
        return {}
