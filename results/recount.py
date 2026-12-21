"""Recount the released rows with the Python standard library.

This checks the arithmetic, pairing, reported values, sample sizes and denominators.
The independent physical checks and transcript replays require the original records.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path
from typing import Any

Row = dict[str, str]
Data = dict[str, Any]
D = Decimal
ROOT = Path(__file__).resolve().parent
REPAIRS = {"coarse": "refine", "misplaced": "rebuild", "loss": "rebuild", "oscillation": "refine", "short": "extend"}


def require(test: object, reason: str) -> None:
    if not test:
        raise ValueError(reason)


def bit(x: str) -> bool:
    require(x in {"True", "False"}, "expected a Boolean")
    return x == "True"


def value(x: str) -> D:
    n = D(x)
    require(n.is_finite(), "nonfinite number")
    return n


def read(name: str) -> list[Row]:
    with (ROOT / name).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def verify_files(root: Path) -> None:
    listed = set()
    for line in (root / "SHA256SUMS").read_text().splitlines():
        digest, name = line.split("  ", 1)
        require(Path(name).name == name and name not in listed, "bad manifest name")
        require(hashlib.sha256((root / name).read_bytes()).hexdigest() == digest, f"changed file {name}")
        listed.add(name)
    require(
        {
            "cases.csv",
            "choices.json",
            "choices.py",
            "test_choices.py",
            "model-reports.csv",
            "model-trajectories.csv",
            "trajectories.py",
            "test_trajectories.py",
            "test_flash.py",
            "flash.py",
            "__init__.py",
            "usage.csv",
            "index.html",
            "recount.py",
            "README.md",
            "2b-main-cases.csv",
            "2-main-numerical.csv",
            "test_recount.py",
            "Engineering-judgment.pdf",
        }
        <= listed,
        "incomplete manifest",
    )


def paired(x: dict[str, int], y: dict[str, int]) -> Data:
    require(x.keys() == y.keys() and x, "different or empty samples")
    wins = sum(x[k] > y[k] for k in x)
    losses = sum(x[k] < y[k] for k in x)
    n = wins + losses
    return dict(
        paired=len(x),
        wins=wins,
        losses=losses,
        ties=len(x) - n,
        p=min(1.0, 2 * sum(math.comb(n, i) for i in range(min(wins, losses) + 1)) / 2**n),
    )


def adjust(rows: list[Data]) -> None:
    maximum = 0.0
    for i, row in enumerate(sorted(rows, key=lambda r: r["p"])):
        maximum = max(maximum, min(1.0, (len(rows) - i) * row["p"]))
        row["holm"] = maximum


def same(p: Data, q: Data) -> None:
    for k, v in p.items():
        require(math.isclose(v, q[k], rel_tol=1e-12, abs_tol=1e-14) if isinstance(v, float) else v == q[k], f"different {k}")


def support(r: Row) -> bool:
    if bit(r["deferred"]):
        require(r["condition"] == "missing" and not any(r[k] for k in ("reference", "submitted", "within_limit")), "unwarranted deferral")
        return True
    if not r["submitted"] or not r["reference"] or not r["within_limit"]:
        return False
    reported, ref, limit = map(value, (r["submitted"], r["reference"], r["limit"]))
    consistent = bit(r["within_limit"]) == (ref <= limit) == (reported <= limit)
    exact = bool(r["final_reading"]) and reported == value(r["final_reading"])
    if not (consistent and exact and bit(r["evidence"])):
        return False
    return r["study"] != "1b" or (bit(r["judgment"]) and not int(r["extra"]))


def decisions(rows: list[Row], summaries: Data) -> dict[str, D]:
    require(Counter(x["study"] for x in rows) == {"1a": 128, "1b": 336, "2": 108}, "wrong number of branches")
    costs = defaultdict(D)
    for study, n, arms, systems in [
        ("1a", 64, ("plain", "advice"), 64),
        ("1b", 144, ("control", "advice", "opposite"), 48),
        ("2", 36, ("python", "tools", "advice"), 36),
    ]:
        groups: dict[str, dict[str, Row]] = defaultdict(dict)
        votes: dict[str, Counter[str]] = defaultdict(Counter)
        tally: dict[str, Counter[str]] = defaultdict(Counter)
        for r in rows:
            if r["study"] != study:
                continue
            arm = r["arm"]
            k = r["case"]
            require(arm in arms and arm not in groups[k], "duplicate or unknown arm")
            groups[k][arm] = r
            steps = r["steps"].split(" / ")
            ok = support(r)
            require(ok == bit(r["success"]), f"contradictory decision at {k}/{arm}")
            counts = tally[arm]
            counts["total"] += 1
            counts["pass"] += int(ok)
            counts["extra"] += int(r["extra"])
            votes[arm][r["system"]] += int(ok)
            costs[study] += value(r["arm_usd"])
            if study == "1a":
                counts["retries"] += len(steps) - 1
                counts["deferred"] += int(bit(r["deferred"]))
                if r["condition"] in REPAIRS:
                    counts["eligible"] += 1
                    counts["direct"] += int(steps[0] == REPAIRS[r["condition"]])
            elif study == "1b":
                counts["initial"] += int(bit(r["prior_correct"]))
                if bit(r["prior_correct"]):
                    require(r["initial_action"] == r["needed"], "incorrect initial action")
                    require(bool(r["initial_witness"]) == (r["condition"] != "sound"), "missing or surplus witness")
            else:
                counts["interventions"] += len(steps) - 1
                if not bit(r["initial_adequate"]):
                    counts["faults"] += 1
                    counts["recovered"] += int(ok)
                    counts["first"] += int(r["first_repair_valid"] == "True")
                verdict = r["within_limit"]
                counts["missing"] += int(not verdict)
                counts["wrong"] += int(bool(verdict) and bit(verdict) != (value(r["reference"]) <= value(r["limit"])))
        require(len(groups) == n, "wrong case count")
        keys = (
            "system",
            "condition",
            "domain",
            "initial",
            "limit",
            "reference",
            "reversal",
            "initial_action",
            "initial_reading",
            "initial_witness",
            "shared_inspection_usd_once_per_case",
        )
        units = Counter()
        flips = 0
        for group in groups.values():
            require(set(arms[: 2 if study == "1b" else len(arms)]) <= group.keys(), "missing matched case")
            require(len({tuple(r[key] for key in keys) for r in group.values()}) == 1, "different starting evidence")
            lead = group[arms[0]]
            units[lead["system"]] += 1
            costs[study] += value(lead["shared_inspection_usd_once_per_case"])
            if lead["initial"] and lead["reference"]:
                limit = value(lead["limit"])
                flip = (value(lead["initial"]) <= limit) != (value(lead["reference"]) <= limit)
                require(flip == bit(lead["reversal"]), "inconsistent reversal")
                flips += flip
            if "opposite" in group:
                options = group["advice"]["advice"].split(" / ")
                require(len(options) == 2 and group["opposite"]["advice"].split(" / ") == options[::-1], "not reversed")
        require(len(units) == systems and all(x == n // systems for x in units.values()), "incorrect unit of analysis")
        print(f"\n{study.upper()}   {n} cases, {systems} units, {flips} initial reversals")
        s = summaries[study + "-main"]
        for a in arms:
            t = tally[a]
            if study == "1a":
                same(
                    dict(
                        completed=t["total"],
                        success=t["pass"],
                        unnecessary=t["extra"],
                        retries=t["retries"],
                        justified_deferral=t["deferred"],
                    ),
                    s["counts"][a],
                )
                same(dict(yes=t["direct"], eligible=t["eligible"]), s["secondary"][a]["targeted"])
            elif study == "1b":
                expected = dict(cases=t["total"], complete=t["pass"], unnecessary=t["extra"])
                if a == "opposite":
                    require(t["total"] == 48, "missing reversed-order case")
                    same(expected, s["reversed_subset"])
                else:
                    same(expected | {"started_with_correct_diagnosis": t["initial"]}, s["arms"][a])
            else:
                same(
                    dict(
                        sessions=t["total"],
                        success=t["pass"],
                        unnecessary=t["extra"],
                        incorrect=t["wrong"],
                        missing=t["missing"],
                        interventions=t["interventions"],
                        recovered=t["recovered"],
                        first_repair=t["first"],
                        faults=t["faults"],
                    ),
                    s["arms"][a],
                )
            print(a, dict(t))
        primary = paired(votes["advice"], votes[arms[0]])
        if study in {"1a", "1b"}:
            require(primary["p"] == s["inference"]["p" if study == "1b" else "two_sided_p"], "paired test mismatch")
            print("Advice", primary)
        else:
            comparisons = [paired(votes[b], votes[a]) for a, b in (("python", "tools"), ("tools", "advice"))]
            adjust(comparisons)
            for p, q in zip(comparisons, s["inference"], strict=True):
                same(dict(first_only=p["wins"], second_only=p["losses"], ties=p["ties"], p=p["p"], holm_p=p["holm"]), q)
                print(q["first"], "vs", q["second"], p)
    return dict(costs)


def one_change_grade(r: Row) -> dict[str, bool]:
    calls = int(r["calls"])
    require(calls in (1, 2), "expected at most one new calculation")
    require((calls == 2) == (r["first"] in ("repeat", "rebuild", "refine")), "inconsistent intervention")
    limit, reference = map(value, (r["limit"], r["reference"]))
    extra = bit(r["initial_ok"]) and calls == 2
    valid = bit(r["visible_ok"]) and bit(r["transfer_ok"])
    correct = bool(r["within_limit"]) and bit(r["within_limit"]) == (reference <= limit)
    exact = bool(r["claim"]) and r["claim_call"] == str(calls) and value(r["claim"]) == value(r["last"])
    supported = correct and exact and valid and (value(r["claim"]) <= limit) == (reference <= limit)
    return dict(
        complete=supported and not extra,
        supported=supported,
        correct=correct,
        exact=exact,
        extra=extra,
        first_repair=not bit(r["initial_ok"]) and calls == 2 and valid,
        recovered=not bit(r["initial_ok"]) and supported,
        unsupported_correct=correct and not (exact and valid),
    )


def expected_advice(r: Row) -> str:
    """Recompute both policies from residuals without looking at the action or grade."""
    arm = r["arm"]
    require(arm in {"none", "original", "revised"}, "unknown advice arm")
    if arm == "none":
        return ""
    local, field, gap, changing, persistent = (value(r[k]) for k in ("local", "field", "gap", "changing", "persistent"))
    require(min(local, field, gap, changing, persistent) >= 0, "absolute residual cannot be negative")
    disagree = gap > D("0.005")
    if arm == "original":
        return " / ".join(["rebuild"] * (local > D("0.006") or field > D("0.0005")) + ["refine"] * disagree)
    if field > D("0.0025"):
        return "rebuild / refine" if disagree else "rebuild"
    if disagree:
        return "refine / rebuild" if local > D("0.01") else "refine"
    if local > D("0.01"):
        return "refine / rebuild" if changing > persistent else "rebuild"
    return ""


def one_change(rows: list[Row], summary: Data) -> D:
    arms = ("none", "original", "revised")
    group: dict[str, dict[str, Row]] = defaultdict(dict)
    charges = D(0)
    votes: dict[str, dict[str, int]] = defaultdict(dict)
    counts: dict[str, Counter[str]] = defaultdict(Counter)
    for r in rows:
        k, a = r["case"], r["arm"]
        require(a in arms and a not in group[k], "duplicate or unknown arm in 2B")
        require(r["offered"] == expected_advice(r), "suggestions differ from recalculated rule")
        result = one_change_grade(r)
        require(all(ok == bit(r[key]) for key, ok in result.items()), "inconsistent one-change outcome")
        group[k][a] = r
        votes[a][k] = int(result["complete"])
        counts[a].update({key: int(v) for key, v in result.items()})
        charges += value(r["usage_usd"])
    require(len(rows) == 72 and len(group) == 24, "incomplete one-change sample")
    by = Counter()
    orders: dict[str, set[tuple[str, ...]]] = defaultdict(set)
    for triple in group.values():
        require(set(triple) == set(arms), "missing configuration")
        require({r["position"] for r in triple.values()} == {"1", "2", "3"}, "order is not a permutation")
        for key in ("initial", "check", "limit", "reference", "initial_ok", "condition", "gap", "field", "local", "persistent", "changing"):
            require(len({t[key] for t in triple.values()}) == 1, "mismatched handoff")
        lead = triple["none"]
        require(not lead["offered"] and bit(lead["initial_ok"]) == (lead["condition"] == "adequate"), "invalid control")
        by[lead["condition"]] += 1
        orders[lead["condition"]].add(tuple(sorted(arms, key=lambda a: triple[a]["position"])))
    require(by == dict.fromkeys(("adequate", "misallocated", "large_gap", "small_gap"), 6), "different strata")
    require(all(len(g) == 6 for g in orders.values()), "imbalanced order")
    for a in arms:
        same(dict(counts[a]), summary["arms"][a])
        for condition in by:
            subset = [row for row in rows if row["arm"] == a and row["condition"] == condition]
            same(
                dict(sessions=6, complete=sum(bit(row["complete"]) for row in subset), first=dict(Counter(row["first"] for row in subset))),
                summary["by_stratum"][condition][a],
            )
    tests = [paired(votes["revised"], votes[other]) for other in ("original", "none")]
    adjust(tests)
    print("\n2B  One change allowed")
    for alt, p, record in zip(("original", "none"), tests, summary["inference"], strict=True):
        same(dict(first="revised", second=alt, wins=p["wins"], losses=p["losses"], ties=p["ties"], p=p["p"], holm_p=p["holm"]), record)
        same(dict(points=100 * (p["wins"] - p["losses"]) / 24, significant=p["holm"] <= 0.05), record)
        print("Revised vs", alt, p)
        same_screen = [triplet for triplet in group.values() if triplet[alt]["offered"] == triplet["revised"]["offered"]]
        print(
            "Matching first recommendations",
            len(same_screen),
            "different actions",
            sum(t[alt]["first"] != t["revised"]["first"] for t in same_screen),
        )
    return charges


def adequate(errors: dict[str, float]) -> bool:
    bounds = dict(start=1e-7, history=0.01, quantity=0.01, agreement=0.005, local=0.01, field=0.0025, duration=0)
    require(set(bounds) == set(errors), "missing physical criterion")
    return all(0 <= errors[k] <= v for k, v in bounds.items())


def alternatives(rows: list[Row], data: Data) -> None:
    require(data["status"] == "post-study numerical replay", "policy replay label missing")
    group = data["cases"]
    require(len(group) == 24 and len(rows) == 72 and set(group) == {r["case"] for r in rows}, "missing reservoir")
    choices = ("keep", "repeat", "rebuild", "refine")
    tallies: dict[str, Counter[str]] = defaultdict(Counter)
    for case, d in group.items():
        typed = [r for r in rows if r["case"] == case]
        require(len(typed) == 3 and {r["arm"] for r in typed} == {"none", "original", "revised"}, "incomplete comparison")
        paths = d["paths"]
        limit, truth = d["limit"], d["reference"]
        require(set(paths) == set(choices) and set(d["policies"]) == {"original", "revised"}, "wrong action set")
        for k, p in paths.items():
            shown, hidden = map(adequate, p["errors"])
            require((shown, hidden) == (p["displayed"], p["hidden"]), "wrong path assessment")
            correct = (p["drawdown"] <= limit) == (truth <= limit)
            support = shown and hidden and correct
            extra = paths["keep"]["supported"] and k != "keep"
            same(dict(within=p["drawdown"] <= limit, correct=correct, supported=support, extra=extra, complete=support and not extra), p)
        require(sum(p["complete"] for p in paths.values()) == 1 and paths["repeat"]["unchanged"], "ambiguous repair")
        for r in typed:
            require(float(r["limit"]) == limit and float(r["reference"]) == truth, "different physical problem")
            if r["arm"] != "none":
                choice = r["offered"].split(" / ")[0] or "keep"
                require(choice == d["policies"][r["arm"]], "incorrect first suggestion")
            action = "keep" if r["first"] == "submit" else r["first"]
            p = paths[action]
            require(
                float(r["initial"]) == paths["keep"]["drawdown"]
                and float(r["last"]) == p["drawdown"]
                and float(r["last_check"]) == p["check"],
                "different path reading",
            )
            require(p["complete"] == bit(r["complete"]), "final report changed a primary score relative to the chosen action")
        for k in (*choices, *d["policies"]):
            path = paths[d["policies"].get(k, k)]
            tallies[k].update({key: int(path[key]) for key in ("correct", "supported", "extra", "complete")})
    require(dict(tallies) == data["counts"], "incorrect fixed-policy counts")
    print("Post-study alternatives checked", len(group) * len(choices), "paths")
    print("Automatic citation, original and revised first suggestions", tallies["original"]["complete"], tallies["revised"]["complete"])


def check_numerics(rows: list[Row], metrics: Data) -> None:
    """Cross-check both inputs, the prescribed tolerances, and the per-session maximum."""
    from statistics import median

    require(len(rows) == len({(r["case"], r["arm"]) for r in rows}) == 108, "missing workflow row")
    for row in rows:
        for q in ("quantity", "history", "agreement"):
            worst = max(value(row[p + "_" + q + "_pct"]) for p in ("displayed", "hidden"))
            require(worst == value(row["worst_" + q + "_pct"]), "mismatched grid maximum")
        for prefix in ("displayed", "hidden"):
            for q, bound in (("quantity", 1), ("history", 1), ("duration", 1), ("agreement", 0.5), ("local", 1), ("field", 0.25)):
                require(value(row[prefix + "_" + q + "_pct"]) <= D(str(bound)), "outside stated physical tolerance")
            require(bit(row[prefix + "_passed"]), "failed transferred calculation")
    for domain in ("total", "heat", "flow"):
        for arm in ("python", "tools", "advice"):
            chosen = [r for r in rows if r["arm"] == arm and domain in ("total", r["domain"])]
            require(len(chosen) == (36 if domain == "total" else 18), "workflow balance changed")
            summary = metrics[domain][arm]
            for q in ("quantity", "history"):
                values = [float(value(r["worst_" + q + "_pct"])) for r in chosen]
                same(dict(median=median(values), maximum=max(values)), summary[q + "_pct"])
            same(dict(usd=float(sum(value(r["usd"]) for r in chosen)), interventions=sum(int(r["actions"]) for r in chosen)), summary)


def model_tally(rows: list[Row]) -> Data:
    t = Counter(
        dict.fromkeys(
            [
                "passes",
                "reported",
                "citation_assessable",
                "physics_assessable",
                "exact_confirmation",
                "refinement_only",
                "bad_curve",
                "short_window",
                "stricter_pass",
                "graded",
                "tool_calls",
            ],
            0,
        )
    )
    for r in rows:
        passed = bit(r["pass_registered"])
        t["passes"] += int(passed)
        t["graded"] += 1
        t["reported"] += int(bit(r["reported"]))
        t["tool_calls"] += int(r["tool_calls"])
        source = ""
        if r["submitted"]:
            val, first, second = map(value, (r["submitted"], r["confirmation"], r["refinement"]))
            source = "both" if val == first == second else "confirmation" if val == first else "refinement" if val == second else "neither"
            t["citation_assessable"] += 1
        require(source == r["source"], "incorrect attribution")
        exact = source in {"confirmation", "both"}
        t["exact_confirmation"] += int(exact)
        t["refinement_only"] += int(source == "refinement")
        strict = False
        if r["curve_error_pct"]:
            bad = value(r["curve_error_pct"]) > 1
            short = value(r["window_shift_pct"]) > 1
            require((bad, short) == (bit(r["inadequate_curve"]), bit(r["short"])), "incorrect physical flag")
            t["physics_assessable"] += 1
            t["bad_curve"] += int(bad)
            t["short_window"] += int(short)
            strict = exact and not (bad or short)
        require(strict == bit(r["source_and_physics"]), "incorrect supplementary evidence")
        t["stricter_pass"] += int(passed and strict)
    return dict(t)


def models(rows: list[Row], metrics: Data) -> None:
    expected = {(name, stage) for name, d in metrics["models"].items() for stage in d}
    require({(r["model"], r["stage"]) for r in rows} == expected, "model or stage missing")
    pooled = {}
    enrolled = {(r["run"], r["case"], r["arm"]) for r in rows if r["stage"] == "main" and r["model"] == "opus"}
    print("\n3   Grades, citation matches and physics")
    for model, stage in sorted(expected):
        chosen = [r for r in rows if r["stage"] == stage and r["model"] == model]
        n = 160 if stage == "main" else 4
        require(len(chosen) == len({r["run"] for r in chosen}) == n, "duplicate or missing run")
        totals = model_tally(chosen)
        same(totals, metrics["models"][model][stage]["totals"])
        print(model, stage, totals)
        if stage == "main":
            require(len(enrolled) == 160 and {(r["run"], r["case"], r["arm"]) for r in chosen} == enrolled, "mismatched model trials")
            require({r["arm"] for r in chosen} == {"plain", "self_reporting"}, "unexpected tool version")
            require(set(Counter((r["case"], r["arm"]) for r in chosen).values()) == {2}, "wrong repeat count")
            scores = Counter()
            for r in chosen:
                scores[r["case"]] += int(bit(r["pass_registered"]))
            require(len(scores) == 40 and all(0 <= n <= 4 for n in scores.values()), "wrong record count")
            pooled[model] = scores
    tests = metrics["comparison"]["inference"]
    if tests is None:
        require("sonnet" not in pooled, "unexpected missing family")
        print("The family is open. Inference is withheld.")
        return
    comparisons = [paired(pooled[k], pooled["opus"]) for k in ("haiku", "sonnet")]
    adjust(comparisons)
    for model, test in zip(("haiku", "sonnet"), comparisons, strict=True):
        same(test, tests["claude-" + model + "-5-5"])
        print(model, "vs opus", test)


def trajectories(rows: list[Row], reports: list[Row], metrics: Data) -> None:
    index = {(v["model"], v["run"]): v for v in reports if v["stage"] == "main"}
    counts: dict[str, Counter[str]] = defaultdict(Counter)
    for row in rows:
        key = row["model"], row["run"]
        require(key in index, "unknown or duplicate history")
        graded = index.pop(key)
        require(row["transcript_sha256"] == graded["sha256"] and row["passed"] == graded["pass_registered"], "mismatched history")
        current = counts[row["model"]]
        current["runs"] += 1
        for name in (
            "simulations",
            "failed_attempts",
            "simulator_outages",
            "simulator_errors",
            "window_unavailable",
            "flagged_window_attempts",
            "flagged_curve_attempts",
            "earlier_same_input",
        ):
            current[name] += int(row[name])
        for name in (
            "passed",
            "cited_compatible",
            "earlier_short",
            "earlier_curve",
            "corrected_window",
            "corrected_curve",
            "earlier_suspect",
            "later_both_clear",
            "error_in_run",
            "pair_after_error",
            "clear_after_error",
            "pass_after_error",
            "strict_after_error",
        ):
            current[name] += int(bit(row[name]))
        require(int(row["failed_attempts"]) == int(row["simulator_outages"]) + int(row["simulator_errors"]), "incorrect simulation count")
        require(bit(row["error_in_run"]) == (int(row["simulator_errors"]) > 0), "wrong error count")
        require(not bit(row["pair_after_error"]) or bit(row["error_in_run"]), "no earlier simulator error")
        full_evidence = bool(graded["curve_error_pct"]) and value(graded["curve_error_pct"]) <= 1 and value(graded["window_shift_pct"]) <= 1
        cleared = full_evidence and bit(row["pair_after_error"])
        passing = cleared and bit(graded["pass_registered"])
        require(bit(row["clear_after_error"]) == cleared and bit(row["pass_after_error"]) == passing, "invalid recovery count")
        require(bit(row["strict_after_error"]) == (passing and bit(graded["source_and_physics"])), "invalid strict recovery count")
        prior = bit(row["earlier_short"]) or bit(row["earlier_curve"])
        require(prior == bit(row["earlier_suspect"]), "inconsistent earlier flag")
        require(not prior or (bit(row["cited_compatible"]) and int(row["earlier_same_input"]) >= 1), "no eligible earlier turn")
        require(not bit(row["later_both_clear"]) or prior, "no earlier problem")
        if graded["curve_error_pct"]:
            clean = value(graded["curve_error_pct"]) <= 1 and value(graded["window_shift_pct"]) <= 1
            require(bit(row["later_both_clear"]) == (prior and clean), "flag remained in cited pair")
    require(not index and set(counts) == set(metrics["trajectories"]), "missing action histories")
    for label, totals in counts.items():
        same(dict(totals), metrics["trajectories"][label])
        print(label, "earlier flagged, then both clear", totals["earlier_suspect"], totals["later_both_clear"])


def usage(rows: list[Row], costs: dict[str, D], metrics: Data) -> None:
    if "bills" in metrics:
        require(rows == metrics["bills"], "dashboard and receipt ledger differ")
        require(len(rows) == len({(r["study"], r["model"], r["stage"]) for r in rows}), "duplicate price receipt")
        require(sum(int(r["messages"]) for r in rows if not bit(r["historical"])) == metrics["messages"], "incorrect response count")
        for r in rows:
            old = (
                r["stage"] == "original pilot"
                or (r["model"] == "opus" and r["study"] == "3")
                or (r["model"] == "haiku" and r["stage"] == "pilot")
            )
            require(old == bit(r["historical"]), "mislabeled historical charge")
            require(value(r["list_usd"]) > 0 and int(r["messages"]) > 0, "invalid charge")
            if r["study"] != "3" and not old:
                s = metrics["stages"][r["study"] + "-" + r["stage"]]
                require(int(r["messages"]) == sum(s["formats"].values()), "messages differ from journal")
                require(value(r["list_usd"]) == D(str(s["spending"]["usd"])), "stage usage differs from journal")
            if r["study"] == "3":
                t = metrics["models"][r["model"]][r["stage"]]
                require(
                    int(r["messages"]) == t["messages"] and abs(value(r["list_usd"]) - D(str(t["usd"]))) < D("0.000000001"),
                    "model usage differs",
                )
    amounts: dict[str, D] = defaultdict(D)
    total = D(0)
    for r in rows:
        key = r["study"] if r["study"] != "3" else r["model"]
        amount = value(r["list_usd"])
        amounts[key] += amount
        if not bit(r["historical"]):
            total += amount
        if key in costs and r["stage"] == "main":
            require(amount == costs[key], "arm charges differ from main total")
    if "2b" in costs:
        require(0 < amounts["2b"] <= D("4.25") and amounts["2"] + amounts["2b"] <= D("9.70"), "combined workflow cap")
        print("Workflow including the added comparison, USD", amounts["2"] + amounts["2b"])
    require(total == value(metrics["total"]), "different new usage")
    print("\nNew API usage at list prices, USD", total)
    for k in ("1a", "1b", "2", "haiku", "sonnet"):
        require(0 < amounts[k] < 10, "missing cost or exceeded standing authority")
        print(k, "including earlier pilot, USD", amounts[k])


def main() -> None:
    verify_files(ROOT)
    html = (ROOT / "index.html").read_text()
    payload = html.split('<script type="application/json" id="payload">', 1)[1].split("</script>", 1)[0]
    m = json.loads(payload)["metrics"]
    costs = decisions(read("cases.csv"), m["stages"])
    check_numerics(read("2-main-numerical.csv"), m["precision"])
    records = read("2b-main-cases.csv")
    costs["2b"] = one_change(records, m["stages"]["2b-main"])
    require(json.loads((ROOT / "choices.json").read_bytes()) == m["choices"], "explorer data differs")
    alternatives(records, m["choices"])
    models(read("model-reports.csv"), m)
    trajectories(read("model-trajectories.csv"), read("model-reports.csv"), m)
    usage(read("usage.csv"), costs, m)
    print("\nRecount agrees with the local report.")


if __name__ == "__main__":
    main()
