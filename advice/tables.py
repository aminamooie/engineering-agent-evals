"""Rebuild the detailed tables of the four Haiku studies: every count, time and cost by workflow."""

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
    "python_advice": "Python with advice",
    "tools": "Tools",
    "tools_advice": "Tools with advice",
    "python_long": "Python, long replies",
    "python_long_advice": "Python with advice, long replies",
    "radius": "Error bound only",
    "interval": "Error bound and interval",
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
        "Workflow|Sessions|Reports|Correct|Correct, not supported|Supported|Unneeded repairs|Complete",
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
    return table("Workflow|Timed sessions|Mean (s)|Median (s)|90th percentile (s)|Input tokens|Output tokens|Cost (USD)", entries)


def precision(s: Row) -> str:
    rows = []
    levels = ("1%", "0.5%", "0.25%", "0.1%", "0.05%", "0.01%")
    for k, r in s["arms"].items():
        a = r["precision"]
        counts = [a["within"][t] for t in levels]
        require(a["defective"] >= a["visible_available"] >= counts[0] and counts == sorted(counts, reverse=True), "quantity cuts")
        rows.append([NAMES[k], a["defective"], *counts])
    return table("Workflow|Faulty starts|" + "|".join(levels), rows)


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
    return table(
        "First compared with second|Only first complete|Only second complete|Same result|Timed pairs|First faster|"
        "Mean difference (s)|Median difference (s)",
        rows,
    )


