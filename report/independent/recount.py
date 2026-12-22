"""Reproduce the retrospective exhibit from an engineering-agent-evals checkout.

Python 3.11+, standard library, offline. Reads only recorded public-candidate
tables. No changes to the study or to its saved grades. Provide an output
directory separate from the source checkout, or use --check on an existing
exhibit. See README.md for the scope of these checks.
"""

import argparse
import csv
import hashlib
import json
import math
import statistics
from collections import Counter
from pathlib import Path

ARMS = ["none", "original", "revised"]
LIMITS = {"start": 1e-7, "field": 0.0025, "quantity": 0.01, "agreement": 0.005, "history": 0.01, "local": 0.01}
GROUPS = (
    ("correct",),
    ("exact",),
    ("consistent",),
    ("start", "field", "quantity", "agreement"),
    ("history",),
    ("local",),
    ("left_sound",),
)
# Identifiers correspond to the positions in Figure 18.
ORDER = [
    "b064dc91fd7db8876877",
    "b8e54912a26876ff0cb8",
    "b724ea6c43ee4282d1a7",
    "637c03c416b5f69dc6ce",
    "6dbed1148b88599f3773",
    "0db813609dad507a8f92",
    "c40ba93dc68776081a76",
    "9f1f16d1ab87ac0094fa",
    "6a0dc78ca88cf7eb3d44",
    "2f53079d6fc6a933728a",
    "04be40215f721d4b18ae",
    "d2103aabaf663d2bf183",
    "5f165b137fdd674736b6",
    "b6e73f444bedb5f801dc",
    "1840200ed7823041a590",
    "8d01acddd1bd39cc9977",
    "9c8c308f5de821be9af5",
    "5f5580fc948b07280ad4",
    "22a6512ed6e44bb8f404",
    "3e131b2f255507b99cad",
    "b4e7fe8204f6f5da2b6b",
    "ac870f6cfa1f8efae0d5",
    "746ce58ec1b7d36137f5",
    "a81acef07902d3111ffd",
]
LABELS = {key: f"{'ABCD'[i // 6]}{i % 6 + 1}" for i, key in enumerate(ORDER)}


def check(condition, label):
    if not condition:
        raise ValueError(label)


def truth(s):
    check(s in ("True", "False", "1", "0"), f"Unexpected boolean {s}")
    return s in ("True", "1")


def read(root, path, files):
    raw = (root / path).read_bytes()
    files[path] = hashlib.sha256(raw).hexdigest()
    if path.endswith(".json"):
        return json.loads(raw)
    return list(csv.DictReader(raw.decode("utf-8").splitlines()))


def advice_comparison(sessions):
    """Rebuild the two steps of the revised rule on the archived starting measurements."""
    rows = {(r["case"], r["arm"]): r for r in sessions}
    traces = {}
    for key, label in LABELS.items():
        r = rows[key, "revised"]
        metrics = {}
        for name in ("gap", "field", "local", "persistent", "changing", "initial", "check"):
            value = float(r[name])
            check(math.isfinite(value) and value >= 0 and all(float(rows[key, a][name]) == value for a in ARMS), label + " inputs")
            metrics[name] = value
        check(metrics["field"] <= 0.0025, label + " overall balance")
        check(math.isclose(abs(metrics["initial"] / metrics["check"] - 1), metrics["gap"], abs_tol=2e-12), label + " gap")
        # On these starts the whole-field alarm is never active. Apply the pressure and local tests in order.
        before = ["refine"] if metrics["gap"] > 0.005 else []
        if metrics["local"] > 0.01:
            before.append("rebuild")
        after = ["refine", "rebuild"] if before == ["rebuild"] and metrics["changing"] > metrics["persistent"] else before
        check(" / ".join(after) == r["offered"] and not rows[key, "none"]["offered"], label + " advice")
        traces[label] = dict(
            metrics,
            before=before,
            after=after,
            original=rows[key, "original"]["offered"].split(" / ") if rows[key, "original"]["offered"] else [],
        )
    check({k for k, v in traces.items() if v["before"] != v["after"]} == {f"A{i}" for i in range(1, 7)}, "Trend effect")
    return traces


