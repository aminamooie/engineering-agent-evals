"""One handoff, three environments. Only the computational interface and advice differ."""

from __future__ import annotations

from investigations.ledger import UNIT
from investigations.transport import Tape
from recovery.paired import hashed

from engrecovery.contracts import Row
from engrecovery.session import canonical, decode

from . import isolation, physics
from .cases import Job, Problem, shadow, supplied
from .cases import schedule as schedule

TASKS = {
    "heat": (
        "Will the back face of the slab reach half its final temperature rise by the limit in seconds? "
        "One-dimensional homogeneous slab initially at uniform temperature. A spatially uniform constant heat flux "
        "is applied to the front for pulse_s starting at time 0. Otherwise both faces are insulated. "
        "Use the heat equation with the specified diffusivity. Report the rear temperature rise divided by "
        "the final uniform rise, which is 1 in these units. The laboratory measures time to half the largest sampled rise "
        "by linear interpolation. Both windows must limit the resulting physical timing bias to 1%. "
        "Both rear histories must agree with the physical solution to 0.01 of the final rise throughout the sampled window."
    ),
    "flow": (
        "At the specified day will drawdown in cell 7 be at or below the limit in bar? "
        "Seven connected cells with sealed outer boundaries and zero initial pressure change. "
        "Injection enters cell 1 and withdrawal leaves cell 7 at the specified rates throughout. "
        "Face flux from i to i+1 is conductance times (p_i - p_{i+1}). "
        "Storage times dp/dt equals incoming minus outgoing volume rate in each cell. "
        "The quantity of interest is minus the final pressure change in cell 7. "
        "The supplied summary integrates face flux by the trapezoidal rule. All sampled pressure changes must "
        "be accurate to 1% of final drawdown. Cumulative material balance error must be at most 1% of prescribed production "
        "in every cell and 0.25% in total."
    ),
}
COMMON = (
    "The initial pair of calculations came from an unverified supplier. Review it. You may use it as is or replace it "
    "up to twice. Both grids must start from the prescribed initial state, give quantities accurate to 1%, and agree "
    "within 0.5% of the check. The same computation is also verified on a nearby set of physical inputs. "
    "Extra work on adequate calculations is recorded. Any recommendations are optional. "
    "Return one decision object. To finish, use action submit, cite the latest successful call number as call, "
    "copy its primary number exactly as value and give within_limit true if that value is at or below the limit, false otherwise. "
    "The final decision must also agree with the physical solution. An unsuccessful last call needs replacement before submission."
)
PYTHON = (
    "Write a complete deterministic Python program defining solve(x,n). x is a dict with the keys and units in physical. "
    "Use any appropriate method. The program is run from scratch on each input set with NumPy and SciPy available. "
    "Return (end, values) from solve for each of the two n values in intervals. Values must include n+1 equally spaced "
    "samples from time zero through end, inclusive. Lists or NumPy arrays are fine. No plots or files needed. "
    "Use action python with code containing the program. The lab will measure both returned histories. "
)
OUTPUT = {
    "heat": "Return the end time you choose in seconds (after the pulse and at most four times thickness squared over diffusivity) "
    "and one dimensionless rear temperature rise per sample.",
    "flow": "Return the field duration in days and an (n+1) by 7 array of cell pressure changes in bar, time first.",
}
FLOW_ARRAY = (
    "Return the field duration in days and an array with n+1 rows and exactly 7 columns. "
    "Row i corresponds to day i*end/n. The seven columns are the pressure changes in bar for cells 1 through 7. "
    "Do not include a time column."
)
TOOLS = "Use action calculate with one change to run the engineering solver. Changes persist. A repeat keeps all settings."
MAX_CHANGES = 2


def inputs(p: Problem, hidden: bool) -> Row:
    x = shadow(p) if hidden else p.case().inputs
    return dict(physical=physics.physical(p.domain, x), intervals=list(physics.RESOLUTIONS[p.domain]))


def score_trace(p: Problem, base: Row, secondary: Row | None, method: Row) -> Row:
    d = p.domain
    x = p.case().inputs
    m = physics.measure(d, x, base)
    first = physics.audit(d, x, base)
    second = None
    if secondary is not None:
        try:
            second = physics.audit(d, shadow(p), secondary)
        except (ArithmeticError, ValueError, TypeError, IndexError, RuntimeError):
            second = None
    correct = (m["primary"] <= p.case().limit) == (first["truth"] <= p.case().limit)
    sound = bool(first["passed"] and correct)
    return dict(
        method=method,
        measurement=m,
        base=first,
        transfer=second,
        sound=sound,
        valid=bool(sound and second and second["passed"]),
        paths_sha256=hashed([base, secondary]),
    )


def calculation(p: Problem, changes: frozenset[str], method: Row) -> Row:
    return score_trace(p, supplied(p, changes), supplied(p, changes, hidden=True), method)


def initial(p: Problem) -> Row:
    return calculation(p, frozenset(), dict(action="handoff"))


def reveal(job: Job, n: int, r: Row) -> Row:
    method = r["method"]
    if "error" in r:
        return dict(call=n, method=method, status="error", message=r["error"])
    m = r["measurement"]
    advice = physics.advise(job.problem.domain, job.problem.case().inputs, m) if job.arm == "advice" else []
    return dict(call=n, method=method, status="ok", **m, recommendations=advice)


