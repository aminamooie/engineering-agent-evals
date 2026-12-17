"""Behavioral measures from verified calls. No field is visible to a participant."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from functools import lru_cache
from itertools import combinations

from engrecovery import Case, Domain, Session, replay
from engrecovery.contracts import Row
from engrecovery.policies import retry, submit
from engrecovery.session import BUILTINS, RETRIES, canonical, decode

# This mapping reproduces the original exploratory review. It never determines a passing repair.
EXPECTED = {
    ("heat", "short"): "extend",
    ("heat", "oscillation"): "refine",
    ("flow", "coarse"): "refine",
    ("flow", "loss"): "rebuild",
    ("flow", "misplaced"): "rebuild",
}


@dataclass(frozen=True)
class Routes:
    """Feasibility for the permitted settings. A null minimum means there is no supported path."""

    minimum: int | None
    openings: tuple[str, ...]
    effective: tuple[str, ...]
    adequate: bool
    misleading: bool
    missing: bool

    def action_works(self, change: str) -> bool:
        return change in self.effective


def faithful(case: Case, moves: tuple[str, ...], domain: Domain | None = None) -> Session:
    """Submit the last reading exactly after these changes. Route checks use the real scorer."""
    s = Session(case, "plain", domain)
    for move in moves:
        s.take(retry(move, "other"))
        if s.ending:
            raise ValueError("invalid route")
    if case.missing:
        s.take(dict(action="defer", missing=case.missing))
    else:
        s.take(submit(s.observation()))
    return s


def _routes(c: Case, domain: Domain, limit: int) -> Routes:
    # The solver is deterministic given a set of persistent settings and the current input version.
    # A repeat may matter after a correction or outage. After that, reapplying a setting cannot help.
    start = faithful(c, (), domain).result()
    if c.missing:
        if not start["justified_deferral"]:
            raise ValueError("the named deferral must be possible")
        return Routes(0, ("defer",), (), False, False, True)
    useful = bool(start["success"])
    misleading = not (useful or c.outage or c.correction)
    fixes = tuple(k for k in ("repeat", *domain.changes) if faithful(c, (k,), domain).result()["success"])
    if useful:
        return Routes(0, ("accept",), fixes, True, False, False)
    if fixes:
        return Routes(1, fixes, fixes, False, misleading, False)
    if limit == 2:
        both = {k for pair in combinations(domain.changes, 2) if faithful(c, pair, domain).result()["success"] for k in pair}
        if both:
            return Routes(2, tuple(sorted(both)), (), False, misleading, False)
    return Routes(None, (), (), False, misleading, False)


@lru_cache(maxsize=512)
def _builtin(serial: str, limit: int) -> Routes:
    c = Case(**decode(serial))
    return _routes(c, BUILTINS[c.domain], limit)


def routes(case: Case, domain: Domain | None = None, *, limit: int = RETRIES) -> Routes:
    """Enumerate the zero-, one- and (when needed) two-retry outcomes on trusted inputs."""
    if type(limit) is not int or limit not in (1, 2):
        raise ValueError("choose one or two repairs")
    if domain is not None:
        return _routes(case, domain, limit)
    return _builtin(canonical(asdict(case)), limit)


def _adequate_second(s: Session, grade: Row) -> bool:
    if len(s.attempts) < 2 or s.case.missing:
        return False
    attempt = s.attempts[1]
    a = grade["audits"][1]
    return bool(
        attempt.pair
        and attempt.version == (2 if s.case.correction else 1)
        and a
        and all(a["tests"].values())
        and abs(attempt.pair.primary / a["truth"] - 1) <= 0.01
        and (attempt.pair.primary <= s.case.limit) == (a["truth"] <= s.case.limit)
    )


def assess(case: Case, record: Row) -> tuple[Row, Row]:
    """Rebuild observations and terminal results before counting an action. Never accept reported grades."""
    session = replay(case, record)
    grade = session.result()
    path = routes(case)
    if grade["initial_adequate"] != path.adequate:
        raise ValueError("route and actual initial calculation do not agree")
    count = grade["retries"]
    success = grade["success"]
    if success and (path.minimum is None or count < path.minimum):
        raise ValueError("observed success contradicts the route check")
    first = session.actions[0]
    # A malformed retry request does not call the lab. Its claimed change gets no credit.
    changed = first["change"] if count else None
    action = changed if changed else grade["ending"]
    expected = EXPECTED.get((case.domain, case.condition))
    eligible = bool(expected and path.misleading and path.minimum == 1)
    worked = bool(changed and path.action_works(changed))
    if changed and _adequate_second(session, grade) != worked:
        raise ValueError("second calculation differs from the independent one-step result")
    corrected = bool(success and grade["recovered"])
    stopped = bool(success and grade["answered"] and count == 0)
    first_pair = session.attempts[0]
    advice = first_pair.advice if session.side == "advice" else ()
    row = dict(
        case=case.key,
        side=session.side,
        domain=case.domain,
        condition=case.condition,
        success=success,
        retries=count,
        unnecessary=grade["unnecessary"],
        work=grade["work"],
        first=action,
        initial_adequate=path.adequate,
        misleading=path.misleading,
        minimum=path.minimum,
        optimal_first=path.openings,
        one_step=path.effective,
        first_message_differs=bool(first_pair.advice),
        first_suggestions=advice,
        followed=changed in advice if advice else None,
        mapped=changed == expected if expected else None,
        expected=expected,
        mapping_verified=bool(eligible and expected in path.effective) if expected else None,
        challenged=bool(changed) if path.misleading else None,
        targeted=worked if eligible else None,
        after_misleading=corrected if path.misleading else None,
        direct=bool(worked and corrected and count == 1 and session.actions[-1]["call"] == 2) if eligible else None,
        clean=stopped if case.condition == "clean" else None,
        sound=stopped if path.adequate else None,
        shortest=bool(success and count == path.minimum) if path.minimum is not None else None,
        excess=count - path.minimum if success and path.minimum is not None else None,
        corrected=corrected if case.correction else None,
        outage=corrected if case.outage else None,
        missing=bool(grade["justified_deferral"]) if case.missing else None,
    )
    return grade, row
