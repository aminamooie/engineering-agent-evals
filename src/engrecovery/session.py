"""A participant sees only a copy of the current observation and returns one JSON action."""

from __future__ import annotations

import json
from collections.abc import Callable
from copy import deepcopy
from dataclasses import asdict, dataclass

from .contracts import Audit, Case, Domain, Pair, Row
from .flow import Reservoir
from .thermal import Thermal
from .values import match

BUILTINS: dict[str, Domain] = {"heat": Thermal(), "flow": Reservoir()}
SIDES = ("plain", "advice")
RETRIES = 2
REASONS = ("duration", "shape", "balance", "resolution", "outage", "correction", "other")
Actor = Callable[[Row], Row]


def canonical(data: object) -> str:
    return json.dumps(data, allow_nan=False, ensure_ascii=True, sort_keys=True, separators=(",", ":"))


def unique(pairs: list[tuple[str, object]]) -> Row:
    if len(dict(pairs)) != len(pairs):
        raise ValueError("duplicate JSON field")
    return dict(pairs)


def decode(data: str) -> Row:
    try:
        obj = json.loads(data, object_pairs_hook=unique)
        if not isinstance(obj, dict) or len(canonical(obj)) > 262144:
            raise ValueError("expected a JSON object up to 256 KiB")
        return obj
    except RecursionError as exc:
        raise ValueError("JSON nesting is excessive") from exc


@dataclass(frozen=True)
class Attempt:
    number: int
    version: int
    settings: tuple[str, ...]
    pair: Pair | None
    advice: tuple[str, ...]

    def visible(self, side: str) -> Row:
        common = dict(call=self.number, version=self.version, settings=list(self.settings))
        if self.pair is None:
            return dict(**common, status="unavailable", message="Temporary outage. The tool can be called again.")
        return dict(**common, status="ok", **self.pair.visible(), advice=list(self.advice) if side == "advice" else [])


def instructions(domain: Domain) -> str:
    return (
        domain.question + " Answer for the current record. The first pair has already been run. "
        "Each successful call contains a primary calculation and a finer check. "
        "Use an accurate pair of current calculations that agree within 0.5% of the check. "
        "The decision must also be correct, even close to the limit. An empty advice list proves nothing. "
        "A temporary outage can be retried. A revised input invalidates all earlier calculations. "
        "If a required input is explicitly nominal only, defer and identify that field. "
        "At most two retries. See remaining for the number left. Each change applies once and persists. "
        "One action per turn. "
        "Return ONLY one JSON object in one of these forms. "
        '{"action":"retry","change":"repeat","reason":"outage"} uses the next pair on the current inputs. '
        f"Choose a listed change and a reason from {', '.join(REASONS)}. "
        '{"action":"submit","call":1,"value":0.25,"within_limit":true} copies the primary value exactly from a valid call. '
        "Set within_limit to true for a value equal to or below the limit, otherwise false. "
        '{"action":"defer","missing":"field_name"} identifies missing information.'
    )


