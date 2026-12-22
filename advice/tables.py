"""Rebuild a portable set of tables for readers who want the denominators and workflow costs."""

from __future__ import annotations

import argparse
import json
from collections.abc import Iterable
from pathlib import Path

from extension.curves import Row, require

from .__main__ import reproduce_all
from .resolution import ARMS, CATEGORIES, INDEX

HERE = Path(__file__).resolve().parent
NAMES = {
    "python": "Python",
    "python_advice": "Python + advice",
    "tools": "Specialist",
    "tools_advice": "Specialist + advice",
    "python_long": "Python, long",
    "python_long_advice": "Python, long + advice",
    "radius": "Radius",
    "interval": "Endpoints",
}


def table(header: str, rows: Iterable[list[object]]) -> str:
    cols = header.split("|")
    lines = ["| " + header.replace("|", " | ") + " |", "|---" + "|---:" * (len(cols) - 1) + "|"]
    for row in rows:
        require(len(row) == len(cols), "table columns")
        lines.append("| " + " | ".join(str(x) for x in row) + " |")
    require(len(lines) > 2, "empty table")
    return "\n".join(lines)


def delivery(s: Row) -> str:
    return table(
        "Workflow|Starts|Reports|Correct|Correct, unsupported|Supported|Extra|Complete",
        (
            [NAMES[k], r["n"], r["answered"], r["correct"], r["unsupported_correct"], r["supported"], r["extra"], r["complete"]]
            for k, r in s["arms"].items()
        ),
    )


def use(s: Row) -> str:
    entries = []
    for k, r in s["arms"].items():
        t = r["times"]
        d = t["phases"]["decision"]
        entries.append(
            [
                NAMES[k],
                t["n"],
                f"{d['mean']:.2f}",
                f"{d['p50']:.2f}",
                f"{d['p90']:.2f}",
                f"{r['input_tokens']:,}",
                f"{r['output_tokens']:,}",
                f"{r['cost_usd']:.6f}",
            ]
        )
    return table("Workflow|Timed|Mean s|Median s|90th percentile s|Input|Output|USD", entries)


def precision(s: Row) -> str:
    rows = []
    levels = ("1%", "0.5%", "0.25%", "0.1%", "0.05%", "0.01%")
    for k, r in s["arms"].items():
        a = r["precision"]
        counts = [a["within"][t] for t in levels]
        require(a["defective"] >= a["visible_available"] >= counts[0] and counts == sorted(counts, reverse=True), "quantity cuts")
        rows.append([NAMES[k], a["defective"], *counts])
    return table("Workflow|Defective starts|" + "|".join(levels), rows)


def matched(contrasts: dict[str, Row]) -> str:
    rows = []
    for label, pair in contrasts.items():
        require(pair["wins"] + pair["losses"] + pair["ties"] == pair["n"], "matched outcomes")
        rows.append(
            [
                label,
                pair["wins"],
                pair["losses"],
                pair["ties"],
                pair["timing_n"],
                pair["faster"],
                f"{pair['mean_difference_s']:+.2f}",
                f"{pair['median_difference_s']:+.2f}",
            ]
        )
    return table("Left minus right|Only left|Only right|Ties|Timed pairs|Left faster|Mean Δ s|Median Δ s", rows)


def pressure(s: Row) -> str:
    content = [
        table(
            "Display|Starts|First action right|Full path right|Exact citations|Complete|No report",
            (
                [NAMES[k], r["n"], r["first_right"], r["action_path"], r["exact"], r["complete"], r["no_report"]]
                for k, r in s["arms"].items()
            ),
        ),
        table(
            "Display|Refined|Needed|Missed|Extra|Justified deferrals|Required deferrals|All deferrals",
            (
                [
                    NAMES[k],
                    r["changed"],
                    r["required"],
                    r["missed_refinement"],
                    r["extra"],
                    r["warranted_withholding"],
                    r["should_withhold"],
                    r["withheld"],
                ]
                for k, r in s["arms"].items()
            ),
        ),
        table(
            "Display|Binary decisions|Physically right|Wrong|Right but unsupported|Timed|Mean s|Median s|Tokens|USD",
            (
                [
                    NAMES[k],
                    r["binary"],
                    r["true_binary"],
                    r["wrong_binary"],
                    r["unsupported_binary"] - r["wrong_binary"],
                    r["timed"],
                    f"{r['mean_s']:.2f}",
                    f"{r['median_s']:.2f}",
                    f"{r['tokens']:,}",
                    f"{r['cost_usd']:.6f}",
                ]
                for k, r in s["arms"].items()
            ),
        ),
        "A correct binary decision is unsupported here if the last interval still spans both answers. "
        "Exact citations and the cost of needless refinement are scored separately.",
        "### Where the paths diverge",
        "Each row below follows one physical system under eight limits. Each display has eight sessions per row. "
        "Open a system to see the estimates and try changing the operating limit.",
    ]
    systems = json.loads(INDEX.read_text(encoding="utf-8"))["schedule"]["main"]["systems"]
    rows = []
    for i, system in enumerate(systems, 1):
        sub = s["systems"][system["key"]]
        require(all(sub[k]["n"] == 8 for k in ARMS), "system size")
        rows.append([f"[System {i}](precision.html#s{i}-clear_below)", *[sub[k]["complete"] for k in ARMS]])
    content.append(table("Complete paths|Radius|Endpoints", rows))
    content.append(
        f"Across 96 matched questions, only the radius display passed in {s['radius_only']}, only the endpoints display "
        f"passed in {s['interval_only']} and {s['ties']} were tied. A tie includes two unsuccessful investigations."
    )
    categories = (
        "Clear, allow",
        "Clear, reject",
        "Near, allow after refinement",
        "Near, reject after refinement",
        "Starting estimates disagree",
        "Both estimates favor an unsafe approval",
        "Still uncertain, higher limit",
        "Still uncertain, lower limit",
    )
    content.append(
        table(
            "Complete paths out of 12|Radius|Endpoints",
            ([label, *[s["categories"][key][a]["complete"] for a in ARMS]] for label, key in zip(categories, CATEGORIES, strict=True)),
        )
    )
    return "\n\n".join(content)


