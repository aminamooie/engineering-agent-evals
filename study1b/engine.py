"""Execute the one allowed change only after a final assessment. Replay starts with fresh physics."""

from __future__ import annotations

from collections.abc import Callable
from copy import deepcopy

from engrecovery import Session
from engrecovery.contracts import Row
from engrecovery.policies import retry
from engrecovery.session import canonical, decode

from .cases import NEEDED, Task, schedule
from .protocol import assess, inspect, reconsider, report

# The driver gets a bookkeeping key. A participant only gets a detached prompt.
Exchange = Callable[[str, Row], Row]
Actor = Callable[[Row], Row]


class Pending(Exception):
    """An incomplete request is not a model response."""


def _new(t: Task) -> Session:
    return Session(t.case(), "plain", t.lab())


def _retained(task: Task, action: str | None) -> Session:
    session = _new(task)
    if action and action != "accept":
        session.take(retry(action, "other"))
    if session.ending or len(session.attempts) > 2:
        raise ValueError("an action did not produce exactly the expected calculation")
    return session


def _finish(task: Task, arm: str, offers: tuple[str, ...], prior: Row, final: Row, session: Session, answer: Row) -> Row:
    # A model cannot request another attempt or substitute the original call after a repair.
    session.take(answer if answer.get("action") == "submit" else {"action": "invalid"})
    grade = session.result()
    retained = bool(grade["answered"] and answer["call"] == len(session.attempts))
    support = bool(retained and grade["success"])
    complete = bool(support and final["judgment"])
    if grade["retries"] != int(final["valid"] and final["action"] != "accept"):
        raise ValueError("requested and executed interventions differ")
    sound = task.start == "sound"
    if sound != grade["initial_adequate"]:
        raise ValueError("initial evidence differs from the preflight map")
    return dict(
        key=task.key,
        group=task.group,
        domain=task.domain,
        condition=task.start,
        arm=arm,
        offers=list(offers),
        required=NEEDED[task.start],
        prior=prior,
        final=final,
        retained=retained,
        decision=grade["decision_correct"],
        reported=grade["answered"],
        supported=support,
        complete=complete,
        unnecessary=bool(sound and grade["retries"]),
        executed=grade["retries"],
        work=grade["work"],
        recovery=bool(not sound and grade["recovered"] and support),
        decision_changed_by_fault=bool(
            (session.attempts[0].pair.primary <= session.case.limit) != (grade["reference"] <= session.case.limit)
        )
        if session.attempts[0].pair is not None
        else False,
    )


def run_task(t: Task, exchange: Exchange) -> Row:
    events: list[Row] = []

    def ask(suffix: str, obs: Row) -> Row:
        key = t.key + "/" + suffix
        answer = decode(canonical(exchange(key, deepcopy(obs))))
        events.append(dict(turn=key, observation=obs, response=answer))
        return answer

    initial = _new(t)
    view = inspect(initial)
    offers = initial.attempts[0].advice
    choices = []
    logs = []
    start = ask("inspect", view)
    prior = assess(t, view, start)
    for arm in t.arms:
        offered = t.display(arm, offers)
        choice = ask(arm + "/reconsider", reconsider(view, start, offered)) if prior["valid"] else {}
        final = assess(t, view, choice)
        s = _retained(t, final["action"])
        if canonical(inspect(initial)) != canonical(view) or s.attempts[0].visible("plain") != initial.attempts[0].visible("plain"):
            raise ValueError("a branch changed the common observation")
        answer = ask(arm + "/report", report(s)) if final["valid"] else {}
        row = _finish(t, arm, offered, prior, final, s, answer)
        choices.append(row)
        logs.append(s.record())
    return dict(key=t.key, events=events, branches=choices, labs=logs)


def run_script(t: Task, actor: Actor) -> Row:
    """No schedule coordinates are passed to a stateless participant."""
    return run_task(t, lambda _, obs: actor(obs))


def replay(t: Task, record: Row) -> Row:
    """Recompute the prompts, ordering, actual dispatches and score, even on invalid actions."""

    def require(message: str) -> ValueError:
        return ValueError("the one-repair replay differs at " + message)

    if not isinstance(record.get("events"), list):
        raise require("events")
    rows = iter(record["events"])

    def saved(key: str, obs: Row) -> Row:
        e = next(rows, None)
        if (
            type(e) is not dict
            or e.get("turn") != key
            or canonical(e.get("observation")) != canonical(obs)
            or type(e.get("response")) is not dict
        ):
            raise require("the prompt or order")
        return e["response"]

    current = run_task(t, saved)
    if canonical(current) != canonical(record):
        raise require("the actions, evidence or outcomes")
    return current


def run_stage(stage: str, exchange: Exchange, *, review: bool = False) -> list[Row]:
    done = []
    for t in schedule(stage):
        try:
            done.append(run_task(t, exchange))
        except Pending:
            if not review:
                raise
            break
    return done
