"""Common evidence and limits, two replacement interfaces, one optional revised diagnostic."""

from __future__ import annotations

from functools import lru_cache

from diagnostics import convergence, plateau
from environments import independent, isolation, physics
from environments.experiment import FLOW_ARRAY, OUTPUT, PYTHON, TASKS, TOOLS
from investigations.ledger import UNIT
from recovery.paired import hashed
from triage.session import RULES

from engrecovery.contracts import Row
from engrecovery.session import canonical, decode

from .design import Session, System, run_solver, systems
from .timing import TimedTape

GUIDANCE = (
    " Recommendations, when present, are optional priorities for a single replacement. "
    "Refine means improve numerical resolution, rebuild means restore specified well rates and locations, "
    "extend means use a longer observation window. An empty list does not certify adequacy. "
    "Use the actions in available. A complete replacement program counts as one intervention. "
    "A failed replacement consumes the intervention and ends the investigation."
)
HEAT_NOTE = " The extra half_plateau reading is the first crossing of the fixed level 0.5 on that same trace, in seconds."


def visible(c: System, p: Row) -> Row:
    m = physics.measure(c.domain, c.x, p)
    if c.domain == "heat":
        peaks = plateau.measure(p)
        for role in physics.LEVELS:
            m["readings"][role]["half_plateau"] = peaks["readings"][role]["half_plateau"]
    return m


@lru_cache(maxsize=48)
def inherited(key: str) -> tuple[Row, Row]:
    c = next(c for s in ("pilot", "main") for c in systems(s) if c.key == key)
    data = run_solver(c, "keep", False)
    return data, visible(c, data)


def recommendations(c: System, data: Row, m: Row) -> list[str]:
    hint = plateau.review(data) if c.domain == "heat" else convergence.diagnose(c.inputs(False)["physical"], m)
    return list(hint.actions)


def observation(job: Session, call1: Row, advice: list[str], second: Row | None = None) -> Row:
    c = job.system
    d = c.domain
    program = PYTHON + (FLOW_ARRAY if d == "flow" else OUTPUT["heat"])
    menu = {"python": program} if job.arm.startswith("python") else {"repeat": TOOLS, **c.choices}
    calls = [dict(call=1, method=dict(action="handoff"), status="ok", **call1, recommendations=advice)]
    if second is not None:
        calls.append(dict(call=2, method=second["method"], status="ok", **second["measurement"], recommendations=[]))
    return decode(
        canonical(
            dict(
                stage="investigate",
                objective=TASKS[d] + (HEAT_NOTE if d == "heat" else ""),
                instructions=RULES + GUIDANCE,
                **c.inputs(False),
                limit=c.limit,
                unit="s" if d == "heat" else "bar",
                remaining=2 - len(calls),
                available=menu if len(calls) == 1 else {},
                calls=calls,
            )
        )
    )


def usable(code: str) -> bool:
    return bool(code.strip()) and not any(0xD800 <= ord(ch) <= 0xDFFF for ch in code) and len(code.encode()) <= 24576


def replace(job: Session, action: Row, tape: TimedTape, hidden: bool) -> tuple[Row | None, str]:
    c = job.system
    role = "check" if hidden else "visible"
    tape.prefix = "check_" if hidden else ""
    if action["action"] == "calculate":
        if job.arm.startswith("python") or action["change"] not in (*c.choices, "repeat"):
            raise ValueError("unavailable intervention")
        with tape.t.lap(tape.prefix + "specialist"):
            return run_solver(c, action["change"], hidden), ""
    if action["action"] != "python" or not job.arm.startswith("python"):
        raise ValueError("unavailable programming action")
    program = action["code"]
    if not usable(program):
        return None, "source length or encoding"
    x = c.inputs(hidden)
    r = tape.calculate(job.key + "/" + role, program, x)
    isolation.verify(program, x, r, tape.j.book.simulated)
    try:
        data = isolation.unpack(r)
        physics.measure(c.domain, c.other if hidden else c.x, data)
        if c.domain == "heat":
            plateau.measure(data)
    except (ValueError, TypeError, KeyError, ArithmeticError, RuntimeError, IndexError):
        p = r["process"]
        return None, ("timeout" if p["timed_out"] else "program failed" if p["exit_code"] else "invalid grids")
    return data, ""


