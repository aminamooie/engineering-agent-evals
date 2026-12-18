"""A single locked, transactional local record of admissions, exact requests and response text."""

from __future__ import annotations

import fcntl
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from recovery.paired import hashed

from engrecovery.contracts import Row
from engrecovery.session import canonical, decode

from .account import Account
from .cases import SCHEMA

DB = "study.sqlite3"
LOCK = "operator.lock"


@dataclass
class Journal:
    db: sqlite3.Connection
    book: Account
    head: str

    def append(self, event: Row) -> None:
        """A failed database commit must end the operation before a request can be sent."""
        encoded = canonical(event)
        n = len(self.book.events) + 1
        token = hashed([self.head, n, event])
        self.book.apply(decode(encoded))
        with self.db:
            self.db.execute("INSERT INTO events VALUES (?,?,?)", (n, encoded, token))
            updated = self.db.execute("UPDATE anchor SET n=?, head=? WHERE n=? AND head=?", (n, token, n - 1, self.head))
            if updated.rowcount != 1:
                raise ValueError("the journal advanced unexpectedly")
        self.head = token
        if self.book.breach:
            raise ValueError("reported cost exceeded the reservation, no further dispatch")


def _load(db: sqlite3.Connection, registration: str, simulated: bool, new: bool) -> Journal:
    if not registration:
        raise ValueError("empty registration")
    tag = hashed([SCHEMA, registration, simulated])
    if new:
        with db:
            db.execute("CREATE TABLE anchor (tag TEXT NOT NULL,n INTEGER NOT NULL,head TEXT NOT NULL)")
            db.execute("CREATE TABLE events (n INTEGER PRIMARY KEY, record TEXT NOT NULL, digest TEXT NOT NULL)")
            db.execute("INSERT INTO anchor VALUES (?,0,?)", (tag, tag))
    if db.execute("PRAGMA quick_check").fetchall() != [("ok",)]:
        raise ValueError("unreadable journal")
    anchor = db.execute("SELECT tag,n,head FROM anchor").fetchall()
    if len(anchor) != 1 or anchor[0][0] != tag:
        raise ValueError("registration or rehearsal marker changed")
    book = Account(registration, simulated)
    previous = tag
    for i, text, token in db.execute("SELECT n,record,digest FROM events ORDER BY n"):
        event = decode(text)
        if i != len(book.events) + 1 or text != canonical(event) or token != hashed([previous, i, event]):
            raise ValueError("a journal record changed")
        book.apply(event)
        previous = token
    if anchor != [(tag, len(book.events), previous)]:
        raise ValueError("missing or truncated journal")
    return Journal(db, book, previous)


@contextmanager
def journal(root: Path, registration: str, *, simulated: bool, create: bool = False) -> Iterator[Journal]:
    """Only an approved first pilot start may initialize. Never recreate a missing file."""
    if root.is_symlink():
        raise ValueError("use the designated local 1B directory")
    new = not root.exists()
    if new:
        if not create:
            raise ValueError("no local 1B journal")
        root.mkdir(mode=0o700, parents=True, exist_ok=False)
        (root / LOCK).touch(mode=0o600, exist_ok=False)
        (root / DB).touch(mode=0o600, exist_ok=False)
    for file in (root / LOCK, root / DB):
        if file.is_symlink() or not file.is_file() or (file.name == DB and not new and file.stat().st_size == 0):
            raise ValueError("lost journal or lock, do not reset a study")
    with (root / LOCK).open("r+") as lock:
        try:
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as error:
            raise ValueError("another operation has this journal open") from error
        # mode=rw prevents accidental re-creation. Keep each reservation durable before the request.
        db = sqlite3.connect((root / DB).resolve().as_uri() + "?mode=rw", uri=True, timeout=0)
        try:
            db.execute("PRAGMA synchronous=FULL")
            if not simulated:
                db.execute("PRAGMA fullfsync=ON")  # macOS device flush for real spending only
            yield _load(db, registration, simulated, new)
        finally:
            db.close()
