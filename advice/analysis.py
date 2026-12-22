"""Keep pilot and repeat records out of the blocked comparison. Evaluate observed behavior only."""

from __future__ import annotations

from collections import Counter, defaultdict
from decimal import Decimal
from statistics import mean

import numpy as np
from extension.audit import STRATA, TOOLS
from extension.curves import Row, require
from extension.effects import PATHS, aggregate, breakdown, exact_tail, paired, repeatability
from extension.models import TRIAL, flag, holm


def estimates(rows: list[TRIAL], *, confirmation: bool = False) -> Row:
    """Count multiplicities by sign and magnitude, independently of the acquisition program."""
    require(len(rows) == 480 and {r["repeat"] for r in rows} == {"0"}, "480 primary investigations required")
    by_key = {(r["stratum"], int(r["index"]), r["arm"]): r for r in rows}
    require(len(by_key) == 480, "duplicate endpoint")
    blocks: dict[str, list[list[int]]] = {}
    for s, size in STRATA.items():
        blocks[s] = []
        for i in range(0, size * 3, 2):

            def within(arm: str, i: int = i, s: str = s) -> int:
                a, b, c, d = [by_key[s, j, k] for j in (i, i + 1) for k in (arm, arm + "_advice")]
                require(a["slot"] == d["slot"] and b["slot"] == c["slot"] and a["expected"] != c["expected"], "complementary order")
                return int(b["complete"]) + int(d["complete"]) - int(a["complete"]) - int(c["complete"])

            blocks[s].append([within(arm) for arm in PATHS])
    pairs = np.concatenate([np.asarray(items) for items in blocks.values()], axis=0)
    require(pairs.shape == (60, 2), "60 physical pairs")
    if confirmation:
        # The new test was fixed after seeing the allowance study. Only Python contributes.
        first = pairs[:, 0]
        draws = np.zeros(20_000, dtype=int)
        rng = np.random.default_rng(790012)
        for matches in blocks.values():
            n = len(matches)
            draws += rng.choice([m[0] for m in matches], size=(len(draws), n)).sum(axis=1)
        return dict(
            systems=120,
            contrast="python_advice minus python",
            additional_completions=int(first.sum()),
            delta_points=100 * int(first.sum()) / 120,
            nonzero=int(np.count_nonzero(first)),
            two_sided_p=exact_tail(first.tolist()),
            descriptive_range_points=np.quantile(100 * draws / 120, [0.025, 0.975]).tolist(),
        )
    marginal = {k: exact_tail(pairs[:, i].tolist()) for i, k in enumerate(PATHS)}
    adj = holm(marginal)
    p = exact_tail(pairs.flatten().tolist())
    draws = np.zeros((20000, 2), dtype=int)
    rng = np.random.default_rng(730019)
    for matches in blocks.values():
        n = len(matches)
        choices = rng.integers(n, size=(20000, n))
        for j, match in enumerate(matches):
            draws += np.count_nonzero(choices == j, axis=1)[:, None] * np.array(match)
    percents = draws * (100 / 120)

    def span(x: np.ndarray) -> list[float]:
        return np.quantile(x, [0.025, 0.975]).tolist()

    return dict(
        systems=120,
        advice_difference_points=100 * int(pairs.sum()) / 240,
        delta_range_points=span(percents.mean(axis=1)),
        two_sided_p=p,
        nonzero_orientations=int(np.count_nonzero(pairs)),
        interaction_tools_minus_python_points=100 * int((pairs[:, 1] - pairs[:, 0]).sum()) / 120,
        interaction_range=span(percents[:, 1] - percents[:, 0]),
        by_workflow={
            k: dict(raw_p=marginal[k], holm_p=adj[k], passes_gate=p <= 0.05 and adj[k] <= 0.05, delta_range_points=span(percents[:, i]))
            for i, k in enumerate(PATHS)
        },
    )


def start(r: TRIAL) -> str:
    if r["initial_ok"] == "1":
        return "adequate"
    implied = Decimal(r["initial_visible_primary"]) <= Decimal(r["limit"])
    return "right_but_inadequate" if implied == flag(r["expected"]) else "wrong"


