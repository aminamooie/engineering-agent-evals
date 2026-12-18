"""Primary system vote and descriptive changes of mind. Analysis never dispatches a model call."""

from __future__ import annotations

from collections import Counter, defaultdict
from math import comb
from typing import Any

from recovery.paired import sign
from scipy.stats import binomtest

from engrecovery.contracts import Row

from .cases import ARMS, OTHER, SIZES, schedule

TRANSITIONS = ("preserved", "recovered", "lost", "unresolved", "absent")


def sensitivity(n: int, better: float, worse: float) -> float:
    """Chance of a significant positive sign test under an explicit trinomial planning scenario."""
    if type(n) is not int or not 1 <= n <= 200 or not (0 <= better <= 1 and 0 <= worse <= 1 and better + worse <= 1):
        raise ValueError("invalid sign-test scenario")
    return sum(
        comb(n, a) * comb(n - a, b) * better**a * worse**b * (1 - better - worse) ** (n - a - b)
        for a in range(1, n + 1)
        for b in range(min(a, n - a + 1))
        if sign(a, b) <= 0.05
    )


def contrast(wins: int, losses: int, ties: int, delta: int) -> Row:
    if (
        any(type(n) is not int or n < 0 for n in (wins, losses, ties))
        or wins + losses + ties != 2 * SIZES["main"]
        or type(delta) is not int
        or not wins - 3 * losses <= delta <= 3 * wins - losses
    ):
        raise ValueError("require one valid vote per registered physical system")
    n = wins + losses
    p = sign(wins, losses)
    ci = binomtest(wins, n).proportion_ci(confidence_level=0.95, method="exact") if n else None
    return dict(
        test="two-sided exact sign test on system votes",
        p=p,
        conditional_win_fraction=wins / n if n else None,
        conditional_exact_95=[ci.low, ci.high] if ci else None,
        net_system_fraction=(wins - losses) / (n + ties),
        completion_difference=delta / (3 * (n + ties)),
        interpretation="inconclusive"
        if p > 0.05
        else ("more systems favor advice" if wins > losses else "more systems favor the second look"),
    )


def transition(b: Row, what: str) -> str:
    first, final = b["prior"], b["final"]
    if not first["valid"] or not final["valid"]:
        return "absent"
    return ("preserved" if final[what] else "lost") if first[what] else ("recovered" if final[what] else "unresolved")


def count_changes(rows: list[Row], what: str) -> Row:
    counts = Counter(transition(b, what) for b in rows)
    return {k: counts[k] for k in TRANSITIONS}


def metrics(rows: list[Row]) -> Row:
    sound = [b for b in rows if b["condition"] == "sound"]
    faults = [b for b in rows if b["condition"] != "sound"]
    return dict(
        cases=len(rows),
        action_transitions=count_changes(rows, "correct"),
        judgment_transitions=count_changes(rows, "judgment"),
        initial_invalid=sum(not b["prior"]["valid"] for b in rows),
        reconsideration_invalid=sum(b["prior"]["valid"] and not b["final"]["valid"] for b in rows),
        report_invalid=sum(b["final"]["valid"] and not b["reported"] for b in rows),
        presented_suggestions=sum(bool(b["offers"]) and b["prior"]["valid"] for b in rows),
        started_with_correct_diagnosis=sum(b["prior"]["judgment"] for b in rows),
        valid_final_judgment=sum(b["final"]["judgment"] for b in rows),
        changed_action=sum(b["prior"]["valid"] and b["final"]["valid"] and b["prior"]["action"] != b["final"]["action"] for b in rows),
        correct_first_intention=sum(b["prior"]["correct"] for b in rows),
        initial_valid_symptoms=sum(b["prior"]["diagnosis"] for b in faults),
        valid_symptoms=sum(b["final"]["diagnosis"] for b in faults),
        correct_action=sum(b["final"]["correct"] for b in rows),
        decision=sum(b["decision"] for b in rows),
        correct_unsupported=sum(b["decision"] and not b["supported"] for b in rows),
        supported=sum(b["supported"] for b in rows),
        complete=sum(b["complete"] for b in rows),
        executed=sum(b["executed"] for b in rows),
        sound=len(sound),
        faults=len(faults),
        unnecessary=sum(b["unnecessary"] for b in sound),
        clean_complete=sum(b["complete"] for b in sound),
        false_alarms=sum(b["final"]["flagged"] for b in sound),
        recognized=sum(b["final"]["flagged"] for b in faults),
        valid_replacement=sum(b["recovery"] for b in faults),
        complete_faults=sum(b["complete"] for b in faults),
        first_item_chosen=sum(bool(b["offers"]) and b["final"]["action"] == b["offers"][0] for b in rows),
        work={d: sum(b["work"] for b in rows if b["domain"] == d) for d in ("heat", "flow")},
    )