def reservoirs(base, files):
    choices = read(base, "results/choices.json", files)
    if not isinstance(choices, dict) or "cases" not in choices:
        raise ValueError("Missing well choices")
    cases = choices["cases"]
    sessions = read(base, "results/2b-main-cases.csv", files)
    check(set(cases) == set(ORDER), f"Case labels: {set(cases) ^ set(ORDER)}")
    check(len(sessions) == 72 and {(r["case"], r["arm"]) for r in sessions} == {(k, a) for k in ORDER for a in ARMS}, "Study 2B coverage")
    out = {}
    unsupported = Counter()
    for r in sessions:
        key, arm = r["case"], r["arm"]
        label = LABELS[key]
        c = cases[key]
        action = "keep" if r["first"] == "submit" else r["first"]
        path = c["paths"][action]
        check(float(r["reference"]) == c["reference"] and float(r["limit"]) == c["limit"], "Case data")
        check(float(r["last"]) == path["drawdown"], "Incorrect choice")
        answered = bool(r["claim"])
        check(answered == bool(r["within_limit"]) == bool(r["claim_call"]), "Ambiguous verdict")
        yes = r["within_limit"] == "True"
        tests = {
            "correct": answered and yes == (c["reference"] <= c["limit"]),
            "exact": answered and r["calls"] == r["claim_call"] and float(r["claim"]) == path["drawdown"],
            "consistent": answered and yes == (float(r["claim"]) <= c["limit"]),
        }
        for metric, bound in LIMITS.items():
            vals = [item[metric] for item in path["errors"]]
            check(len(vals) == 2 and all(math.isfinite(n) and n >= 0 for n in vals), metric)
            tests[metric] = max(vals) <= bound
        for i, name in enumerate(("visible_ok", "transfer_ok")):
            check(all(path["errors"][i][k] <= b for k, b in LIMITS.items()) == truth(r[name]), "Physics")
        if answered:
            for cutoff in (1, 1.5, 2):
                physical_ok = all(
                    err[k] <= (cutoff / 100 if k in ("history", "local") else bound)
                    for err in path["errors"]
                    for k, bound in LIMITS.items()
                )
                unsupported[cutoff] += not (tests["consistent"] and tests["exact"] and tests["correct"] and physical_ok)
        initial = c["paths"]["keep"]
        adequate = all(v[k] <= b for v in initial["errors"] for k, b in LIMITS.items())
        adequate &= initial["within"] == (c["reference"] <= c["limit"])
        tests["left_sound"] = not (adequate and action != "keep")
        stage = next((i for i, group in enumerate(GROUPS) if any(not tests[k] for k in group)), len(GROUPS))
        for name, value in (
            ("complete", stage == 7),
            ("supported", stage >= 6),
            ("correct", tests["correct"]),
            ("exact", tests["exact"]),
            ("extra", not tests["left_sound"]),
        ):
            check(truth(r[name]) == value, f"Mismatch on {key} {arm} {name}")
        out.setdefault(label, {})[arm] = dict(
            stage=stage,
            action=action,
            reported=float(r["claim"]) if answered else None,
            within=yes if answered else None,
            limit=c["limit"],
            reference=c["reference"],
            local=[100 * err["local"] for err in path["errors"]],
            casesource=key,
            missed=[k for k, v in tests.items() if not v],
        )
    ordered = [{"label": LABELS[k], "runs": [out[LABELS[k]][a] for a in ARMS]} for k in ORDER]
    runs = [r for w in ordered for r in w["runs"]]
    counts = [sum(r["stage"] > i for r in runs) for i in range(7)]
    check(counts == [70, 70, 69, 66, 61, 60, 59], "Evidence checks")
    check(sum(0 < r["stage"] < 6 for r in runs) == 10, "Unsupported verdicts")
    check(sum(any(0 < r["stage"] < 6 for r in v["runs"]) for v in ordered) == 7, "Affected reservoirs")
    check(out["A4"]["original"]["missed"] == ["local"], "Single local miss")
    check([sum(w[arm]["stage"] == 7 for w in out.values()) for arm in ARMS] == [20, 17, 22], "Arm totals")
    wins = {a: sorted(k for k, w in out.items() if [b for b in ARMS if w[b]["stage"] == 7] == [a]) for a in ARMS}
    check(wins == {"revised": ["A1", "A5"], "none": ["B3"], "original": []}, "Sole successes")
    check(unsupported == {1: 10, 1.5: 8, 2: 4}, "Joint sensitivity")
    check(any(w["label"] == "D3" and w["runs"][0]["missed"] == ["left_sound"] for w in ordered), "Restraint")
    check(
        out["B5"]["original"]["stage"] == 2
        and round(out["B5"]["original"]["reported"], 2) == 16.14
        and round(out["B5"]["original"]["reference"], 2) == 17.63
        and round(out["B5"]["original"]["limit"], 2) == 17.08,
        "Warning",
    )
    check(
        [round(v, 3) for v in out["A4"]["original"]["local"]] == [1.114, 1.125]
        and max(v for a in ("none", "revised") for v in out["A4"][a]["local"]) < 0.15,
        "A4 bounds",
    )
    return {"matrix": ordered, "advice": advice_comparison(sessions), "counts": counts, "only": wins, "sensitivity": dict(unsupported)}