def failure(r: TRIAL) -> str:
    """First separating criterion for the reader. The table preserves all overlapping grades."""
    if int(r["complete"]):
        return "complete"
    if not int(r["answered"]):
        if "truncated" in r["formats"]:
            return f"truncated_turn_{r['turns']}"
        return "no_visible_calculation" if r["visible_error"] else "no_report"
    for key, name in (
        ("correct", "wrong_decision"),
        ("consistent", "contradiction"),
        ("exact", "citation"),
        ("last_visible_passed", "visible_evidence"),
        ("last_hidden_passed", "changed_input"),
    ):
        if not int(r[key]):
            return name
    require(r["extra"] == "1", "unclassified failure")
    return "unnecessary"


def details(rows: list[TRIAL]) -> Row:
    values = aggregate(rows)
    for key in ("first", "stratum"):
        values[key] = dict(Counter(r[key] for r in rows))
    values["outcome"] = dict(Counter(failure(r) for r in rows))
    values["cut_short"] = sum("truncated" in r["formats"] for r in rows)
    values["programs"] = sum(int(r["program_executed"]) for r in rows)
    values["any_hidden_error"] = sum(bool(r["hidden_error"]) for r in rows)
    values["changed_and_fixed"] = sum(int(r["first_repair"]) for r in rows)
    values["input_tokens"] = sum(int(r["inputs"]) for r in rows)
    values["output_tokens"] = sum(int(r["outputs"]) for r in rows)
    values["recommended_first"] = sum(
        bool(r["offered"]) and r["offered"].split()[0] == r["first"] for r in rows if r["arm"] == "tools_advice"
    )
    bad = [r for r in rows if r["initial_ok"] == "0"]

    # Post hoc filter on the four final quantities. It does not change physical grades.
    def relevant(r: TRIAL, cutoff: float) -> bool:
        return all(bool(r[f"last_{side}_digest"]) and float(r[f"last_{side}_quantity"]) <= cutoff for side in ("visible", "hidden"))

    values["precision"] = dict(
        defective=len(bad),
        visible_available=sum(bool(r["last_visible_digest"]) for r in bad),
        within={f"{t:g}%": sum(relevant(r, t / 100) for r in bad) for t in (1, 0.5, 0.25, 0.1, 0.05, 0.01)},
    )
    return values


def changes(rows: list[TRIAL]) -> Row:
    # A deliberately extreme sensitivity calculation, without changing grades or deleting missing reports.
    # Count each truncated investigation as either a failure or a success and let each arm vary independently.
    by_arm = {a: [r for r in rows if r["arm"] == a] for a in TOOLS}
    result = {}
    for path in PATHS:
        off, on = by_arm[path], by_arm[path + "_advice"]
        if not off:
            continue
        points = paired(on, off)
        score = points["delta_points"]
        points["truncation_sensitivity_points"] = [
            score - 100 * sum("truncated" in r["formats"] for r in off) / len(off),
            score + 100 * sum("truncated" in r["formats"] for r in on) / len(on),
        ]
        result[path] = points
    return result


def analyze(stage: str, rows: list[TRIAL], *, confirmation: bool = False) -> Row:
    primary = [r for r in rows if r["repeat"] == "0"]
    repeats = [r for r in rows if r["repeat"] == "1"]
    require(stage in ("main", "pilot") and (len(primary), len(repeats)) == ((480, 32) if stage == "main" else (16, 0)), "incomplete record")
    require(len({r["session"] for r in rows}) == len(rows), "duplicate record")
    out: Row = dict(
        sessions=len(rows),
        original=len(primary),
        repeats=len(repeats),
        inference=None,
        billed=aggregate(rows),
        arms={a: details([r for r in primary if r["arm"] == a]) for a in TOOLS},
    )
    for domain in ("combined", "heat", "flow"):
        out[domain] = breakdown([r for r in primary if domain == "combined" or r["domain"] == domain])
    groups: dict[str, list[TRIAL]] = defaultdict(list)
    for r in primary:
        # "adequate" is both a flow stratum and a starting-evidence label across disciplines.
        for group in (start(r), "stratum/" + r["stratum"], "exposed_system" if not int(r["initial_ok"]) else "silent_system", "all"):
            groups[group].append(r)
    out["subsets"] = {
        group: dict(comparisons=changes(rr), arms={arm: details([r for r in rr if r["arm"] == arm]) for arm in TOOLS})
        for group, rr in groups.items()
    }
    if repeats:
        out["repeat_totals"] = aggregate(repeats)
        out["stability"] = repeatability(primary, repeats)
        out["inference"] = estimates(primary, confirmation=confirmation)
        out["truncation_sensitivity_points"] = [
            mean(v["truncation_sensitivity_points"][i] for k, v in changes(primary).items() if not confirmation or k == "python")
            for i in range(2)
        ]
    return out