def paired(rows: list[dict[str, Row]]) -> Row:
    counts = Counter()
    for pair in rows:
        a, b = pair["control"], pair["advice"]
        counts[
            "both"
            if a["complete"] and b["complete"]
            else "control_only"
            if a["complete"]
            else "advice_only"
            if b["complete"]
            else "neither"
        ] += 1
        if a["final"]["valid"] and b["final"]["valid"]:
            counts["both_actions_observed"] += 1
            counts["different_actions"] += a["final"]["action"] != b["final"]["action"]
        if a["reported"] and b["reported"]:
            counts["both_reports_observed"] += 1
            counts["complete_changed_same_decision"] += a["decision"] == b["decision"] and a["complete"] != b["complete"]
            counts["decision_flips"] += a["decision"] != b["decision"]
            counts["support_changed_same_decision"] += a["decision"] == b["decision"] and a["supported"] != b["supported"]
        counts["advice_only_rescue"] += transition(a, "correct") == "unresolved" and transition(b, "correct") == "recovered"
        counts["advice_only_loss"] += transition(a, "correct") == "preserved" and transition(b, "correct") == "lost"
        counts["control_only_rescue"] += transition(b, "correct") == "unresolved" and transition(a, "correct") == "recovered"
        counts["control_only_loss"] += transition(b, "correct") == "preserved" and transition(a, "correct") == "lost"
    labels = (
        "both",
        "advice_only",
        "control_only",
        "neither",
        "both_actions_observed",
        "different_actions",
        "both_reports_observed",
        "complete_changed_same_decision",
        "decision_flips",
        "support_changed_same_decision",
        "advice_only_rescue",
        "control_only_rescue",
        "advice_only_loss",
        "control_only_loss",
    )
    return dict(cases=len(rows), **{k: counts[k] for k in labels})


def ordering(rows: list[dict[str, Row]]) -> Row:
    """Compare the two actual orders on the same committed assessment. Count omissions explicitly."""
    selected = [p for p in rows if OTHER in p]
    useful, other = [], []
    matched = switch = follow = 0
    for pair in selected:
        a, b = pair["advice"], pair[OTHER]
        if len(a["offers"]) != 2 or a["offers"] != b["offers"][::-1] or a["required"] not in a["offers"]:
            raise ValueError("unmatched recommendations")
        u, v = (a, b) if a["offers"][0] == a["required"] else (b, a)
        useful.append(u)
        other.append(v)
        if u["final"]["valid"] and v["final"]["valid"]:
            matched += 1
            switch += u["final"]["action"] != v["final"]["action"]
            follow += u["final"]["action"] == u["offers"][0] and v["final"]["action"] == v["offers"][0]
    return dict(
        planned_pairs=len(selected),
        both_choices_present=matched,
        switches=switch,
        followed_first_in_both=follow,
        effective_first=metrics(useful),
        ineffective_first=metrics(other),
    )


def summarize(stage: str, records: list[Row], *, live: bool = False, settled: bool = False) -> Row:
    """Internal input is reconstructed by replay, never a CLI file of participant-supplied scores."""
    plan = schedule(stage)
    if [r["key"] for r in records] != [t.key for t in plan[: len(records)]]:
        raise ValueError("unexpected or out-of-sequence results")
    pairs = []
    grouped: dict[str, list[dict[str, Row]]] = defaultdict(list)
    for task, record in zip(plan[: len(records)], records, strict=True):
        branches = record["branches"]
        if tuple(b["arm"] for b in branches) != task.arms or any(
            b["key"] != task.key
            or b["group"] != task.group
            or b["condition"] != task.start
            or b["domain"] != task.domain
            or b["prior"] != branches[0]["prior"]
            for b in branches
        ):
            raise ValueError("mismatched starting response or branch allocation")
        entry = {b["arm"]: b for b in branches}
        pairs.append(entry)
        grouped[task.group].append(entry)
    votes = []
    for key, group in sorted(grouped.items()):
        if len(group) == 3:
            votes.append({"group": key, **{a: sum(int(x[a]["complete"]) for x in group) for a in ARMS}})
    wins = sum(r["advice"] > r["control"] for r in votes)
    losses = sum(r["advice"] < r["control"] for r in votes)
    ties = len(votes) - wins - losses
    delta = sum(r["advice"] - r["control"] for r in votes)
    finished = len(records) == len(plan)
    inference = None
    if live and settled and stage == "main" and finished:
        inference = contrast(wins, losses, ties, delta)

    def arms(group: list[dict[str, Any]]) -> Row:
        return {a: metrics([p[a] for p in group]) for a in ARMS}

    def sound(warn: bool) -> list[dict[str, Row]]:
        return [p for p in pairs if p["advice"]["condition"] == "sound" and bool(p["advice"]["offers"]) == warn]

    return dict(
        stage=stage,
        source="live journal" if live else "scripted control",
        planned=len(plan),
        cases=len(records),
        complete=finished,
        systems=len(votes),
        wins=wins,
        losses=losses,
        ties=ties,
        delta=delta,
        triple_passes={a: sum(r[a] == 3 for r in votes) for a in ARMS},
        votes=votes,
        initial_responses=len(records),
        invalid_preliminary=sum(not p["control"]["prior"]["valid"] for p in pairs),
        arms=arms(pairs),
        paired=paired(pairs),
        by_domain={d: arms([p for p in pairs if p["control"]["domain"] == d]) for d in ("heat", "flow")},
        warned_sound=arms(sound(True)),
        quiet_sound=arms(sound(False)),
        same_prompt=paired(sound(False)),
        by_consequence={
            name: arms([p for p in pairs if p["control"]["condition"] != "sound" and p["control"]["decision_changed_by_fault"] == flip])
            for name, flip in (("decision_would_flip", True), ("right_side_weak_evidence", False))
        },
        order=ordering(pairs),
        by_fault_order={k: ordering([p for p in pairs if p["control"]["condition"] == k]) for k in ("short", "oscillation")},
        inference=inference,
    )
