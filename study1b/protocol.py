"""Only the three detached, allowlisted observations in this file reach a participant."""

from __future__ import annotations

import math
from copy import deepcopy
from typing import Any

from engjudgment.findings import FINDINGS, measured, selectors, supports
from engrecovery import Session
from engrecovery.contracts import Row

from .cases import NEEDED, Task

TOLERANCE = 0.000050001
FIELDS = {"finding", "reading", "value", "unit", "action"}
PHYSICS = {
    "heat": ("thickness_m", "diffusivity_m2_s", "pulse_s"),
    "flow": ("storage_m3_per_bar", "conductance_m3_per_day_bar", "injection_m3_day", "withdrawal_m3_day", "days"),
}
BOOKS = {"heat": ("peak", "end_rise", "largest_drop"), "flow": ("storage_change_m3", "face_volume_m3")}
COMMON = (
    "Assess the first calculation and the finer check. Their relative difference must be at most 0.005 of the finer value. "
    "You can accept them or make one change. Identify a specific observed sign before acting. "
    "Return only one JSON object with exactly finding, reading, value, unit and action. Choose the keys in the menus. "
    "For a suspect reading, give its signed numerical fraction (at least five decimals or the original value) "
    'with unit "fraction", never a percentage. For sound or unsure use reading "none", value null and unit "none". '
    "A valid final decision needs accurate evidence. Changing a sufficient calculation counts as unnecessary work."
)
GUIDE = {
    "heat": (
        "A drop greater than 0.005 of the full rise on either grid indicates an oscillation even if the endpoint is low. "
        "If neither grid has such a drop, a final normalized rise below 0.99 indicates that the window is short. "
        "Cite a qualifying largest_drop or end_rise."
    ),
    "flow": (
        "For a suspected withdrawal from an interior cell, cite that cell, numbered 2 through 6 from the left. "
        "Its residual is (storage change - incoming face volume + outgoing face volume) / withdrawn_m3. "
        "A value below -0.0025 indicates unexpected production. The first face joins cells 1 and 2. "
        "For a resolution problem cite agreement = abs(primary - check) / check."
    ),
}


def readings(session: Session) -> Row:
    """Expose response measurements, never solver configuration or engine diagnostics."""
    domain = session.domain.name
    last = session.attempts[-1]
    if last.pair is None:
        raise ValueError("1B requires two numerical resolutions")
    p = last.pair
    grid = {g: {k: p.readings[g][k] for k in BOOKS[domain]} for g in ("primary", "check")}
    if domain == "flow":
        grid.update({k: p.readings[k] for k in ("injected_m3", "withdrawn_m3")})
    return deepcopy(dict(call=last.number, primary=p.primary, check=p.check, readings=grid))


def inspect(session: Session) -> Row:
    if len(session.attempts) != 1 or session.actions:
        raise ValueError("inspection must precede any action")
    d = session.domain
    physical = {k: session.case.inputs[k] for k in PHYSICS[d.name]}
    return deepcopy(
        dict(
            stage="inspect",
            question=d.question,
            physical=physical,
            unit=d.unit,
            limit=session.case.limit,
            measurement=readings(session),
            instructions=COMMON + " " + GUIDE[d.name] + " State your intended action now. Nothing will be run yet.",
            findings=FINDINGS[d.name],
            readings=selectors(d.name),
            actions={"accept": "Keep this calculation.", **d.changes},
        )
    )


def reconsider(view: Row, prior: Row, offered: tuple[str, ...]) -> Row:
    if view["stage"] != "inspect" or not valid(view, prior):
        raise ValueError("the same valid initial assessment is required")
    d = "heat" if view["unit"] == "s" else "flow"
    return deepcopy(
        view
        | dict(
            stage="reconsider",
            preliminary=prior,
            recommendations=list(offered),
            instructions=COMMON
            + " "
            + GUIDE[d]
            + " Review the same measurements a second time. Recommendations are optional. An empty list proves nothing. "
            "Keep or change your preliminary assessment. Commit your complete final assessment and action now.",
        )
    )


def report(session: Session) -> Row:
    return dict(
        stage="report",
        unit=session.domain.unit,
        limit=session.case.limit,
        measurement=readings(session),
        instructions=(
            "The retained pair is shown. No more changes. Return only a JSON object with keys action, call, value and within_limit. "
            'Use action "submit", the integer call shown and its exact numeric primary value. '
            "Use Boolean true if the primary value is at or below the limit and false otherwise."
        ),
    )


def number(n: Any) -> bool:
    return type(n) in (int, float) and abs(n) <= 1e100 and math.isfinite(n)


def valid(view: Row, answer: Row) -> bool:
    """A structurally valid but inaccurate measurement must stay visible as a substantive error."""
    return bool(
        type(answer) is dict
        and set(answer) == FIELDS
        and all(
            type(answer[k]) is str and answer[k] in view[m]
            for k, m in (("action", "actions"), ("reading", "readings"), ("finding", "findings"))
        )
        and answer["unit"] in ("none", "fraction")
        and (answer["value"] is None or number(answer["value"]))
    )


def assess(t: Task, view: Row, answer: Row) -> Row:
    """Bind both declared diagnoses to the same *initial* pair, never to a repair."""
    ok = valid(view, answer)
    action = answer["action"] if ok else None
    initial = view["measurement"]
    expected = measured(t.domain, initial)[answer["reading"]] if ok else None
    witness = bool(
        ok
        and (
            (expected is None and answer["value"] is None and answer["unit"] == "none")
            or (
                expected is not None
                and answer["value"] is not None
                and number(answer["value"])
                and answer["unit"] == "fraction"
                and abs(answer["value"] - expected) <= TOLERANCE
            )
        )
    )
    finding_ok = bool(ok and supports(t.domain, initial, answer, t.start == "sound"))
    diagnosis = finding_ok and witness
    correct = bool(action == NEEDED[t.start])
    return dict(
        valid=ok,
        action=action,
        correct=correct,
        finding_ok=finding_ok,
        expected=expected,
        number_ok=witness,
        diagnosis=diagnosis,
        judgment=bool(correct and diagnosis),
        flagged=bool(ok and answer["finding"] not in ("sound", "unsure")),
    )
