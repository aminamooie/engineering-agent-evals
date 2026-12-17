"""Read evidence, including the offline browser's compact list of choices."""

from __future__ import annotations

from collections.abc import Iterator
from typing import BinaryIO

from engrecovery.contracts import Row
from engrecovery.session import canonical, decode

from .challenge import score, trial
from .systems import problems

MAX_BYTES = 262144


def records(stream: BinaryIO) -> Iterator[Row]:
    while data := stream.readline(MAX_BYTES + 2):
        if len(data) > MAX_BYTES + 1 or not data.endswith(b"\n"):
            raise ValueError("each record needs a newline and at most 256 KiB")
        yield decode(data.decode("utf-8"))


def _web_number(value: float | None) -> float | int | None:
    # JSON.stringify emits 0 rather than 0.0. Preserve a strict distinction from true and false.
    return int(value) if isinstance(value, float) and value.is_integer() else value


def browser_receipt(log: Row) -> Row:
    """The browser exports decisions and displayed numbers, never a verdict."""
    calls = log["lab"]["calls"]
    return dict(
        schema="practice-choices/1",
        key=log["lab"]["case"],
        side=log["lab"]["side"],
        choice=log["first"]["choice"],
        report=log["report"],
        observed=[[_web_number(c["primary"]), _web_number(c["check"])] for c in calls],
        reading_value=_web_number(log["first"]["reading_value"]),
    )


def verify_receipt(receipt: Row) -> Row:
    """Recompute both the binding and the chosen path. A practice file does not prove authorship or timing."""
    matches = [p for p in problems() if p.key == receipt.get("key")]
    if len(matches) != 1 or type(receipt.get("choice")) is not dict or type(receipt.get("report")) is not dict:
        raise ValueError("expected a decision from the practice page")
    p = matches[0]
    side = receipt.get("side", "")

    def play(obs: Row) -> Row:
        return receipt["choice" if obs["stage"] == "inspect" else "report"]

    log = trial(p, side, play)
    if canonical(browser_receipt(log)) != canonical(receipt):
        raise ValueError("the chosen path and the practice readings disagree")
    return score(p, side, log)