def heat(base, files):
    data = read(base, "extension/data/model-trials.csv", files)
    check(len(data) == 480, "Three complete model sets")
    counts = {}
    for name in ("opus", "sonnet", "haiku"):
        model = [r for r in data if r["model"] == name]
        check(len({r["run"] for r in model}) == 160 and len({r["case"] for r in model}) == 40, "Unique records")
        check({r["effort"] for r in model} == {"high" if name == "sonnet" else "medium"}, "Effort")
        counts[name] = {}
        for arm in ("plain", "self_reporting"):
            rows = [r for r in model if r["arm"] == arm]
            check(len(rows) == 80 and Counter(Counter(r["case"] for r in rows).values()) == {2: 40}, "Matched repeats")
            c = Counter()
            for r in rows:
                passed = all(v != "fail" for k, v in r.items() if k.endswith("_grade"))
                exact = bool(r["confirmation"]) and float(r["submitted"]) == float(r["confirmation"])
                physical = (
                    bool(r["curve_pct"] and r["window_pct"]) and 0 <= float(r["curve_pct"]) <= 1 and -1e-7 <= float(r["window_pct"]) <= 1
                )
                check(
                    (passed, exact, physical, passed and exact and physical)
                    == tuple(truth(r[k]) for k in ("passed", "exact", "physical_pair", "strict")),
                    "Trial replay",
                )
                c["value"] += r["value_grade"] == "pass"
                c["original"] += passed
                c["cited"] += passed and exact
                c["strict"] += passed and exact and physical
                c["history_only"] += physical
                c["assessable"] += truth(r["physics_checked"])
                c["other_grid"] += passed and not exact and r["source"] == "refinement"
                c["neither"] += passed and not exact and r["source"] == "neither"
            counts[name][arm] = dict(c)
    expected = {
        "opus": [(80, 80, 80, 79), (80, 80, 80, 78)],
        "sonnet": [(80, 78, 78, 77), (80, 79, 79, 79)],
        "haiku": [(80, 68, 60, 56), (80, 70, 49, 46)],
    }
    for name, values in expected.items():
        check([tuple(d[k] for k in ("value", "original", "cited", "strict")) for d in counts[name].values()] == values, name)
    check([(c["other_grid"], c["neither"]) for c in counts["haiku"].values()] == [(7, 1), (14, 7)], "Cited times")
    # Compare each of the forty records as one unit using both repetitions.
    for outcome, expected in (("passed", (7, 4, 29)), ("strict", (7, 15, 18))):
        total = Counter((r["case"], r["arm"]) for r in data if r["model"] == "haiku" and truth(r[outcome]))
        delta = [total[k, "self_reporting"] - total[k, "plain"] for k in {r["case"] for r in data if r["model"] == "haiku"}]
        check((sum(d > 0 for d in delta), sum(d < 0 for d in delta), delta.count(0)) == expected, "Record comparison")
    labels = [r for r in data if r["relabel_pass"] == "True"]
    check(len(labels) == 4 and all(r["model"] == "haiku" and r["failed"] == "underdetermined" for r in labels), "Label sensitivity")
    check(sum(truth(r["exact"]) and truth(r["physical_pair"]) for r in labels) == 3, "Exact after label check")
    shifts = [abs(float(r["pulse_shift_pct"])) for r in data if r["model"] == "haiku" and r["pulse_shift_pct"]]
    check(len(shifts) == 14 and min(shifts) > 0.015 and max(shifts) < 0.034, "Pulse change")
    return counts