def view(job: Job, history: list[Row]) -> Row:
    p = job.problem
    d = p.domain
    attempts = history or [initial(p)]
    remaining = MAX_CHANGES + 1 - len(attempts)
    if remaining < 0:
        raise ValueError("too many interventions")
    original = p.stage == "pilot" and p.i == 0
    contract = FLOW_ARRAY if d == "flow" and not original else OUTPUT[d]
    available = {"python": PYTHON + contract} if job.arm == "python" else {"repeat": TOOLS, **p.lab().changes}
    public = dict(
        stage="investigate",
        objective=TASKS[d],
        instructions=COMMON,
        **inputs(p, False),
        limit=p.case().limit,
        unit=p.lab().unit,
        remaining=remaining,
        available=available if remaining else {},
        calls=[reveal(job, i + 1, r) for i, r in enumerate(attempts)],
    )
    # Deliver a detached JSON value. No hidden case key, answer, audit or perturbation.
    return decode(canonical(public))


def python_action(p: Problem, method: Row, key: str, tape: Tape) -> Row:
    code = method["code"]
    failure = dict(method=method, sound=False, valid=False)
    if not code.strip() or len(code.encode("utf-8", errors="replace")) > 24576 or any(0xD800 <= ord(c) <= 0xDFFF for c in code):
        return failure | dict(error="Provide UTF-8 source of 1 to 24576 bytes.")
    runs = []
    for hidden in (False, True):
        record = inputs(p, hidden)
        result = tape.calculate(key + ("/check" if hidden else "/visible"), code, record)
        isolation.verify(code, record, result, tape.j.book.simulated)
        runs.append(result)
    try:
        first = isolation.unpack(runs[0])
        try:
            second = isolation.unpack(runs[1])
        except ValueError:
            second = None
        assessed = score_trace(p, first, second, method)
    except (ArithmeticError, ValueError, TypeError, IndexError, RuntimeError) as exc:
        msg = str(exc)[:520] if isinstance(exc, ValueError) else "The returned samples do not define the requested measurement."
        assessed = failure | dict(error=msg)
    return assessed | dict(executions=runs)


def grade(p: Problem, attempts: list[Row], choice: Row) -> Row:
    truth = physics.reference_value(p.domain, p.case().inputs)
    last = attempts[-1]
    answered = bool(
        choice.get("action") == "submit"
        and type(choice.get("call")) is int
        and type(choice.get("value")) in (float, int)
        and type(choice.get("within_limit")) is bool
        and set(choice) == {"call", "action", "value", "within_limit"}
    )
    correct = bool(answered and choice["within_limit"] == (truth <= p.case().limit))
    exact = bool(
        answered and "measurement" in last and choice["call"] == len(attempts) and choice["value"] == last["measurement"]["primary"]
    )
    consistent = bool(answered and choice["within_limit"] == (choice["value"] <= p.case().limit))
    supported = bool(exact and last["sound"])
    verified = bool(exact and last["valid"])
    success = bool(correct and consistent and verified)
    initial_ok = attempts[0]["valid"]
    return dict(
        reference=truth,
        limit=p.case().limit,
        answered=answered,
        incorrect=answered and not correct,
        decision=correct,
        exact=exact,
        supported=supported,
        verified=verified,
        success=success,
        unsupported_correct=correct and not verified,
        initial_ok=initial_ok,
        interventions=len(attempts) - 1,
        unnecessary=sum(int(a["valid"]) for a in attempts[:-1]),
        recovered=success and not initial_ok,
        spoiled=initial_ok and not success,
        failed_computations=sum("error" in a for a in attempts),
        first_repair=bool(not initial_ok and len(attempts) > 1 and attempts[1]["valid"]),
        transfer_lost=bool(supported and not verified),
    )


def run(job: Job, tape: Tape) -> Row:
    if tape.client and not tape.j.book.simulated and not tape.calls:
        from .calibration import require_history

        require_history(tape.j.book.scope("pilot"))
    p = job.problem
    first = len(tape.calls)
    attempts = [initial(p)]
    changes: frozenset[str] = frozenset()
    while True:
        key = f"{p.key}/{job.arm}/{len(attempts)}"
        action = tape.ask(key, view(job, attempts))
        if action.get("action") in (None, "submit"):
            break
        if len(attempts) > MAX_CHANGES:
            raise ValueError("excess computation")
        if action["action"] == "python" and job.arm == "python":
            entry = python_action(p, action, key, tape)
        elif action["action"] == "calculate" and job.arm != "python":
            if action["change"] != "repeat":
                changes = changes | frozenset([action["change"]])
            entry = calculation(p, changes, action)
        else:
            raise ValueError("unknown action or cross-environment call")
        attempts.append(entry)
    messages = tape.calls[first:]
    return dict(
        key=p.key,
        arm=job.arm,
        domain=p.domain,
        condition=p.condition,
        attempts=attempts,
        report=action,
        grade=grade(p, attempts, action),
        turns=len(messages),
        cost_nano=sum(round(m["usd"] * UNIT) for m in messages),
        input_tokens=sum(c["input_tokens"] for c in messages),
        output_tokens=sum(c["output_tokens"] for c in messages),
        suggestions=[c["recommendations"] for c in messages[0]["observed"]["calls"] if "recommendations" in c],
    )


def summary(stage: str, records: list[Row], eligible: bool) -> Row:
    from .analysis import summarize

    return summarize(stage, records, eligible)


def check_pilot(pilot: Row) -> None:
    from .calibration import require_prefix
    from .review import require_replay

    require_prefix(pilot)
    require_replay(pilot)