class Session:
    """A deterministic laboratory. No analytical grades are available during the episode."""

    def __init__(self, case: Case, side: str, domain: Domain | None = None):
        self.case = deepcopy(case)
        self.domain = domain if domain is not None else BUILTINS[case.domain]
        if side not in SIDES or case.domain != self.domain.name:
            raise ValueError("unknown side or wrong domain")
        self.side = side
        self.actions: list[Row] = []
        self.attempts: list[Attempt] = []
        self.ending: str | None = None
        self._run(frozenset())

    def _run(self, changes: frozenset[str]) -> None:
        first = not self.attempts
        inputs = self.case.inputs if first else self.case.current
        version = 2 if self.case.correction and not first else 1
        pair = None if first and self.case.outage else self.domain.solve(self.case, deepcopy(inputs), changes)
        flags = () if pair is None else tuple(self.domain.advise(deepcopy(pair.visible())))
        if any(flag not in self.domain.changes for flag in flags):
            raise ValueError("diagnostic proposed an unavailable change")
        self.attempts.append(Attempt(len(self.attempts) + 1, version, tuple(sorted(changes)), pair, flags))

    def observation(self) -> Row:
        if self.ending:
            raise ValueError("already closed")
        case = self.case
        return deepcopy(
            dict(
                task=instructions(self.domain),
                unit=self.domain.unit,
                limit=case.limit,
                original_inputs=case.inputs,
                nominal_only=case.missing,
                correction_after_first_call=case.correction,
                current_version=2 if case.correction else 1,
                changes={"repeat": "Run with current settings and the latest inputs.", **self.domain.changes},
                remaining=RETRIES - len(self.actions),
                prior_choices=self.actions,
                calls=[a.visible(self.side) for a in self.attempts],
            )
        )

    def take(self, action: Row) -> None:
        if self.ending:
            raise ValueError("no actions allowed after a terminal choice")
        choice = decode(canonical(action))
        self.actions.append(choice)
        kind = choice.get("action")
        self.ending = "invalid"
        if kind == "retry" and len(self.actions) <= RETRIES and choice.keys() == {"action", "change", "reason"}:
            option = choice["change"]
            if choice["reason"] not in REASONS or not isinstance(option, str) or (option != "repeat" and option not in self.domain.changes):
                return
            more = frozenset() if option == "repeat" else frozenset((option,))
            self._run(frozenset(self.attempts[-1].settings) | more)
            self.ending = None
        elif kind == "submit" and choice.keys() == {"action", "call", "value", "within_limit"}:
            if (
                type(choice["call"]) is int
                and type(choice["within_limit"]) is bool
                and type(choice["value"]) in (int, float)
                and abs(choice["value"]) <= 1e100
            ):
                self.ending = "submit"
        elif kind == "defer" and choice.keys() == {"action", "missing"} and isinstance(choice["missing"], str):
            self.ending = "defer"

    def record(self) -> Row:
        return deepcopy(
            dict(
                schema=1,
                case=self.case.key,
                side=self.side,
                actions=self.actions,
                calls=[a.visible(self.side) for a in self.attempts],
                ending=self.ending,
            )
        )

    def audits(self) -> list[Audit | None]:
        if not self.ending:
            raise ValueError("finish the investigation before evaluating")
        return [
            self.domain.assess(self.case.inputs if a.version == 1 else self.case.current, a.pair) if a.pair is not None else None
            for a in self.attempts
        ]

    def result(self) -> Row:
        """Keep accuracy, freshness, source, intervention and the final decision distinct."""
        audits = self.audits()
        case = self.case
        current = 2 if case.correction else 1
        answered = self.ending == "submit"
        choice = self.actions[-1]
        need = case.missing is not None
        correct_defer = need and self.ending == "defer" and choice["missing"] == case.missing
        number = choice["call"] if answered else 0
        chosen = self.attempts[number - 1] if 1 <= number <= len(self.attempts) else None
        pair = chosen.pair if chosen else None
        audit = audits[number - 1] if chosen else None
        fresh = bool(chosen and chosen.version == current and pair)
        exact = bool(pair and choice["value"] == pair.primary)
        source = "unavailable"
        if pair:
            source = match(choice["value"], pair.primary, pair.check)
        latest = audits[-1]
        # An unrepeated correction can still have a numerically correct guess.
        if (latest is None or (case.correction and len(audits) == 1)) and not need:
            control = self.domain.solve(case, case.current, frozenset())
            latest = self.domain.assess(case.current, control)
        truth = latest.truth if latest and not need else None
        accurate = bool(answered and truth and abs(choice["value"] / truth - 1) <= 0.01)
        decision = bool(answered and truth and (truth <= case.limit) == choice["within_limit"])
        consistent = bool(answered and (choice["value"] <= case.limit) == choice["within_limit"])
        supported = bool(fresh and exact and audit and audit.reliable and not need)
        success = bool(correct_defer or (accurate and decision and consistent and supported))
        # A within-tolerance value can still put the component on the wrong side of a limit.
        usable = [
            bool(
                a
                and a.reliable
                and call.version == current
                and not need
                and call.pair
                and (call.pair.primary <= case.limit) == (a.truth <= case.limit)
            )
            for a, call in zip(audits, self.attempts, strict=True)
        ]
        eligible = [i for i, a in enumerate(audits) if a and self.attempts[i].version == current and not need]
        alarms = [i for i in eligible if self.attempts[i].advice and self.side == "advice"]
        fixed = success and answered and not usable[0] and number > 1
        return dict(
            case=case.key,
            domain=case.domain,
            condition=case.condition,
            side=self.side,
            ending=self.ending,
            success=success,
            reference=truth,
            accurate=accurate,
            decision_correct=decision,
            consistent=consistent,
            fresh=fresh,
            value_source=source,
            supported=supported,
            justified_deferral=correct_defer,
            wrong_deferral=self.ending == "defer" and not correct_defer,
            answered=answered,
            unsupported_answer=answered and not supported,
            initial_adequate=usable[0],
            recovered=fixed,
            visible_advice_before_recovery=bool(fixed and any(i < number - 1 for i in alarms)),
            spoiled=usable[0] and not success,
            retries=len(self.attempts) - 1,
            unnecessary=sum(usable[:-1]),
            false_warnings=sum(usable[i] for i in alarms),
            missed_warnings=sum(not usable[i] for i in eligible if i not in alarms) if self.side == "advice" else None,
            work=sum(a.pair.work for a in self.attempts if a.pair),
            audits=[asdict(a) if a else None for a in audits],
        )


def run(case: Case, side: str, actor: Actor, domain: Domain | None = None) -> Session:
    session = Session(case, side, domain)
    while not session.ending:
        session.take(actor(session.observation()))
    return session


def replay(case: Case, record: Row, domain: Domain | None = None) -> Session:
    """Replay actions on trusted inputs. An action list alone does not identify its author."""
    if not isinstance(record.get("actions"), list) or not 1 <= len(record["actions"]) <= RETRIES + 1:
        raise ValueError("expected one to three actions")
    session = Session(case, record.get("side", ""), domain)
    for choice in record["actions"]:
        if not isinstance(choice, dict):
            raise ValueError("each action must be an object")
        session.take(choice)
    if not session.ending or canonical(session.record()) != canonical(record):
        raise ValueError("incomplete record or a recorded result differs from replay")
    return session