def pressure(s: Row) -> str:
    content = [
        table(
            "Display|Sessions|First step right|All steps right|Estimate cited exactly|Complete|No report",
            (
                [NAMES[k], r["n"], r["first_right"], r["action_path"], r["exact"], r["complete"], r["no_report"]]
                for k, r in s["arms"].items()
            ),
        ),
        table(
            "Display|Asked for finer calculation|Needed it|Failed to ask|Asked without need|Withheld with reason|Should withhold|Withheld",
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
            "Display|Yes or no answers|Right|Wrong|Right, not supported|Timed sessions|Mean (s)|Median (s)|Tokens|Cost (USD)",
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
        "In this study a right yes or no is not supported if the interval around the last estimate still reaches across the limit.",
        "### Problem by problem",
        "Each row is one flow problem with eight different limits, so there are eight sessions per display. "
        "From a local copy, the links open the problem on an interactive page.",
    ]
    systems = json.loads(INDEX.read_text(encoding="utf-8"))["schedule"]["main"]["systems"]
    rows = []
    for i, system in enumerate(systems, 1):
        sub = s["systems"][system["key"]]
        require(all(sub[k]["n"] == 8 for k in ARMS), "system size")
        rows.append([f"[Problem {i}](precision.html#s{i}-clear_below)", *[sub[k]["complete"] for k in ARMS]])
    content.append(table("Complete sessions out of 8|Error bound only|Error bound and interval", rows))
    content.append(
        f"On {s['ties']} of the 96 questions, both displays led to the same result. Only the display without the interval was "
        f"complete on {s['radius_only']}, and only the one with it on {s['interval_only']}."
    )
    categories = (
        "Clear from the start, allow",
        "Clear from the start, reject",
        "Allow after a finer calculation",
        "Reject after a finer calculation",
        "The two starting estimates give different answers",
        "Both starting estimates wrongly allow the rate",
        "Still open after a finer calculation, limit above the estimate",
        "Still open after a finer calculation, limit below the estimate",
    )
    content.append(
        table(
            "Complete sessions out of 12|Error bound only|Error bound and interval",
            ([label, *[s["categories"][key][a]["complete"] for a in ARMS]] for label, key in zip(categories, CATEGORIES, strict=True)),
        )
    )
    return "\n\n".join(content)


def by_start(s: Row) -> str:
    """Two partitions of the same systems. Report both without pooling or testing subgroups."""
    arms = ("python", "python_advice", "tools", "tools_advice")
    strata = {
        "steady": "Heat: sound",
        "short": "Heat: recording far too short",
        "near": "Heat: recording slightly too short",
        "oscillation": "Heat: a temperature that swings up and down",
        "adequate": "Flow: sound",
        "misallocated": "Flow: fluid taken from the wrong cell",
        "small_gap": "Flow: time steps too long, results agree",
        "large_gap": "Flow: time steps too long, results differ",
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
        return table("Starting calculation|Problems|Python|Python with advice|Tools|Tools with advice", rows)

    rep = s["stability"]
    changes = rep["by_arm"]
    require(
        set(changes) == set(arms) and all(c["n"] == 8 and sum(c[k] for k in ("wins", "losses", "ties")) == 8 for c in changes.values()),
        "repeat coverage",
    )
    require(rep["n"] == 32 and sum(c["ties"] for c in changes.values()) == rep["same_grade"], "repeat agreement")
    return "\n\n".join(
        [
            "### Results by starting calculation",
            "The last four columns count complete sessions. Both tables divide the same 120 problems, first by the answer that the "
            "starting calculation suggests and then by its fault. The study was not designed to test these smaller groups separately.",
            split(status, ""),
            split(strata, "stratum/"),
            "### Repeated sessions",
            "Eight problems, one from each row of the last table, were repeated once in every workflow. "
            f"The first action was the same in {rep['same_action']} of 32 pairs, and the grade (complete or not) in "
            f"{rep['same_grade']}. A pair also counts as the same if neither session took a usable action, or if neither was "
            "complete. The main counts do not include these repeats.",
            table(
                "Workflow|Only first complete|Same grade|Only repeat complete",
                ([NAMES[key], changes[key]["losses"], changes[key]["ties"], changes[key]["wins"]] for key in arms),
            ),
        ]
    )


def render(results: Row) -> str:
    d, e, f, g = [results[key]["main"]["statistics"] for key in ("2D", "2E", "2F", "2G")]
    require((d["original"], e["original"], f["pooled"]["n"]) == (480, 160, 192) and g["original"] == 480, "main samples")
    lines = [
        "# Detailed tables for the Haiku studies",
        "[About these studies](README.md) · [Glossary](../docs/glossary.md) · [Interactive pages](../lab/README.md)",
        "These tables cover the main sessions of the four studies with Claude Haiku 5.5. Every session counts, including those "
        "that ended without a report. Pilot sessions are left out.",
        "## How to read the tables",
        "**Grades.** An answer is *correct* if it agrees with the reference. It is *supported* if the calculation behind it also "
        "passes every accuracy check and the report cites it exactly. A session is *complete* if its answer is supported and the "
        "agent did not replace a sound calculation. *Unneeded repairs* counts every replacement of a sound calculation, whether or "
        "not the rest of the session succeeded.",
        "**Times and costs.** The time runs from the first request to the final answer and includes the calculations that the agent "
        "saw. It leaves out the check on the second problem, which the agent never saw. Interrupted sessions have no time. The cost is "
        "the estimated charge for all replies, without local computing. Times also depend on how busy the service and my computer were.",
        "**Pairs.** Each problem was solved in every workflow, so two workflows can be compared problem by problem. A negative time "
        "difference means that the first one was faster. The median of the differences is not the difference of the two medians.",
        "**Accuracy.** These tables cover the sessions that began with a faulty calculation. Each session has four values, two "
        "resolutions on the problem itself and two on the second problem, and the largest of their errors decides. If the agent kept "
        "the starting calculation or took no usable action, the starting calculation counts. A missing calculation counts as a "
        "failure. The studies asked for 1%. I applied the stricter limits afterward.",
        "## Study 2D: advice with short replies",
        "Each workflow has 120 sessions with up to 4,096 tokens per reply. On the 24 sound calculations the list of suggestions was empty.",
        delivery(d),
        use(d),
        matched(
            {
                "Python with advice, Python without": d["combined"]["contrasts"]["python_advice minus python"],
                "Tools with advice, tools without": d["combined"]["contrasts"]["tools_advice minus tools"],
                "Tools, Python (both without advice)": d["combined"]["contrasts"]["tools minus python"],
                "Tools, Python (both with advice)": d["combined"]["contrasts"]["tools_advice minus python_advice"],
            }
        ),
        "### Accuracy on the 96 problems with a faulty start",
        precision(d),
        "### Heat and flow separately",
        table(
            "Problems and workflow|Sessions|Reports|Calculation passes|Supported|Complete",
            (
                [label + ", " + NAMES[k], r["n"], r["answered"], r["physical"], r["supported"], r["complete"]]
                for group, label in (("heat", "Heat"), ("flow", "Flow"))
                for k, r in d[group]["arms"].items()
            ),
        ),
        by_start(d),
        "## Study 2E: longer replies in Python",
        "The limit was 4,096 or 12,288 tokens per reply. All four rows use the same 40 problems, which are new and do not appear in 2D.",
        delivery(e),
        use(e),
        matched(
            {
                "Long replies, short replies (without advice)": e["comparisons"]["python"],
                "Long replies, short replies (with advice)": e["comparisons"]["python_advice"],
            }
        ),
        "### Accuracy on the 32 problems with a faulty start",
        precision(e),
        "## Study 2F: when to withhold judgment",
        "Both displays give the estimate, a bound on its error and the rule for deciding. One also prints the two ends of the "
        "resulting interval. The agent should withhold judgment if the interval still reaches across the limit after one finer "
        "calculation.",
        pressure(f),
        "## Study 2G: advice with long replies",
        "Each workflow has 120 sessions with up to 12,288 tokens per reply, on 120 new problems. The planned main comparison was "
        "Python with and without advice.",
        delivery(g),
        use(g),
        matched(
            {
                "Python with advice, Python without": g["combined"]["contrasts"]["python_advice minus python"],
                "Tools with advice, tools without": g["combined"]["contrasts"]["tools_advice minus tools"],
                "Tools, Python (both without advice)": g["combined"]["contrasts"]["tools minus python"],
                "Tools, Python (both with advice)": g["combined"]["contrasts"]["tools_advice minus python_advice"],
            }
        ),
        "### Accuracy on the 96 problems with a faulty start",
        precision(g),
        "### Heat and flow separately",
        table(
            "Problems and workflow|Sessions|Reports|Calculation passes|Supported|Complete",
            (
                [label + ", " + NAMES[k], r["n"], r["answered"], r["physical"], r["supported"], r["complete"]]
                for group, label in (("heat", "Heat"), ("flow", "Flow"))
                for k, r in g[group]["arms"].items()
            ),
        ),
        by_start(g),
        "## How to check the tables",
        "Run `python -m advice.tables --check` after [installing the package](../README.md#quick-start). "
        "The [guide to this folder](README.md) explains how the problems were chosen and what each comparison can show.",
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
