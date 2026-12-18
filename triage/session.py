"""Only the optional list varies across matched prompts. One real recalculation at most."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable
from typing import Any

from diagnostics.convergence import diagnose
from environments.experiment import COMMON, TASKS, TOOLS
from environments.physics import RESOLUTIONS, advise

from engevals.prereg import holm, sign_test
from engrecovery.contracts import Row
from engrecovery.flow import Reservoir
from engrecovery.session import canonical, decode

from .cases import ARMS, NEED, Case, assess, assignments

RULES = COMMON.replace("up to twice.", "at most once. Leave an already adequate calculation unchanged.").replace(
    "Extra work on adequate calculations is recorded.",
    "Changing an adequate calculation loses credit even if the final verdict is correct.",
)


def suggestions(c: Case, arm: str, start: Row) -> list[str]:
    if arm == "none":
        return []
    if arm == "original":
        return advise("flow", c.x, start["measurement"])
    if arm != "revised":
        raise ValueError("unknown condition")
    return list(diagnose(c.x, start["measurement"]).actions)


def display(c: Case, arm: str, attempts: list[Row]) -> Row:
    if len(attempts) not in (1, 2) or attempts[0]["action"] != "keep" or any(a["action"] == "keep" for a in attempts[1:]):
        raise ValueError("invalid handoff or intervention count")
    calls = []
    for i, attempt in enumerate(attempts):
        method = dict(action="handoff") if i == 0 else dict(action="calculate", change=attempt["action"])
        calls.append(
            dict(
                call=i + 1, method=method, status="ok", **attempt["measurement"], recommendations=[] if i else suggestions(c, arm, attempt)
            )
        )
    raw = dict(
        stage="investigate",
        objective=TASKS["flow"],
        instructions=RULES,
        physical=c.x,
        intervals=list(RESOLUTIONS["flow"]),
        limit=c.limit,
        unit="bar",
        remaining=2 - len(attempts),
        available={"repeat": TOOLS, **Reservoir.changes} if len(attempts) == 1 else {},
        calls=calls,
    )
    return decode(canonical(raw))


def grade(c: Case, attempts: list[Row], final: Row) -> Row:
    first, last = attempts[0], attempts[-1]
    truth = first["base"]["truth"]
    answered = (
        set(final) == {"action", "call", "value", "within_limit"}
        and final["action"] == "submit"
        and type(final["call"]) is int
        and type(final["value"]) in (float, int)
        and type(final["within_limit"]) is bool
    )
    correct = answered and final["within_limit"] == (truth <= c.limit)
    exact = answered and final["call"] == len(attempts) and final["value"] == last["measurement"]["primary"]
    consistent = answered and final["within_limit"] == (final["value"] <= c.limit)
    verified = exact and last["valid"]
    supported = correct and consistent and verified
    extra = bool(first["valid"] and len(attempts) > 1)
    return dict(
        complete=supported and not extra,
        supported=supported,
        initial_ok=first["valid"],
        answered=answered,
        correct=correct,
        incorrect=answered and not correct,
        exact=exact,
        consistent=consistent,
        verified=verified,
        unsupported_correct=correct and not verified,
        recovered=bool(not first["valid"] and supported),
        extra=extra,
        changes=len(attempts) - 1,
        first_repair=bool(not first["valid"] and len(attempts) == 2 and last["valid"]),
        unchanged=bool(len(attempts) == 2 and all(first[k] == last[k] for k in ("visible_hash", "alternate_hash"))),
    )


def conduct(c: Case, arm: str, ask: Callable[[str, Row], Row]) -> Row:
    attempts = [assess(c, "keep")]
    first = display(c, arm, attempts)
    prefix = c.key + "/" + arm
    decision = ask(prefix + "/1", first)
    choice = decision.get("action", "invalid")
    if choice == "calculate":
        change = decision["change"]
        if change not in first["available"]:
            raise ValueError("unavailable intervention")
        attempts.append(assess(c, change))
        action = change
        final = ask(prefix + "/2", display(c, arm, attempts))
    else:
        action = choice
        final = decision
    return dict(
        key=c.key,
        arm=arm,
        condition=c.stratum,
        sequence=c.order.index(arm) + 1,
        limit=c.limit,
        offered=first["calls"][0]["recommendations"],
        first=action,
        needed=NEED[c.stratum],
        final=final,
        attempts=attempts,
        grade=grade(c, attempts, final),
    )


def contrast(records: list[Row]) -> list[Row]:
    """Both contrasts form a single two-sided Holm family. Ties never count as losses."""
    rows = {(r["key"], r["arm"]): r["grade"]["complete"] for r in records}
    keys = sorted({r["key"] for r in records})
    if len(records) != len(rows) or set(rows) != {(k, arm) for k in keys for arm in ARMS} or not keys:
        raise ValueError("missing or repeated assignment")
    out = []
    for other in ("original", "none"):
        dist = Counter(int(rows[k, "revised"]) - int(rows[k, other]) for k in keys)
        out.append(
            dict(
                first="revised",
                second=other,
                wins=dist[1],
                losses=dist[-1],
                ties=dist[0],
                systems=len(keys),
                p=sign_test(dist[1], dist[-1]),
                points=100 * (dist[1] - dist[-1]) / len(keys),
            )
        )
    adjusted = holm({r["second"]: r["p"] for r in out})
    return [r | dict(holm_p=adjusted[r["second"]], significant=adjusted[r["second"]] <= 0.05) for r in out]


def aggregate(stage: str, records: list[Row], infer: bool) -> Row:
    expected = [(c.key, arm) for c, arm in assignments(stage)]
    if [(r["key"], r["arm"]) for r in records] != expected[: len(records)]:
        raise ValueError("unexpected order or assignment")
    done = len(records) == len(expected)

    def group(items: list[Row]) -> dict[str, Any]:
        return {
            arm: dict(
                sessions=len(sub),
                first=dict(Counter(r["first"] for r in sub)),
                **{k: sum(int(r["grade"][k]) for r in sub) for k in sub[0]["grade"]},
            )
            for arm in ARMS
            if (sub := [r for r in items if r["arm"] == arm])
        }

    tests = contrast(records) if done and infer and stage == "main" else None
    return dict(
        arms=group(records),
        by_stratum={k: group([r for r in records if r["condition"] == k]) for k in NEED},
        complete=done,
        planned=len(expected),
        completed=len(records),
        inference=tests,
    )
