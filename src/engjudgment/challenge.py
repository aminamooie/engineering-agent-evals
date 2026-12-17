"""A two-turn exercise. Record the symptom and the intervention before revealing their consequences."""

from __future__ import annotations

from copy import deepcopy
from hashlib import sha256

from engrecovery import Session
from engrecovery.contracts import Row
from engrecovery.policies import retry
from engrecovery.session import Actor, canonical, decode

from .findings import FINDINGS, measured, selectors, supports
from .systems import Problem


def stamp(item: object) -> str:
    return sha256(canonical(item).encode()).hexdigest()


def initial_prompt(session: Session) -> Row:
    if len(session.attempts) != 1 or session.actions:
        raise ValueError("expected the initial call")
    lab = session.domain
    guide = (
        "A smooth record ending below 0.99 of full rise suggests a short window. "
        "A fall >0.005 on either grid signals oscillation and can make the endpoint misleading."
        if lab.name == "heat"
        else "Check that each unwarranted withdrawal is at most 0.25% of production. Cite the specific nonproducing cell. "
        "A withdrawal gives a negative residual (storage change minus net expected inflow, divided by total withdrawal)."
    )
    task = (
        f"{lab.question} Use both resolutions. Require agreement within 0.5% of the finer value. {guide} "
        "The first calculation has already run. You may make one change or accept it. "
        "Choose one finding, one reading and one action now. Use 'none' for no suspect reading. "
        "An empty list of suggestions does not guarantee accuracy. Return only a JSON object with keys finding, reading and action. "
        "You will then decide using the retained primary reading."
    )
    return deepcopy(
        dict(
            stage="inspect",
            task=task,
            remaining=1,
            unit=lab.unit,
            limit=session.case.limit,
            original_inputs=session.case.inputs,
            calls=[session.attempts[0].visible(session.side)],
            findings=FINDINGS[lab.name],
            readings=selectors(lab.name),
            actions={"accept": "Keep the original calculation.", **lab.changes},
        )
    )


def valid(first: Row, choice: Row) -> bool:
    keys = {"action": "actions", "reading": "readings", "finding": "findings"}
    return choice.keys() == keys.keys() and all(isinstance(choice[k], str) and choice[k] in first[menu] for k, menu in keys.items())


def report_prompt(session: Session) -> Row:
    last = session.attempts[-1].visible(session.side)
    return deepcopy(
        dict(
            stage="report",
            remaining=0,
            task=(
                "Submit the retained primary value and decide if it is at or below the stated limit. No more changes. "
                'Return one JSON object with action "submit", integer call, numeric value and Boolean within_limit.'
            ),
            unit=session.domain.unit,
            limit=session.case.limit,
            calls=[last],
        )
    )


def trial(problem: Problem, side: str, actor: Actor) -> Row:
    """The participant sees detached observations. Never ask for a diagnosis after a new call."""
    return _play(problem, side, actor)[0]


def _play(problem: Problem, side: str, actor: Actor) -> tuple[Row, Session]:
    lab = problem.lab()
    s = Session(problem.case(), side, lab)
    first = initial_prompt(s)
    choice = decode(canonical(actor(deepcopy(first))))
    ok = valid(first, choice)
    value = measured(problem.domain, first["calls"][0])[choice["reading"]] if ok else None
    # Bind the pointer to the exact original observation before dispatching the action.
    start = dict(observation=stamp(first), choice=choice, accepted=ok, reading_value=value)
    digest = stamp(start)
    report = None
    if ok:
        if choice["action"] != "accept":
            s.take(retry(choice["action"], "other"))
        report = decode(canonical(actor(report_prompt(s))))
    # The inherited lab allows two changes. This wrapper never dispatches a second change.
    s.take(report if report is not None and report.get("action") == "submit" else {"action": "invalid"})
    return dict(schema="one-repair/1", first=start, first_sha256=digest, report=report, lab=s.record()), s


def restore(problem: Problem, side: str, log: Row) -> Session:
    """Rerun the actions on trusted inputs, including the selected measurement. Do not accept reported grades."""
    if type(log.get("first")) is not dict or type(log["first"].get("choice")) is not dict:
        raise ValueError("missing the initial decision")
    first = log["first"]["choice"]
    report = log.get("report")
    if report is not None and type(report) is not dict:
        raise ValueError("invalid final response")

    def recorded(obs: Row) -> Row:
        if obs["stage"] == "inspect":
            return first
        if report is None:
            raise ValueError("missing the final response")
        return report

    rebuilt, s = _play(problem, side, recorded)
    if canonical(rebuilt) != canonical(log):
        raise ValueError("the one-repair record differs from replay")
    return s


def score(problem: Problem, side: str, log: Row) -> Row:
    """Keep the decision, actual evidence, intervention, diagnosis and complete sequence distinct."""
    s = restore(problem, side, log)
    grade = s.result()
    route = problem.possibilities()
    start = log["first"]
    first = log["lab"]["calls"][0]
    choice = start["choice"]
    ok = start["accepted"]
    action = choice["action"] if ok else "invalid"
    retained = bool(grade["answered"] and log["report"]["call"] == len(s.attempts))
    supported = retained and grade["success"]
    # A correct action alone is not a supported diagnosis. Both are tested before the final answer counts.
    best = bool(ok and action in route.openings)
    diagnosis = bool(ok and supports(problem.domain, first, choice, route.adequate))
    recognized = bool(ok and choice["finding"] not in ("sound", "unsure"))
    changed = grade["retries"] == 1
    if changed != (ok and action != "accept") or grade["retries"] > 1:
        raise ValueError("a dispatched correction must obtain exactly one additional calculation")
    complete = bool(supported and best and diagnosis)
    return dict(
        key=problem.key,
        domain=problem.domain,
        group=problem.group,
        condition=problem.condition,
        side=side,
        first=action,
        reason=choice.get("finding") if ok else "invalid",
        reading=choice.get("reading") if ok else None,
        measured=start["reading_value"],
        suggestions=first["advice"],
        minimum=route.minimum,
        available=route.openings,
        misleading=route.misleading,
        checked=changed if route.misleading else None,
        flagged=recognized if route.misleading else None,
        false_alarm=recognized if route.adequate else None,
        recognized_symptom=diagnosis if route.misleading else None,
        best=best,
        diagnosis=diagnosis,
        retained=retained,
        decision=grade["decision_correct"],
        supported=supported,
        corrected=bool(changed and supported) if route.misleading else None,
        clean=bool(not changed and supported) if route.adequate else None,
        retries=grade["retries"],
        work=grade["work"],
        complete=complete,
    )