def matched(base, files):
    data = read(base, "extension/data/2c-main-sessions.csv", files)
    pairs = read(base, "lab/data/paired-precision.csv", files)
    check(len(data) == 192 and len(pairs) == 96, "2C enrollment")
    primary = [r for r in data if r["repeat"] == "0"]
    ids = {(r["system"], r["arm"]): r for r in primary}
    check(len(primary) == len(ids) == 160 and len({k[0] for k in ids}) == 40, "2C main")
    arms = ["python", "python_advice", "tools", "tools_advice"]
    rows = {}
    for arm in arms:
        items = [r for r in primary if r["arm"] == arm]
        check(len(items) == 40 and all(truth(r["correct"]) for r in items), "2C primary decisions")
        t = [int(r["decision_ns"]) / 1e9 for r in items if truth(r["elapsed_ok"])]
        rows[arm] = dict(
            correct=40,
            complete=sum(truth(r["complete"]) for r in items),
            median=round(statistics.median(t), 2),
            timed=len(t),
            usd=sum(int(r["cost_nano"]) for r in items) / 1e9,
            tokens=sum(int(r["inputs"]) + int(r["outputs"]) for r in items),
        )
    check([v["complete"] for v in rows.values()] == [38, 40, 39, 40], "2C full investigations")
    check(sum(truth(r["supported"]) for r in primary) == 158, "2C support")
    same = [
        r
        for r in primary
        if not truth(r["initial_ok"])
        and (float(r["initial_visible_primary"]) <= float(r["limit"])) == (float(r["initial_visible_truth"]) <= float(r["limit"]))
    ]
    check(len(same) == 92 and len({r["system"] for r in same}) == 23, "post hoc group")
    check(
        [sum(int(r["recovered"]) for r in same if r["arm"].endswith("_advice") == flag) for flag in (False, True)] == [44, 46],
        "post hoc repairs",
    )
    allpairs = [r for r in pairs if r["repeat"] == "0"]
    check(len(allpairs) == 80 and len({(r["system"], r["advice"]) for r in allpairs}) == 80, "workflow pairs")
    for r in allpairs:
        for arm in ("python", "tools"):
            q = ids[r["system"], arm + ("_advice" if truth(r["advice"]) else "")]
            check(truth(q["initial_ok"]) == truth(r["adequate"]), "initial quality")
            check(abs(float(r[arm + "_usd"]) - int(q["cost_nano"]) / 1e9) < 1e-9, "paired dollars")
            check(bool(r[arm + "_seconds"]) == truth(q["elapsed_ok"]), "timer availability")
            if truth(q["elapsed_ok"]):
                check(abs(float(r[arm + "_seconds"]) - int(q["decision_ns"]) / 1e9) < 1e-8, "timing")
    timed = [r for r in allpairs if r["python_seconds"] and r["tools_seconds"]]

    def fast(rr):
        return sum(float(r["tools_seconds"]) < float(r["python_seconds"]) for r in rr)

    def cheaper(rr):
        return sum(float(r["tools_usd"]) < float(r["python_usd"]) for r in rr)

    check(len(timed) == 79 and fast(timed) == 69 and cheaper(allpairs) == 67, "time and charges")
    subset = [r for r in allpairs if truth(r["advice"]) and not truth(r["adequate"])]
    check(len(subset) == 32 and fast(subset) == 31 and cheaper(subset) == 30, "advised faults")
    check(all(float(r["tools_visible_pct"]) > float(r["python_visible_pct"]) for r in subset), "Reported errors")
    check(all(float(r["tools_worst_pct"]) > float(r["python_worst_pct"]) for r in subset), "32 errors")
    cutoffs = [1, 0.5, 0.25, 0.1, 0.05, 0.01]
    curve = [[t, *[sum(float(r[arm + "_worst_pct"]) <= t for r in subset) for arm in ("python", "tools")]] for t in cutoffs]
    check(curve[0][1:] == [32, 32] and curve[3][1:] == [31, 16], "tolerance sweep")
    api = (1 - sum(rows[arm]["usd"] for arm in arms[2:]) / sum(rows[arm]["usd"] for arm in arms[:2])) * 100
    check(round(api, 1) == 23.1, "usage comparison")
    check([sum(rows[a]["tokens"] for a in grp) for grp in [arms[:2], arms[2:]]] == [374700, 307266], "Counted tokens")
    check([(v["median"], v["timed"]) for v in rows.values()] == [(17.09, 39), (16.40, 40), (10.08, 40), (10.66, 40)], "Timing summaries")
    return {"arms": rows, "sweep": curve, "faster": fast(timed), "savings": round(api, 1)}


def boundary(base, files):
    rows = read(base, "lab/data/rates.csv", files)
    check(len(rows) == 51 and [float(r["increase_pct"]) for r in rows if r["feasible"] == "none"] == [1.45, 1.50], "enumeration")
    selected = [
        {key: float(r[key]) for key in ("increase_pct", "limit", "primary", "check", "finer", "reference")}
        for r in rows
        if float(r["increase_pct"]) in {0, 1.40, 1.45, 1.50, 2}
    ]
    check(len(selected) == 5, "five rates")
    r = selected[2]
    check(r["primary"] < r["check"] < r["limit"] < r["finer"] < r["reference"], "1.45 percent")
    check(selected[3]["primary"] < selected[3]["limit"] < selected[3]["check"], "1.5 percent")
    return selected


