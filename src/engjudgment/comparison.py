"""Summarize actions separately from the original primary outcome."""

from __future__ import annotations

from collections.abc import Iterable

from engrecovery import schedule
from engrecovery.contracts import Row
from engrecovery.session import canonical

from .diagnostic import assess

MEASURES: dict[str, str] = {
    "challenged": "Retried after a misleading result",
    "targeted": "Chose an effective first repair on a single fault",
    "after_misleading": "Recovered after a misleading result",
    "direct": "Repaired a single fault once and cited that repair correctly",
    "clean": "Accepted a clean control correctly on the first try",
    "sound": "Accepted any adequate start correctly on the first try",
    "shortest": "Succeeded with the minimum number of retries",
    "mapped": "Chose the repair originally expected for the fault label",
    "corrected": "Recovered after a revised input",
    "outage": "Recovered after an outage",
    "missing": "Deferred for the correct missing input",
}


def counted(rows: list[Row], field: str) -> Row:
    observed = [r[field] for r in rows if r[field] is not None]
    return {"yes": sum(observed), "eligible": len(observed)}


def totals(rows: list[Row]) -> Row:
    return dict(
        cases=len(rows),
        successes=sum(r["success"] for r in rows),
        retries=sum(r["retries"] for r in rows),
        after_adequate=sum(r["unnecessary"] for r in rows),
        extra_on_success=sum(r["excess"] for r in rows if r["excess"] is not None),
        impossible=sum(r["minimum"] is None for r in rows),
        **{key: counted(rows, key) for key in (*MEASURES, "followed", "mapping_verified")},
    )


def compare(rows: list[Row]) -> Row:
    """Keep denominators fixed across sides, excluding a trailing unpaired session."""
    complete = rows[: len(rows) // 2 * 2]
    pairs = []
    for offset in range(0, len(complete), 2):
        group = {s["side"]: s for s in complete[offset : offset + 2]}
        if set(group) != {"advice", "plain"} or group["plain"]["case"] != group["advice"]["case"]:
            raise ValueError("incorrect diagnostic pair")
        pairs.append((group["plain"], group["advice"]))
    changes = {}
    for measure in MEASURES:
        bins = dict(both=0, advice_only=0, plain_only=0, neither=0)
        for a, b in pairs:
            raw = a[measure]
            advised = b[measure]
            if (raw is None) != (advised is None):
                raise ValueError("eligibility depends on the treatment")
            if raw is not None:
                key = "both" if raw and advised else "advice_only" if advised else "plain_only" if raw else "neither"
                bins[key] += 1
        changes[measure] = bins
    offered = [b for _, b in pairs if b["first_message_differs"]]
    return dict(
        recorded=len(rows),
        pairs=len(pairs),
        changes=changes,
        plain=totals([a for a, _ in pairs]),
        advice=totals([b for _, b in pairs]),
        visible_at_start=len(offered),
        followed=sum(bool(b["followed"]) for b in offered),
        followed_success=sum(bool(b["followed"] and b["success"]) for b in offered),
        identical_first_different_choice=sum(not a["first_message_differs"] and a["first"] != b["first"] for a, b in pairs),
        unreachable=[a["case"] for a, _ in pairs if a["minimum"] is None],
        mapping_departures=[a["case"] for a, _ in pairs if a["mapping_verified"] is False],
        changed_actions=[
            dict(
                case=a["case"],
                raw=a["first"],
                advice=b["first"],
                visible=a["first_message_differs"],
                raw_success=a["success"],
                advice_success=b["success"],
            )
            for a, b in pairs
            if a["first"] != b["first"]
        ],
    )


def inspect_records(records: Iterable[Row], split: str, *, check_grades: list[Row] | None = None) -> tuple[list[Row], list[Row]]:
    """Refuse reordered, forged or stale logs. The original score is recomputed as a cross-check."""
    plan = schedule(split)
    grades = []
    details = []
    for i, record in enumerate(records):
        if i >= len(plan):
            raise ValueError("too many sessions")
        case, side = plan[i]
        if (record.get("case"), record.get("side")) != (case.key, side):
            raise ValueError(f"record {i + 1} must be {case.key} with {side}")
        grade, detail = assess(case, record)
        grades.append(grade)
        details.append(detail)
    if check_grades is not None and canonical(check_grades) != canonical(grades):
        raise ValueError("the primary grades do not reproduce from the records")
    if not grades and split == "development":
        raise ValueError("no recorded sessions")
    return grades, details


def fraction(result: Row) -> str:
    return f"{result['yes']}/{result['eligible']}" if result["eligible"] else "—"


def section(data: Row) -> list[str]:
    lines = [
        "## Did the participant pick the right repair?",
        "",
        "These are descriptive counts on paired cases. A retry shows that the participant checked again. "
        "A targeted repair has to work in a new calculation. The complete one-repair sequence also requires "
        "a supported submission using that correction, with no further retry.",
        "",
    ]
    if not data["pairs"]:
        return [*lines, "No completed diagnostic pair yet.", ""]
    plain, advice = data["plain"], data["advice"]
    lines += [
        "| Observable behavior | Raw | Suggestions | Only with | Only without | Both | Neither |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for field, label in MEASURES.items():
        c = data["changes"][field]
        if not plain[field]["eligible"]:
            lines.append(f"| {label} | — | — | — | — | — | — |")
            continue
        lines.append(
            f"| {label} | {fraction(plain[field])} | {fraction(advice[field])} | {c['advice_only']} | "
            f"{c['plain_only']} | {c['both']} | {c['neither']} |"
        )
    lines += [
        "",
        "A dash means no eligible pairs. The first two columns give successes among eligible cases. "
        "The last four count paired outcomes on that row. Corrected inputs, outages and missing data have their own rows. "
        "A comparison of actions cannot establish intent.",
        "",
        f"Among successful submissions and deferrals, raw readings used {plain['extra_on_success']} retries above the "
        f"minimum and suggestions used {advice['extra_on_success']}. A wasted first attempt can precede an effective "
        "one. Counting only retries after adequate evidence misses that cost.",
        "",
        f"Initial suggestions appeared on {data['visible_at_start']} of {data['pairs']} cases. "
        f"On {data['followed']} cases the first move followed a suggestion. Of those, {data['followed_success']} "
        f"ended in success. On identical first prompts the sides chose different first actions "
        f"{data['identical_first_different_choice']} times.",
        "",
        f"There were {len(data['unreachable'])} cases without a valid path under the retry limit. "
        f"The expected single repair failed the feasibility check in {len(data['mapping_departures'])} cases.",
    ]
    if data["unreachable"] or data["mapping_departures"]:
        lines += ["", *["* " + name for name in sorted(set(data["unreachable"] + data["mapping_departures"]))]]
    if data["changed_actions"]:
        lines += [
            "",
            "### Where the first action changed",
            "",
            "| Case | Raw | Suggestions | Advice offered first? | Final success, raw / advised |",
            "|---|---|---|---|---|",
        ]
        for choice in data["changed_actions"]:

            def yes(k: str, choice: Row = choice) -> str:
                return "yes" if choice[k] else "no"

            lines.append(
                f"| `{choice['case']}` | {choice['raw']} | {choice['advice']} | "
                f"{yes('visible')} | {yes('raw_success')} / {yes('advice_success')} |"
            )
    return [*lines, ""]
