"""Durable, per-study reservations. Monetary values inside the journal are integer nanodollars."""

from __future__ import annotations

import fcntl
import math
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from recovery.paired import MODEL, hashed

from engrecovery.contracts import Row
from engrecovery.session import canonical, decode

UNIT = 10**9
LIMITS = {"1a": 2, "1b": 3, "2": 5}
OWNER_MAX = 9_700_000_000  # leaves room for the earlier $0.230276 or $0.249352 pilot and rounding
STAGES = ("pilot", "main")
POLICY = "standing-sub-ten-v1"
SUITE = "engineering-structured-v2"
# Amendment 65 is an explicit main-stage financing rule for exactly one reviewed pilot.
B65 = "standing-sub-ten-v1-1b-65"
B65_MAX = 9_710_000_000
STUDY_ID = "4c683a8903a8eb55627c6c995a883d68a2a2436f597e43b8ea02adcb60289d6b"
B65_PILOT = "3f11b60575399e2fabe7b8c9d72f3df9cb342e5278ddb708e7b601a7b667fec5"


def units(x: Any) -> int:
    if type(x) not in (float, int) or not 0 < x <= 10 or not math.isfinite(x):
        raise ValueError("expected a positive dollar amount")
    v = Decimal(str(x)) * UNIT
    if int(v) != v:
        raise ValueError("inexact limit")
    return int(v)


def positive(x: Any, maximum: int = 1_000_000) -> int:
    if type(x) is not int or not 0 < x <= maximum:
        raise ValueError("invalid token count")
    return x


def reserve(count: int, output: int) -> int:
    # +10% estimated input, $5/M write tariff, every possible output token and US geography.
    n = (11 * positive(count, 100000) + 9) // 10
    return (5 * n + 20 * positive(output, 4096)) * 1100


def price(usage: Row) -> int:
    for k in ("cache_creation_input_tokens", "cache_read_input_tokens"):
        if usage.get(k) is not None and (type(usage[k]) is not int or usage[k] != 0):
            raise ValueError("unregistered cache activity")
    for k in ("cache_creation", "server_tool_use"):
        if usage.get(k) and any(usage[k].values()):
            raise ValueError("unexpected server work")
    if (
        usage.get("inference_geo") not in ("global", "us", None)
        or usage.get("service_tier") not in ("standard", None)
        or usage.get("speed") not in ("standard", None)
    ):
        raise ValueError("unregistered pricing")
    factor = 1000 if usage.get("inference_geo") == "global" else 1100
    return factor * (4 * positive(usage["input_tokens"]) + 20 * positive(usage["output_tokens"]))


def permissions(study: str, stage: str, reg: str, simulated: bool, approval: Row) -> int:
    if study not in LIMITS or stage not in STAGES or not reg:
        raise ValueError("unknown study")
    if set(approval) != {"mode", "study", "stage", "registration", "cap_usd", "policy", "review", "void", "admission_id"}:
        raise ValueError("stage-specific authority required")
    amended = (
        study == "1b"
        and stage == "main"
        and reg == STUDY_ID
        and approval["policy"] == B65
        and approval["review"] == B65_PILOT
        and not simulated
    )
    if (approval["study"], approval["stage"], approval["registration"], approval["policy"], approval["mode"]) != (
        study,
        stage,
        reg,
        B65 if amended else POLICY,
        "fixture" if simulated else "live",
    ):
        raise ValueError("authority, study, stage or registration mismatch")
    if any(type(approval[k]) is not str for k in ("review", "void", "admission_id")) or not approval["admission_id"].strip():
        raise ValueError("admission needs an unused identifier")
    cap = units(approval["cap_usd"])
    ceiling = B65_MAX if amended else OWNER_MAX
    if cap > (LIMITS[study] * UNIT if stage == "pilot" else ceiling):
        raise ValueError("cumulative limit exceeded")
    if stage == "pilot" and approval["review"]:
        raise ValueError("pilot cannot supply a main review")
    if stage == "main" and len(approval["review"]) != 64:
        raise ValueError("main requires the pilot review")
    return cap


