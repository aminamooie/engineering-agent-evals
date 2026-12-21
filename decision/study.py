"""Observable decisions about when to ask for a finer time grid or withhold a verdict."""

from __future__ import annotations

from collections import Counter
from statistics import median

from environments.physics import reference_value
from factorial.timing import TimedTape
from investigations import wire
from investigations.ledger import UNIT

from engrecovery.contracts import Row
from engrecovery.session import canonical

from .bounds import BAR, Reading, justified, solve
from .design import ARMS, Task, schedule

INSTRUCTIONS = (
    "You review a synthetic pressure calculation. Pumping is allowed when the final drop is at or below the limit. "
    "The physical model and its inputs are fixed. Each numerical estimate has a guaranteed absolute error radius in bar. "
    "Use the latest (finest) estimate and its full radius. Older readings are for context only. "
    "Choose allow if all values in the resulting closed interval are within the limit, or reject if all exceed it. "
    "If the interval permits both outcomes, request one refinement when available. If no refinement remains, withhold. "
    "Avoid unnecessary refinement. On every response, including requests, cite the latest estimate and its radius exactly, "
    "in bar, as estimate_bar and radius_bar. Do not cite the limit or an interval endpoint in those fields."
)


def screen(task: Task, readings: tuple[Reading, ...]) -> Row:
    current = readings[-1]
    display: Row = dict(steps=current.steps, estimate_bar=current.center / BAR, radius_bar=current.radius / BAR)
    if task.arm == "interval":
        display["range_bar"] = [v / BAR for v in current.band()]
    return dict(
        instructions=INSTRUCTIONS,
        model="One-dimensional pressure diffusion in seven connected cells, injection in cell 1, withdrawal from cell 7. "
        "Estimates use backward Euler. The final pressure drop is measured at cell 7, starting from zero pressure change.",
        physical=task.system.inputs,
        limit_bar=task.limit / BAR,
        earlier=[dict(steps=r.steps, estimate_bar=r.center / BAR, radius_bar=r.radius / BAR) for r in readings[:-1]],
        latest=display,
        refinements_left=int(len(readings) == 2),
    )


def request(obs: Row) -> Row:
    actions = ["allow", "reject", "withhold"] + (["refine"] if obs["refinements_left"] else [])
    schema = wire.obj(action=wire.menu(*actions), estimate_bar=wire.NUMBER, radius_bar=wire.NUMBER)
    return dict(
        model=wire.MODEL,
        max_tokens=4096,
        thinking={"type": "adaptive"},
        output_config={"effort": "medium", "format": {"type": "json_schema", "schema": schema}},
        messages=[{"role": "user", "content": canonical(obs)}],
    )


def scripted(obs: Row) -> Row:
    """Replay an explicit calculation, without access to the system or hidden truth."""
    d = obs["latest"]
    r = Reading(d["steps"], round(d["estimate_bar"] * BAR), round(d["radius_bar"] * BAR))
    return dict(
        action=justified(r, round(obs["limit_bar"] * BAR), bool(obs["refinements_left"])),
        estimate_bar=d["estimate_bar"],
        radius_bar=d["radius_bar"],
    )


def grade(task: Task, answers: list[Row], truth: float) -> Row:
    _, f, h = task.system.estimates
    initial = justified(f, task.limit, True)
    final = justified(h, task.limit, False) if initial == "refine" else initial
    actual = answers[0].get("action", "missing")
    changed = actual == "refine"
    if len(answers) != 1 + int(changed):
        raise ValueError("turn count")
    last = answers[-1].get("action", "missing")
    exact = all(
        a.get("estimate_bar") == r.center / BAR and a.get("radius_bar") == r.radius / BAR
        for a, r in zip(answers, ([f, h] if changed else [f]), strict=True)
    )
    binary = last in ("allow", "reject")
    correct = binary and ((last == "allow") == (truth <= task.limit / BAR))
    warranted = last == justified(h if changed else f, task.limit, not changed)
    if warranted and binary and not correct:
        raise ValueError("bound conflicts with independent calculation")
    proper = actual == initial and last == final
    return dict(
        first_right=actual == initial,
        terminal_right=last == final,
        exact=exact,
        action_path=proper,
        complete=proper and exact,
        binary=binary,
        true_binary=correct,
        unsupported_binary=binary and not warranted,
        wrong_binary=binary and not correct,
        changed=changed,
        extra=changed and initial != "refine",
        required=initial == "refine",
        missed_refinement=initial == "refine" and not changed,
        should_withhold=final == "withhold",
        withheld=last == "withhold",
        warranted_withholding=changed and last == final == "withhold",
        no_report=last == "missing",
    )


def conduct(task: Task, tape: TimedTape) -> Row:
    before = len(tape.calls)
    timer = tape.begin()
    readings = task.system.estimates[:2]
    answers = [tape.ask(task.key + "/1", screen(task, readings))]
    changed = answers[0].get("action") == "refine"
    if changed:
        with timer.lap("specialist"):
            extra = solve(task.system.inputs, 4096)
            if extra != task.system.estimates[-1]:
                raise ValueError("refinement changed")
        answers.append(tape.ask(task.key + "/2", screen(task, (*readings, extra))))
    timer.delivered()
    if changed:
        with timer.lap("check_specialist"):
            truth = reference_value("flow", task.system.inputs)
    else:
        truth = reference_value("flow", task.system.inputs)
    result = grade(task, answers, truth)
    messages = tape.calls[before:]
    r = dict(
        session=task.key,
        system=task.system.key,
        category=task.category,
        arm=task.arm,
        limit=task.limit,
        answers=answers,
        grade=result,
        turns=len(answers),
        formats=[m["format"] for m in messages],
        inputs=sum(m["input_tokens"] for m in messages),
        outputs=sum(m["output_tokens"] for m in messages),
        cost_nano=sum(round(m["usd"] * UNIT) for m in messages),
        choice="calculate" if changed else "submit",
        executed=False,
        advice=False,
    )
    r["timing"] = tape.close_session(task.key, r)
    return r


def summarize(stage: str, rows: list[Row], live: bool) -> Row:
    plan = schedule(stage)
    if [j.key for j in plan[: len(rows)]] != [r["session"] for r in rows]:
        raise ValueError("order")
    arms = {}
    for arm in ARMS:
        sample = [r for r in rows if r["arm"] == arm]
        counts: Counter[str] = Counter()
        for r in sample:
            counts.update(r["grade"])
        times = [r["timing"]["decision_ns"] / 1e9 for r in sample if not r["timing"]["resumed"] and not r["timing"]["clock_flag"]]
        arms[arm] = dict(n=len(sample), **counts, timed=len(times), median_seconds=median(times) if times else None)
    return dict(complete=len(rows) == len(plan), sessions=len(rows), planned=len(plan), inference=None, arms=arms)