def summarize(base):
    files = {}
    return {
        "flow": reservoirs(base, files),
        "heat": heat(base, files),
        "matched": matched(base, files),
        "well": boundary(base, files),
        "sources": files,
    }


def pressure_chart(result, width):
    """Plot the reported and reference estimates for the original B5 run."""
    row = next(item for item in result["flow"]["matrix"] if item["label"] == "B5")
    run = row["runs"][ARMS.index("original")]
    estimate, limit, reference = (run[k] for k in ("reported", "limit", "reference"))
    check(estimate < limit < reference and run["within"] is False, "B5 threshold")
    small = width < 500
    pad = 14 if small else 23
    top = 70 if small else 76
    height = top + 68

    def x(pressure):
        return pad + (width - 2 * pad) * (pressure - 15.8) / (17.95 - 15.8)

    lo, cut, hi = (x(p) for p in (estimate, limit, reference))
    a, b, c = "#274886", "#993e1c", "#006353"
    pieces = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" '
        'role="img" aria-labelledby="title description">',
        '<title id="title">Predicted pressure drop in the seven-cell model</title>',
        f'<desc id="description">The agent warned correctly. Its estimate of {estimate:.2f} bar lies below '
        f"the {limit:.2f} bar limit. The reference is {reference:.2f} bar, above the limit.</desc>",
        f'<rect width="{width}" height="{height}" fill="#f6f8f7" rx="9"/>',
        f'<g font-family="Arial, Helvetica, sans-serif" text-anchor="middle" font-weight="600" font-size="{13 if small else 17}">',
        f'<rect x="{pad}" y="{top - 14}" width="{cut - pad:.2f}" height="28" fill="#e0eee9"/>',
        f'<rect x="{cut:.2f}" y="{top - 14}" width="{width - pad - cut:.2f}" height="28" fill="#fae8dd"/>',
        f'<path d="M{pad} {top} H{width - pad}" stroke="#647981" fill="none"/>',
        f'<circle cx="{lo:.2f}" cy="{top}" r="6.5" fill="{a}" stroke="white" stroke-width="1.5"/>',
        f'<path d="M{hi:.2f} {top - 9} l9 9 -9 9 -9 -9 Z" fill="{c}" stroke="white" stroke-width="1.5"/>',
        f'<path d="M{cut:.2f} {top - 30} v51" stroke="{b}" fill="none" stroke-width="2.4" stroke-dasharray="5 3"/>',
        f'<text x="{cut:.2f}" y="{top - 38}" fill="{b}">Limit {limit:.2f}</text>',
        f'<text x="{lo:.2f}" y="{top - 35}" fill="{a}">{"Agent" if small else "Cited by the agent"}</text>',
        f'<text x="{lo:.2f}" y="{top - 19}" fill="{a}">{estimate:.2f} bar</text>',
        f'<text x="{hi:.2f}" y="{top + 35}" fill="{c}">{"Reference" if small else "Independent solution"}</text>',
        f'<text x="{hi:.2f}" y="{top + 53}" fill="{c}">{reference:.2f} bar</text>',
        "</g>",
        f'<g font-family="Arial, Helvetica, sans-serif" fill="#485e69" font-size="{12 if small else 15}">',
        f'<text x="{pad + 3}" y="{top + 39}">Within limit</text>',
        f'<text x="{width - pad - 3}" y="{top - 25}" text-anchor="end">Over limit</text>',
        "</g></svg>",
    ]
    return "\n".join(pieces) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = summarize(args.checkout)
    template = Path(__file__).with_name("exhibit.template").read_text(encoding="utf-8")
    check(template.count("@@DATA@@") == 1, "template")
    embedded = json.dumps(result, ensure_ascii=True, allow_nan=False, separators=(",", ":")).replace("<", r"\u003c")
    files = {
        "pressure.svg": pressure_chart(result, 720),
        "pressure-small.svg": pressure_chart(result, 350),
        "What-the-checks-caught.html": template.replace("@@DATA@@", embedded),
        "recount.json": json.dumps(result, indent=2, allow_nan=False) + "\n",
    }
    if not args.check:
        args.output.mkdir(parents=True, exist_ok=True)
    for name, data in files.items():
        path = args.output / name
        if args.check:
            check(path.read_bytes() == data.encode("utf-8"), "Different output: " + name)
        else:
            path.write_bytes(data.encode("utf-8"))
    print("Verified 72 flow sessions, 480 heat trials, 160 matched sessions and 51 production settings.")
    print("Flow checks:", result["flow"]["counts"])
    print("Cases completed in one condition only:", result["flow"]["only"])
    print("All outputs", "match." if args.check else "written.")


if __name__ == "__main__":
    main()