def by_start(s: Row) -> str:
    """Two partitions of the same systems. Report both without pooling or testing subgroups."""
    arms = ("python", "python_advice", "tools", "tools_advice")
    strata = {
        "steady": "Heat, sound",
        "short": "Heat, short window",
        "near": "Heat, almost long enough",
        "oscillation": "Heat, oscillating",
        "adequate": "Pressure, sound",
        "misallocated": "Misplaced withdrawal",
        "small_gap": "Pressure estimates close",
        "large_gap": "Pressure estimates far apart",
    }
    status = {"adequate": "Sound", "right_but_inadequate": "Faulty, right answer", "wrong": "Faulty, wrong answer"}

    def split(labels: dict[str, str], prefix: str) -> str:
        rows: list[list[object]] = []
        totals = {key: 0 for key in arms}
        assigned = 0
        for name, label in labels.items():
            sub = s["subsets"][prefix + name]["arms"]
            n = sub["python"]["n"]
            require(n > 0 and set(sub) == set(arms) and all(row["n"] == n for row in sub.values()), "unmatched subset")
            assigned += n
            for key in arms:
                require(0 <= sub[key]["complete"] <= n, "subset count")
                totals[key] += sub[key]["complete"]
            rows.append([label, n, *(sub[key]["complete"] for key in arms)])
        require(all(totals[k] == s["arms"][k]["complete"] and assigned == s["arms"][k]["n"] for k in arms), "subset totals")
        return table("Starting calculation|Systems|Python|Python + advice|Specialist|Specialist + advice", rows)

    rep = s["stability"]
    changes = rep["by_arm"]
    require(
        set(changes) == set(arms) and all(c["n"] == 8 and sum(c[k] for k in ("wins", "losses", "ties")) == 8 for c in changes.values()),
        "repeat coverage",
    )
    require(rep["n"] == 32 and sum(c["ties"] for c in changes.values()) == rep["same_grade"], "repeat agreement")
    return "\n\n".join(
        [
            "### What was already right?",
            "Each number after **Systems** is a count of complete investigations. "
            "Each table splits the same 120 systems in a different way. These are descriptive comparisons.",
            split(status, ""),
            split(strata, "stratum/"),
            "### What changed on a second run?",
            "The same eight systems, one from each row of the last table, were each run again in every workflow. "
            f"The first action matched in {rep['same_action']}/32 and the pass or fail grade matched in {rep['same_grade']}/32. "
            "An action match includes two attempts where neither produced a usable action. "
            "An unchanged grade includes two failures. These repeats are excluded from the main counts.",
            table(
                "Workflow|First run only passed|Both grades alike|Repeat only passed",
                ([NAMES[key], changes[key]["losses"], changes[key]["ties"], changes[key]["wins"]] for key in arms),
            ),
        ]
    )