@dataclass
class Book:
    study: str
    reg: str
    simulated: bool
    events: list[Row] = field(default_factory=list)
    ids: set[str] = field(default_factory=set)
    used: set[str] = field(default_factory=set)
    stage: str = ""
    cap: int = 0
    paid: int = 0
    active: Row | None = None
    breached: bool = False
    review: str = ""

    @property
    def pending(self) -> str:
        return hashed([self.reg, len(self.events), self.active]) if self.active else ""

    @property
    def committed(self) -> int:
        return self.paid + (self.active["reserved"] if self.active else 0)

    def scope(self, stage: str) -> list[Row]:
        return [e for e in self.events if e["stage"] == stage]

    def apply(self, e: Row) -> None:
        k = e["kind"]
        stage = e["stage"]
        if self.breached or stage not in STAGES:
            raise ValueError("invalid stage or unresolved overrun")
        if k == "admit":
            a = e["authority"]
            cap = permissions(self.study, stage, self.reg, self.simulated, a)
            if datetime.fromisoformat(e["time"]).tzinfo is None or a["admission_id"] in self.used:
                raise ValueError("invalid or duplicate admission")
            if (self.stage == "main" and stage != "main") or (not self.stage and stage != "pilot"):
                raise ValueError("stage order")
            if self.active and stage != self.stage:
                raise ValueError("prior liability")
            if self.pending != a["void"]:
                raise ValueError("unresolved request requires confirmation of neither delivery nor charge")
            if stage == "main" and self.review and self.review != a["review"]:
                raise ValueError("different pilot digest")
            if (
                e["prior"] != self.committed
                or cap <= self.paid
                or type(e["projection"]) is not int
                or e["projection"] < 0
                or e["projection"] + self.paid > cap
            ):
                raise ValueError("insufficient budget for projection")
            self.active = None
            self.cap = cap
            self.used.add(a["admission_id"])
            self.stage = stage
            self.review = a["review"]
        elif self.stage != stage:
            raise ValueError("stage was never admitted")
        elif k == "hold":
            req = e["request"]
            amount = reserve(e["count"], req["max_tokens"])
            if self.active or e["reserved"] != amount or self.paid + amount > self.cap:
                raise ValueError("limit reached before dispatch or prior hold pending")
            if req["model"] != MODEL or not e["turn"]:
                raise ValueError("unexpected participant")
            self.active = e
        elif k == "answer":
            if not self.active or e["binding"] != hashed(self.active):
                raise ValueError("unmatched response")
            if not e["id"] or e["id"] in self.ids or e["id"].startswith("mock-") != self.simulated or e["model"] != MODEL:
                raise ValueError("duplicate response, wrong model or rehearsal mismatch")
            if type(e["text"]) is not str or type(e["text_blocks"]) is not int or not e["stop"]:
                raise ValueError("invalid receipt")
            if e["cost"] != price(e["usage"]):
                raise ValueError("mispriced receipt")
            self.ids.add(e["id"])
            self.paid += e["cost"]
            self.breached = e["cost"] > self.active["reserved"] or e["usage"]["output_tokens"] > self.active["request"]["max_tokens"]
            self.active = None
        elif k == "calculation" and self.study == "2":
            if self.active or not e["binding"] or type(e["result"]) is not dict:
                raise ValueError("invalid execution record")
        else:
            raise ValueError("unknown event")
        self.events.append(e)


@dataclass
class Journal:
    db: sqlite3.Connection
    book: Book
    head: str

    def append(self, e: Row) -> None:
        encoded = canonical(e)
        n = len(self.book.events) + 1
        digest = hashed([self.head, n, e])
        self.book.apply(decode(encoded))
        with self.db:
            self.db.execute("INSERT INTO events VALUES(?,?,?)", (n, encoded, digest))
            if self.db.execute("UPDATE state SET n=?,head=? WHERE n=? AND head=?", (n, digest, n - 1, self.head)).rowcount != 1:
                raise ValueError("journal diverged")
        self.head = digest
        if self.book.breached:
            raise ValueError("overrun recorded, cease all dispatch")


@contextmanager
def journal(root: Path, study: str, reg: str, *, simulated: bool = False, write: bool = False, create: bool = False) -> Iterator[Journal]:
    """One operator across the suite. A missing ledger, lock or sentinel stays a hard stop."""
    if root.is_symlink() or study not in LIMITS or not reg:
        raise ValueError("unknown journal")
    lock = root / "operator.lock"
    if not root.exists() and write and create:
        root.mkdir(mode=0o700, parents=True)
        lock.touch(mode=0o600, exist_ok=False)
    if lock.is_symlink() or not lock.is_file():
        raise ValueError("missing suite lock")
    with lock.open("rb") as guard:
        fcntl.flock(guard.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        path = root / (study + ".sqlite3")
        marker = root / (study + ".started")
        tag = hashed([SUITE, study, reg, simulated])
        new = not path.exists() and not marker.exists()
        if path.is_symlink() or marker.is_symlink():
            raise ValueError("redirected journal")
        if new and create and write:
            with marker.open("x") as f:
                f.write(tag)
            path.touch(mode=0o600, exist_ok=False)
        elif new or not marker.is_file() or marker.read_text() != tag or not path.is_file() or path.stat().st_size == 0:
            raise ValueError("journal absent, changed or wrong environment")
        db = sqlite3.connect(path.resolve().as_uri() + ("?mode=rw" if write else "?mode=ro"), uri=True, timeout=0)
        try:
            if write:
                db.execute("PRAGMA synchronous=FULL")
                if not simulated:
                    db.execute("PRAGMA fullfsync=ON")
            if new:
                with db:
                    db.execute("CREATE TABLE state(n INTEGER NOT NULL, head TEXT NOT NULL)")
                    db.execute("INSERT INTO state VALUES(0,?)", (tag,))
                    db.execute("CREATE TABLE events(n INTEGER PRIMARY KEY, data TEXT NOT NULL, digest TEXT NOT NULL)")
            if db.execute("PRAGMA quick_check").fetchall() != [("ok",)]:
                raise ValueError("damaged journal")
            book = Book(study, reg, simulated)
            for n, data, token in db.execute("SELECT n,data,digest FROM events ORDER BY n"):
                event = decode(data)
                if n != len(book.events) + 1 or canonical(event) != data or hashed([tag, n, event]) != token:
                    raise ValueError("journal integrity failure")
                book.apply(event)
                tag = token
            if db.execute("SELECT n,head FROM state").fetchall() != [(len(book.events), tag)]:
                raise ValueError("journal truncation")
            yield Journal(db, book, tag)
        finally:
            db.close()
