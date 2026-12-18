"""Keep the original laboratories, scoring, treatments, and untouched main samples."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable
from dataclasses import asdict, replace

from recovery import paired as old
from study1b import analysis, binding, cases, engine, independent, preflight

from engjudgment import comparison, diagnostic
from engrecovery import Case, Session, schedule
from engrecovery.cases import digest, make
from engrecovery.contracts import Row
from engrecovery.session import canonical
from engrecovery.thermal import scale_of

from .wire import request

Ask = Callable[[str, Row], Row]


class Pilot(cases.Task):
    """A different slab and reservoir. The assigned limit stays fixed across the three versions."""

    @property
    def group(self) -> str:
        return "judgment-structured-v2-pilot-" + self.domain

    def case(self) -> Case:
        base = super().case()
        # Put the slab on the low side and the reservoir on the high side. For flow, choose the
        # limit halfway between the intended and diverted drawdowns, fixed before any response.
        if self.domain == "heat":
            return replace(base, limit=scale_of(base.inputs) * 0.148)
        original = make(self.group, "flow", "clean")
        actual = self.lab().solve(original, original.inputs, frozenset()).primary
        diverted = self.lab().solve(replace(original, condition="misplaced"), original.inputs, frozenset()).primary
        return replace(base, limit=round((actual + diverted) / 2, 8))


def a_plan(stage: str) -> list[tuple[Case, str]]:
    if stage == "main":
        return schedule(stage)
    if stage != "pilot":
        raise ValueError("unknown stage")
    return [(make("structured-v2-" + c.key, c.domain, c.condition), side) for c, side in schedule("pilot")]


def b_plan(stage: str) -> list[cases.Task]:
    if stage == "main":
        return cases.schedule("main")
    if stage != "pilot":
        raise ValueError("unknown stage")
    plan = [Pilot("pilot", d, 0, start) for d, starts in cases.STARTS.items() for start in starts]
    return sorted(plan, key=lambda t: digest("order/" + t.key))


def inventory(which: str, stage: str) -> list[Row]:
    if which == "1a":
        return [dict(case=asdict(c), arm=a) for c, a in a_plan(stage)]
    if which != "1b":
        raise ValueError("unknown paired study")
    return [t.spec() for t in b_plan(stage)]


def run_a(c: Case, side: str, ask: Ask) -> Row:
    s = Session(c, side)
    while not s.ending:
        n = len(s.actions) + 1
        s.take(ask(f"{c.key}/{side}/{n}", s.observation()))
    record = s.record()
    grade, measures = diagnostic.assess(c, record)
    if grade != s.result():
        raise ValueError("replay grade changed")
    return dict(key=c.key, arm=side, log=record, grade=grade, behavior=measures)


def run_b(t: cases.Task, ask: Ask) -> Row:
    result = engine.run_task(t, ask)
    # Check the retained calculation and the scoring against the independent table on the main set.
    if t.stage == "pilot" and canonical(engine.replay(t, result)) != canonical(result):
        raise ValueError("diagnostic replay differs")
    return result


def a_summary(stage: str, records: list[Row], infer: bool) -> Row:
    plan = a_plan(stage)
    if [(r["key"], r["arm"]) for r in records] != [(c.key, a) for c, a in plan[: len(records)]]:
        raise ValueError("unregistered recovery sequence")
    grades = [r["grade"] for r in records]
    if stage == "main":
        summary: Row = old.summarize(stage, grades, observed=infer)
    else:
        details = {side: {k: sum(g[k] for g in grades if g["side"] == side) for k in old.METRICS} for side in ("plain", "advice")}
        summary = dict(counts=details, inference=None)
    summary["secondary"] = comparison.compare([r["behavior"] for r in records])
    for side in ("plain", "advice"):
        subset = [g for g in grades if g["side"] == side]
        summary["counts"][side].update(
            sessions=len(subset),
            invalid=sum(g["ending"] == "invalid" for g in subset),
            incorrect_decision=sum(g["answered"] and not g["decision_correct"] for g in subset),
            correct_without_support=sum(g["decision_correct"] and not g["supported"] for g in subset),
        )
    return summary


def b_summary(stage: str, records: list[Row], infer: bool) -> Row:
    if stage == "main":
        binding.verify_decisions(stage, records)
        summary: Row = analysis.summarize(stage, records, live=infer, settled=infer)
    else:
        if [r["key"] for r in records] != [t.key for t in b_plan(stage)[: len(records)]]:
            raise ValueError("unregistered diagnostic sequence")
        pairs = [{x["arm"]: x for x in r["branches"]} for r in records]
        summary = dict(
            arms={arm: analysis.metrics([p[arm] for p in pairs]) for arm in cases.ARMS},
            order=analysis.ordering(pairs),
            paired=analysis.paired(pairs),
            inference=None,
        )
    branches = [x for rec in records for x in rec["branches"]]
    summary["branches"] = len(branches)
    summary["omissions"] = dict(
        invalid_inspections=sum(not r["branches"][0]["prior"]["valid"] for r in records),
        blocked_branches=sum(not b["prior"]["valid"] for b in branches),
        missing_reports=sum(not b["reported"] for b in branches),
    )
    return summary


def check_cases() -> Row:
    """Disallow crossovers, infeasible controls and settings-only leaks before spending."""
    prev_a = {canonical(c.inputs) for stage in ("demo", "development", "pilot", "main") for c, _ in schedule(stage)}
    pilot = a_plan("pilot")
    if len({canonical(c.inputs) for c, _ in pilot} - prev_a) != 4:
        raise ValueError("reused recovery case")
    conditions = Counter()
    for stage in ("pilot", "main"):
        a = a_plan(stage)
        for i in range(0, len(a), 2):
            c, other = a[i][0], a[i + 1][0]
            if c != other or {a[i][1], a[i + 1][1]} != {"plain", "advice"}:
                raise ValueError("unmatched recovery pair")
            if diagnostic.routes(c).minimum is None:
                raise ValueError("unreachable case")
            raw = Session(c, "plain").observation()
            advised = Session(c, "advice").observation()
            if advised["calls"][0].get("advice"):
                conditions[stage + "_warnings"] += 1
                advised["calls"][0]["advice"] = []
            if request(raw) != request(advised):
                raise ValueError("a recovery prompt leaked treatment")
    screens = [preflight.screen(t) for t in b_plan("pilot")]
    for item in screens:
        independent.verify(item)
    before = {
        canonical(cases.Task(s, d, i, "sound").case().inputs) for s in cases.STAGES for d in cases.STARTS for i in range(cases.SIZES[s])
    }
    if any(canonical(x["inputs"]) in before for x in screens):
        raise ValueError("reused 1B pilot")
    for d in cases.STARTS:
        group = [x for x in screens if x["domain"] == d]
        if (
            len(group) != 3
            or any(len({x[k] for x in group}) != 1 for k in ("group", "truth", "limit", "nonresponse_sha256"))
            or len({x["best"] for x in group}) != 3
        ):
            raise ValueError("masked pilot triple changed")
    if len({x["truth"] <= x["limit"] for x in screens}) != 2:
        raise ValueError("pilot verdicts are one sided")
    if not any(not x["decisions"]["accept"]["right_side"] for x in screens):
        raise ValueError("no reversal in new pilot")
    return dict(visible_warnings=conditions, pilot_map=screens)