def render(results: Row) -> str:
    d, e, f, g = [results[key]["main"]["statistics"] for key in ("2D", "2E", "2F", "2G")]
    require((d["original"], e["original"], f["pooled"]["n"]) == (480, 160, 192) and g["original"] == 480, "main samples")
    lines = [
        "# The work behind each score",
        "[Read the findings](README.md) · [Inspect a matched case](index.html) · [Try a pressure decision](precision.html)",
        "These tables follow Claude Haiku 5.5 on the main samples. Pilots and repeated sessions are separate. "
        "Each row counts all assigned sessions, even when no decision arrived. A complete investigation needs a supported "
        "conclusion and restraint. **Extra** counts every unnecessary intervention, including those with another problem.",
        "Decision times include the calls and any calculation visible to the agent. Validation on an input the agent could "
        "not see is timed separately. The time columns omit interrupted or clock-flagged sessions. All replies count toward "
        "tokens and estimated model charges. The cost excludes local computation. Absolute times depend on service and host load.",
        "In each contrast, **Only left** and **Only right** count pairs where just that workflow completed the investigation. "
        "A negative time difference means the left workflow finished sooner. These are paired differences in elapsed seconds. "
        "Subtracting the two separate medians would usually give a different answer.",
        "### Reading the numerical thresholds",
        "For every initially defective investigation, take the largest relative error in the last primary and finer quantities "
        "on the original and changed inputs. The tables count how many pass each cutoff. When an agent retains an inherited "
        "calculation or gives no usable action, the inherited calculation remains on record. A missing calculation cannot pass. "
        "The quantity check alone can pass without a report or with poor physical support. Only 1% was requested. The other "
        "columns apply stricter tolerances afterward to the same numbers.",
        "## 2D · Advice at a common ceiling",
        "Each workflow had 120 cases with at most 4,096 tokens per reply. Advice was silent on the 24 adequate systems.",
        delivery(d),
        use(d),
        matched(
            {
                "Python with advice minus without": d["combined"]["contrasts"]["python_advice minus python"],
                "Specialist with advice minus without": d["combined"]["contrasts"]["tools_advice minus tools"],
                "Specialist minus Python, no advice": d["combined"]["contrasts"]["tools minus python"],
                "Specialist minus Python, advice": d["combined"]["contrasts"]["tools_advice minus python_advice"],
            }
        ),
        "### Quantity accuracy on the 96 initially defective systems",
        precision(d),
        "### Where the completion counts came from",
        table(
            "Domain and workflow|Assigned|Reports|Physically adequate|Supported|Complete",
            (
                [label + " · " + NAMES[k], r["n"], r["answered"], r["physical"], r["supported"], r["complete"]]
                for group, label in (("heat", "Heat"), ("flow", "Flow"))
                for k, r in d[group]["arms"].items()
            ),
        ),
        by_start(d),
        "## 2E · Python with more room to reply",
        "Short means 4,096 tokens and long means 12,288. The same 40 systems appear in all four rows. They differ from 2D.",
        delivery(e),
        use(e),
        matched({"Long minus short, no advice": e["comparisons"]["python"], "Long minus short, advice": e["comparisons"]["python_advice"]}),
        "### Quantity accuracy on the 32 initially defective systems",
        precision(e),
        "## 2F · A decision near the operating limit",
        "Both displays include the estimate, radius and rule. One also prints the two endpoints. Withholding a verdict is "
        "correct when one refinement has been used and the remaining interval permits both decisions.",
        pressure(f),
        "## 2G · Advice at 12,288 tokens per reply",
        "Every arm used the same response ceiling on 120 new systems. Only the Python advice comparison was primary.",
        delivery(g),
        use(g),
        matched(
            {
                "Python with advice minus without": g["combined"]["contrasts"]["python_advice minus python"],
                "Specialist with advice minus without": g["combined"]["contrasts"]["tools_advice minus tools"],
                "Specialist minus Python, no advice": g["combined"]["contrasts"]["tools minus python"],
                "Specialist minus Python, advice": g["combined"]["contrasts"]["tools_advice minus python_advice"],
            }
        ),
        "### Quantity accuracy on the 96 initially defective systems",
        precision(g),
        "### Where the completion counts came from",
        table(
            "Domain and workflow|Assigned|Reports|Physically adequate|Supported|Complete",
            (
                [label + " · " + NAMES[k], r["n"], r["answered"], r["physical"], r["supported"], r["complete"]]
                for group, label in (("heat", "Heat"), ("flow", "Flow"))
                for k, r in g[group]["arms"].items()
            ),
        ),
        by_start(g),
        "## How to check the tables",
        "Run `python -m advice.tables --check` after [installing the core package](../README.md#quick-start). "
        "The [protocols and interpretation](README.md) explain the sampling and scope of each comparison.",
    ]
    return "\n\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Compare the saved tables and exit")
    args = parser.parse_args()
    path = HERE / "Tables.md"
    text = render(reproduce_all())
    if args.check:
        require(path.read_text(encoding="utf-8") == text, "Haiku results tables changed")
    else:
        path.write_text(text, encoding="utf-8")
    print("Reproduced the four main samples and the workflow tables.")


if __name__ == "__main__":
    main()