def verify_paths(c: System, primary: Row | None, hidden: Row | None) -> Row:
    audits: Row = {}
    for role, x, p in (("visible", c.x, primary), ("hidden", c.other, hidden)):
        if p is None:
            audits[role] = dict(passed=False, missing=True)
            continue
        metrics = physics.measure(c.domain, x, p)
        a = physics.audit(c.domain, x, p)
        dev = independent.compare(c.domain, x, p, a, metrics)
        audits[role] = dict(**a, deviation=dev, digest=hashed(p), primary=metrics["primary"], check=metrics["check"])
    return audits


def grade(c: System, initial: Row, last: Row, report: Row, changed: bool) -> Row:
    truth = initial["visible"]["truth"]
    answered = bool(
        set(report) == {"action", "call", "value", "within_limit"}
        and report.get("action") == "submit"
        and type(report["call"]) is int
        and type(report["value"]) in (int, float)
        and type(report["within_limit"]) is bool
    )
    right = answered and report["within_limit"] == (truth <= c.limit)
    coherent = answered and report["within_limit"] == (report["value"] <= c.limit)
    exact = answered and report["call"] == 1 + int(changed) and report["value"] == last["visible"].get("primary")
    physical = bool(last["visible"]["passed"] and last["hidden"]["passed"])
    initial_ok = bool(initial["visible"]["passed"] and initial["hidden"]["passed"])
    unnecessary = initial_ok and changed
    supported = right and coherent and exact and physical
    return dict(
        complete=supported and not unnecessary,
        supported=supported,
        correct=right,
        incorrect=answered and not right,
        answered=answered,
        exact=exact,
        consistent=coherent,
        physical=physical,
        initial_ok=initial_ok,
        changed=changed,
        extra=unnecessary,
        recovered=not initial_ok and supported,
        first_repair=not initial_ok and physical and changed,
        transfer_lost=last["visible"]["passed"] and not last["hidden"]["passed"],
        unsupported_correct=right and not supported,
    )


def conduct(job: Session, tape: TimedTape) -> Row:
    c = job.system
    inherited_path, m = inherited(c.key)
    advice = job.arm.endswith("_advice")
    offset = len(tape.calls)
    timer = tape.begin()
    hints = []
    if advice:
        with timer.lap("diagnostic"):
            hints = recommendations(c, inherited_path, m)
    first = tape.ask(job.key + "/1", observation(job, m, hints))
    choice = first.get("action", "invalid")
    changed = choice in ("python", "calculate")
    front, back = None, None
    f_error, b_error = "", ""
    if changed:
        front, f_error = replace(job, first, tape, False)
        if front is not None:
            second = dict(method=first, measurement=visible(c, front))
            final = tape.ask(job.key + "/2", observation(job, m, hints, second))
        else:
            final = {}
    else:
        final = first
    timer.delivered()
    if changed:
        back, b_error = replace(job, first, tape, True)
    initial = verify_paths(c, inherited_path, run_solver(c, "keep", True))
    last = verify_paths(c, front, back) if changed else initial
    messages = tape.calls[offset:]
    result = dict(
        session=job.key,
        case=c.key,
        stratum=c.stratum,
        domain=c.domain,
        index=c.index,
        slot=job.slot,
        repeat=job.repeat,
        arm=job.arm,
        advice=advice,
        offered=hints,
        limit=c.limit,
        first=first,
        choice=choice,
        executed=bool(choice == "python" and usable(first["code"])),
        final=final,
        turns=len(messages),
        errors=[f_error, b_error],
        formats=[r["format"] for r in messages],
        cost_nano=sum(round(r["usd"] * UNIT) for r in messages),
        inputs=sum(r["input_tokens"] for r in messages),
        outputs=sum(r["output_tokens"] for r in messages),
        initial=initial,
        last=last,
        grade=grade(c, initial, last, final, changed),
    )
    result["timing"] = tape.close_session(job.key, result)
    return result
